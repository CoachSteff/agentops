from __future__ import annotations

import hashlib
import os
import re
import shutil
import tempfile
from pathlib import Path
from urllib.parse import urlparse

import yaml
from pydantic import BaseModel, Field, field_validator

from agentops.paths import CONFIG_FILE, ICONS_DIR, USER_DIR, default


RESERVED_IDS = {"settings", "__proto__", "constructor", "prototype"}
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
_ICON_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
_ALLOWED_URL_SCHEMES = {"http", "https"}

# SHA-256 of every bundled icon an earlier release copied into ~/.agentops/icons.
# A user file matching one of these was never edited, so it is safe to replace
# with the current bundled version. Add the outgoing hash whenever a bundled icon changes.
_PREVIOUS_BUNDLED_ICONS = {
    "default.svg": {"7c186a39967bffc0d12bfe9323e0829dc690d9ed017a3cbd3a6cdf20b8184e26"},
    "mission-control.svg": {"5f89a4eeb3b0b8cef3e21bfd275dd4b3d39a85792cdcb51e4bff190009b54bc2"},
}


class Service(BaseModel):
    id: str
    name: str
    url: str
    icon: str | None = None
    repo: str | None = None
    default: bool = False

    @field_validator("id")
    @classmethod
    def _id_slug(cls, v: str) -> str:
        v = v.strip()
        if not v or any(c.isspace() for c in v):
            raise ValueError("service id must be a non-empty slug without whitespace")
        if not _ID_RE.match(v):
            raise ValueError(
                "service id must match [a-z0-9][a-z0-9_-]* (max 64 chars)"
            )
        if v in RESERVED_IDS:
            raise ValueError(f"service id '{v}' is reserved")
        return v

    @field_validator("name")
    @classmethod
    def _name_clean(cls, v: str) -> str:
        v = "".join(c for c in v if c.isprintable()).strip()
        if not v:
            raise ValueError("service name must not be empty")
        if len(v) > 64:
            raise ValueError("service name must be 64 characters or fewer")
        return v

    @field_validator("repo")
    @classmethod
    def _repo_path(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        if not v:
            return None
        if len(v) > 1024 or not v.isprintable():
            raise ValueError("repo must be a printable path of 1024 characters or fewer")
        if not Path(v).expanduser().is_absolute():
            raise ValueError("repo must be an absolute path (or start with ~)")
        return v

    @field_validator("url")
    @classmethod
    def _url_scheme(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("url must not be empty")
        parsed = urlparse(v)
        if parsed.scheme.lower() not in _ALLOWED_URL_SCHEMES:
            raise ValueError("url must use http or https scheme")
        if not parsed.netloc:
            raise ValueError("url must include a host")
        return v

    @field_validator("icon")
    @classmethod
    def _icon_filename(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        if not v:
            return None
        # Reject any path separators, traversal, or absolute paths.
        if "/" in v or "\\" in v or v.startswith(".") or ".." in v:
            raise ValueError("icon must be a bare filename inside ~/.agentops/icons/")
        if not _ICON_RE.match(v):
            raise ValueError(
                "icon filename must match [A-Za-z0-9][A-Za-z0-9_.-]* (max 128 chars)"
            )
        return v


class Window(BaseModel):
    width: int = 1400
    height: int = 900
    min_width: int = 900
    min_height: int = 600
    remember_size: bool = True

    @field_validator("width", "height", "min_width", "min_height")
    @classmethod
    def _clamp(cls, v: int) -> int:
        if v < 400 or v > 10000:
            raise ValueError("window dimensions must be between 400 and 10000")
        return v


class AgentOpsConfig(BaseModel):
    version: int = 1
    window: Window = Field(default_factory=Window)
    services: list[Service] = Field(default_factory=list)

    @field_validator("services")
    @classmethod
    def _unique_ids(cls, v: list[Service]) -> list[Service]:
        ids = [s.id for s in v]
        if len(ids) != len(set(ids)):
            raise ValueError("service ids must be unique")
        return v


def bootstrap_user_dir() -> None:
    """Copy default config + icons to ~/.agentops/; refresh unedited outdated bundled icons."""
    USER_DIR.mkdir(parents=True, exist_ok=True)
    ICONS_DIR.mkdir(parents=True, exist_ok=True)

    if not CONFIG_FILE.exists():
        src = default("services.yaml")
        if src.exists():
            shutil.copy(src, CONFIG_FILE)

    default_icons = default("icons")
    if default_icons.exists():
        for icon in default_icons.iterdir():
            target = ICONS_DIR / icon.name
            if not target.exists():
                shutil.copy(icon, target)
            elif _sha256(target) in _PREVIOUS_BUNDLED_ICONS.get(icon.name, ()):
                shutil.copy(icon, target)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_config() -> AgentOpsConfig:
    bootstrap_user_dir()
    with CONFIG_FILE.open("r") as f:
        raw = yaml.safe_load(f) or {}
    return AgentOpsConfig.model_validate(raw)


def config_mtime() -> float:
    """Return CONFIG_FILE mtime, or 0.0 if missing."""
    try:
        return CONFIG_FILE.stat().st_mtime
    except FileNotFoundError:
        return 0.0


def save_config(cfg: AgentOpsConfig) -> None:
    """Atomically write the config file, rotating a single .bak backup.

    The input must already be a validated AgentOpsConfig — callers should run
    model_validate on untrusted input before reaching here.
    """
    USER_DIR.mkdir(parents=True, exist_ok=True)
    data = cfg.model_dump(mode="json", exclude_none=False)
    for svc in data.get("services", []):
        if svc.get("repo") is None:
            svc.pop("repo", None)
    # Re-validate defensively — cheap and guarantees no subclass bypass.
    AgentOpsConfig.model_validate(data)

    dumped = yaml.safe_dump(data, sort_keys=False, default_flow_style=False)

    if CONFIG_FILE.exists():
        backup = CONFIG_FILE.with_suffix(CONFIG_FILE.suffix + ".bak")
        try:
            shutil.copy2(CONFIG_FILE, backup)
        except OSError:
            pass

    fd, tmp_path = tempfile.mkstemp(
        prefix=".services.", suffix=".yaml.tmp", dir=str(CONFIG_FILE.parent)
    )
    try:
        with os.fdopen(fd, "w") as f:
            f.write(dumped)
        os.replace(tmp_path, CONFIG_FILE)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


REPO_ICON_NAME = "agentops-icon.svg"


def resolve_repo_icon(repo: str | None) -> Path | None:
    """Return <repo>/agentops-icon.svg when it is a small, real SVG file.

    This is how a service's icon travels between Macs: it is committed in the
    service's own repository, so every clone carries it.
    """
    if not repo:
        return None
    candidate = Path(repo).expanduser() / REPO_ICON_NAME
    try:
        if not candidate.is_file() or candidate.is_symlink():
            return None
        size = candidate.stat().st_size
        if size <= 0 or size > 2 * 1024 * 1024:
            return None
        with candidate.open("rb") as f:
            head = f.read(64)
        if not head.decode("utf-8", errors="strict").lstrip().startswith("<"):
            return None
    except (OSError, UnicodeDecodeError):
        return None
    return candidate


def service_icon(svc: "Service") -> Path | None:
    """The icon to show for a service: its repo's icon first, then the configured file."""
    return resolve_repo_icon(svc.repo) or resolve_icon(svc.icon)


def resolve_icon(icon: str | None) -> Path | None:
    """Turn a config icon reference into an absolute path inside ICONS_DIR.

    Absolute paths and anything containing path separators are rejected —
    only bare filenames resolved against ~/.agentops/icons/ are accepted.
    """
    if not icon:
        return None
    if "/" in icon or "\\" in icon or icon.startswith("."):
        return None
    icons_root = ICONS_DIR.resolve()
    candidate = (ICONS_DIR / icon).resolve()
    try:
        candidate.relative_to(icons_root)
    except ValueError:
        return None
    if candidate.exists() and candidate.is_file():
        return candidate
    return None
