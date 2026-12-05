from __future__ import annotations

import base64
import json
import mimetypes
import subprocess
import sys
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
    service_icon,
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
    p = service_icon(svc)
    return {
        "id": svc.id,
        "name": svc.name,
        "url": svc.url,
        "icon": svc.icon,
        "repo": svc.repo,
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


# Height of the macOS NSTitlebarContainerView. Mirrors --titlebar-h in shell.css:
# the shell keeps that top band empty so the native drag strip owns it.
TITLEBAR_BAND = 32.0

_drag_strip_class = None


def _drag_strip() -> type | None:
    """Return (and cache) the NSView subclass that drags the window.

    Defined lazily because it subclasses AppKit, which only exists on macOS,
    and because re-declaring an Objective-C class name would raise.
    """
    global _drag_strip_class
    if _drag_strip_class is not None:
        return _drag_strip_class
    import AppKit
    import objc

    class AgentOpsDragStrip(AppKit.NSView):
        """Transparent strip over the titlebar band that moves the window.

        The WKWebView is the window's content view and, with a full-size
        content view, it spans the titlebar band and swallows every mouse
        event there - which is why dragging dies without this. The strip sits
        above it inside the titlebar container and hands mouse-downs to
        performWindowDragWithEvent_, which also honours the system's
        double-click-to-zoom/minimise preference.
        """

        def mouseDown_(self, event):
            window = self.window()
            if window is not None:
                window.performWindowDragWithEvent_(event)
            else:  # pragma: no cover - defensive
                objc.super(AgentOpsDragStrip, self).mouseDown_(event)

        def hitTest_(self, point):
            # Let clicks on the traffic lights fall through to the buttons
            # underneath; everything else in the band is a drag handle.
            window = self.window()
            if window is not None:
                local = self.convertPoint_fromView_(point, self.superview())
                for kind in (
                    AppKit.NSWindowCloseButton,
                    AppKit.NSWindowMiniaturizeButton,
                    AppKit.NSWindowZoomButton,
                ):
                    button = window.standardWindowButton_(kind)
                    if button is not None and not button.isHidden():
                        rect = self.convertRect_fromView_(button.bounds(), button)
                        if AppKit.NSPointInRect(local, rect):
                            return None
            return objc.super(AgentOpsDragStrip, self).hitTest_(point)

    _drag_strip_class = AgentOpsDragStrip
    return _drag_strip_class


def _titlebar_container(native) -> object | None:
    """The NSTitlebarContainerView, found by class name rather than by index."""
    content = native.contentView()
    if content is None:
        return None
    frame = content.superview()
    if frame is None:
        return None
    for view in frame.subviews():
        # KVO swizzling means the class name is not always an exact match.
        if "NSTitlebarContainerView" in view.__class__.__name__:
            return view
    return None


def _unify_titlebar(window: webview.Window) -> None:
    """Hide the macOS title bar and let the web content run full height.

    The window stays non-frameless so the traffic lights survive; we make the
    titlebar transparent and extend the content view underneath it, which is
    what gives the shell one continuous surface instead of a stacked title bar.

    Three things are needed, and each fixes a separate failure:

    * pywebview's non-frameless branch paints the titlebar container with an
      opaque ``windowBackgroundColor`` (``cocoa.py``) *before* ``before_show``
      fires, which defeats ``setTitlebarAppearsTransparent_``. Clearing that
      colour is what actually makes the band disappear.
    * ``setStyleMask_`` after construction keeps the content size and shrinks
      the window frame by the titlebar height, so the frame is restored.
    * A full-size content view puts the WKWebView under the titlebar band,
      where it eats every mouse event, so the window can no longer be dragged.
      A transparent native strip on top restores it.

    Best effort: pywebview only exposes the NSWindow on the Cocoa backend, so a
    different backend (or an internals change upstream) degrades to the plain
    title bar rather than failing the launch.
    """
    if sys.platform != "darwin":
        return
    try:
        import AppKit

        native = window.native
        if native is None:
            return
        # NSWindowStyleMaskFullSizeContentView - content view spans the titlebar.
        # It also drops the frame by the titlebar height, so put the frame back.
        frame = native.frame()
        native.setStyleMask_(native.styleMask() | (1 << 15))
        native.setTitlebarAppearsTransparent_(True)
        native.setTitleVisibility_(1)  # NSWindowTitleHidden
        native.setFrame_display_(frame, True)

        container = _titlebar_container(native)
        if container is None:
            return
        container.setBackgroundColor_(AppKit.NSColor.clearColor())

        strip_class = _drag_strip()
        strip = strip_class.alloc().initWithFrame_(
            AppKit.NSMakeRect(0, 0, container.frame().size.width, TITLEBAR_BAND)
        )
        strip.setAutoresizingMask_(AppKit.NSViewWidthSizable)
        # Topmost inside the container, which itself sits above the content
        # view - and survives the later setContentView_ of the WKWebView.
        container.addSubview_positioned_relativeTo_(strip, AppKit.NSWindowAbove, None)
    except Exception as exc:  # pragma: no cover - depends on pywebview internals
        print(f"agentops: could not unify the title bar ({exc})", file=sys.stderr)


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
    window.events.before_show += _unify_titlebar
    webview.start()
