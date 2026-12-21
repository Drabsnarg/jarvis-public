/* Jarvis GUI alpha frontend. Vanilla JS, no build step. All data comes from /api/*.
   Untrusted text is inserted with textContent; the markdown renderer escapes before formatting. */
(function () {
  "use strict";

  var REFRESH_MS = 30000;
  var TOAST_MS = 5000;
  var VIEW_KEY = "jarvis-gui-view";
  var F = window.JarvisFilters;
  var state = { snap: null, selected: null, doc: null, inFlight: false, toastTimer: null, detailsOpen: false,
    open: {}, inboxOpen: true, feedOpen: false, view: F.cleanView(null) };
  var CHIP_LABELS = { needs_me: "Needs me", codex: "Codex's turn", claude: "Claude Code's turn", idle: "Idle",
    unclear: "Turn unclear" };
  var tokenMeta = document.querySelector('meta[name="jarvis-token"]');
  var TOKEN = tokenMeta ? tokenMeta.getAttribute("content") : "";

  function $(id) { return document.getElementById(id); }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = String(text);
    return e;
  }

  function rel(epoch) {
    if (!epoch) return "unknown";
    var s = Math.round(Date.now() / 1000 - epoch);
    if (s < 0) s = 0;
    if (s < 60) return s + " s ago";
    if (s < 3600) return Math.floor(s / 60) + " min ago";
    if (s < 86400) return Math.floor(s / 3600) + " h ago";
    var d = Math.floor(s / 86400);
    return d + (d === 1 ? " day ago" : " days ago");
  }

  function gb(n) { return (n / 1073741824).toFixed(1) + " GB"; }

  var TURN_OWNERS = { "Codex's turn": 1, "Claude Code's turn": 1, "Your turn": 1 };

  function badgeClass(owner) {
    if (owner === "Codex") return "badge badge-codex";
    if (owner === "Claude Code") return "badge badge-claude";
    if (owner === "CJ") return "badge badge-cj";
    return "badge";
  }

  // ---------------------------------------------------------------- theme
  function applyTheme(t) {
    document.documentElement.setAttribute("data-theme", t);
    $("theme").textContent = t === "dark" ? "Light theme" : "Dark theme";
  }
  function initTheme() {
    var t = "dark";
    try { t = localStorage.getItem("jarvis-gui-theme") || "dark"; } catch (e) { /* storage unavailable */ }
    applyTheme(t === "light" ? "light" : "dark");
    $("theme").addEventListener("click", function () {
      var next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyTheme(next);
      try { localStorage.setItem("jarvis-gui-theme", next); } catch (e) { /* ignore */ }
    });
  }

  // ---------------------------------------------------------------- filters, search, sort (D26)
  function loadView() {
    var v = null;
    try { v = JSON.parse(localStorage.getItem(VIEW_KEY) || "null"); } catch (e) { v = null; /* storage unavailable */ }
    state.view = F.cleanView(v);
  }
  function saveView() {
    try { localStorage.setItem(VIEW_KEY, JSON.stringify(state.view)); } catch (e) { /* ignore */ }
  }
  function setView(change) {
    var v = { chips: state.view.chips.slice(), query: state.view.query, sort: state.view.sort };
    for (var k in change) if (Object.prototype.hasOwnProperty.call(change, k)) v[k] = change[k];
    state.view = F.cleanView(v);
    saveView();
    if (state.snap) { renderControls(state.snap); renderGrid(state.snap); }
  }
  function initControls() {
    loadView();
    var search = $("search"), sort = $("sort");
    search.value = state.view.query;
    sort.value = state.view.sort;
    search.addEventListener("input", function () { setView({ query: search.value }); });
    sort.addEventListener("change", function () { setView({ sort: sort.value }); });
  }
  function renderControls(snap) {
    var box = $("chips");
    box.textContent = "";
    var counts = F.counts(snap.projects);
    F.CHIPS.forEach(function (c) {
      var on = state.view.chips.indexOf(c) !== -1;
      var b = el("button", "chip chip-" + c + (on ? " chip-on" : ""));
      b.type = "button";
      b.setAttribute("aria-pressed", on ? "true" : "false");
      b.appendChild(el("span", "chip-label", CHIP_LABELS[c]));
      b.appendChild(el("span", "chip-count", String(counts[c] || 0)));
      b.addEventListener("click", function () {
        var chips = state.view.chips.filter(function (x) { return x !== c; });
        if (!on) chips.push(c);
        setView({ chips: chips });
      });
      box.appendChild(b);
    });
    if (state.view.chips.length || state.view.query) {
      var clear = el("button", "linkbtn chip-clear", "Show all");
      clear.type = "button";
      clear.addEventListener("click", function () { $("search").value = ""; setView({ chips: [], query: "" }); });
      box.appendChild(clear);
    }
  }

  // Plan -> Build -> Audit -> Fix -> Ready, from plain.stage(); "Stage unknown" is greyed, never guessed.
  function stageBar(st) {
    st = st || { known: false, index: null, label: "Stage unknown", steps: ["Plan", "Build", "Audit", "Fix", "Ready"], why: "" };
    var bar = el("div", "stage" + (st.known ? "" : " stage-unknown"));
    bar.setAttribute("role", "img");
    bar.setAttribute("aria-label", st.known ? "Stage: " + st.label + " (" + (st.index + 1) + " of " + st.steps.length + ")" : "Stage unknown");
    if (st.why) bar.title = st.why;
    var track = el("div", "stage-track");
    st.steps.forEach(function (name, i) {
      var cls = "stage-step";
      if (st.known && i < st.index) cls += " stage-done";
      if (st.known && i === st.index) cls += " stage-now stage-" + name.toLowerCase();
      track.appendChild(el("span", cls));
    });
    bar.appendChild(track);
    bar.appendChild(el("span", "stage-label", st.known ? st.label : "stage unknown"));
    return bar;
  }

  // ---------------------------------------------------------------- data
  function refresh(fresh) {  // v1.1.32 (D146): the server keeps the snapshot; only the Refresh button asks for a new one
    if (state.inFlight) return;
    state.inFlight = true;
    $("refresh").disabled = true;
    fetch("/api/workspaces" + (fresh === true ? "?fresh=1" : ""), { cache: "no-store" })
      .then(function (r) {
        if (!r.ok) throw new Error("server answered HTTP " + r.status);
        return r.json();
      })
      .then(function (snap) {
        state.snap = snap;
        render();
      })
      .catch(function (err) {
        showBanner("Could not refresh from the local server: " + err.message +
          ". Is the GUI still running? The view below may be out of date.");
      })
      .then(function () {
        state.inFlight = false;
        $("refresh").disabled = false;
      });
  }

  // v1.1.28 (D137): the one legacy toast. Its X (dismiss), Esc when nothing else is open, ONE timer (six copies in
  // other files each kept their own, so an older timer could hide a newer message); they all call this now.
  function toast(text, isError, ms) {
    var t = $("toast");
    function hide() {
      if (state.toastTimer) clearTimeout(state.toastTimer);
      t.hidden = true;
      if (window.UI) window.UI.layerClosed(t);
    }
    if (window.UI) window.UI.setToastText(t, text, "Dismiss this message", hide); else t.textContent = text;
    t.className = isError ? "toast toast-error" : "toast";
    t.hidden = false;
    if (window.UI) window.UI.layerOpen(t, hide, { kind: "toast", passive: true });
    if (state.toastTimer) clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(hide, ms || TOAST_MS);
  }
  window.JarvisToast = toast;

  // ---------------------------------------------------------------- open in terminal (the one launcher)
  function openTerminal(pid, button) {
    button.disabled = true;
    fetch("/api/open-terminal", {
      method: "POST", cache: "no-store",
      headers: { "Content-Type": "application/json", "X-Jarvis-Token": TOKEN },
      body: JSON.stringify({ project_id: pid })
    })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (res) {
        if (res.ok) toast("Terminal opened for " + pid);
        else toast("Couldn't open a terminal for " + pid + ". " + (res.j.error || "The server said no."), true);
      })
      .catch(function () { toast("Couldn't reach Jarvis to open a terminal. Is the GUI still running?", true); })
      .then(function () { setTimeout(function () { button.disabled = false; }, 2000); });
  }

  function terminalButton(pid) {
    var b = el("button", "btn", "Open in PowerShell");
    b.type = "button";
    b.title = "Opens a new, empty terminal in this project's folder. Jarvis types nothing and runs nothing in it.";
    b.addEventListener("click", function () { openTerminal(pid, b); });
    return b;
  }

  // v1.1.28 (D137): the banner has an X; a dismissed text stays hidden until the text changes
  var bannerDismissed = null;
  function showBanner(text) {
    var b = $("banner");
    function hide() { bannerDismissed = b.getAttribute("data-text"); b.hidden = true; if (window.UI) window.UI.layerClosed(b); }
    if (text && text !== bannerDismissed) {
      if (b.getAttribute("data-text") !== text || b.hidden) {
        b.setAttribute("data-text", text);
        if (window.UI) window.UI.setToastText(b, text, "Dismiss this notice", hide); else b.textContent = text;
      }
      b.hidden = false;
      if (window.UI) window.UI.layerOpen(b, hide, { kind: "banner", passive: true });
    } else {
      if (!text) { bannerDismissed = null; b.removeAttribute("data-text"); b.textContent = ""; }
      b.hidden = true;
      if (window.UI) window.UI.layerClosed(b);
    }
  }
  window.JarvisBanner = { show: showBanner };

  // ---------------------------------------------------------------- canvas
  function render() {
    var snap = state.snap;
    var overall = $("overall");
    var counts = { red: 0, amber: 0, green: 0 };
    snap.projects.forEach(function (p) { counts[p.color] = (counts[p.color] || 0) + 1; });
    overall.className = "pill pill-" + (snap.overall || "unknown");
    overall.textContent = snap.plain ? snap.plain.top : (snap.error ? "Drive check failed" :
      counts.red + " need fixing \u00b7 " + counts.amber + " need a look \u00b7 " + counts.green + " all good");
    overall.title = snap.error || "";
    $("last-refresh").textContent = new Date(snap.generated_epoch * 1000).toLocaleTimeString();
    showBanner(snap.plain ? snap.plain.banner : (snap.error || ""));

    renderInbox(snap);
    renderFeed(snap);
    renderHostRow(snap);
    renderControls(snap);
    renderGrid(snap);

    if (state.selected) {
      var still = findNode(state.selected);
      if (still) renderPanel(still, true); else closePanel();
    }
  }

  function renderGrid(snap) {
    var grid = $("ws-grid");
    grid.textContent = "";
    if (!snap.projects.length && !snap.error) {
      grid.appendChild(el("p", "muted", "No projects found in " + snap.root + "."));
      return;
    }
    var shown = F.apply(snap.projects, state.view);
    shown.forEach(function (p) { grid.appendChild(projectNode(p)); });
    $("ws-count").textContent = shown.length === snap.projects.length ? String(snap.projects.length) :
      shown.length + " of " + snap.projects.length;
    if (!shown.length && snap.projects.length) {
      var none = el("div", "empty-filter");
      none.appendChild(el("p", "muted", "No projects match."));
      var b = el("button", "linkbtn", "Show all");
      b.type = "button";
      b.addEventListener("click", function () { $("search").value = ""; setView({ chips: [], query: "" }); });
      none.appendChild(b);
      grid.appendChild(none);
    }
  }

  // ---------------------------------------------------------------- Needs-you inbox (D20)
  // Every string comes from plain.inbox(); items are parsed file text, inserted with textContent.
  function renderInbox(snap) {
    var box = $("inbox");
    box.textContent = "";
    var ib = snap.plain && snap.plain.inbox;
    if (!ib) { box.hidden = true; return; }
    box.hidden = false;
    var det = el("details", "inbox-details");
    det.open = state.inboxOpen;
    det.addEventListener("toggle", function () { state.inboxOpen = det.open; });
    var sum = el("summary", "inbox-summary");
    sum.appendChild(el("span", "inbox-title", ib.title));
    if (ib.total) sum.appendChild(el("span", "badge badge-needs", String(ib.total)));
    det.appendChild(sum);
    if (ib.empty_text) det.appendChild(el("p", "muted inbox-line", ib.empty_text));
    ib.groups.forEach(function (g) {
      var grp = el("div", "inbox-group");
      var head = el("button", "linkbtn inbox-project", g.project);
      head.type = "button";
      head.title = "Open " + g.project;
      head.addEventListener("click", function () { select(g.project); });
      grp.appendChild(head);
      var ul = el("ul", "items");
      g.items.forEach(function (text) {
        var li = el("li");
        li.appendChild(el("span", "item-text", text));
        var meta = el("span", "item-meta");
        meta.appendChild(el("span", "item-source", g.project + " · " + g.source));
        var open = el("button", "linkbtn", "Open project");
        open.type = "button";
        open.addEventListener("click", function () { select(g.project); });
        meta.appendChild(open);
        li.appendChild(meta);
        ul.appendChild(li);
      });
      grp.appendChild(ul);
      if (g.more_text) grp.appendChild(el("p", "muted small", g.more_text));
      if (g.note) grp.appendChild(el("p", "muted small", g.note));
      det.appendChild(grp);
    });
    if (window.JarvisInboxExtra) window.JarvisInboxExtra(det);  // Jarvis's own suggested fixes (alerts.js)
    if (ib.more_text) det.appendChild(el("p", "muted small", ib.more_text));
    if (ib.note) det.appendChild(el("p", "muted inbox-line", ib.note));
    box.appendChild(det);
  }

  // ---------------------------------------------------------------- recent activity (D26)
  // Every string comes from plain.feed(); event text is data, inserted with textContent.
  function renderFeed(snap) {
    var box = $("feed");
    box.textContent = "";
    var fd = snap.plain && snap.plain.feed;
    if (!fd || (!fd.items.length && !fd.empty_text)) { box.hidden = true; return; }
    box.hidden = false;
    var det = el("details", "feed-details");
    det.open = state.feedOpen;
    det.addEventListener("toggle", function () { state.feedOpen = det.open; });
    var sum = el("summary", "feed-summary");
    sum.appendChild(el("span", "feed-title", fd.title));
    if (fd.items.length) {
      var latest = fd.items[0];
      var peek = el("span", "feed-peek");
      peek.appendChild(el("span", "feed-project", latest.project));
      peek.appendChild(el("span", "feed-text", latest.text));
      peek.appendChild(el("span", "feed-when", latest.when));
      sum.appendChild(peek);
    }
    det.appendChild(sum);
    if (fd.empty_text) det.appendChild(el("p", "muted inbox-line", fd.empty_text));
    var ol = el("ol", "feed-list");
    fd.items.forEach(function (ev) {
      var li = el("li", "feed-item tl-" + ev.kind);
      li.appendChild(el("span", "tl-dot"));
      var b = el("button", "linkbtn feed-project", ev.project);
      b.type = "button";
      b.title = "Open " + ev.project;
      b.addEventListener("click", function () { select(ev.project); });
      li.appendChild(b);
      var t = el("span", "feed-text", ev.text);
      if (ev.detail) t.title = ev.detail;
      li.appendChild(t);
      var w = el("span", "feed-when", ev.when);
      w.title = ev.date;
      li.appendChild(w);
      ol.appendChild(li);
    });
    det.appendChild(ol);
    box.appendChild(det);
  }

  function findNode(id) {
    if (id === "__host") return { host: true };
    var snap = state.snap;
    for (var i = 0; i < snap.projects.length; i++) if (snap.projects[i].id === id) return snap.projects[i];
    return null;
  }

  function renderHostRow(snap) {
    var row = $("host-row");
    row.textContent = "";
    var h = snap.host;
    var color = snap.label.ok ? "green" : "red";
    var n = el("button", "node node-" + color);
    n.type = "button";
    n.dataset.id = "__host";
    var head = el("div", "node-head");
    head.appendChild(el("span", "dot dot-" + color));
    head.appendChild(el("span", "node-name", h.computer));
    head.appendChild(el("span", "node-kind", "host"));
    n.appendChild(head);
    n.appendChild(el("div", "node-stage", "Python " + h.python + " · label " + snap.label.drive + " = " +
      (snap.label.label === null ? "unreadable" : "\"" + snap.label.label + "\"") + (snap.label.ok ? " (OK)" : " (MISMATCH)")));
    var foot = el("div", "node-foot");
    h.disks.forEach(function (d) {
      foot.appendChild(el("span", "", d.error ? d.path + " " + d.error : d.path + " " + gb(d.free) + " free of " + gb(d.total)));
    });
    n.appendChild(foot);
    n.addEventListener("click", function () { select("__host"); });
    if (state.selected === "__host") n.classList.add("selected");
    row.appendChild(n);

    snap.empty_states.forEach(function (s) {
      var e = el("div", "node static");
      var hd = el("div", "node-head");
      hd.appendChild(el("span", "dot"));
      hd.appendChild(el("span", "node-name", s.title));
      hd.appendChild(el("span", "node-kind", "engine"));
      e.appendChild(hd);
      e.appendChild(el("div", "node-stage", s.text));
      row.appendChild(e);
    });
  }

  function projectNode(p) {
    var n = el("button", "node node-" + p.color);
    n.type = "button";
    n.dataset.id = p.id;
    if (state.selected === p.id) n.classList.add("selected");
    var head = el("div", "node-head");
    head.appendChild(el("span", "dot dot-" + p.color));
    head.appendChild(el("span", "node-name", p.id));
    head.appendChild(el("span", "node-kind", p.kind));
    n.appendChild(head);
    if (p.plain && p.plain.about) n.appendChild(aboutLine(p.plain.about, true));
    var summary = el("div", "node-stage node-summary", p.plain ? p.plain.card : "");
    if (p.plain) summary.title = p.plain.what;
    n.appendChild(summary);
    if (p.plain) n.appendChild(stageBar(p.plain.stage));
    var foot = el("div", "node-foot");
    var owner = p.turn ? p.turn.owner : "unknown";
    var label = p.plain ? p.plain.turn_label : owner;
    foot.appendChild(el("span", badgeClass(TURN_OWNERS[label] ? owner : ""), label));
    if (p.plain && p.plain.needs_badge) foot.appendChild(el("span", "badge badge-needs", p.plain.needs_badge));
    var reds = p.alerts.filter(function (a) { return a.level === "red"; }).length;
    var ambers = p.alerts.length - reds;
    if (reds) foot.appendChild(el("span", "count-red", reds + " to fix"));
    if (ambers) foot.appendChild(el("span", "count-amber", ambers + " to look at"));
    if (p.commits && p.commits.length) foot.appendChild(el("span", "", "last change " + rel(p.commits[0].time)));
    n.appendChild(foot);
    n.addEventListener("click", function () { select(p.id); });
    return n;
  }

  // What the project is for (D26). Text comes from RESUME's ABOUT: or the drafts file; textContent only.
  function aboutLine(ab, short) {
    var box = el("div", short ? "about about-card" : "about about-full");
    if (ab.empty) box.classList.add("about-empty");
    box.appendChild(el("span", "about-text", short ? ab.card : ab.text));
    if (ab.draft) {
      var tag = el("span", "tag tag-draft", "draft");
      tag.title = "Written by Claude Code from the project's own notes; not confirmed by you yet.";
      box.appendChild(tag);
    }
    if (short && ab.card !== ab.text) box.title = ab.text;
    return box;
  }

  // ---------------------------------------------------------------- panel
  function select(id) {
    if (state.selected !== id) { state.doc = null; state.detailsOpen = false; state.open = {}; }
    state.selected = id;
    var nodes = document.querySelectorAll(".node[data-id]");
    for (var i = 0; i < nodes.length; i++) nodes[i].classList.toggle("selected", nodes[i].dataset.id === id);
    var node = findNode(id);
    if (node) renderPanel(node, false);
  }

  function reducedMotion() {
    return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  function showPanel() {
    var panel = $("panel");
    if (!panel.hidden && panel.classList.contains("open")) return;
    // v1.1.28 (D137): a layer: Esc closes it when it is top-most; focus moves in and returns to the opener
    if (window.UI) window.UI.layerOpen(panel, closePanel, { kind: "panel" });
    panel.hidden = false;
    panel.tabIndex = -1;
    try { panel.focus({ preventScroll: true }); } catch (e) { panel.focus(); }
    if (reducedMotion()) { panel.classList.add("open"); return; }
    requestAnimationFrame(function () { requestAnimationFrame(function () { panel.classList.add("open"); }); });
  }

  function closePanel() {
    state.selected = null;
    state.doc = null;
    var panel = $("panel");
    if (window.UI) window.UI.layerClosed(panel);
    panel.classList.remove("open");
    setTimeout(function () { if (!state.selected && !panel.classList.contains("open")) panel.hidden = true; }, reducedMotion() ? 0 : 240);
    var nodes = document.querySelectorAll(".node.selected");
    for (var i = 0; i < nodes.length; i++) nodes[i].classList.remove("selected");
  }

  // v1.1.28 (D137): the panel for content that is not a project (and for the overlay test): a title, a body
  window.JarvisPanel = {
    open: function (title, build) {
      state.selected = null;
      state.doc = null;
      $("panel-title").textContent = title || "";
      var body = $("panel-body");
      body.textContent = "";
      if (build) build(body);
      showPanel();
    },
    close: closePanel
  };

  function section(title) {
    var s = el("section", "section");
    s.appendChild(el("h3", "", title));
    return s;
  }

  function dropdown(key, title, openByDefault) {
    var det = el("details", "section dd");
    det.open = Object.prototype.hasOwnProperty.call(state.open, key) ? state.open[key] : openByDefault;
    det.addEventListener("toggle", function () { state.open[key] = det.open; });
    det.appendChild(el("summary", "dd-summary", title));
    return det;
  }

  // One D20 list (decisions or needs). Items are parsed file text, inserted with textContent; the
  // link opens the item's source document through the same /api/file viewer as the Documents buttons.
  function listDropdown(p, key, title, openByDefault, list, docSec) {
    var det = dropdown(key, title + " (" + list.total + ")", openByDefault);
    var ul = el("ul", "items");
    list.items.forEach(function (text) {
      var li = el("li");
      li.appendChild(el("span", "item-text", text));
      var meta = el("span", "item-meta");
      meta.appendChild(el("span", "item-source", list.source));
      var link = el("button", "linkbtn", list.doc === "handoff" ? "Open the handoff" : "Open RESUME.md");
      link.type = "button";
      link.addEventListener("click", function () {
        openDoc(p.id, list.doc, docSec);
        docSec.scrollIntoView({ block: "nearest" });
      });
      meta.appendChild(link);
      li.appendChild(meta);
      ul.appendChild(li);
    });
    det.appendChild(ul);
    if (list.more_text) det.appendChild(el("p", "muted small", list.more_text));
    if (list.note) det.appendChild(el("p", "muted small", list.note));
    return det;
  }

  function kv(pairs) {
    var dl = el("dl", "kv");
    pairs.forEach(function (p) {
      dl.appendChild(el("dt", "", p[0]));
      dl.appendChild(el("dd", "", p[1] === null || p[1] === undefined ? "unknown" : p[1]));
    });
    return dl;
  }

  function loopLine(f) {
    if (!f) return "none";
    return f.name + " (" + f.date.replace("T", " ") + (f.committed ? ", last changed in git" : ", not committed: file time") +
      "; " + f.count + " file" + (f.count === 1 ? "" : "s") + " in folder)";
  }

  function renderPanel(node, keepScroll) {
    var panel = $("panel");
    var body = $("panel-body");
    var scroll = body.scrollTop;
    var keepDoc = keepScroll ? body.querySelector(".doc") : null;
    body.textContent = "";
    showPanel();
    if (node.host) { renderHostPanel(body); }
    else { renderProjectPanel(body, node, keepDoc); }
    if (keepScroll) body.scrollTop = scroll;
  }

  function renderHostPanel(body) {
    var snap = state.snap;
    var h = snap.host;
    $("panel-title").textContent = h.computer + " (host)";
    var s = section("Host");
    var pairs = [["Computer", h.computer], ["Python", h.python + " (" + h.python_exe + ")"],
      ["Observed root", h.root],
      ["Drive label", snap.label.drive + " = " + (snap.label.label === null ? "unreadable" : "\"" + snap.label.label + "\"") +
        (snap.label.ok ? " (matches " : " (does NOT match ") + snap.label.expected + ")"],
      ["Server started", h.started_at.replace("T", " ")]];
    h.disks.forEach(function (d) {
      pairs.push(["Disk " + d.path, d.error ? d.error : gb(d.free) + " free of " + gb(d.total)]);
    });
    s.appendChild(kv(pairs));
    body.appendChild(s);
    var e = section("Engine");
    e.appendChild(kv(snap.empty_states.map(function (x) { return [x.title, x.text]; })));
    body.appendChild(e);
  }

  function renderProjectPanel(body, p, keepDoc) {
    $("panel-title").textContent = p.id;
    var pl = p.plain || { what: "", move: "", alerts: [], source: "generated" };
    var docSec = section("Documents");  // made first so any item below can open its source in it

    // a. What it is for, where it stands, and the two actions
    var head = el("section", "page-head");
    if (pl.about) {
      head.appendChild(aboutLine(pl.about, false));
      if (pl.about.origin && pl.about.source !== "none") head.appendChild(el("p", "muted small about-origin", pl.about.origin));
      if (window.JarvisAboutControls && pl.about.source === "drafted") window.JarvisAboutControls(head, p.id, pl.about);
    }
    var status = el("div", "page-status");
    status.appendChild(stageBar(pl.stage));
    var owner = p.turn ? p.turn.owner : "unknown";
    if (pl.turn_label) status.appendChild(el("span", badgeClass(TURN_OWNERS[pl.turn_label] ? owner : ""), pl.turn_label));
    if (pl.needs_badge) status.appendChild(el("span", "badge badge-needs", pl.needs_badge));
    head.appendChild(status);
    var act = el("div", "actions");
    act.appendChild(terminalButton(p.id));
    act.appendChild(copyPathButton(p.path || ""));
    if(window.JarvisProjectDispatch&&window.UI)act.appendChild(window.UI.btn('Supervised project tasks','',function(){window.JarvisProjectDispatch.open(p.id);}));
    head.appendChild(act);
    body.appendChild(head);

    // b. What happened, with the move: plain.move_view decides (move / hidden / idle / unclear)
    var w = dropdown("what", "What happened", true);
    w.appendChild(el("p", "summary", pl.what));
    if (pl.source === "resume") w.appendChild(el("p", "muted small", "In the project's own words."));
    var mvw = pl.move_view || { show: true, kind: "unclear", text: "Couldn't tell what's next." };
    if (mvw.show) {
      var mv = el("p", mvw.kind === "move" ? "move move-callout" : "move muted");
      if (mvw.kind === "move") {
        mv.appendChild(el("strong", "", "Your move: "));
        mv.appendChild(document.createTextNode(mvw.text.replace(/^Your move:\s*/, "")));
      } else {
        mv.textContent = mvw.text;
      }
      w.appendChild(mv);
    }
    body.appendChild(w);

    // c. D20 lists: What it needs from you (open), Decisions made (closed)
    var dd = pl.dropdowns || {};
    if (dd.needs) body.appendChild(listDropdown(p, "needs", "What it needs from you", true, dd.needs, docSec));
    if (dd.decisions) body.appendChild(listDropdown(p, "decisions", "Decisions made", false, dd.decisions, docSec));

    // d. Alerts (plain)
    if (pl.alerts.length) {
      var a = section("Needs a look");
      pl.alerts.forEach(function (x) {
        var d = el("div", "alert alert-" + x.level);
        d.appendChild(el("div", "", x.text));
        var fix = el("div", "alert-fix");
        fix.appendChild(el("strong", "", "Fix: "));
        fix.appendChild(document.createTextNode(x.fix));
        d.appendChild(fix);
        a.appendChild(d);
      });
      body.appendChild(a);
    }

    // e. Activity: what happened here, newest first (D26)
    body.appendChild(renderTimeline(p, pl.timeline || [], docSec));

    // f. Documents: project notes, README, and every handoff and audit (allowed kinds only)
    var btns = el("div", "doc-buttons");
    [["resume", "Project notes", "RESUME.md", p.resume_present], ["readme", "README", "README.md", p.readme_present]]
      .forEach(function (b) {
        var bt = el("button", "btn btn-doc");
        bt.type = "button";
        bt.appendChild(el("span", "doc-kind", b[1]));
        bt.appendChild(el("span", "doc-topic", b[3] ? b[2] : "none yet"));
        bt.disabled = !b[3];
        bt.addEventListener("click", function () { openDoc(p.id, b[0], docSec); });
        btns.appendChild(bt);
      });
    docSec.appendChild(btns);
    var docs = pl.docs || { handoff: [], audit: [] };
    [["handoff", "Handoffs"], ["audit", "Audits"]].forEach(function (k) {
      docSec.appendChild(docList(p, k[0], k[1], docs[k[0]] || [], docSec));
    });
    if (keepDoc && state.doc && state.doc.project === p.id) docSec.appendChild(keepDoc);
    body.appendChild(docSec);

    renderDetails(body, p, pl);
  }

  // The activity timeline. Text and detail are data from the server, inserted with textContent;
  // each item that has a document opens it through the same safe viewer (/api/file).
  function renderTimeline(p, items, docSec) {
    var det = dropdown("activity", "Activity" + (items.length ? " (" + items.length + ")" : ""), true);
    if (!items.length) { det.appendChild(el("p", "muted", "No activity recorded yet.")); return det; }
    var limit = state.open.activity_all ? items.length : 12;
    var ol = el("ol", "timeline");
    items.slice(0, limit).forEach(function (ev) {
      var li = el("li", "tl-item tl-" + ev.kind);
      li.appendChild(el("span", "tl-dot"));
      var main = el("div", "tl-main");
      main.appendChild(el("span", "tl-text", ev.text));
      if (ev.detail) main.appendChild(el("span", "tl-detail", ev.detail));
      var meta = el("div", "tl-meta");
      var when = el("span", "tl-when", ev.when);
      when.title = ev.date;
      meta.appendChild(when);
      if (ev.doc) {
        var open = el("button", "linkbtn", "Open");
        open.type = "button";
        open.title = "Opens the document as it is now";
        open.addEventListener("click", function () {
          openDoc(p.id, ev.doc.kind, docSec, ev.doc.name);
          docSec.scrollIntoView({ block: "nearest" });
        });
        meta.appendChild(open);
      }
      main.appendChild(meta);
      li.appendChild(main);
      ol.appendChild(li);
    });
    det.appendChild(ol);
    if (items.length > limit) {
      var more = el("button", "linkbtn", "Show all " + items.length);
      more.type = "button";
      more.addEventListener("click", function () { state.open.activity_all = true; renderPanel(findNode(p.id), true); });
      det.appendChild(more);
    }
    return det;
  }

  // Every handoff or audit the server's guard lists for this project; the server picks the file.
  function docList(p, kind, title, list, docSec) {
    var det = dropdown("docs_" + kind, title + " (" + list.length + ")", false);
    det.classList.add("doc-list");
    if (!list.length) { det.appendChild(el("p", "muted small", "None yet.")); return det; }
    var ul = el("ul", "docs");
    list.forEach(function (d) {
      var li = el("li");
      var b = el("button", "linkbtn doc-link", d.topic || d.name);
      b.type = "button";
      b.title = d.name;
      b.addEventListener("click", function () { openDoc(p.id, kind, docSec, d.name); });
      li.appendChild(b);
      var meta = el("span", "doc-meta", d.date);
      li.appendChild(meta);
      if (d.newest) li.appendChild(el("span", "tag", "newest"));
      if (!d.saved) li.appendChild(el("span", "tag tag-draft", "not saved in git"));
      ul.appendChild(li);
    });
    det.appendChild(ul);
    return det;
  }

  function copyPathButton(path) {
    var b = el("button", "btn", "Copy path");
    b.type = "button";
    b.title = path ? "Copies " + path + " to the clipboard" : "No folder path";
    b.disabled = !path;
    b.addEventListener("click", function () {
      copyText(path).then(function (ok) {
        if (ok) toast("Copied " + path);
        else toast("Couldn't copy the path. Select it in Details instead.", true);
      });
    });
    return b;
  }

  // Clipboard only: nothing is opened or run.
  function copyText(text) {
    function fallback() {
      var ta = el("textarea", "offscreen");
      ta.value = text;
      ta.setAttribute("readonly", "");
      document.body.appendChild(ta);
      ta.select();
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      ta.remove();
      return ok;
    }
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text).then(function () { return true; }, function () { return fallback(); });
    }
    return Promise.resolve(fallback());
  }

  function renderDetails(body, p, pl) {
    // Details: every raw field, collapsed by default
    var det = el("details", "details");
    det.open = state.detailsOpen;
    det.addEventListener("toggle", function () { state.detailsOpen = det.open; });
    det.appendChild(el("summary", "", "Details (raw data)"));
    body.appendChild(det);

    if (p.error) det.appendChild(el("div", "alert alert-red", "This project could not be read fully: " + p.error));

    var f = section("Folder");
    f.appendChild(kv([["Path", p.path || "unknown"]]));
    det.appendChild(f);

    var t = section("Whose turn");
    var ro = p.resume_owner;
    t.appendChild(kv([["Turn", p.turn ? p.turn.owner : "unknown"], ["Why", p.turn ? p.turn.reason : ""],
      ["Method", p.turn ? p.turn.method : ""],
      ["RESUME owner", !ro ? "not checked" : ro.owner ? ro.owner + " (next action last changed " +
        new Date(ro.time * 1000).toLocaleString() + ")" : "not used: " + ro.why],
      ["Move reason", pl.move_reason || ""],
      ["Stage", pl.stage ? pl.stage.label + " (" + pl.stage.why + ")" : "unknown"]]));
    det.appendChild(t);

    var r = section("RESUME.md");
    var res = p.resume || {};
    r.appendChild(kv([["Updated", res.updated], ["Stage", res.stage], ["Last completed step", res.last_completed_step],
      ["Next action and owner", res.next_action], ["Plain summary", res.plain_summary]]));
    det.appendChild(r);

    if (pl.source === "resume") {
      var gsum = section("Jarvis's own reading (used when there is no PLAIN SUMMARY)");
      gsum.appendChild(el("p", "", pl.generated_what + (pl.generated_move ? " " + pl.generated_move : "")));
      det.appendChild(gsum);
    }

    var l = section("Handoff and audit");
    l.appendChild(kv([["Newest handoff", loopLine(p.handoff)], ["Newest audit", loopLine(p.audit)],
      ["Audit verdict", p.audit ? p.audit.verdict : "no audit"],
      ["Verdict line", p.audit && p.audit.verdict_text ? p.audit.verdict_text : "none"],
      ["Verdict read from", p.audit && p.audit.verdict_from ? p.audit.verdict_from +
        (p.audit.working_differs ? "; the working copy differs" : "") : "none"]]));
    det.appendChild(l);

    var g = section("Git");
    var gs = p.git || {};
    var ab = gs.ahead === null || gs.ahead === undefined ? "unknown (no upstream)" :
      gs.ahead + " ahead, " + gs.behind + " behind " + gs.upstream + " (as of the last fetch)";
    g.appendChild(kv([["Branch", gs.branch || "none (detached or unknown)"],
      ["Uncommitted files", gs.dirty_count === undefined ? "unknown" : String(gs.dirty_count)],
      ["Ahead / behind", ab], ["Remote", p.has_remote === null ? "unknown" : p.has_remote ? "yes" : "none"],
      ["Last commit", p.commits.length ? p.commits[0].short + " " + p.commits[0].subject + " (" + rel(p.commits[0].time) + ")" : "none"]]));
    if (p.errors && p.errors.length) g.appendChild(el("p", "muted", "Read problems: " + p.errors.join("; ")));
    det.appendChild(g);

    var c = section("Recent commits (raw)");
    var ul = el("ul", "commits");
    p.commits.forEach(function (x) {
      var li = el("li");
      li.appendChild(el("code", "", x.short));
      li.appendChild(el("span", "", x.subject));
      var wh = el("span", "when", rel(x.time));
      wh.title = new Date(x.time * 1000).toLocaleString() + " · " + x.author;
      li.appendChild(wh);
      ul.appendChild(li);
    });
    c.appendChild(ul);
    det.appendChild(c);

    var ra = section("Alerts (raw)");
    if (!p.alerts.length) ra.appendChild(el("p", "muted", "No alerts."));
    p.alerts.forEach(function (x) {
      ra.appendChild(el("p", "", x.level.toUpperCase() + ": " + x.text + " Fix: " + x.fix));
    });
    det.appendChild(ra);
  }

  function openDoc(pid, kind, container, name) {
    var old = container.querySelector(".doc");
    if (old) old.remove();
    var box = el("div", "doc");
    var head = el("div", "doc-head");
    var title = el("span", "", "Loading…");
    head.appendChild(title);
    var close = el("button", "btn btn-ghost", "Hide");
    close.type = "button";
    close.addEventListener("click", function () { box.remove(); state.doc = null; });
    head.appendChild(close);
    box.appendChild(head);
    var md = el("div", "md");
    box.appendChild(md);
    container.appendChild(box);
    state.doc = { project: pid, kind: kind, name: name || null };
    var url = "/api/file?project=" + encodeURIComponent(pid) + "&doc=" + encodeURIComponent(kind) +
      (name ? "&name=" + encodeURIComponent(name) : "");
    fetch(url, { cache: "no-store" })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (res) {
        if (!res.ok) { title.textContent = "Not available (" + (res.j.error || "error") + ")"; return; }
        title.textContent = res.j.project + " / " + res.j.name;
        if (res.j.copy_note) box.insertBefore(el("p", "doc-copy", res.j.copy_note), md);
        md.innerHTML = renderMarkdown(res.j.text);
      })
      .catch(function (err) { title.textContent = "Could not load: " + err.message; });
  }

  // ---------------------------------------------------------------- minimal safe markdown
  function esc(s) {
    return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function inline(s) {
    return s.split(/(`[^`]+`)/).map(function (part) {
      if (/^`[^`]+`$/.test(part)) return "<code>" + esc(part.slice(1, -1)) + "</code>";
      var e = esc(part);
      e = e.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
      e = e.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, "$1 <span class=\"muted\">($2)</span>");
      return e;
    }).join("");
  }

  function splitRow(line) {
    var t = line.trim().replace(/\\\|/g, "\u0000");
    if (t.charAt(0) === "|") t = t.slice(1);
    if (t.charAt(t.length - 1) === "|") t = t.slice(0, -1);
    return t.split("|").map(function (c) { return c.replace(/\u0000/g, "|").trim(); });
  }

  function renderMarkdown(text) {
    var lines = text.split("\n");
    var out = [];
    var para = [];
    function flush() { if (para.length) { out.push("<p>" + inline(para.join(" ")) + "</p>"); para = []; } }
    var i = 0;
    while (i < lines.length) {
      var line = lines[i];
      var m;
      if (/^\s*```/.test(line)) {
        flush();
        var code = [];
        i++;
        while (i < lines.length && !/^\s*```/.test(lines[i])) { code.push(lines[i]); i++; }
        out.push("<pre><code>" + esc(code.join("\n")) + "</code></pre>");
        i++;
        continue;
      }
      if ((m = /^(#{1,6})\s+(.*)$/.exec(line))) {
        flush();
        var lv = Math.min(6, m[1].length + 2);
        out.push("<h" + lv + ">" + inline(m[2]) + "</h" + lv + ">");
        i++;
        continue;
      }
      if (/^\s*\|/.test(line)) {
        flush();
        var rows = [];
        while (i < lines.length && /^\s*\|/.test(lines[i])) { rows.push(lines[i]); i++; }
        var html = "<div class=\"table-wrap\"><table>";
        rows.forEach(function (r, idx) {
          if (/^\s*\|?\s*:?-{2,}/.test(r)) return;
          var tag = idx === 0 ? "th" : "td";
          html += "<tr>" + splitRow(r).map(function (c) { return "<" + tag + ">" + inline(c) + "</" + tag + ">"; }).join("") + "</tr>";
        });
        out.push(html + "</table></div>");
        continue;
      }
      if (/^\s*([-*+]|\d+\.)\s+/.test(line)) {
        flush();
        var ordered = /^\s*\d+\./.test(line);
        var items = [];
        while (i < lines.length && lines[i].trim() !== "") {
          var lm = /^\s*([-*+]|\d+\.)\s+(.*)$/.exec(lines[i]);
          if (lm) items.push(lm[2]);
          else if (items.length && /^\s+/.test(lines[i])) items[items.length - 1] += " " + lines[i].trim();
          else break;
          i++;
        }
        var tagl = ordered ? "ol" : "ul";
        out.push("<" + tagl + ">" + items.map(function (x) { return "<li>" + inline(x) + "</li>"; }).join("") + "</" + tagl + ">");
        continue;
      }
      if (/^\s*>/.test(line)) {
        flush();
        var q = [];
        while (i < lines.length && /^\s*>/.test(lines[i])) { q.push(lines[i].replace(/^\s*>\s?/, "")); i++; }
        out.push("<blockquote>" + inline(q.join(" ")) + "</blockquote>");
        continue;
      }
      if (/^\s*(---+|\*\*\*+)\s*$/.test(line)) { flush(); out.push("<hr>"); i++; continue; }
      if (line.trim() === "") { flush(); i++; continue; }
      para.push(line.trim());
      i++;
    }
    flush();
    return out.join("\n");
  }

  // Shared Board renderer: the Holosphere mounts the same persisted project view here.
  window.JarvisBoardWorkspace = {
    renderProject: function (id, target) {
      return fetch("/api/workspaces", { cache: "no-store" }).then(function (r) {
        if (!r.ok) throw new Error("Project data is unavailable (HTTP " + r.status + ").");
        return r.json();
      }).then(function (snap) {
        state.snap = snap;
        var p = (snap.projects || []).filter(function (x) { return x.id === id; })[0];
        if (!p) throw new Error("That project is no longer in the verified workspace list.");
        target.textContent = "";
        renderProjectPanel(target, p, null);
        return p;
      });
    },
    terminalButton: terminalButton
  };

  // ---------------------------------------------------------------- start
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !$("panel").hidden) closePanel(); });
  $("panel-close").addEventListener("click", closePanel);
  $("refresh").addEventListener("click", function () { refresh(true); });
  initTheme();
  initControls();
  refresh();
  setInterval(refresh, REFRESH_MS);
})();
