"""Icon import hardening tests."""
from __future__ import annotations

import pytest

from agentops import icons as icons_mod
from agentops import paths as paths_mod
from agentops.icons import IconImportError, delete_icon, import_icon, list_icons


@pytest.fixture
def icons_home(tmp_path, monkeypatch):
    icons_dir = tmp_path / ".agentops" / "icons"
    icons_dir.mkdir(parents=True)
    monkeypatch.setattr(paths_mod, "ICONS_DIR", icons_dir)
    monkeypatch.setattr(icons_mod, "ICONS_DIR", icons_dir)
    return icons_dir


PNG_MAGIC = b"\x89PNG\r\n\x1a\n" + b"\x00" * 8


def test_import_png_accepted(tmp_path, icons_home):
    src = tmp_path / "My Logo.png"
    src.write_bytes(PNG_MAGIC + b"rest")

    filename = import_icon(src)

    assert filename == "My-Logo.png"
    assert (icons_home / filename).exists()


def test_import_svg_accepted(tmp_path, icons_home):
    src = tmp_path / "icon.svg"
    src.write_text("<svg xmlns='...'/>")
    assert import_icon(src) == "icon.svg"


def test_import_rejects_bad_extension(tmp_path, icons_home):
    src = tmp_path / "evil.sh"
    src.write_text("#!/bin/sh\nrm -rf /\n")
    with pytest.raises(IconImportError, match="unsupported"):
        import_icon(src)


def test_import_rejects_magic_mismatch(tmp_path, icons_home):
    src = tmp_path / "fake.png"
    src.write_bytes(b"this is not a png")
    with pytest.raises(IconImportError, match="contents"):
        import_icon(src)


def test_import_rejects_oversize(tmp_path, icons_home, monkeypatch):
    monkeypatch.setattr(icons_mod, "MAX_ICON_BYTES", 16)
    src = tmp_path / "big.png"
    src.write_bytes(PNG_MAGIC + b"x" * 100)
    with pytest.raises(IconImportError, match="too large"):
        import_icon(src)


def test_import_rejects_empty(tmp_path, icons_home):
    src = tmp_path / "empty.png"
    src.write_bytes(b"")
    with pytest.raises(IconImportError, match="empty"):
        import_icon(src)


def test_import_collision_suffix(tmp_path, icons_home):
    src1 = tmp_path / "logo.png"
    src1.write_bytes(PNG_MAGIC)
    src2 = tmp_path / "logo.png"  # same stem
    src2.write_bytes(PNG_MAGIC)

    f1 = import_icon(src1)
    f2 = import_icon(src2)
    assert f1 == "logo.png"
    assert f2 == "logo-1.png"
    assert (icons_home / f2).exists()


def test_delete_icon_inside_dir(icons_home):
    (icons_home / "a.svg").write_text("<svg/>")
    assert delete_icon("a.svg") is True
    assert not (icons_home / "a.svg").exists()


def test_delete_icon_rejects_traversal(icons_home):
    with pytest.raises(IconImportError):
        delete_icon("../evil")
    with pytest.raises(IconImportError):
        delete_icon("/etc/passwd")


def test_delete_icon_missing_returns_false(icons_home):
    assert delete_icon("nope.svg") is False


def test_list_icons(icons_home):
    (icons_home / "a.svg").write_text("<svg/>")
    (icons_home / "b.png").write_bytes(PNG_MAGIC)
    (icons_home / "ignored.txt").write_text("x")
    assert list_icons() == ["a.svg", "b.png"]
