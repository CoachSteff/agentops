from __future__ import annotations

import base64
import json
import mimetypes
import subprocess
import webbrowser
from pathlib import Path

import webview
from pydantic import ValidationError

from agentops import __version__, icons as icons_mod
from agentops.config import (
    AgentOpsConfig,
    config_mtime,
    load_config,
    resolve_icon,
    save_config,
)
from agentops.icons import IconImportError
from agentops.paths import CONFIG_FILE, ICONS_DIR, STATE_FILE, asset

REPO_URL = "https://github.com/CoachSteff/agentops"
VALID_THEMES = {"system", "light", "dark"}


def _read_state() -> dict:
    if not STATE_FILE.exists():
        return {}
    try:
        data = json.loads(STATE_FILE.read_text())
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def _write_state(**updates) -> None:
    """Merge updates into state.json without clobbering unrelated keys."""
    state = _read_state()
    state.update(updates)
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state))


def _to_data_uri(path: Path) -> str:
    mime, _ = mimetypes.guess_type(str(path))
    if not mime:
        mime = "image/svg+xml" if path.suffix.lower() == ".svg" else "application/octet-stream"
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{data}"


def _service_dto(svc) -> dict:
    p = resolve_icon(svc.icon)
    return {
        "id": svc.id,
        "name": svc.name,
        "url": svc.url,
        "icon": svc.icon,
        "default": svc.default,
        "icon_url": _to_data_uri(p) if p else None,
    }


def _format_validation_errors(exc: ValidationError) -> list[dict]:
    out = []
    for err in exc.errors():
        out.append(
            {
                "path": [str(p) for p in err.get("loc", [])],
                "message": err.get("msg", "invalid value"),
            }
        )
    return out


class JsApi:
    def __init__(self, config: AgentOpsConfig) -> None:
        self.config = config
        self._window: webview.Window | None = None
        self._last_mtime: float = config_mtime()

    def bind_window(self, window: webview.Window) -> None:
        self._window = window

    # ---- runtime (v0.1) -------------------------------------------------

    def list_services(self) -> list[dict]:
        return [_service_dto(s) for s in self.config.services]

    def select_service(self, service_id: str) -> dict:
        _write_state(last_service=service_id)
        return {"ok": True}

    def get_last_service(self) -> str | None:
        return _read_state().get("last_service")

    def get_prefs(self) -> dict:
        """UI preferences persisted in state.json (theme, sidebar)."""
        state = _read_state()
        theme = state.get("theme")
        if theme not in VALID_THEMES:
            theme = "system"
        return {
            "theme": theme,
            "sidebar_expanded": bool(state.get("sidebar_expanded", False)),
        }

    def set_theme(self, theme: str) -> dict:
        if theme not in VALID_THEMES:
            return {"ok": False, "error": "invalid theme"}
        _write_state(theme=theme)
        return {"ok": True, "theme": theme}

    def set_sidebar_expanded(self, expanded: bool) -> dict:
        _write_state(sidebar_expanded=bool(expanded))
        return {"ok": True}

    def about(self) -> dict:
        return {"version": __version__, "repo_url": REPO_URL}

    def open_in_browser(self, url: str) -> None:
        # Hard scheme check — webbrowser will happily open file:// etc.
        if not isinstance(url, str):
            return
        u = url.strip().lower()
        if not (u.startswith("http://") or u.startswith("https://")):
            return
        webbrowser.open(url)

    # ---- settings pane --------------------------------------------------

    def get_config(self) -> dict:
        """Return current config state + metadata for the settings pane."""
        self.config = load_config()
        self._last_mtime = config_mtime()
        return {
            "ok": True,
            "config": self.config.model_dump(mode="json"),
            "mtime": self._last_mtime,
            "available_icons": icons_mod.list_icons(),
        }

    def save_config(self, payload: dict, expected_mtime: float | None = None) -> dict:
        """Validate + write the config. Returns structured errors, never raises."""
        if not isinstance(payload, dict):
            return {"ok": False, "error": "invalid payload"}

        # Conflict check — the user (or another process) edited the YAML
        # after the pane opened. Refuse to clobber; let the UI reload.
        current = config_mtime()
        if (
            expected_mtime is not None
            and current
            and abs(current - float(expected_mtime)) > 0.001
        ):
            return {
                "ok": False,
                "conflict": True,
                "error": "config file was modified outside AgentOps",
                "mtime": current,
            }

        try:
            cfg = AgentOpsConfig.model_validate(payload)
        except ValidationError as exc:
            return {
                "ok": False,
                "errors": _format_validation_errors(exc),
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

        try:
            save_config(cfg)
        except OSError as exc:
            return {"ok": False, "error": f"could not write config: {exc}"}

        self.config = cfg
        self._last_mtime = config_mtime()
        return {
            "ok": True,
            "mtime": self._last_mtime,
            "services": [_service_dto(s) for s in cfg.services],
        }

    def pick_and_import_icon(self) -> dict:
        if self._window is None:
            return {"ok": False, "error": "no window available"}
        try:
            result = self._window.create_file_dialog(
                webview.OPEN_DIALOG,
                allow_multiple=False,
                file_types=("Icon Files (*.svg;*.png;*.jpg;*.jpeg;*.webp)",),
            )
        except Exception as exc:
            return {"ok": False, "error": f"file dialog failed: {exc}"}

        if not result:
            return {"ok": False, "cancelled": True}

        src = Path(result[0])
        try:
            filename = icons_mod.import_icon(src)
        except IconImportError as exc:
            return {"ok": False, "error": str(exc)}
        except OSError as exc:
            return {"ok": False, "error": f"copy failed: {exc}"}

        path = ICONS_DIR / filename
        return {
            "ok": True,
            "filename": filename,
            "icon_url": _to_data_uri(path) if path.exists() else None,
        }

    def delete_icon(self, filename: str) -> dict:
        if not isinstance(filename, str):
            return {"ok": False, "error": "invalid filename"}
        try:
            removed = icons_mod.delete_icon(filename)
        except IconImportError as exc:
            return {"ok": False, "error": str(exc)}
        except OSError as exc:
            return {"ok": False, "error": str(exc)}
        return {"ok": True, "removed": removed}

    def reveal_in_finder(self, kind: str) -> dict:
        targets = {"config": CONFIG_FILE, "icons": ICONS_DIR}
        if kind not in targets:
            return {"ok": False, "error": "invalid target"}
        path = targets[kind]
        if not path.exists():
            return {"ok": False, "error": "path does not exist"}
        try:
            if path.is_dir():
                subprocess.run(["open", str(path)], check=False)
            else:
                subprocess.run(["open", "-R", str(path)], check=False)
        except OSError as exc:
            return {"ok": False, "error": str(exc)}
        return {"ok": True}

    def reload_services(self) -> dict:
        try:
            self.config = load_config()
            self._last_mtime = config_mtime()
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        return {
            "ok": True,
            "services": [_service_dto(s) for s in self.config.services],
            "mtime": self._last_mtime,
        }


def launch() -> None:
    config = load_config()
    api = JsApi(config)
    shell = asset("shell.html")
    window = webview.create_window(
        title="AgentOps",
        url=str(shell),
        js_api=api,
        width=config.window.width,
        height=config.window.height,
        min_size=(config.window.min_width, config.window.min_height),
    )
    api.bind_window(window)
    webview.start()
