# Changelog

## 0.2.1 — 2026-08-29

- **Reload button** in the sidebar (also `⌘R`) re-reads `services.yaml` and hard-reloads the active service so stale/cached pages refresh.
- **Light / Dark / System theme** preference in Settings → Appearance. Applies live, persists in `state.json`, and follows the OS when set to System.
- **Collapsible sidebar** — a toggle at the top expands the icon rail to show service name labels; the choice is remembered.
- **About AgentOps** section in Settings shows the live version and links to the GitHub repo.
- Removed the stray horizontal scrollbar in the sidebar.
- Fixed version drift: `__version__` now derives from package metadata, so `--version` and About always match the release. Bundled `.app` Info.plist version corrected.

## 0.2.0 — 2026-04-24

- **Native Settings pane** (`⌘,` or gear icon) replaces manual YAML editing as the canonical way to configure services. Add, edit, reorder, and remove services without restarting; sidebar reloads live.
- **Icon importer** — pick any SVG/PNG/JPEG/WebP through a native file dialog; contents are magic-byte sniffed, size-capped (2 MB), slug-renamed, and copied into `~/.agentops/icons/`.
- **Atomic config writes** with one rolling `.bak` backup, plus conflict detection if the YAML was modified outside AgentOps between opening and saving the pane.
- **Security hardening** on the config layer:
  - URLs restricted to `http` / `https` (rejects `javascript:`, `file:`, `data:`, etc.)
  - Service IDs restricted to `[a-z0-9][a-z0-9_-]*`, reserved IDs blocked
  - Icon references must be bare filenames inside the icons directory — absolute paths and traversal rejected
  - Window dimensions clamped to 400–10000
  - `open_in_browser` scheme-checks URLs before calling `webbrowser.open`
  - Iframe `sandbox` attribute limits what embedded services can do
- **Reveal in Finder** buttons for the config file and icons folder
- Version bumped to 0.2.0

## 0.1.1 — 2026-04-24

- Added `TEST_PLAN.md` covering config, UI, iframe/overlay regressions, keyboard shortcuts, persistence, install, and packaged-bundle sanity
- Added `tests/test_config.py` — 14 pytest cases for config loading, bootstrap, validation, icon resolution, and state persistence
- Added `dev` optional dependency group in `pyproject.toml` (installs pytest)

## 0.1.0 — 2026-04-18

Initial release.

- One-window companion app for local agent services
- Sidebar with service icons, iframe-hosted main view
- YAML-driven config at `~/.agentops/services.yaml`
- Keyboard shortcuts: `Cmd+1..9` to switch, `Cmd+R` to reload
- macOS `.app` bundle via PyInstaller (WKWebView, pywebview Cocoa backend)
- "Open in Browser" fallback for services that refuse iframe embedding
