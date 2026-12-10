"""Show exactly what DuckDB and the OS report when the database file is held by another process.

    uv run python scripts/diagnose_lock.py

Uses a throw-away database in a temp directory (no DPRS data is touched). Prints one line per
observation; with --gha the lines are emitted as GitHub Actions annotations.
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import duckdb

GHA = "--gha" in sys.argv


_LINES: list[str] = []


def out(label: str, value: object) -> None:
    text = f"{label}: {value!r}".replace("\r", "\\r").replace("\n", "\\n")
    _LINES.append(text)
    if not GHA:
        print(text, flush=True)


def flush_gha() -> None:
    # GitHub keeps only a few annotations per step: emit everything as ONE annotation.
    body = "%0A".join(line.replace("%", "%25") for line in _LINES)
    print(f"::notice title=diagnose_lock::{body}", flush=True)


HOLDER = (
    "import sys, time, duckdb\n"
    "con = duckdb.connect(sys.argv[1])\n"
    "con.execute('CREATE TABLE IF NOT EXISTS t (i INTEGER)')\n"
    "print('READY', flush=True)\n"
    "sys.stdin.read()\n"
)


def try_duckdb(path: Path, read_only: bool) -> None:
    try:
        duckdb.connect(str(path), read_only=read_only).close()
        out(f"duckdb read_only={read_only}", "OPENED")
    except Exception as exc:  # noqa: BLE001
        out(f"duckdb read_only={read_only} type", f"{type(exc).__module__}.{type(exc).__name__}")
        out(f"duckdb read_only={read_only} mro", [c.__name__ for c in type(exc).__mro__])
        out(f"duckdb read_only={read_only} str", str(exc))
        skip = ("args", "with_traceback", "add_note")
        attrs = {k: getattr(exc, k) for k in dir(exc) if not k.startswith("_") and k not in skip}
        out(f"duckdb read_only={read_only} attrs", attrs)


def try_python_open(path: Path) -> None:
    for mode in ("rb", "r+b"):
        try:
            with open(path, mode):
                pass
            out(f"python open {mode}", "OK")
        except OSError as exc:
            out(f"python open {mode}", (exc.errno, getattr(exc, "winerror", None), exc.strerror))


def try_createfile(path: Path) -> None:
    if os.name != "nt":
        return
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = ctypes.c_void_p
    GENERIC_READ, GENERIC_WRITE = 0x80000000, 0x40000000
    combos = {
        "R share=R": (GENERIC_READ, 1),
        "R share=RW": (GENERIC_READ, 3),
        "R share=RWD": (GENERIC_READ, 7),
        "RW share=0": (GENERIC_READ | GENERIC_WRITE, 0),
        "RW share=R": (GENERIC_READ | GENERIC_WRITE, 1),
        "attrs only share=RWD": (0, 7),
    }
    for name, (access, share) in combos.items():
        h = k32.CreateFileW(str(path), access, share, None, 3, 0x80, None)
        if h in (None, ctypes.c_void_p(-1).value):
            out(f"CreateFileW {name}", f"FAIL winerror={ctypes.get_last_error()}")
        else:
            k32.CloseHandle(ctypes.c_void_p(h))
            out(f"CreateFileW {name}", "OK")


def main() -> None:
    out("platform", (sys.platform, sys.version, duckdb.__version__))
    if os.name == "nt":
        out("ui language", ctypes.windll.kernel32.GetUserDefaultUILanguage())
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.duckdb"
        duckdb.connect(str(path)).close()
        out("--- no holder", "")
        try_duckdb(path, True)
        holder = subprocess.Popen(
            [sys.executable, "-c", HOLDER, str(path)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )
        assert holder.stdout is not None and holder.stdout.readline().strip() == "READY"
        out("--- held by other process pid", holder.pid)
        try_duckdb(path, True)
        try_duckdb(path, False)
        try_python_open(path)
        try_createfile(path)
        holder.communicate("")
        time.sleep(0.5)
        out("--- holder stopped", holder.returncode)
        try_duckdb(path, True)
        try_python_open(path)
        out("--- same process, two connections", "")
        con = duckdb.connect(str(path))
        try_duckdb(path, True)
        try:
            duckdb.connect(str(path), config={"threads": 1}).close()
            out("same process different config", "OPENED")
        except Exception as exc:  # noqa: BLE001
            out("same process different config", f"{type(exc).__name__}: {exc}")
        con.close()


if __name__ == "__main__":
    try:
        main()
    finally:
        if GHA:
            flush_gha()
