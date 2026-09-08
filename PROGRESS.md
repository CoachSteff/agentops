# Progress

Chronological milestone log for AgentOps. Append-only — newest at the bottom.

## 2026-09-08 18:14 — Sidebar redesign (warm rail), uncommitted

- Done: reskinned the sidebar to the "unified warm rail" mockups. New warm-neutral
  palette + terracotta accent in `shell.css` (light and dark), brand block with `AO`
  monogram / workspace name / panel toggle, card-style active nav item, `⌘1..9` hints
  on expanded rows, SVG reload + settings glyphs, footer version line with status dot.
  Rail is 64px collapsed / 232px expanded (was 56 / 200).
- Verified: 42/42 pytest green (no Python touched); collapsed, expanded, dark and
  Settings states screenshotted in a stubbed Chromium harness; `[hidden]` overlay
  regression clean; toggle works both directions.
- NOT verified: appearance in the real WKWebView window — the app was launched but
  the user had not yet reported back when this was written.
- Next: user's visual feedback on the live window, then iterate on the UI.
- Risk: `--accent` is shared, so the Settings pane turned terracotta too. Intentional,
  but a one-token revert if it's unwanted.

## 2026-09-08 18:45 — Unified window chrome + settings pane redesign, uncommitted

- Done: removed the macOS title bar. `_unify_titlebar()` in `app.py` runs on `before_show`
  and sets a transparent titlebar + hidden title + full-size content view on the NSWindow
  (reached via pywebview's `window.native`), guarded so failure falls back to the old bar.
  The shell relayouts to `.titlebar` (30px traffic-light drag strip) over
  `.sidebar` + `.main`, with a 44px content toolbar carrying the status dot,
  `AgentOps / <service>` breadcrumb, and Reload / Open in Browser. Opening Settings swaps
  the same bar into Reveal config · Reveal icons · Cancel · Save changes.
- Done: Settings pane rebuilt to the mockup — left section nav (General, Services,
  Shortcuts, About), card sections, four-up window-geometry grid, and service cards with
  monogram, id chip, 3-column Name/ID/URL grid, icon picker and default-service checkbox.
  Card headers mirror the inputs live. Mockup's Notifications & Daemon block skipped: no
  backend. Same for the Services & MCP / AI & Models / Workspace / Permissions tabs.
- Verified: 42/42 pytest green; harness screenshots of settings (light + dark), collapsed
  rail and service view; `[hidden]` overlay regression clean and the iframe is topmost at
  (700,500) after closing Settings; Add service jumps to the Services tab; theme toggle
  applies. Real app relaunched from the venv with no stderr, so the native chrome block
  did not raise.
- NOT verified: how the unified chrome actually looks in WKWebView — this process has no
  Screen Recording permission, so I could not capture the live window. Traffic-light
  alignment inside the 30px strip and window dragging need a human look.
- Next: user's read on the live window; then commit the assets + `app.py` + docs.

## 2026-09-08 18:51 — Settings pane approved; unified chrome regressed, handing over

- Done: user reviewed the live window. Settings pane redesign APPROVED as-is.
- Broken: the unified window chrome. User's verdict — "Top bar is not gone, it's inactive
  (I cannot drag it around anymore)." `_unify_titlebar()` (`app.py:259`) runs without
  raising, but the title-bar band still paints and window dragging is dead. Revert is one
  line: `app.py:300`.
- Lead: pywebview's non-frameless branch paints the titlebar container's last subview with
  an opaque `NSColor.windowBackgroundColor()` at `webview/platforms/cocoa.py:709-712`,
  which runs before `before_show` fires. The "can't drag" half is undiagnosed.
- Next session will port the approach from the open-source VoiceBox app,
  https://github.com/jamiepine/voicebox.
- Verified: 42/42 pytest green; harness screenshots (light, dark, collapsed rail, service
  view); overlay regression clean. NOT verified by the agent: anything about the live
  window — no Screen Recording permission, so `screencapture` fails.

## 2026-09-08 19:50 — Unified window chrome fixed (drag restored)

- Diagnosed the regression by probing the live NSWindow with PyObjC (view hierarchy +
  `hitTest_`) instead of guessing — no Screen Recording permission needed.
  - Band still painted: pywebview's non-frameless branch sets an opaque
    `windowBackgroundColor` on `NSTitlebarContainerView` (`cocoa.py:709`) before
    `before_show`, defeating `setTitlebarAppearsTransparent_`.
  - Drag dead: with `NSFullSizeContentViewWindowMask`, `hitTest_` at every point in the
    top band returned `WebKitHost` — the WKWebView is the content view, spans the band and
    swallows the events. `setMovableByWindowBackground_(True)` is inert for the same reason.
  - Bonus, previously unnoticed: `setStyleMask_` after construction kept the content size
    and shrank the window frame by 32px, so every launch lost 32px of height.
- Done: `_unify_titlebar()` now clears the container's background, restores the frame after
  the style-mask change, and installs `AgentOpsDragStrip` — a transparent `NSView` in the
  titlebar container whose `mouseDown_` calls `performWindowDragWithEvent_` and whose
  `hitTest_` passes the traffic lights through. `--titlebar-h` 30px → 32px to match the
  native band exactly (`TITLEBAR_BAND` in `app.py`).
- Verified in the real app (`agentops.app.launch()` with an injected main-thread probe):
  frame 1400x900 = configured size, full-size content view on, titlebar transparent, title
  hidden, container background clear, drag strip claims the whole band including the gaps
  between traffic lights, all three traffic lights still hit their own widgets, and clicks
  below the band reach the webview. 42/42 pytest green.
- Docs: `CLAUDE.md` rewritten for the new technique + the band-height coupling rule;
  `CHANGELOG.md` Unreleased no longer overstates — the "not working yet" bullet is replaced
  and the 32px shrink fix is recorded.
- Next: user's eyes on the live window (dragging + traffic-light alignment).

## 2026-09-08 20:01 — Chrome polish approved and committed as 6f42f2f

- Done, on the user's live-window feedback across three rounds:
  - Removed the `.titlebar` spacer element. It was a full-width 32px row painted in
    `--sidebar-bg`, which read as a stripe across the top of the content pane. The band is
    now `padding-top` on `.sidebar-brand` and `.topbar`, so both surfaces reach the top
    edge of the window; both are 76px tall with 44px of content below the band, which is
    what keeps their hairlines aligned. User: "yes yes yes! This is exactly what I wanted".
  - Collapsed rail 64px → 80px so the traffic lights sit inside the sidebar. The number
    comes from the probe: the zoom button's right edge is at x=69, so 64px was 5px short.
  - Rail tooltips rebuilt. They were `<span>`s inside each button at `left: 100% + 10px`,
    clipped by the sidebar's own scroll container (`overflow-x: hidden`) and showing as a
    sliver of a pill over the content pane; the buttons' `title` attributes also fired the
    OS tooltip underneath. Now one body-level `#rail-tooltip`, `position: fixed`, placed
    from the hovered button's `getBoundingClientRect()`, fed by `data-tip`, with `title`
    swapped for `aria-label`. Hidden on scroll, click, resize, blur and sidebar expand.
- Verified: 42/42 pytest green; `node --check src/agentops/assets/shell.js` clean; app
  relaunched from the venv after each change with no stderr; each of the three fixes
  confirmed visually by the user on the live window (screenshots).
- Committed: `6f42f2f` — `app.py`, the three shell assets, `CHANGELOG.md`, and `CLAUDE.md`.
  `CLAUDE.md` was untracked by oversight, not by policy: nothing in `.gitignore` covers it,
  and only the `AGENTS.md` / `GEMINI.md` symlinks are excluded, via `.git/info/exclude`.
- Next: `git push` (not done — nothing has left the machine), then pick up the open
  `ROADMAP.md` items. Version deliberately left at 0.2.1.

## 2026-09-08 20:11 — Released v0.2.2

- User confirmed the two open unknowns on the live window: dragging the window by the top
  band works, and light/dark/system theme switching works. Chrome phase is fully verified.
- Done: bumped 0.2.1 → 0.2.2 in lockstep (`pyproject.toml`, `agentops.spec` both plist
  keys, `__init__.py` frozen fallback). Dated the CHANGELOG `Unreleased` block as
  `0.2.2 — 2026-09-08`. Updated `CLAUDE.md`'s version note and tag list.
- Verified: 42/42 pytest green before and after the edits.
- Build + install: `./install.sh` rebuilt `AgentOps.app` via PyInstaller and replaced
  `/Applications/AgentOps.app`; frozen bundle reports 0.2.2.
- Shipped: committed the release, pushed `main` to `origin` (the two previously-local
  commits went out too), tagged `v0.2.2` and pushed the tag.
