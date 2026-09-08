# CLAUDE.md — AgentOps

Guidance for Claude Code (and other AI agents) working in this repository.

## What this is

AgentOps is a **lightweight companion browser for local AI agent services** on macOS. It gives you one minimal, native-feeling window with a slim icon sidebar to open, group, and switch between local web UIs (Craft Agents, Mission Control, n8n, Claude Code, your own tools) without the noise of a full browser — no URL bar, no tabs.

Under the hood it's a small **Python + pywebview (WKWebView / Cocoa backend)** app. The window loads a local HTML/JS/CSS "shell"; the shell talks to Python over pywebview's `js_api` bridge; each selected service is rendered in a sandboxed `<iframe>`. The macOS title bar is hidden and the content view runs the full height of the window, so sidebar, toolbar and service view read as one unified surface. As of v0.2 a native **Settings pane** (⌘,) is the canonical way to add/edit/reorder/remove services, import icons, and pick a theme — no YAML hand-editing or restart required.

- **Language:** Python 3.12+ (backend), vanilla HTML/CSS/JS (frontend shell)
- **Platform:** macOS 13+ only (Windows/Linux are on the roadmap, not built)
- **Packaging:** PyInstaller → `AgentOps.app`
- **License:** MIT
- **Repo:** https://github.com/CoachSteff/agentops (public, default branch `main`)

> **Port allocation.** Before assigning a localhost port to any new service, **read `~/LOCALHOST_PORTS.md`**, pick a port not listed there, and verify it's free (`nc -z localhost <port>` → silent = taken). Then **you MUST update `~/LOCALHOST_PORTS.md`**: add a row for the port you claimed (`port | service | project | status | date`), and update/retire the row if a service changes or drops a port. Never reuse a listed port. (New AgentOps "facturen" services take the `77xx` block — next free `7773`.)

## Architecture

```mermaid
graph LR
    CLI["cli.py (typer)"] --> App["app.py launch()"]
    App --> Cfg["config.py load_config()"]
    Cfg --> Paths["paths.py (~/.agentops)"]
    App --> WV["pywebview window"]
    WV --> Shell["assets/shell.html + .js + .css"]
    Shell -- "js_api bridge" --> JsApi["JsApi (app.py)"]
    Shell --> Iframe["iframe → service URL"]
```

**Data flow:** `cli._run()` → `app.launch()` loads config, constructs `JsApi`, opens the pywebview window pointed at `shell.html`. On `pywebviewready`, `shell.js` calls `api.list_services()`, restores the last service via `api.get_last_service()`, and points the iframe at the chosen service URL. Selecting a service persists it via `api.select_service()`.

## Source layout

