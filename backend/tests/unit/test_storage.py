from pathlib import Path

import pytest

from app.core.errors import InvalidIdError, PathOutsideRootError
from app.core.ids import new_id
from app.core.storage import Storage, atomic_write_text, resolve_within


def test_layout_and_document_paths(tmp_path: Path) -> None:
    storage = Storage(tmp_path / "data")
    storage.ensure_layout()
    for sub in ("documents", "exports", "temp", "logs"):
        assert (tmp_path / "data" / sub).is_dir()

    doc_id = new_id()
    assert storage.document_dir(doc_id) == tmp_path / "data" / "documents" / doc_id
    assert storage.document_markdown_path(doc_id).name == "document.md"
    assert storage.document_meta_path(doc_id).name == "meta.json"
    assert storage.page_text_path(doc_id, 7).name == "0007.txt"
    with pytest.raises(ValueError):
        storage.page_text_path(doc_id, 0)


@pytest.mark.parametrize("bad", ["../etc", "x", "", "0193-not-uuid", "../" + new_id()])
def test_document_dir_rejects_invalid_ids(tmp_path: Path, bad: str) -> None:
    with pytest.raises(InvalidIdError):
        Storage(tmp_path).document_dir(bad)


@pytest.mark.parametrize(
    "bad",
    [
        "../outside.txt",
        "a/../../outside.txt",
        "/etc/passwd",
        "C:/Windows/win.ini",
        "\\\\server\\share\\x.pdf",
    ],
)
def test_resolve_within_rejects_traversal(tmp_path: Path, bad: str) -> None:
    with pytest.raises(PathOutsideRootError):
        resolve_within(tmp_path, bad)


def test_resolve_within_rejects_symlink_escape(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    try:
        (root / "link").symlink_to(outside, target_is_directory=True)
    except OSError:  # Windows without Developer Mode/admin cannot create symlinks
        pytest.skip("symlinks not permitted on this system")
    with pytest.raises(PathOutsideRootError):
        resolve_within(root, "link/file.pdf")


def test_resolve_within_accepts_nested(tmp_path: Path) -> None:
    result = resolve_within(tmp_path, "RSUD KEDIRI/RAWAT_JALAN/SEP 001.pdf")
    assert result == (tmp_path / "RSUD KEDIRI" / "RAWAT_JALAN" / "SEP 001.pdf").resolve()


def test_atomic_write_leaves_no_temp_files(tmp_path: Path) -> None:
    target = tmp_path / "a" / "b.md"
    atomic_write_text(target, "PAGE 1\nhalo dunia")
    atomic_write_text(target, "PAGE 1\nversi 2")
    assert target.read_text(encoding="utf-8") == "PAGE 1\nversi 2"
    assert sorted(p.name for p in target.parent.iterdir()) == ["b.md"]


def test_clean_temp_only_touches_temp(tmp_path: Path) -> None:
    storage = Storage(tmp_path)
    storage.ensure_layout()
    (storage.temp_dir / "leftover.png").write_bytes(b"x")
    keep = storage.exports_dir / "keep.xlsx"
    keep.write_bytes(b"x")
    storage.clean_temp()
    assert list(storage.temp_dir.iterdir()) == []
    assert keep.exists()
