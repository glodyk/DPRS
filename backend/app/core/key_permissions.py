"""Restrict and check access to the audit key files (ARCHITECTURE §6.1).

* Linux/WSL/macOS: folder ``0700``, file ``0600``, owned by the running user.
* Windows: a protected DACL (no inherited entries) with one entry granting full access to
  the account that runs DPRS. Done with the Win32 security API through ``ctypes``: no
  Administrator rights (the owner may always change the DACL of their own file), no
  external tool, and no parsing of localized ``icacls`` output.

``restrict`` never raises for permission problems: the caller reports them through
``is_restricted`` (health ``AUDIT_KEY_PERMISSIONS``). Paths are never logged.
"""

from __future__ import annotations

import os
import stat
import sys
from collections.abc import Callable
from pathlib import Path

IS_WINDOWS = os.name == "nt"


# POSIX ---------------------------------------------------------------------------------
def _posix_restrict(path: Path, *, directory: bool) -> None:
    os.chmod(path, 0o700 if directory else 0o600)


def _posix_is_restricted(path: Path) -> bool:
    st = path.stat()
    owner_ok = not hasattr(os, "getuid") or st.st_uid == os.getuid()
    return owner_ok and stat.S_IMODE(st.st_mode) & 0o077 == 0


# Windows -------------------------------------------------------------------------------
if sys.platform == "win32":  # pragma: no cover - exercised by the windows-latest CI job
    import ctypes
    from ctypes import wintypes

    _advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    _TOKEN_QUERY = 0x0008
    _TOKEN_USER_CLASS = 1
    _SE_FILE_OBJECT = 1
    _DACL_SECURITY_INFORMATION = 0x00000004
    _PROTECTED_DACL_SECURITY_INFORMATION = 0x80000000
    _ACL_REVISION = 2
    _FILE_ALL_ACCESS = 0x001F01FF
    _OBJECT_INHERIT_ACE = 0x1
    _CONTAINER_INHERIT_ACE = 0x2
    _INHERIT_ONLY_ACE = 0x8
    _ACCESS_ALLOWED_ACE_TYPE = 0
    _ACL_SIZE_INFORMATION_CLASS = 2

    class _SidAndAttributes(ctypes.Structure):
        _fields_ = [("Sid", ctypes.c_void_p), ("Attributes", wintypes.DWORD)]

    class _AclSizeInformation(ctypes.Structure):
        _fields_ = [
            ("AceCount", wintypes.DWORD),
            ("AclBytesInUse", wintypes.DWORD),
            ("AclBytesFree", wintypes.DWORD),
        ]

    class _AceHeader(ctypes.Structure):
        _fields_ = [
            ("AceType", ctypes.c_ubyte),
            ("AceFlags", ctypes.c_ubyte),
            ("AceSize", ctypes.c_ushort),
        ]

    _advapi32.OpenProcessToken.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.HANDLE),
    ]
    _advapi32.GetTokenInformation.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    ]
    _advapi32.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.LPWSTR)]
    _advapi32.GetLengthSid.argtypes = [ctypes.c_void_p]
    _advapi32.GetLengthSid.restype = wintypes.DWORD
    _advapi32.InitializeAcl.argtypes = [ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD]
    _advapi32.AddAccessAllowedAceEx.argtypes = [
        ctypes.c_void_p,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_void_p,
    ]
    _advapi32.SetNamedSecurityInfoW.argtypes = [
        wintypes.LPWSTR,
        ctypes.c_int,
        wintypes.DWORD,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
    ]
    _advapi32.SetNamedSecurityInfoW.restype = wintypes.DWORD
    _advapi32.GetNamedSecurityInfoW.argtypes = [
        wintypes.LPCWSTR,
        ctypes.c_int,
        wintypes.DWORD,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_void_p),
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_void_p),
    ]
    _advapi32.GetNamedSecurityInfoW.restype = wintypes.DWORD
    _advapi32.GetAclInformation.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.c_int,
    ]
    _advapi32.GetAce.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p)]
    _kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    _kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    def _check(ok: int) -> None:
        if not ok:
            raise ctypes.WinError(ctypes.get_last_error())  # type: ignore[attr-defined,unused-ignore]

    def _sid_to_string(psid: int | None) -> str:
        out = wintypes.LPWSTR()
        _check(_advapi32.ConvertSidToStringSidW(psid, ctypes.byref(out)))
        try:
            return str(out.value)
        finally:
            _kernel32.LocalFree(out)

    def _with_user_sid[T](fn: Callable[[int], T]) -> T:
        token = wintypes.HANDLE()
        _check(
            _advapi32.OpenProcessToken(
                _kernel32.GetCurrentProcess(), _TOKEN_QUERY, ctypes.byref(token)
            )
        )
        try:
            size = wintypes.DWORD()
            _advapi32.GetTokenInformation(token, _TOKEN_USER_CLASS, None, 0, ctypes.byref(size))
            buf = ctypes.create_string_buffer(size.value)
            _check(
                _advapi32.GetTokenInformation(
                    token, _TOKEN_USER_CLASS, ctypes.addressof(buf), size, ctypes.byref(size)
                )
            )
            user = ctypes.cast(buf, ctypes.POINTER(_SidAndAttributes)).contents
            return fn(int(user.Sid))
        finally:
            _kernel32.CloseHandle(token)

    def current_user_sid() -> str:
        return _with_user_sid(_sid_to_string)

    def _windows_restrict(path: Path, *, directory: bool) -> None:
        def apply(psid: int) -> None:
            acl_size = 8 + 12 - 4 + _advapi32.GetLengthSid(psid) + 8
            acl = ctypes.create_string_buffer(acl_size)
            acl_ptr = ctypes.addressof(acl)
            _check(_advapi32.InitializeAcl(acl_ptr, acl_size, _ACL_REVISION))
            flags = _OBJECT_INHERIT_ACE | _CONTAINER_INHERIT_ACE if directory else 0
            _check(
                _advapi32.AddAccessAllowedAceEx(
                    acl_ptr, _ACL_REVISION, flags, _FILE_ALL_ACCESS, psid
                )
            )
            rc = _advapi32.SetNamedSecurityInfoW(
                str(path),
                _SE_FILE_OBJECT,
                _DACL_SECURITY_INFORMATION | _PROTECTED_DACL_SECURITY_INFORMATION,
                None,
                None,
                acl_ptr,
                None,
            )
            if rc != 0:
                raise ctypes.WinError(rc)  # type: ignore[attr-defined,unused-ignore]

        _with_user_sid(apply)

    def allowed_sids(path: Path) -> list[str] | None:
        """SIDs granted access by the DACL; ``None`` for a NULL DACL (everyone)."""
        dacl = ctypes.c_void_p()
        sd = ctypes.c_void_p()
        rc = _advapi32.GetNamedSecurityInfoW(
            str(path),
            _SE_FILE_OBJECT,
            _DACL_SECURITY_INFORMATION,
            None,
            None,
            ctypes.byref(dacl),
            None,
            ctypes.byref(sd),
        )
        if rc != 0:
            raise ctypes.WinError(rc)  # type: ignore[attr-defined,unused-ignore]
        try:
            if not dacl.value:
                return None
            info = _AclSizeInformation()
            _check(
                _advapi32.GetAclInformation(
                    dacl, ctypes.byref(info), ctypes.sizeof(info), _ACL_SIZE_INFORMATION_CLASS
                )
            )
            sids: list[str] = []
            for i in range(info.AceCount):
                ace = ctypes.c_void_p()
                _check(_advapi32.GetAce(dacl, i, ctypes.byref(ace)))
                header = ctypes.cast(ace, ctypes.POINTER(_AceHeader)).contents
                if header.AceFlags & _INHERIT_ONLY_ACE:
                    continue
                if header.AceType != _ACCESS_ALLOWED_ACE_TYPE:
                    if header.AceType == 1:  # access-denied entries only remove access
                        continue
                    sids.append(f"<ace type {header.AceType}>")
                    continue
                sids.append(_sid_to_string((ace.value or 0) + 8))  # header + ACCESS_MASK
            return sids
        finally:
            _kernel32.LocalFree(sd)

    def _windows_is_restricted(path: Path) -> bool:
        sids = allowed_sids(path)
        return sids is not None and len(sids) > 0 and set(sids) == {current_user_sid()}


# Public API ----------------------------------------------------------------------------
def restrict(path: Path, *, directory: bool) -> bool:
    """Restrict ``path`` to the running user. Returns False if the OS refused."""
    try:
        if sys.platform == "win32":
            _windows_restrict(path, directory=directory)
        else:
            _posix_restrict(path, directory=directory)
    except OSError:
        return False
    return True


def is_restricted(path: Path) -> bool:
    """True if only the running user can access ``path``."""
    try:
        if sys.platform == "win32":
            return _windows_is_restricted(path)
        return _posix_is_restricted(path)
    except OSError:
        return False