- `src/agentops/cli.py` — typer CLI. `agentops` (default = run), `agentops run`, `agentops config-path`, `--version`.
- `src/agentops/app.py` — `launch()` + `JsApi` (the JS↔Python bridge). `_unify_titlebar()` runs on the window's `before_show` event and, on macOS only, unifies the window chrome in four steps: it adds `NSFullSizeContentViewWindowMask` so the web content runs the full height, makes the title bar transparent and hides the title, **clears the opaque `windowBackgroundColor` pywebview paints onto `NSTitlebarContainerView`** (without this the band still paints and transparency has no visible effect), **restores the window frame** (`setStyleMask_` after construction keeps the content size and shrinks the frame by the 32px titlebar height), and **installs an `AgentOpsDragStrip`** — a transparent `NSView` in the titlebar container whose `mouseDown_` calls `performWindowDragWithEvent_` and whose `hitTest_` returns `None` over the traffic lights so those still click through. The strip is required because the full-size content view puts the WKWebView under the band, where it swallows every mouse event and kills dragging. `_titlebar_container()` finds the container by class-name substring (KVO swizzles the class). It reaches the NSWindow through pywebview's `window.native` and is wrapped in a guard: any failure just leaves the ordinary title bar in place. Beyond the v0.1 runtime methods (`list_services`, `select_service`, `get_last_service`, `open_in_browser`), it now exposes prefs (`get_prefs`, `set_theme`, `set_sidebar_expanded`), `about`, and the settings-pane API (`get_config`, `save_config`, `pick_and_import_icon`, `delete_icon`, `reveal_in_finder`, `reload_services`). `bind_window()` wires the pywebview window in so `pick_and_import_icon` can open a native file dialog. `open_in_browser` scheme-checks to http/https. Icons are inlined as base64 data URIs.
- `src/agentops/config.py` — pydantic models (`Service`, `Window`, `AgentOpsConfig`) with **hardened validators**: URLs restricted to http/https with a host, ids `[a-z0-9][a-z0-9_-]*` (≤64) with reserved ids blocked, names printable/≤64, icons must be bare filenames (no separators/traversal), window dims clamped 400–10000. Plus `bootstrap_user_dir()`, `load_config()`, `resolve_icon()` (resolves only inside `ICONS_DIR`), `config_mtime()`, and `save_config()` (atomic tempfile+`os.replace`, rolling single `.bak`, defensive re-validate).
- `src/agentops/icons.py` — secure icon importer: `import_icon()` (ext allowlist, 2 MB cap, magic-byte sniff, slug-rename, path-escape guard), `delete_icon()`, `list_icons()`. Raises `IconImportError`.
- `src/agentops/paths.py` — path constants and dev-vs-frozen resource resolution (`resource_root()` handles PyInstaller `sys._MEIPASS`).
- `src/agentops/__init__.py` — `__version__`, derived from installed package metadata (`importlib.metadata.version`), falling back to a hardcoded string in frozen builds.
- `src/agentops/assets/` — `shell.html`, `shell.js`, `shell.css` (the UI: drag strip, sidebar rail, content toolbar, sandboxed iframe, empty/frame-error overlays, Settings pane, theme + collapsible-sidebar controls). No build step, no framework. Layout is `body > .workspace > (.sidebar + .main)`, and `.main` is `.topbar + .stage`; the overlays and the Settings pane are absolutely positioned inside `.stage`. Rail is 80px collapsed / 232px expanded — the collapsed width is set so the traffic lights (right edge at 69px) sit inside the sidebar. There is no spacer element for the title bar: `--titlebar-h` (32px, matching `TITLEBAR_BAND` in `app.py` and AppKit's `NSTitlebarContainerView`) is reserved as `padding-top` on `.sidebar-brand` and `.topbar`, so both surfaces reach the top edge of the window and the traffic lights float over the sidebar's own background instead of a separate strip. Both are `--titlebar-h + --toolbar-h` (76px) tall with `--toolbar-h` (44px) of content below the band, which is what keeps their hairlines aligned.
- `src/agentops/defaults/` — `services.yaml` (seed config) + `icons/` (default SVGs), copied to `~/.agentops/` on first run.
- `tests/test_config.py` — pytest suite (config, bootstrap, validation, hardening, save/atomic-write, icon resolution, state roundtrip).
- `tests/test_icons.py` — pytest suite for the icon importer (sniffing, size cap, slug/collision, path-escape). 42 tests total, all green.

## User runtime files (`~/.agentops/`)

Created on first launch by `bootstrap_user_dir()`. **Never committed.**

- `services.yaml` — user's service list + window sizing. Read at startup **and** re-read live by the Settings pane / reload button (`get_config`, `reload_services`). Saves through the pane are atomic and keep a `.bak`; they rewrite the file and **do not preserve YAML comments**. Hand-edits still work but need a Settings-pane reopen or restart to show.
- `services.yaml.bak` — single rolling backup written on each in-app save.
- `icons/` — user icons (SVG/PNG/JPEG/WebP), referenced by bare filename in the YAML. Managed via the importer in Settings, or dropped in manually.
- `state.json` — remembers `last_service` **plus** UI prefs `theme` (`system`/`light`/`dark`) and `sidebar_expanded`. Written with a merge (`_write_state`) so keys don't clobber each other. Corruption is tolerated (falls back to defaults).

## Common commands

```bash
# Dev run (no build)
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
agentops

# Tests
pip install -e ".[dev]"
pytest

# Build + install the .app to /Applications
./install.sh            # venv + PyInstaller + make-icns + copy to /Applications
./uninstall.sh          # remove app, keep ~/.agentops
./uninstall.sh --purge  # also remove ~/.agentops

# Print config path / version
agentops config-path
agentops --version
```

The `.app` icon is generated from `icon.svg` by `scripts/make-icns.sh` (pure macOS built-ins: `qlmanage` + `sips` + `iconutil`). Build config lives in `agentops.spec`.

## Conventions & gotchas

- **Config re-reads are live now (v0.2).** The Settings pane and the sidebar reload button re-read `services.yaml` and refresh the sidebar without a restart (`get_config` on open, `reload_services` on demand). A hand-edit made while the app is running still won't appear until you reopen Settings or restart. The pane's `save_config` does an mtime **conflict check** and refuses to clobber a file edited outside AgentOps since the pane opened.
- **Version is now single-sourced from package metadata** (`__init__.py` uses `importlib.metadata.version("agentops")`). The hardcoded fallback there, `pyproject.toml` `version`, and `agentops.spec` (`CFBundleShortVersionString`/`CFBundleVersion`) are all `0.2.2` and consistent. When bumping, update `pyproject.toml`, `agentops.spec`, and the frozen-build fallback in `__init__.py` together.
- **In-app config edits rewrite the YAML and drop comments.** `save_config` serializes the validated model back out, so any comments/notes users keep in `services.yaml` are lost on the next in-app save. This is documented in the README.
- **Security posture (v0.2):** config validators reject non-http(s) URLs, path traversal in icon refs, reserved/oddly-shaped ids, and out-of-range window sizes; the icon importer magic-byte-sniffs and size-caps uploads; the iframe carries a `sandbox` allowlist; `open_in_browser` scheme-checks. Don't loosen these without a reason.
- **iframe embedding limitation:** services sending `X-Frame-Options: DENY` or strict `Content-Security-Policy: frame-ancestors` cannot be embedded. The shell shows a frame-error panel with an "Open in Browser" fallback. The regression-sensitive area is the `[hidden]` overlay handling in `shell.js`/`shell.css` (see commit `77352dd` and section C of `TEST_PLAN.md`) — be careful not to let empty-state / frame-error / settings overlays stack on top of the iframe and intercept clicks.
- **Frozen vs dev resource paths:** always resolve bundled assets through `paths.asset()` / `paths.default()` (which use `resource_root()`), never hard-coded paths — this is what makes the PyInstaller `.app` find its assets.
- **Not code-signed** — first launch needs right-click → Open to bypass Gatekeeper.
- **Keyboard shortcuts** are handled in `shell.js`: `Cmd+1..9` switch services (sidebar order), `Cmd+R` reloads the active iframe (also re-reads config), `Cmd+,` toggles the Settings pane. They are also listed in-app under Settings → Shortcuts, so update both.
- **Nothing interactive may sit in the top `--titlebar-h` band.** There is no `.titlebar` element any more — the band is padding at the top of `.sidebar-brand` and `.topbar` — but a native `AgentOpsDragStrip` still covers it above the web content and claims its clicks, so anything the shell paints there is unreachable — keep it empty. `-webkit-app-region: drag` is not an option: it is a Chromium/Electron property and does nothing in WKWebView, so dragging has to come from the native side. `setMovableByWindowBackground_` is *not* used either — it is inert here, because the WKWebView consumes the mouse events before the window background ever sees them. If you change the band height, change `--titlebar-h` (CSS) and `TITLEBAR_BAND` (`app.py`) together, or the drag zone and the visual strip drift apart.
- **Rail tooltips are body-level, not per-button.** `.sidebar` is a scroll container (`overflow-y: auto` / `overflow-x: hidden`), so a tooltip parented to a rail button gets clipped at the rail's edge and shows as a sliver over the content pane. `#rail-tooltip` is a single `position: fixed` element outside the sidebar, positioned by `showRailTooltip()` in `shell.js` from the hovered button's `getBoundingClientRect()`, and fed by each button's `data-tip`. Buttons carry `aria-label` rather than `title`, so the OS tooltip doesn't double up on it. Hide it on scroll, click, resize, blur and sidebar expand — a fixed element does not follow its anchor.
- **One toolbar, two modes.** `.topbar` holds the breadcrumb plus either `#topbar-actions-service` (Reload, Open in Browser) or `#topbar-actions-settings` (Reveal config, Reveal icons, Cancel, Save changes). `openSettings()` / `closeSettings()` swap them and rewrite the breadcrumb; keep the two in sync when adding actions.
- **Settings tabs are pure show/hide.** `selectTab()` toggles `hidden` on `.settings-group[data-panel]`. Validation errors that land on a service row force the Services tab open — an error behind a hidden tab is invisible.
- `dist/` and `build/` are git-ignored PyInstaller artifacts; `dist/AppIcon.iconset/` and `*.icns` are generated. Don't commit them.

## Roadmap

**Shipped in v0.2:** in-app config editing + live reload (Settings pane), theme switcher, collapsible sidebar, About, secure icon importer. **Still open** (see `ROADMAP.md`): filesystem-watch auto-reload, service status dots, native menubar, `agentops://` deeplinks (v0.2/v0.3), Windows/Linux builds, service groups, per-service window state (v0.3), and code signing/notarization, auto-update, multi-window (later).

## Git

- Tracked, remote `origin` = https://github.com/CoachSteff/agentops (public). Default branch `main`, currently at **v0.2.2** and in sync with `origin/main`. Tagged releases: `v0.1.0`, `v0.2.0`, `v0.2.1`, `v0.2.2`.
- Commit author identity in this repo: `CS Workx <publishing@cs-workx.be>`.
- When committing as an agent, add: `Co-Authored-By: Craft Agent <agents-noreply@craft.do>`.
