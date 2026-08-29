"""Import user-picked icon files into ~/.agentops/icons/ safely."""
from __future__ import annotations

import re
import shutil
from pathlib import Path

from agentops.paths import ICONS_DIR


MAX_ICON_BYTES = 2 * 1024 * 1024  # 2 MB
ALLOWED_EXTS = {".svg", ".png", ".jpg", ".jpeg", ".webp"}

_MAGIC = {
    ".png": [b"\x89PNG\r\n\x1a\n"],
    ".jpg": [b"\xff\xd8\xff"],
    ".jpeg": [b"\xff\xd8\xff"],
    ".webp": [b"RIFF"],  # followed by size + "WEBP" at offset 8
}

_SLUG_RE = re.compile(r"[^A-Za-z0-9_.-]+")


class IconImportError(ValueError):
    pass


def _slugify(stem: str) -> str:
    s = _SLUG_RE.sub("-", stem).strip("-._")
    return s or "icon"


def _sniff_ok(ext: str, head: bytes) -> bool:
    if ext == ".svg":
        # Accept only something that looks like XML/SVG text.
        try:
            text = head.decode("utf-8", errors="strict").lstrip()
        except UnicodeDecodeError:
            return False
        return text.startswith("<")
    if ext == ".webp":
        return head.startswith(b"RIFF") and len(head) >= 12 and head[8:12] == b"WEBP"
    for sig in _MAGIC.get(ext, []):
        if head.startswith(sig):
            return True
    return False


def import_icon(src: Path) -> str:
    """Validate and copy an icon into ICONS_DIR. Returns the stored filename."""
    if not src.exists() or not src.is_file():
        raise IconImportError("file does not exist")

    ext = src.suffix.lower()
    if ext not in ALLOWED_EXTS:
        raise IconImportError(
            f"unsupported extension '{ext}' (allowed: {', '.join(sorted(ALLOWED_EXTS))})"
        )

    size = src.stat().st_size
    if size <= 0:
        raise IconImportError("file is empty")
    if size > MAX_ICON_BYTES:
        raise IconImportError(
            f"file is too large ({size} bytes, max {MAX_ICON_BYTES})"
        )

    with src.open("rb") as f:
        head = f.read(64)
    if not _sniff_ok(ext, head):
        raise IconImportError("file contents do not match its extension")

    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    icons_root = ICONS_DIR.resolve()

    base = _slugify(src.stem)
    filename = f"{base}{ext}"
    dest = (ICONS_DIR / filename).resolve()

    counter = 1
    while dest.exists():
        filename = f"{base}-{counter}{ext}"
        dest = (ICONS_DIR / filename).resolve()
        counter += 1

    try:
        dest.relative_to(icons_root)
    except ValueError:
        raise IconImportError("resolved destination escapes icons directory")

    shutil.copyfile(src, dest)
    return filename


def delete_icon(filename: str) -> bool:
    """Delete an icon inside ICONS_DIR. Returns True if deleted."""
    if not filename or "/" in filename or "\\" in filename or filename.startswith("."):
        raise IconImportError("invalid icon filename")
    icons_root = ICONS_DIR.resolve()
    target = (ICONS_DIR / filename).resolve()
    try:
        target.relative_to(icons_root)
    except ValueError:
        raise IconImportError("path escapes icons directory")
    if not target.exists():
        return False
    target.unlink()
    return True


def list_icons() -> list[str]:
    if not ICONS_DIR.exists():
        return []
    out = []
    for p in sorted(ICONS_DIR.iterdir()):
        if p.is_file() and p.suffix.lower() in ALLOWED_EXTS:
            out.append(p.name)
    return out
