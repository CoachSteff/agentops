---
title: Handover — AgentOps
project: agentops
date: 2026-09-08
time: 20:01
phase: polish
---

<mission>
AgentOps is a lightweight companion browser for local AI agent services on macOS — one
minimal window, a slim icon rail, each service in a sandboxed iframe. The chrome phase is
DONE: the window reads as one unified surface, it drags, and the redesigned Settings pane
has landed as a commit. What remains for this phase is a push and a decision on whether
this becomes v0.3.
</mission>

<current_state>
Working, and confirmed by the user on the live window: the macOS title bar no longer reads
as a separate strip; the sidebar and content pane both reach the top edge and the traffic
lights float over the sidebar's own background. The window drags by that band, the traffic
lights click, and the collapsed rail (80px) contains them. The redesigned Settings pane was
approved on sight. Rail tooltips render as clean pills outside the sidebar. Service
switching, theme, reload, save/reload of config, and the overlay behaviour are untouched
and working.

Nothing is known-broken. The `_unify_titlebar()` regression the previous handover described
("top bar not gone, cannot drag") is FIXED — see `<verification>` for how, and PROGRESS.md
2026-09-08 19:50 for the three separate root causes.

Uncommitted: only PROGRESS.md, HANDOVER.md and handover/ (this handover itself). Unpushed:
commit `6f42f2f` — nothing has left the machine yet.
</current_state>

<artifacts>
- repo / branch: agentops @ main — last commit `6f42f2f` ("feat: unified window chrome and
  redesigned Settings pane"), 1 commit ahead of `origin/main`, NOT pushed.
- key files:
  - `src/agentops/app.py` — `_unify_titlebar()` plus `AgentOpsDragStrip` (`_drag_strip()`)
    and `_titlebar_container()`. `TITLEBAR_BAND = 32.0` must match `--titlebar-h` in CSS.
  - `src/agentops/assets/shell.css` — `--titlebar-h` 32px, `--toolbar-h` 44px,
    `--rail-w` 80px (sized so the traffic lights fit; their right edge is at x=69).
  - `src/agentops/assets/shell.html` — `body > .workspace > (.sidebar + .main)`; there is
    no `.titlebar` element any more. `#rail-tooltip` sits at the end of body.
  - `src/agentops/assets/shell.js` — `showRailTooltip()` / `hideRailTooltip()`,
    `openSettings`/`closeSettings`, `applySidebarExpanded`.
- spec / docs: `CLAUDE.md` is the architecture brief and is current (now tracked).
  `CHANGELOG.md`'s Unreleased block is accurate — the "not working yet" caveat is gone.
  `ROADMAP.md` holds the open items. No `init.sh`; startup is one command.
- running app: `.venv/bin/agentops` from the repo root (editable install — asset edits need
  only a relaunch to re-read, `app.py` edits likewise). An instance was left running as
  pid 75221; it may or may not still be alive.
- tests: `tests/test_config.py`, `tests/test_icons.py` — `.venv/bin/python -m pytest`.
</artifacts>

<decisions>
- Settings pane design is SETTLED and approved — do not redesign it.
- The chrome technique is settled: transparent titlebar + full-size content view + cleared
  container background + a native drag strip. Do not reintroduce
  `setMovableByWindowBackground_` (inert — the WKWebView eats the events first) or
  `-webkit-app-region: drag` (a Chromium property, does nothing in WKWebView).
- The top `--titlebar-h` band stays empty. The drag strip claims its clicks, so anything
  the shell paints there is unreachable. This is why the toolbar row was NOT pulled up into
  the band to make the chrome shorter.
- Rail tooltips live outside the sidebar. Parenting them to a button re-breaks them: the
  sidebar is a scroll container and clips them.
- Mockup content with no backend stays out: Notifications & Daemon toggles, and the
  Services & MCP / AI & Models / Workspace / Permissions tabs.
- No Tailwind, no webfont, no build step. Terracotta `--accent` is shared app-wide.
</decisions>

<constraints>
- Python 3.12+ backend, vanilla HTML/CSS/JS frontend, macOS 13+ only, pywebview 6.2.1.
- Don't loosen the v0.2 security posture: config validators (http/https only, no icon path
  traversal, id shape, clamped window dims), the icon importer's magic-byte sniff and 2 MB
  cap, the iframe `sandbox` allowlist, and `open_in_browser`'s scheme check.
- Resolve bundled assets through `paths.asset()` / `paths.default()`, never hard-coded paths.
- Version lives in three places that move together: `pyproject.toml`, `agentops.spec`, and
  the frozen-build fallback in `__init__.py`. Still 0.2.1 — deliberately not bumped.
- `TITLEBAR_BAND` (`app.py`) and `--titlebar-h` (CSS) must change together, or the drag zone
  and the visual band drift apart.
