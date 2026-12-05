(() => {
  "use strict";

  const sidebar = document.querySelector(".sidebar");
  const sidebarTop = document.getElementById("sidebar-top");
  const railTooltip = document.getElementById("rail-tooltip");
  const frame = document.getElementById("service-view");
  const emptyState = document.getElementById("empty-state");
  const frameError = document.getElementById("frame-error");
  const openInBrowserBtn = document.getElementById("open-in-browser");
  const emptyOpenSettingsBtn = document.getElementById("empty-open-settings");
  const settingsBtn = document.getElementById("settings-btn");
  const reloadBtn = document.getElementById("reload-btn");
  const sidebarToggle = document.getElementById("sidebar-toggle");
  const brandTile = document.getElementById("brand-tile");
  const sidebarVersion = document.getElementById("sidebar-version");
  const settingsPane = document.getElementById("settings-pane");
  const settingsBanner = document.getElementById("settings-banner");
  const servicesListEl = document.getElementById("services-list");
  const rowTemplate = document.getElementById("service-row-template");

  const crumbCurrent = document.getElementById("crumb-current");
  const crumbChip = document.getElementById("crumb-chip");
  const serviceActions = document.getElementById("topbar-actions-service");
  const settingsActions = document.getElementById("topbar-actions-settings");
  const topbarReload = document.getElementById("topbar-reload");
  const topbarExternal = document.getElementById("topbar-external");

  const winInputs = {
    width: document.getElementById("win-width"),
    height: document.getElementById("win-height"),
    min_width: document.getElementById("win-min-width"),
    min_height: document.getElementById("win-min-height"),
  };

  let services = [];
  let currentId = null;
  let availableIcons = [];
  let settingsOpen = false;
  let settingsMtime = 0;
  let settingsConfig = null;

  // ---- Toolbar breadcrumb ---------------------------------------------

  function setCrumb(label, chip) {
    crumbCurrent.textContent = label;
    if (chip) {
      crumbChip.textContent = chip;
      crumbChip.hidden = false;
    } else {
      crumbChip.hidden = true;
      crumbChip.textContent = "";
    }
  }

  function syncServiceActions() {
    const enabled = !!currentId;
    topbarReload.disabled = !enabled;
    topbarExternal.disabled = !enabled;
  }

  // ---- Sidebar / service view ---------------------------------------

  // Icons are always monochrome. An SVG is used as a mask over currentColor,
  // so it takes the text colour and follows the theme; a raster image cannot
  // be masked without turning into a silhouette, so it is greyscaled instead.
  function iconMarkup(svc) {
    if (svc.icon_url && svc.icon_url.startsWith("data:image/svg+xml")) {
      const span = document.createElement("span");
      span.className = "icon-mask";
      span.style.webkitMaskImage = `url("${svc.icon_url}")`;
      span.style.maskImage = `url("${svc.icon_url}")`;
      return span;
    }
    if (svc.icon_url) {
      const img = document.createElement("img");
      img.src = svc.icon_url;
      img.alt = "";
      return img;
    }
    const span = document.createElement("span");
    span.className = "initial";
    span.textContent = (svc.name || "?").trim().charAt(0).toUpperCase();
    return span;
  }

  // ---- Rail tooltips --------------------------------------------------
  // One shared element, positioned in viewport coordinates. It cannot live
  // inside the button: the sidebar scrolls, so its overflow would clip it.

  let tipButton = null;

  function hideRailTooltip() {
    tipButton = null;
    railTooltip.hidden = true;
  }

  function showRailTooltip(btn) {
    if (btn === tipButton) return;
    const text = btn.dataset.tip;
    if (!text || document.body.classList.contains("sidebar-expanded")) return;
    tipButton = btn;
    railTooltip.textContent = text;
    railTooltip.hidden = false;
    const rect = btn.getBoundingClientRect();
    railTooltip.style.left = `${Math.round(rect.right + 10)}px`;
    railTooltip.style.top = `${Math.round(rect.top + rect.height / 2)}px`;
  }

  sidebar.addEventListener("mouseover", (event) => {
    const btn = event.target.closest(".service-btn");
    if (btn) showRailTooltip(btn);
    else hideRailTooltip();
  });
  sidebar.addEventListener("mouseleave", hideRailTooltip);
  sidebar.addEventListener("scroll", hideRailTooltip, { passive: true });
  sidebar.addEventListener("click", hideRailTooltip);
  window.addEventListener("blur", hideRailTooltip);
  window.addEventListener("resize", hideRailTooltip);

  function renderSidebar() {
    sidebarTop.textContent = "";
    services.forEach((svc, idx) => {
      const btn = document.createElement("button");
      btn.className = "service-btn";
      btn.dataset.id = svc.id;
      btn.dataset.tip = idx < 9 ? `${svc.name}  (⌘${idx + 1})` : svc.name;
      btn.setAttribute("aria-label", svc.name);
      btn.appendChild(iconMarkup(svc));
      const label = document.createElement("span");
      label.className = "label";
      label.textContent = svc.name;
      btn.appendChild(label);
      if (idx < 9) {
        const hint = document.createElement("span");
        hint.className = "shortcut";
        hint.textContent = `⌘${idx + 1}`;
        btn.appendChild(hint);
      }
      btn.addEventListener("click", () => selectService(svc.id));
      if (svc.id === currentId) btn.classList.add("active");
      sidebarTop.appendChild(btn);
    });
  }

  function setActive(id) {
    currentId = id;
    document.querySelectorAll("#sidebar-top .service-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.id === id);
    });
  }

  function selectService(id) {
    if (settingsOpen) closeSettings({ silent: true });
    const svc = services.find((s) => s.id === id);
    if (!svc) {
      if (!services.length) showEmpty();
      return;
    }
    setActive(id);
    emptyState.hidden = true;
    frameError.hidden = true;
    frame.hidden = false;
    document.title = `AgentOps — ${svc.name}`;
    setCrumb(svc.name, svc.url);
    syncServiceActions();
    frame.src = svc.url;
    window.pywebview?.api?.select_service(id);
  }

  function showEmpty() {
    currentId = null;
    emptyState.hidden = false;
    frame.hidden = true;
    frame.src = "about:blank";
    frameError.hidden = true;
    setCrumb("No service", null);
    syncServiceActions();
  }

  function reloadCurrentFrame() {
    if (!currentId || settingsOpen) return;
    const svc = services.find((s) => s.id === currentId);
    if (!svc) return;
    // Force a fresh fetch by re-assigning src (blank first defeats caching).
    frame.src = "about:blank";
    requestAnimationFrame(() => {
      frame.src = svc.url;
    });
  }

  async function reloadAll() {
    reloadBtn.classList.add("spinning");
    try {
      const res = await window.pywebview?.api?.reload_services();
      if (res?.ok && Array.isArray(res.services)) {
        services = res.services;
        if (!services.find((s) => s.id === currentId)) {
          const def = services.find((s) => s.default) || services[0];
          currentId = def ? def.id : null;
        }
        renderSidebar();
      }
      reloadCurrentFrame();
    } finally {
      setTimeout(() => reloadBtn.classList.remove("spinning"), 400);
    }
  }

  // ---- Theme ---------------------------------------------------------

  let currentTheme = "system";
  const darkQuery = window.matchMedia("(prefers-color-scheme: dark)");

  function applyTheme(theme) {
    currentTheme = theme;
    document.documentElement.dataset.theme = theme;
    document.documentElement.classList.toggle("sys-dark", darkQuery.matches);
    document.querySelectorAll(".theme-option").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.themeValue === theme);
    });
  }

  // React to OS appearance changes while on "system".
  darkQuery.addEventListener("change", () => {
    document.documentElement.classList.toggle("sys-dark", darkQuery.matches);
  });

  async function setTheme(theme) {
    applyTheme(theme);
    await window.pywebview?.api?.set_theme(theme);
  }

  // ---- Sidebar expand/collapse --------------------------------------

  function applySidebarExpanded(expanded) {
    document.body.classList.toggle("sidebar-expanded", expanded);
    hideRailTooltip();
    sidebarToggle.setAttribute("aria-expanded", String(expanded));
    sidebarToggle.title = expanded ? "Collapse sidebar" : "Expand sidebar";
    sidebarToggle.setAttribute("aria-label", expanded ? "Collapse sidebar" : "Expand sidebar");
    // Collapsed, the monogram doubles as the expand button; expanded, the panel
    // icon in the brand row takes over and the tile is just branding.
    if (brandTile) {
      brandTile.title = expanded ? "AgentOps" : "AgentOps — expand sidebar";
      brandTile.setAttribute("aria-label", expanded ? "AgentOps" : "Expand sidebar");
      brandTile.setAttribute("aria-hidden", String(expanded));
      brandTile.tabIndex = expanded ? -1 : 0;
    }
  }

  async function toggleSidebar() {
    const expanded = !document.body.classList.contains("sidebar-expanded");
    applySidebarExpanded(expanded);
    await window.pywebview?.api?.set_sidebar_expanded(expanded);
  }

  // ---- About ---------------------------------------------------------

  let aboutRepoUrl = "";

  async function loadAbout() {
    const info = await window.pywebview?.api?.about();
    if (!info) return;
    aboutRepoUrl = info.repo_url || "";
    const el = document.getElementById("about-version");
    if (el) el.textContent = `AgentOps v${info.version}`;
    if (sidebarVersion) sidebarVersion.textContent = `AgentOps v${info.version}`;
  }

  // ---- Settings pane -------------------------------------------------

  function banner(kind, message) {
    if (!message) {
      settingsBanner.hidden = true;
      settingsBanner.textContent = "";
      return;
    }
    settingsBanner.hidden = false;
    settingsBanner.className = `settings-banner ${kind}`;
    settingsBanner.textContent = message;
  }

  function selectTab(name) {
    document.querySelectorAll(".settings-tab").forEach((tab) => {
      tab.classList.toggle("active", tab.dataset.tab === name);
    });
    document.querySelectorAll(".settings-group").forEach((group) => {
      group.hidden = group.dataset.panel !== name;
    });
  }

  async function openSettings() {
    settingsOpen = true;
    settingsBtn.classList.add("active");
    frame.src = "about:blank";
    frame.hidden = true;
    emptyState.hidden = true;
    frameError.hidden = true;
    settingsPane.hidden = false;
    serviceActions.hidden = true;
    settingsActions.hidden = false;
    setCrumb("Settings", "services.yaml");
    banner(null);

    const result = await window.pywebview.api.get_config();
    if (!result?.ok) {
      banner("error", result?.error || "Could not load config.");
      return;
    }
    settingsConfig = result.config;
    settingsMtime = result.mtime || 0;
    availableIcons = result.available_icons || [];
    renderSettings(settingsConfig);
  }

  function closeSettings({ silent = false } = {}) {
    settingsOpen = false;
    settingsBtn.classList.remove("active");
    settingsPane.hidden = true;
    settingsActions.hidden = true;
    serviceActions.hidden = false;
    if (currentId) {
      const svc = services.find((s) => s.id === currentId);
      if (svc) {
        frame.hidden = false;
        frame.src = svc.url;
        setCrumb(svc.name, svc.url);
      } else if (!silent) {
        showEmpty();
      }
    } else if (!services.length) {
      showEmpty();
    }
    syncServiceActions();
  }

  function renderSettings(cfg) {
    const w = cfg.window || {};
    winInputs.width.value = w.width ?? 1400;
    winInputs.height.value = w.height ?? 900;
    winInputs.min_width.value = w.min_width ?? 900;
    winInputs.min_height.value = w.min_height ?? 600;

    servicesListEl.textContent = "";
    (cfg.services || []).forEach((svc) => {
      servicesListEl.appendChild(buildServiceRow(svc));
    });
  }

  function initials(name) {
    const words = (name || "").trim().split(/[\s_-]+/).filter(Boolean);
    if (!words.length) return "?";
    // One word gets a single initial, like the sidebar rail does.
    if (words.length === 1) return words[0][0].toUpperCase();
    return (words[0][0] + words[1][0]).toUpperCase();
  }

  function buildServiceRow(svc) {
    const node = rowTemplate.content.firstElementChild.cloneNode(true);
    const nameInput = node.querySelector('[data-field="name"]');
    const idInput = node.querySelector('[data-field="id"]');
    const title = node.querySelector('[data-role="title"]');
    const slug = node.querySelector('[data-role="slug"]');
    const badge = node.querySelector('[data-role="badge"]');

    nameInput.value = svc.name ?? "";
    idInput.value = svc.id ?? "";
    node.querySelector('[data-field="url"]').value = svc.url ?? "";
    node.querySelector('[data-field="repo"]').value = svc.repo ?? "";
    const iconSelect = node.querySelector('[data-field="icon"]');
    populateIconOptions(iconSelect, svc.icon || "");
    node.querySelector('[data-field="default"]').checked = !!svc.default;

    // Card header mirrors the fields as you type.
    const syncHead = () => {
      const name = nameInput.value.trim();
      title.textContent = name || "New service";
      badge.textContent = initials(name);
      slug.textContent = idInput.value.trim();
      slug.hidden = !idInput.value.trim();
    };
    nameInput.addEventListener("input", syncHead);
    idInput.addEventListener("input", syncHead);
    syncHead();

    node.querySelector('[data-action="remove"]').addEventListener("click", () => {
      node.remove();
    });

    node.querySelector('[data-action="pick-icon"]').addEventListener("click", async () => {
      const res = await window.pywebview.api.pick_and_import_icon();
      if (res?.cancelled) return;
      if (!res?.ok) {
        rowError(node, res?.error || "Could not import icon.");
        return;
      }
      if (!availableIcons.includes(res.filename)) availableIcons.push(res.filename);
      availableIcons.sort();
      document.querySelectorAll('select[data-field="icon"]').forEach((sel) => {
        const kept = sel.value;
        populateIconOptions(sel, sel === iconSelect ? res.filename : kept);
      });
      rowError(node, null);
    });

    node.querySelector('[data-field="default"]').addEventListener("change", (e) => {
      if (!e.target.checked) return;
      servicesListEl.querySelectorAll('[data-field="default"]').forEach((cb) => {
        if (cb !== e.target) cb.checked = false;
      });
    });

    attachDrag(node);
    return node;
  }

  function populateIconOptions(select, selected) {
    select.textContent = "";
    const none = document.createElement("option");
    none.value = "";
    none.textContent = "— none (show initial) —";
    select.appendChild(none);
    availableIcons.forEach((name) => {
      const opt = document.createElement("option");
      opt.value = name;
      opt.textContent = name;
      select.appendChild(opt);
    });
    select.value = selected || "";
  }

  function rowError(node, message) {
    const box = node.querySelector('[data-role="errors"]');
    if (!message) {
      box.hidden = true;
      box.textContent = "";
      return;
    }
    box.hidden = false;
    box.textContent = message;
  }

  function clearAllRowErrors() {
    servicesListEl.querySelectorAll('[data-role="errors"]').forEach((el) => {
      el.hidden = true;
      el.textContent = "";
    });
  }

  // ---- Drag reorder --------------------------------------------------

  let dragging = null;

  function attachDrag(row) {
    row.addEventListener("dragstart", (e) => {
      dragging = row;
      row.classList.add("dragging");
      e.dataTransfer.effectAllowed = "move";
    });
    row.addEventListener("dragend", () => {
      row.classList.remove("dragging");
      servicesListEl.querySelectorAll(".drop-target").forEach((r) => r.classList.remove("drop-target"));
      dragging = null;
    });
    row.addEventListener("dragover", (e) => {
      if (!dragging || dragging === row) return;
      e.preventDefault();
      row.classList.add("drop-target");
    });
    row.addEventListener("dragleave", () => row.classList.remove("drop-target"));
    row.addEventListener("drop", (e) => {
      if (!dragging || dragging === row) return;
      e.preventDefault();
      const rect = row.getBoundingClientRect();
      const before = (e.clientY - rect.top) < rect.height / 2;
      servicesListEl.insertBefore(dragging, before ? row : row.nextSibling);
      row.classList.remove("drop-target");
    });
  }

  // ---- Collect + save -----------------------------------------------

  function collectPayload() {
    const clampInt = (v, d) => {
      const n = parseInt(v, 10);
      return Number.isFinite(n) ? n : d;
    };
    const win = {
      width: clampInt(winInputs.width.value, 1400),
      height: clampInt(winInputs.height.value, 900),
      min_width: clampInt(winInputs.min_width.value, 900),
      min_height: clampInt(winInputs.min_height.value, 600),
      remember_size: settingsConfig?.window?.remember_size ?? true,
    };

    const rows = Array.from(servicesListEl.querySelectorAll(".service-card"));
    const svcs = rows.map((row) => ({
      id: row.querySelector('[data-field="id"]').value.trim(),
      name: row.querySelector('[data-field="name"]').value.trim(),
      url: row.querySelector('[data-field="url"]').value.trim(),
      icon: row.querySelector('[data-field="icon"]').value || null,
      repo: row.querySelector('[data-field="repo"]').value.trim() || null,
      default: row.querySelector('[data-field="default"]').checked,
    }));

    return {
      version: settingsConfig?.version ?? 1,
      window: win,
      services: svcs,
    };
  }

  async function saveSettings() {
    clearAllRowErrors();
    banner(null);
    const payload = collectPayload();
    const result = await window.pywebview.api.save_config(payload, settingsMtime);

    if (result?.ok) {
      settingsMtime = result.mtime || 0;
      services = result.services || [];
      // Preserve current selection if it still exists.
      if (!services.find((s) => s.id === currentId)) {
        const def = services.find((s) => s.default) || services[0];
        currentId = def ? def.id : null;
      }
      renderSidebar();
      banner("success", "Saved.");
      setTimeout(() => banner(null), 1500);
      return;
    }

    if (result?.conflict) {
      banner(
        "warn",
        "services.yaml was modified outside AgentOps. Reloading — please re-apply your changes.",
      );
      const refreshed = await window.pywebview.api.get_config();
      if (refreshed?.ok) {
        settingsConfig = refreshed.config;
        settingsMtime = refreshed.mtime || 0;
        availableIcons = refreshed.available_icons || [];
        renderSettings(settingsConfig);
      }
      return;
    }

    if (Array.isArray(result?.errors) && result.errors.length) {
      showValidationErrors(result.errors);
      banner("error", "Please fix the highlighted fields.");
      return;
    }
    banner("error", result?.error || "Save failed.");
  }

  function showValidationErrors(errors) {
    const rows = Array.from(servicesListEl.querySelectorAll(".service-card"));
    const globals = [];
    let hitRow = false;
    errors.forEach((err) => {
      const path = err.path || [];
      if (path[0] === "services" && path.length >= 2) {
        const idx = parseInt(path[1], 10);
        const row = rows[idx];
        if (row) {
          const field = path[2];
          const msg = field ? `${field}: ${err.message}` : err.message;
          const existing = row.querySelector('[data-role="errors"]').textContent;
          rowError(row, existing ? `${existing}\n${msg}` : msg);
          hitRow = true;
          return;
        }
      }
      globals.push(`${path.join(".") || "config"}: ${err.message}`);
    });
    // Errors are useless behind a hidden tab.
    if (hitRow) selectTab("services");
    if (globals.length) banner("error", globals.join(" · "));
  }

  // ---- Keyboard ------------------------------------------------------

  window.addEventListener("keydown", (e) => {
    const mod = e.metaKey || e.ctrlKey;
    if (!mod) return;
    if (e.key === ",") {
      e.preventDefault();
      settingsOpen ? closeSettings() : openSettings();
      return;
    }
    if (settingsOpen) return; // don't hijack shortcuts while editing
    if (e.key >= "1" && e.key <= "9") {
      const idx = parseInt(e.key, 10) - 1;
      if (services[idx]) {
        e.preventDefault();
        selectService(services[idx].id);
      }
    } else if (e.key.toLowerCase() === "r") {
      if (currentId) {
        e.preventDefault();
        reloadAll();
      }
    }
  });

  // ---- Wire buttons --------------------------------------------------

  function openActiveInBrowser() {
    const svc = services.find((s) => s.id === currentId);
    if (svc) window.pywebview?.api?.open_in_browser(svc.url);
  }

  openInBrowserBtn?.addEventListener("click", openActiveInBrowser);
  topbarExternal?.addEventListener("click", openActiveInBrowser);
  topbarReload?.addEventListener("click", reloadAll);

  emptyOpenSettingsBtn?.addEventListener("click", openSettings);
  reloadBtn?.addEventListener("click", reloadAll);
  sidebarToggle?.addEventListener("click", toggleSidebar);
  brandTile?.addEventListener("click", () => {
    if (!document.body.classList.contains("sidebar-expanded")) toggleSidebar();
  });
  settingsBtn.addEventListener("click", () => {
    settingsOpen ? closeSettings() : openSettings();
  });

  document.querySelectorAll(".settings-tab").forEach((tab) => {
    tab.addEventListener("click", () => selectTab(tab.dataset.tab));
  });

  document.querySelectorAll(".theme-option").forEach((btn) => {
    btn.addEventListener("click", () => setTheme(btn.dataset.themeValue));
  });

  document.getElementById("about-repo")?.addEventListener("click", (e) => {
    e.preventDefault();
    if (aboutRepoUrl) window.pywebview?.api?.open_in_browser(aboutRepoUrl);
  });
  document.getElementById("settings-cancel").addEventListener("click", () => closeSettings());
  document.getElementById("settings-save").addEventListener("click", saveSettings);

  document.getElementById("settings-reveal-config").addEventListener("click", () => {
    window.pywebview.api.reveal_in_finder("config");
  });
  document.getElementById("settings-reveal-icons").addEventListener("click", () => {
    window.pywebview.api.reveal_in_finder("icons");
  });

  document.getElementById("services-add").addEventListener("click", () => {
    selectTab("services");
    const row = buildServiceRow({ id: "", name: "", url: "", icon: "", repo: "", default: false });
    servicesListEl.appendChild(row);
    row.querySelector('[data-field="name"]').focus();
  });

  // ---- Init ----------------------------------------------------------

  async function init() {
    try {
      const prefs = (await window.pywebview.api.get_prefs()) || {};
      applyTheme(prefs.theme || "system");
      applySidebarExpanded(!!prefs.sidebar_expanded);
    } catch (err) {
      applyTheme("system");
    }
    loadAbout();
    try {
      services = (await window.pywebview.api.list_services()) || [];
    } catch (err) {
      console.error("Failed to load services:", err);
      services = [];
    }
    if (!services.length) {
      renderSidebar();
      showEmpty();
      return;
    }
    const last = await window.pywebview.api.get_last_service();
    const initial =
      services.find((s) => s.id === last) ||
      services.find((s) => s.default) ||
      services[0];
    renderSidebar();
    selectService(initial.id);
  }

  window.addEventListener("pywebviewready", init);
})();
