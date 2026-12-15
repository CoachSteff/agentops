# Changelog

Everything that ships in AgentOps, newest first. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow [Semantic Versioning](https://semver.org).
Releases before 0.3.0 were written before backlog items existed, so they carry no item id. Each line since ends with its
backlog item.

## [Unreleased]

## [0.3.1] - 2026-12-15

### Fixed

- `BACKLOG.md` and `AGENTS.md` were git-ignored, so the links to them in the README and `CONTRIBUTING.md` led nowhere; both are now tracked (B-001).

## [0.3.0] - 2026-12-15

### Added

- Brand and licence notices for a public example: `TRADEMARKS.md` and `CONTRIBUTING.md`, and a README top with badges
  and the educational-example notice (B-001).
- `BACKLOG.md` and a changelog in the Keep a Changelog format; changes now ship as releases (B-001).

### Changed

- The README opens in the standard public form, and the package metadata no longer points at the issue tracker, which is
  switched off (B-001).

## [0.2.6] - 2026-12-05

- **Service icons travel with the service's repository.** A service can now name its local folder with `repo:` (or *Repository folder* in Settings). If that folder holds an `agentops-icon.svg`, AgentOps shows it instead of the `icon:` file, so an icon committed to the service's repo reaches every Mac that clones it, with nothing to copy into `~/.agentops/icons/`. The file must be a real SVG under 2 MB; anything else is ignored and the usual fallback applies.

## [0.2.5] - 2026-12-05

- Fixed bundled icons never updating on an existing install. `~/.agentops/icons` was only filled on first run, so a Mac set up before 0.2.4 kept the old colour `default.svg` and `mission-control.svg`, which the monochrome sidebar draws as solid blocks. On launch AgentOps now replaces a bundled icon that still matches an earlier release byte for byte; an icon you edited or imported is never touched.

## [0.2.4] - 2026-10-24

- **Monochrome service icons** — sidebar icons are now always black and white. SVG icons are drawn as a mask over the rail's text colour, so they follow the light/dark theme and the active-item emphasis; raster icons are shown in greyscale, and a service without an icon gets an outlined initial instead of a coloured tile.
- The bundled `mission-control.svg` and `default.svg` are redrawn as simple line glyphs on a transparent background.

## [0.2.3] - 2026-09-10

- Removed agent/dev working files that had leaked into the public repo (`CLAUDE.md`, `HANDOVER.md`, `PROGRESS.md`, and the `handover/` session notes) and added them to `.gitignore` so they stay local-only. No runtime changes.

## [0.2.2] - 2026-09-08

- **Unified window chrome** — the macOS title bar no longer reads as a separate strip: the content view runs the full height of the window and the sidebar and the content pane both reach the top edge of the window, with the traffic lights floating over the sidebar's own background — no separate strip across the top of the content pane. Dragging the window by that band still works, via a native drag strip that hands off to `performWindowDragWithEvent_`; the traffic lights, double-click-to-zoom and the system's title-bar preferences are all preserved.
- Fixed the window opening 32px shorter than the configured height — switching on the full-size content view after the window was built silently shrank the frame.
- **Content toolbar** above the service view: status dot, `AgentOps / <service>` breadcrumb with the endpoint URL, and Reload / Open in Browser. Opening Settings swaps the same bar into Reveal config · Reveal icons · Cancel · Save changes — one toolbar, two modes.
- **Redesigned Settings pane** — a left section nav (General, Services, Shortcuts, About) beside card-based sections. Window geometry is a four-up grid of boxed fields; each service is a card with a monogram, id chip, three-column Name / ID / URL grid, icon picker and a "set as default service on startup" checkbox that mirrors the header as you type.
- **Warm rail redesign** — warm-neutral palette with a terracotta accent (light and dark), brand block with monogram, card-style active nav item, `⌘1..9` hints on expanded rows, SVG reload/settings glyphs, and a footer version line with a status dot. Rail is 80px collapsed / 232px expanded.
- Fixed collapsed-rail tooltips being clipped by the sidebar's own scroll container, which showed them as a sliver of a pill over the content pane. They are now drawn outside the sidebar and positioned against the hovered button, and no longer double up with the OS tooltip.
- Keyboard shortcuts are now documented in-app under Settings → Shortcuts.

## [0.2.1] - 2026-08-29

- **Reload button** in the sidebar (also `⌘R`) re-reads `services.yaml` and hard-reloads the active service so stale/cached pages refresh.
- **Light / Dark / System theme** preference in Settings → Appearance. Applies live, persists in `state.json`, and follows the OS when set to System.
- **Collapsible sidebar** — a toggle at the top expands the icon rail to show service name labels; the choice is remembered.
- **About AgentOps** section in Settings shows the live version and links to the GitHub repo.
- Removed the stray horizontal scrollbar in the sidebar.
- Fixed version drift: `__version__` now derives from package metadata, so `--version` and About always match the release. Bundled `.app` Info.plist version corrected.

## [0.2.0] - 2026-04-24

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

## [0.1.1] - 2026-04-24

- Added `TEST_PLAN.md` covering config, UI, iframe/overlay regressions, keyboard shortcuts, persistence, install, and packaged-bundle sanity
- Added `tests/test_config.py` — 14 pytest cases for config loading, bootstrap, validation, icon resolution, and state persistence
- Added `dev` optional dependency group in `pyproject.toml` (installs pytest)

## [0.1.0] - 2026-04-18

Initial release.

- One-window companion app for local agent services
- Sidebar with service icons, iframe-hosted main view
- YAML-driven config at `~/.agentops/services.yaml`
- Keyboard shortcuts: `Cmd+1..9` to switch, `Cmd+R` to reload
- macOS `.app` bundle via PyInstaller (WKWebView, pywebview Cocoa backend)
- "Open in Browser" fallback for services that refuse iframe embedding

[Unreleased]: https://github.com/CoachSteff/agentops/compare/v0.3.1...HEAD
[0.3.1]: https://github.com/CoachSteff/agentops/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/CoachSteff/agentops/compare/v0.2.6...v0.3.0
[0.2.6]: https://github.com/CoachSteff/agentops/compare/v0.2.5...v0.2.6
[0.2.5]: https://github.com/CoachSteff/agentops/compare/v0.2.4...v0.2.5
[0.2.4]: https://github.com/CoachSteff/agentops/compare/v0.2.3...v0.2.4
[0.2.3]: https://github.com/CoachSteff/agentops/compare/v0.2.2...v0.2.3
[0.2.2]: https://github.com/CoachSteff/agentops/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/CoachSteff/agentops/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/CoachSteff/agentops/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/CoachSteff/agentops/releases/tag/v0.1.0
