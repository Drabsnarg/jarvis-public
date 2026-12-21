// D42/D47: the shell. The left rail's six side tabs (Jarvis Chat, Notifications, Board, Agents,
// Settings, Health) open one glass drawer beside the sphere; every drawer section folds and
// remembers whether it was open (this browser only). The project panel (#panel, filled by app.js)
// gets a scrim: a click outside it or Esc closes it. window.JarvisApi: the API base from
// <meta name="jarvis-api-base"> (empty = this same server) and the write token; the new modules use
// it so the page could later be served elsewhere. No secrets live in the page beyond the per-start
// token the local server injects.
(function () {
  "use strict";
  function $(id) { return document.getElementById(id); }
  var metaBase = document.querySelector('meta[name="jarvis-api-base"]');
  var metaToken = document.querySelector('meta[name="jarvis-token"]');
  var BASE = (metaBase && metaBase.getAttribute("content")) || "";
  var TOKEN = metaToken ? metaToken.getAttribute("content") : "";

  window.JarvisApi = {
    base: BASE,
    url: function (path) { return BASE + path; },
    get: function (path) {
      return fetch(BASE + path, { cache: "no-store" }).then(function (r) { return r.json(); });
    },
    post: function (path, body) {
      return fetch(BASE + path, {
        method: "POST", cache: "no-store",
        headers: { "Content-Type": "application/json", "X-Jarvis-Token": TOKEN },
        body: JSON.stringify(body)
      }).then(function (r) {
        return r.json().then(function (d) { return { ok: r.ok, status: r.status, data: d }; },
                             function () { return { ok: false, status: r.status, data: {} }; });
      });
    }
  };

  function store(key, value) {
    try {
      if (value === undefined) return window.localStorage.getItem(key);
      window.localStorage.setItem(key, value);
    } catch (e) { /* private window or blocked storage: the default applies */ }
    return null;
  }
  window.JarvisStore = store;

  // ---------------------------------------------------------------- A109: the app window's size and place
  // In Edge's app window (the tray and the "Jarvis" shortcut open it with --app=, so it has no
  // toolbar) the page keeps its size and place in this browser only, and asks for them back when it
  // opens. Edge itself may already keep them; if Edge refuses resizeTo/moveTo, nothing happens.
  // Only four numbers are stored (nothing sensitive).
  (function () {
    var appWindow = window.toolbar && window.toolbar.visible === false;
    if (!appWindow) return;
    var KEY = "jarvis.window", saved = null;
    try { saved = JSON.parse(store(KEY) || "null"); } catch (e) { saved = null; }
    if (saved && saved.w >= 640 && saved.h >= 480 && saved.w <= 10000 && saved.h <= 10000) {
      try {
        if (Math.abs(window.outerWidth - saved.w) > 8 || Math.abs(window.outerHeight - saved.h) > 8) window.resizeTo(saved.w, saved.h);
        if (Math.abs(window.screenX - saved.x) > 8 || Math.abs(window.screenY - saved.y) > 8) window.moveTo(saved.x, saved.y);
      } catch (e) { /* not allowed here: Edge's own placement stays */ }
    }
    var t = null;
    function keep() {
      clearTimeout(t);
      t = setTimeout(function () {
        store(KEY, JSON.stringify({ w: window.outerWidth, h: window.outerHeight, x: window.screenX, y: window.screenY }));
      }, 400);
    }
    window.addEventListener("resize", keep);
    window.addEventListener("beforeunload", function () {
      store(KEY, JSON.stringify({ w: window.outerWidth, h: window.outerHeight, x: window.screenX, y: window.screenY }));
    });
  })();

  // ---------------------------------------------------------------- drawers
  var TITLES = { chat: ["01 /", "Jarvis Chat"], situation: ["02 /", "The Situation"], gmail: ["03 /", "Gmail Review"], calendar: ["04 /", "Calendar"], search: ["05 /", "Search and Knowledge"], research: ["06 /", "Research Desk"], files: ["07 /", "File Inbox"], automation: ["08 /", "Automation Recipes"], backup: ["09 /", "Backup and Recovery"], notify: ["10 /", "Notifications"], board: ["11 /", "Board"],
                 agents: ["05 /", "Agents"], settings: ["06 /", "Settings"], health: ["07 /", "Health"], monitor: ["08 /", "System Monitor"] };
  var open = null;
  function setDrawer(name) {
    if (name && !TITLES[name]) name = null;
    open = name;
    if (!name) document.body.classList.remove("drawer-open");
    $("drawer").hidden = !name;
    Array.prototype.forEach.call(document.querySelectorAll(".rail-btn"), function (b) {
      b.setAttribute("aria-expanded", b.getAttribute("data-drawer") === name ? "true" : "false");
    });
    Array.prototype.forEach.call(document.querySelectorAll(".drawer-group"), function (g) {
      g.hidden = g.getAttribute("data-group") !== name;
    });
    if (name) {
      $("drawer-num").textContent = TITLES[name][0];
      document.body.classList.add("drawer-open");
      $("drawer-title").textContent = TITLES[name][1];
    }
    // v1.1.28 (D137): the side tab is a layer: its X, Esc when it is top-most, focus back to the rail button
    if (window.UI) {
      if (name) window.UI.layerOpen($("drawer"), function () { setDrawer(null); }, { kind: "drawer" });
      else window.UI.layerClosed($("drawer"));
    }
    document.dispatchEvent(new CustomEvent("jarvis:drawer", { detail: name }));
  }
  window.JarvisDrawer = setDrawer;
  Array.prototype.forEach.call(document.querySelectorAll(".rail-btn"), function (b) {
    b.addEventListener("click", function () {
      var name = b.getAttribute("data-drawer");
      setDrawer(open === name ? null : name);
    });
  });
  Array.prototype.forEach.call(document.querySelectorAll("[data-open-drawer]"), function (b) {
    b.addEventListener("click", function () { setDrawer(b.getAttribute("data-open-drawer")); });
  });
  $("drawer-close").addEventListener("click", function () { setDrawer(null); });
  var m = /(?:^#|&)drawer=(chat|situation|gmail|calendar|search|research|files|automation|backup|notify|board|agents|settings|health|monitor)(?:&|$)/.exec(window.location.hash || "");
  // v1.1.34 (D150 item 2): a link can open one menu, but only once every classic script has run, so each side tab
  // (search, gmail, files, automation, backup) already listens for jarvis:drawer; before this a cold load fired it too early.
  if (m) {
    var openLinked = function () { setTimeout(function () { setDrawer(m[1]); }, 0); };
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", openLinked);
    else openLinked();
  }
  if (/(?:^#|&)theme=light(?:&|$)/.test(window.location.hash || "")) {  // after app.js applied the saved theme
    document.addEventListener("DOMContentLoaded", function () {
      document.documentElement.setAttribute("data-theme", "light");
      if ($("theme")) $("theme").textContent = "Dark theme";
    });
  }

  // ---------------------------------------------------------------- folds: remembered, and "nothing here" when empty
  Array.prototype.forEach.call(document.querySelectorAll("details.fold"), function (d) {
    var key = "jarvis.fold." + d.getAttribute("data-fold");
    var saved = store(key);
    if (saved === "open") d.open = true;
    if (saved === "closed") d.open = false;
    d.addEventListener("toggle", function () { store(key, d.open ? "open" : "closed"); });
    var inner = d.querySelector("section[id]");
    if (!inner) { d.classList.add("has-content"); return; }
    var sync = function () { d.classList.toggle("has-content", !inner.hidden); };
    sync();
    if (window.MutationObserver) new MutationObserver(sync).observe(inner, { attributes: true, attributeFilter: ["hidden"] });
  });

  // ---------------------------------------------------------------- the overlay's scrim
  var panel = $("panel"), scrim = $("scrim");
  function syncScrim() { scrim.hidden = panel.hidden; }
  if (window.MutationObserver) new MutationObserver(syncScrim).observe(panel, { attributes: true, attributeFilter: ["hidden"] });
  scrim.addEventListener("click", function () { $("panel-close").click(); });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && panel.hidden && open && !(window.UI && window.UI.top())) setDrawer(null);
  });

  // ---------------------------------------------------------------- the Notifications badge (from the sphere's graph)
  var agentResults = 0, lastGraph = {}, sharedUnread = null;
  document.addEventListener("jarvis:notifications", function (e) {
    sharedUnread = e.detail && e.detail.connected ? (e.detail.unread || 0) : null;
    document.dispatchEvent(new CustomEvent("jarvis:graph-badge", { detail: lastGraph }));
  });
  document.addEventListener("jarvis:agents", function (e) {
    agentResults = (e.detail && e.detail.results) || 0;
    document.dispatchEvent(new CustomEvent("jarvis:graph-badge", { detail: lastGraph }));
  });
  document.addEventListener("jarvis:graph", function (e) {
    lastGraph = e.detail || {};
    document.dispatchEvent(new CustomEvent("jarvis:graph-badge", { detail: lastGraph }));
  });
  document.addEventListener("jarvis:graph-badge", function (e) {
    var g = e.detail || {};
    var openAlerts = (g.alerts || []).filter(function (a) { return a.state === "open"; }).length;
    var n = (sharedUnread === null ? openAlerts : sharedUnread) + (g.tasks || []).length + ((g.approvals || {}).ready || 0) + agentResults;
    var badge = $("notify-count");
    badge.textContent = n > 99 ? "99+" : String(n);
    badge.hidden = n === 0;
    $("rail-notify").setAttribute("aria-label", "Notifications" + (n ? ", " + n + " waiting" : ""));
    var ac = $("approvals-count");
    if (ac) ac.textContent = (g.approvals || {}).ready ? String(g.approvals.ready) + " waiting" : "";
  });
})();