- Commit author is `CS Workx <publishing@cs-workx.be>`; agent commits add
  `Co-Authored-By: Craft Agent <agents-noreply@craft.do>`. Commit only when asked.
- Before claiming a localhost port, read AND update `~/LOCALHOST_PORTS.md`.
</constraints>

<verification>
- Ran: `.venv/bin/python -m pytest` → 42 passed, after every change.
- Ran: `node --check src/agentops/assets/shell.js` → clean.
- Ran: the real app via `agentops.app.launch()` with a probe injected on the main thread —
  window frame 1400x900 (= configured size, so the 32px shrink is gone), full-size content
  view on, titlebar transparent, title hidden, container background clear, drag strip
  claims the whole band including the gaps between the traffic lights, all three lights
  resolve to their own widgets, clicks below the band reach the webview.
- Ran: `.venv/bin/agentops` after each change — no stderr.
- User-confirmed on the live window (screenshots): band gone above the content pane,
  traffic lights inside the 80px rail, tooltip pill renders correctly.
- NOT verified: window dragging by hand — the user reported the band was dead BEFORE the
  fix and has not explicitly re-confirmed dragging AFTER it. Hit-testing says the strip
  owns the band, but a human should still drag the window once.
- NOT verified: appearance in dark mode since the chrome changes; the packaged `.app`
  (`./install.sh`) has not been rebuilt or run; behaviour at very narrow window widths.
- This process has no Screen Recording permission — `screencapture` fails, so every visual
  claim is either the user's or comes from AppKit hit-testing, never from seeing pixels.
</verification>

<next_steps>
1. Drag the window by the top band once by hand, and eyeball dark mode — the two gaps in
   `<verification>`. Both are quick.
2. `git push` — `6f42f2f` is local only.
3. Decide whether this is v0.3. If yes, bump `pyproject.toml`, `agentops.spec` and the
   frozen-build fallback in `__init__.py` together, move the CHANGELOG Unreleased block
   under a dated heading, and tag.
4. Rebuild the bundle (`./install.sh`) and confirm the chrome survives PyInstaller — the
   native code path is unchanged by freezing, but it has not been run frozen.
5. Then pick up `ROADMAP.md`: filesystem-watch auto-reload, service status dots, native
   menubar, `agentops://` deeplinks.
</next_steps>

<unknowns_and_do_not_assume>
- Do not assume dragging is confirmed working by a human. Hit-testing proves the strip owns
  the band; nobody has reported actually dragging the window since the fix.
- Do not assume the frozen `.app` behaves like the dev run. `_unify_titlebar` depends on
  pywebview internals (`window.native`, the titlebar container's position in the view
  hierarchy) and the bundle has not been rebuilt since these changes.
- Do not assume the 30px→32px band change is cosmetic only. 32px is AppKit's real
  `NSTitlebarContainerView` height on this macOS; if a future macOS changes it, the CSS
  band and the native strip both need re-deriving rather than inheriting.
- `--rail-w: 80px` is derived from the traffic lights' measured right edge (x=69), not
  chosen for looks. Narrowing it puts the green button back over the content pane.
- A pre-existing Chromium console warning fires on the Settings ID field's
  `pattern="[a-z0-9][a-z0-9_-]*"`. Browser-side hinting only; the Python validator is
  unaffected. Don't "fix" it as fallout.
- `/tmp/ao-probe.py`, `/tmp/ao-fix-probe.py` and `/tmp/ao-verify.py` are scratch diagnostic
  scripts from this session, not part of the repo. The technique (inject a main-thread
  block, dump the view hierarchy, call `hitTest_`) is worth repeating for any future native
  chrome work — it needs no Screen Recording permission.
</unknowns_and_do_not_assume>

<source_of_truth_rank>
When this brief disagrees with reality, trust in this order:
running code > tests > CLAUDE.md / README > PROGRESS.md > this HANDOVER > older handovers.
The user's report of the live window outranks all of them for anything visual — this
session could not see the window at all.
</source_of_truth_rank>

<startup_protocol>
1. Read: `CLAUDE.md`, PROGRESS.md (last three blocks), this file, then `app.py`'s
   `_unify_titlebar` / `AgentOpsDragStrip` block and `shell.css`'s chrome variables.
2. Run: `git status` (expect a clean tree apart from any new handover files),
   `git log --oneline -3` (expect `6f42f2f` on top, unpushed), and
   `.venv/bin/python -m pytest` (expect 42 passed).
3. Run `.venv/bin/agentops`, then DRAG THE WINDOW by the top band and switch to dark mode.
   Those are the two unverified claims.
4. Confirm current_state matches what you see; say out loud if it has drifted.
5. Only then start next_steps[1].
</startup_protocol>
