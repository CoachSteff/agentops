(() => {
  "use strict";

  const sidebarTop = document.getElementById("sidebar-top");
  const frame = document.getElementById("service-view");
  const emptyState = document.getElementById("empty-state");
  const frameError = document.getElementById("frame-error");
  const openInBrowserBtn = document.getElementById("open-in-browser");
  const emptyOpenSettingsBtn = document.getElementById("empty-open-settings");
  const settingsBtn = document.getElementById("settings-btn");
  const reloadBtn = document.getElementById("reload-btn");
  const sidebarToggle = document.getElementById("sidebar-toggle");
  const settingsPane = document.getElementById("settings-pane");
  const settingsBanner = document.getElementById("settings-banner");
  const servicesListEl = document.getElementById("services-list");
  const rowTemplate = document.getElementById("service-row-template");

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

  // ---- Sidebar / service view ---------------------------------------

  function iconMarkup(svc) {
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

  function renderSidebar() {
    sidebarTop.textContent = "";
    services.forEach((svc, idx) => {
      const btn = document.createElement("button");
      btn.className = "service-btn";
      btn.dataset.id = svc.id;
      btn.title = `${svc.name}  (⌘${idx + 1})`;
      btn.appendChild(iconMarkup(svc));
      const label = document.createElement("span");
      label.className = "label";
      label.textContent = svc.name;
      btn.appendChild(label);
      const tip = document.createElement("span");
      tip.className = "tooltip";
      tip.textContent = svc.name;
      btn.appendChild(tip);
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
    frame.src = svc.url;
    window.pywebview?.api?.select_service(id);
  }

  function showEmpty() {
    currentId = null;
    emptyState.hidden = false;
    frame.hidden = true;
    frame.src = "about:blank";
    frameError.hidden = true;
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
    sidebarToggle.setAttribute("aria-expanded", String(expanded));
    sidebarToggle.title = expanded ? "Collapse sidebar" : "Expand sidebar";
    sidebarToggle.setAttribute("aria-label", expanded ? "Collapse sidebar" : "Expand sidebar");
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

  async function openSettings() {
    settingsOpen = true;
    settingsBtn.classList.add("active");
    frame.src = "about:blank";
    frame.hidden = true;
    emptyState.hidden = true;
    frameError.hidden = true;
    settingsPane.hidden = false;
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
    if (currentId) {
      const svc = services.find((s) => s.id === currentId);
      if (svc) {
        frame.hidden = false;
        frame.src = svc.url;
      } else if (!silent) {
        showEmpty();
      }
    } else if (!services.length) {
      showEmpty();
    }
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

  function buildServiceRow(svc) {
    const node = rowTemplate.content.firstElementChild.cloneNode(true);
    node.querySelector('[data-field="name"]').value = svc.name ?? "";
    node.querySelector('[data-field="id"]').value = svc.id ?? "";
    node.querySelector('[data-field="url"]').value = svc.url ?? "";
    const iconSelect = node.querySelector('[data-field="icon"]');
    populateIconOptions(iconSelect, svc.icon || "");
    node.querySelector('[data-field="default"]').checked = !!svc.default;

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

    const rows = Array.from(servicesListEl.querySelectorAll(".service-row"));
    const svcs = rows.map((row) => ({
      id: row.querySelector('[data-field="id"]').value.trim(),
      name: row.querySelector('[data-field="name"]').value.trim(),
      url: row.querySelector('[data-field="url"]').value.trim(),
      icon: row.querySelector('[data-field="icon"]').value || null,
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
    const rows = Array.from(servicesListEl.querySelectorAll(".service-row"));
    const globals = [];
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
          return;
        }
      }
      globals.push(`${path.join(".") || "config"}: ${err.message}`);
    });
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

  openInBrowserBtn?.addEventListener("click", () => {
    const svc = services.find((s) => s.id === currentId);
    if (svc) window.pywebview?.api?.open_in_browser(svc.url);
  });

  emptyOpenSettingsBtn?.addEventListener("click", openSettings);
  reloadBtn?.addEventListener("click", reloadAll);
  sidebarToggle?.addEventListener("click", toggleSidebar);
  settingsBtn.addEventListener("click", () => {
    settingsOpen ? closeSettings() : openSettings();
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
    servicesListEl.appendChild(
      buildServiceRow({ id: "", name: "", url: "", icon: "", default: false }),
    );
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
