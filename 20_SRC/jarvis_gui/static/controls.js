// D47: control from Jarvis. Everything here only asks the engine through its existing token-
// protected, logged routes; risky actions ask first (UI.confirm). It builds:
// - window.JarvisOverlay.open(id): a node's glass overlay (Overview / Controls / Stats / Train), opened
//   by a double-click on the sphere or from the Board; an agent opens its console (agent-console.js);
// - the "Jarvis" menu in the top bar: Stop everything or Start again, back up now, a test alert;
// - the Board's "Everything on the sphere" list (the accessible fallback for the 3D view);
// - the Health tab, and the Settings sections for profiles, backups, alerts and the CJ-run scripts.
// Restore, deploy, rollback and install are never run from here: their exact command is shown to copy.
(function () {
  "use strict";
  var UI = window.UI, api = window.JarvisApi;
  if (!UI || !api) return;
  var el = UI.el, st = { graph: null, own: false };
  function $(id) { return document.getElementById(id); }

  // ---------------------------------------------------------------- the graph (from the sphere, or our own poll)
  document.addEventListener("jarvis:graph", function (e) { st.graph = e.detail; renderAll(); });
  function ownPoll() {
    api.get("/api/runtime").then(function (g) { st.graph = g; renderAll(); }, function () {});
  }
  setTimeout(function () {  // no 3D view in this browser: keep the lists and Health fed anyway
    if (!st.graph || (window.JarvisSphere && window.JarvisSphere.available === false)) {
      st.own = true; ownPoll(); setInterval(function () { if (!document.hidden) ownPoll(); }, 10000);
    }
  }, 2500);
  function sphereNode(id) {
    var s = (st.graph && st.graph.sphere) || { nodes: [] };
    return s.nodes.filter(function (n) { return n.id === id; })[0] || null;
  }
  function graphNode(id) {
    return ((st.graph && st.graph.nodes) || []).filter(function (n) { return n.id === id; })[0] || null;
  }
  function membersOf(id) {
    var s = (st.graph && st.graph.sphere) || { nodes: [] };
    return s.nodes.filter(function (n) { return n.parent === id; });
  }

  // ---------------------------------------------------------------- shared actions
  function pauseResume(action, target, label) {
    var all = target === "all";
    var go = function () {
      return UI.write("/api/runtime/" + action, { target: target }).then(function () { refresh(); });
    };
    if (action === "resume" && !all) return go();
    return UI.confirm({
      // v1.1.42 design review M4/L1 (D169): one name, Stop everything / Start again, the same words as the Control Center
      title: action === "pause" ? (all ? "Stop everything?" : "Stop " + label + "?") : "Start again?",
      text: action === "pause" ? (all ? "Jarvis stops all its own work within a second. Nothing starts again until you press Start again (on the phone it asks for your Jarvis password). Alerts to you still go out." :
                                  label + " is paused until you start it again. Nothing else changes.") :
            "Jarvis starts again everything Stop everything stopped, within a second.",
      ok: action === "pause" ? (all ? "Stop everything" : "Stop it") : "Start again", danger: action === "pause"
    }).then(function (yes) { if (yes) go(); });
  }
  function request(action) {
    var words = {
      backup_now: ["Back up now?", "Jarvis makes one encrypted backup now, the same way as the nightly one. It takes a few seconds.", "Back up now"],
      test_alert: ["Send a test alert?", "One test alert goes to your own email and phone. Nothing goes to anyone else.", "Send it"]
    }[action];
    return UI.confirm({ title: words[0], text: words[1], ok: words[2] }).then(function (yes) {
      if (yes) UI.write("/api/control", { action: action });
    });
  }
  function teamSwitch(on) {
    return UI.confirm({
      title: on ? "Switch the prospecting team on?" : "Switch the prospecting team off?",
      text: on ? "The team starts looking for weak business websites and makes samples that wait for your review. It never sends anything to anyone." :
                 "The team stops. Samples already waiting stay in Approvals.",
      ok: on ? "Switch on" : "Switch off", danger: !on
    }).then(function (yes) { if (yes) UI.write("/api/control", { action: "team", on: on }).then(refresh); });
  }
  function refresh() {
    if (window.JarvisSphere && window.JarvisSphere.reload) window.JarvisSphere.reload(); else ownPoll();
  }

  // ---------------------------------------------------------------- the top bar's Jarvis menu
  var slot = $("jarvis-menu-slot");
  if (slot) {
    slot.appendChild(UI.menu("Jarvis \u25be", function () {
      var paused = st.graph && st.graph.engine && st.graph.engine !== "running";
      var off = !(st.graph && st.graph.connected);
      return [
        { label: "Stop everything", danger: true, disabled: off || paused, run: function () { pauseResume("pause", "all"); } },
        { label: "Start again", disabled: off || !paused, run: function () { pauseResume("resume", "all"); } },
        { label: "Back up now", disabled: off, run: function () { request("backup_now"); } },
        { label: "Send a test alert", disabled: off, run: function () { request("test_alert"); } },
        { label: "Edit the sphere's layout", run: function () { if (window.JarvisSphere && window.JarvisSphere.setEditing) window.JarvisSphere.setEditing(true); } },
        { label: "Open Health", run: function () { window.JarvisDrawer("health"); } }
      ];
    }));
  }

  // ---------------------------------------------------------------- the node overlay
  var LABELS = { what: "What it is", summary: "Now", last_result: "Last result", state: "State", restarts: "Restarts",
                 last_exit: "Last exit code", held: "Waiting for you", limits: "Limits", every: "Runs", next_due: "Next run",
                 engine: "Engine", core_running: "Core running", last_tick: "Last heartbeat", alerts_waiting: "Alerts waiting",
                 mount: "Drive", letter: "Drive letter", watched_by: "Watched by", turn: "Whose turn", alerts: "Alerts",
                 last_change: "Last change", model: "Model", data_class: "Data", schedule: "Runs", enabled: "Switched on",
                 cap_per_day: "Daily limit", place: "Where", starts: "Starts", runs: "Runs", failures: "Failures",
                 skipped: "Skipped", avg_ms: "Average time (ms)", max_ms: "Longest (ms)", exits: "Exits", attempts: "AI calls",
                 attempts_today: "AI calls today", ok: "Answered", failed: "Failed", refusals: "Refused", tokens: "Tokens",
                 cost_usd: "Cost (USD)", model_cost: "AI cost", mode: "Brain mode", local_model: "Local model",
                 claude_cap: "Claude's daily limit", folders: "May write", mount_changes: "Drive changes", version: "Version",
                 runs_today: "Runs today", feedback: "Ratings", knowledge_notes: "Knowledge notes", runs_per_day: "Runs a day" };
  var SKIP = { controls: 1, tabs: 1, training: 1, team: 1, recent: 1, name: 1, paused: 1, failed: 1, note: 1, what: 1, summary: 1 };
  function plainValue(v) {
    if (v === true) return "yes";
    if (v === false) return "no";
    if (Array.isArray(v)) return v.length ? v.join(", ") : "none";
    if (v && typeof v === "object") return Object.keys(v).map(function (k) { return (LABELS[k] || k.replace(/_/g, " ")) + ": " + plainValue(v[k]); }).join("; ");
    return v;
  }
  function kvOf(data) {
    return UI.kv(Object.keys(data || {}).filter(function (k) { return !SKIP[k]; }).map(function (k) {
      return [LABELS[k] || k.replace(/_/g, " "), plainValue(data[k])];
    }));
  }

  function open(id) {
    var n = sphereNode(id), g = graphNode(id);
    if (!n) { UI.toast("That part isn't on the sphere any more. Reload to see the newest picture.", true); return; }
    if (n.kind === "project" && window.JarvisHolosphereWorkspaces) {
      window.JarvisHolosphereWorkspaces.openProject(id.replace(/^project:/, ""));
      return;
    }
    if ((n.kind === "root" || id === "jarvis" || id === "core") && window.JarvisHolosphereWorkspaces) {
      window.JarvisHolosphereWorkspaces.openManager();
      return;
    }
    if (window.JarvisWorkerConsole && window.JarvisWorkerConsole.supports(id)) {
      window.JarvisWorkerConsole.open(id);
      return;
    }
    if ((n.kind === "user_agent" || id.indexOf("agent:") === 0 || id === "prospecting-manager") && window.JarvisAgentConsole) {
      window.JarvisAgentConsole.open(id);
      return;
    }
    UI.dialog({ eyebrow: n.group ? "Group" : (n.kind || "part").replace(/_/g, " "), title: n.label, build: function (body) {
      var head = UI.el("div", "g-row");
      head.appendChild(UI.badge(n.visual));
      if (n.group) head.appendChild(UI.chip(window.JarvisSphereCore.countsText(n.counts)));
      body.appendChild(head);
      body.appendChild(el("p", "g-faint", "Identity: " + n.id + " · Type: " + n.kind));
      if (n.kind === "group") body.appendChild(el("p", "g-muted", "A display group for navigating its members. It is not an executing agent and has no model, permissions, schedule or lifecycle of its own."));
      if (n.kind === "agent") body.appendChild(el("p", "g-muted", "An agent defined in engine configuration. Effective limits and recorded activity are read-only here; editable custom agents use the Agents group. Instructions and models cannot be edited independently for this node."));
      if(n.kind==='project'&&window.JarvisProjectDispatch){body.appendChild(UI.btn('Supervised project tasks','',function(){window.JarvisProjectDispatch.open(id.replace(/^project:/,''));}));}
      if (id === "grp:agents" && window.JarvisAgentConsole) {
        body.appendChild(UI.btn("New agent", "g-btn-primary", window.JarvisAgentConsole.create));
          body.appendChild(UI.btn('Set up research helper','g-btn',window.JarvisAgentConsole.research));
      }
      var tabs = [{ id: "use", label: n.group ? "Members" : "Overview" }];
      var sup = (g && g.tabs && g.tabs.supervise) || {};
      if (g) tabs.push({ id: "controls", label: "Controls" }, { id: "stats", label: "Stats" }, { id: "history", label: "Logs & history" });
      // Fixed service/job nodes do not train an AI model. Optional AI workers use their console.
      if (sup.training && ["brain", "provider", "user_agent"].indexOf(n.kind) >= 0) tabs.push({ id: "train", label: "Train" });
      UI.tabs(body, tabs, function (tab, panel) {
        if (tab === "use") return n.group && !g ? members(panel, n) : overview(panel, n, g);
        if (tab === "controls") return controlsTab(panel, n, g);
        if (tab === "stats") return panel.appendChild(kvOf((g.tabs || {}).stats));
        if (tab === "history") {
          panel.appendChild(el("p", "g-muted", "Loading recent runtime events…"));
          api.get("/api/runtime/events?after=" + Math.max(0, Number(st.graph.last_event_id || 0) - 200)).then(function (data) {
            if (!panel.isConnected) return;
            UI.clear(panel);
            var events = (data.events || []).filter(function (event) { return event.node === id; });
            panel.appendChild(el("p", "g-faint", "Events for this node from the latest 200 event IDs. Older events remain in the engine log. Resource use: Unavailable; owned-process accounting is not exposed."));
            if (!events.length) panel.appendChild(el("p", "g-muted", "No recent recorded events for this node."));
            events.forEach(function (event) { panel.appendChild(el("p", "", [event.ts, event.kind, event.code, event.detail].filter(Boolean).join(" · "))); });
          }).catch(function () { if (panel.isConnected) UI.clear(panel).appendChild(el("p", "g-muted", "Runtime history could not be loaded.")); });
          return;
        }
        if (tab === "train") return trainTab(panel, g, sup.training);
      }, window.location.hash.indexOf("tab=controls") >= 0 ? "controls" : null);
    } });
  }
  function overview(panel, n, g) {
    var use = (g && g.tabs && g.tabs.use) || {};
    if (use.summary) panel.appendChild(el("p", "", use.summary));
    if (use.what) panel.appendChild(el("p", "g-muted", use.what));
    if (use.team && use.team.text) panel.appendChild(el("p", "g-muted", use.team.text));
    panel.appendChild(kvOf(use));
    if (n.group) { panel.appendChild(el("hr", "g-sep")); members(panel, n); }
  }
  function members(panel, n) {
    var list = el("ul", "g-list");
    membersOf(n.id).forEach(function (m) {
      var li = el("li");
      li.appendChild(UI.badge(m.visual));
      li.appendChild(el("span", "g-grow", m.label));
      li.appendChild(UI.btn("Open", "g-btn-sm", function () { var top = UI.top(); if (top) top.close(); open(m.id); }));
      list.appendChild(li);
    });
    if (!list.firstChild) panel.appendChild(el("p", "g-muted", "Nothing in this group yet."));
    panel.appendChild(list);
  }
  function controlsTab(panel, n, g) {
    var sup = (g.tabs && g.tabs.supervise) || {}, connected = st.graph && st.graph.connected;
    panel.appendChild(kvOf(sup));
    var row = el("div", "g-row");
    if (!connected) { panel.appendChild(el("p", "g-muted", "Jarvis's engine isn't connected to this page, so nothing here can be changed.")); return; }
    if (sup.controls === "all") {
      var paused = st.graph.engine !== "running";
      row.appendChild(UI.btn(paused ? "Start again" : "Stop everything", paused ? "g-btn-primary" : "g-btn-danger",
                             function () { pauseResume(paused ? "resume" : "pause", "all"); }));
      row.appendChild(UI.menu("More \u25be", [
        { label: "Back up now", run: function () { request("backup_now"); } },
        { label: "Send a test alert", run: function () { request("test_alert"); } },
        { label: "Change profile", run: function () { window.JarvisDrawer("settings"); } }]));
    } else if (sup.controls === "node") {
      var off = sup.paused || sup.failed;
      row.appendChild(UI.btn(off ? "Start " + n.label : "Stop " + n.label, off ? "g-btn-primary" : "g-btn-danger", function () {
        pauseResume(off ? "resume" : "pause", g.id, n.label);
      }));
      if (g.id === "prospecting-manager") teamRow(row, g);
    } else if (sup.controls === "brain") {
      if (window.JarvisBrainPanel) window.JarvisBrainPanel(panel);
    } else if (sup.controls === "local") {
      row.appendChild(UI.btn(sup.enabled ? "Switch local AI off" : "Switch local AI on", sup.enabled ? "g-btn-danger" : "g-btn-primary", function () {
        UI.write("/api/local", { on: !sup.enabled }).then(refresh);
      }));
    } else {
      panel.appendChild(el("p", "g-muted", sup.note || "Jarvis only watches this. It has nothing to switch."));
    }
    if (row.firstChild) panel.appendChild(row);
  }
  function teamRow(row, g) {
    var on = !!(((g.tabs || {}).use || {}).team || {}).enabled;
    row.appendChild(UI.btn(on ? "Switch the team off" : "Switch the team on", on ? "g-btn-danger" : "", function () { teamSwitch(!on); }));
  }
  function trainTab(panel, g, tr) {
    panel.appendChild(el("p", "g-muted", tr.text));
    panel.appendChild(UI.btn(tr.on ? "Switch training off" : "Switch training on", "", function () {
      UI.write("/api/training", { node: g.id, on: !tr.on }).then(refresh);
    }));
  }
  window.JarvisOverlay = { open: open };
  // A109: the command palette runs these same confirmed actions (each still asks first)
  window.JarvisActions = { pauseResume: pauseResume, request: request };

  // ---------------------------------------------------------------- Board: everything on the sphere, as text
  function renderBoard() {
    var box = $("board-nodes"), s = st.graph && st.graph.sphere;
    if (!box || !s) return;
    UI.clear(box);
    var root = sphereNode(s.root);
    if (root) {
      var top = el("div", "g-row");
      top.appendChild(UI.badge(root.visual, "Jarvis " + window.JarvisSphereCore.WORD[root.visual]));
      top.appendChild(UI.btn("Open", "g-btn-sm", function () { open(root.id); }));
      box.appendChild(top);
    }
    s.groups.forEach(function (gid) {
      var gn = sphereNode(gid), sec = el("div", "board-group");
      var h = el("h4");
      h.appendChild(document.createTextNode(gn.label));
      h.appendChild(UI.chip(window.JarvisSphereCore.countsText(gn.counts)));
      sec.appendChild(h);
      var list = el("ul", "g-list");
      var walk = function (pid, depth) {
        membersOf(pid).forEach(function (m) {
          var li = el("li");
          li.style.paddingLeft = (depth * 14) + "px";
          li.appendChild(UI.badge(m.visual));
          li.appendChild(el("span", "g-grow", m.label));
          li.appendChild(UI.btn("Open", "g-btn-sm g-btn-ghost", function () { open(m.id); }));
          list.appendChild(li);
          walk(m.id, depth + 1);
        });
      };
      walk(gid, 0);
      if (graphNode(gid)) {
        var self = el("li");
        self.appendChild(UI.badge(gn.visual));
        self.appendChild(el("span", "g-grow", gn.label + " itself"));
        self.appendChild(UI.btn("Open", "g-btn-sm g-btn-ghost", function () { open(gid); }));
        list.insertBefore(self, list.firstChild);
      }
      sec.appendChild(list);
      box.appendChild(sec);
    });
  }

  // ---------------------------------------------------------------- Health
  // A109: the last local reply's speed, from the AI brain's status (read when Health opens)
  var speed = null;
  function localSpeed() {
    if (!speed || speed.tokens_per_s === null || speed.tokens_per_s === undefined) return "none yet";
    return speed.tokens_per_s + " tokens a second" + (speed.load_ms !== null && speed.load_ms !== undefined ?
      ", model load " + (speed.load_ms / 1000).toFixed(1) + " s" : "") + (speed.model ? " (" + speed.model + ")" : "");
  }
  function loadSpeed() {
    api.get("/api/brain/status").then(function (s) {
      var sp = s && s.local_options && s.local_options.last_speed;
      if (JSON.stringify(sp || null) !== JSON.stringify(speed)) { speed = sp || null; renderHealth(); }
    }, function () { /* Health still shows the rest */ });
  }
  function renderHealth(target) {
    var box = target || $("health-tab"), g = st.graph;
    if (!box || !g) return;
    UI.clear(box);
    var h = g.health || {};
    var big = el("div", "health-big");
    big.appendChild(UI.badge({ green: "running", amber: "paused", red: "failed" }[h.status] || "off",
                             { green: "Healthy", amber: "Needs a look", red: "Not well" }[h.status] || "Unknown"));
    box.appendChild(big);
    if (h.text) box.appendChild(el("p", "", h.text));
    var stats = (window.JarvisSphere && window.JarvisSphere.stats) || {};
    var MODES = { smooth: "drawing smoothly", low: "a few frames a second (only the glow moves)", still: "paused (nothing is moving)",
                  paused: "paused (the window is hidden)" };
    box.appendChild(UI.kv([["Engine", g.engine], ["Core running", h.core_running === undefined ? null : (h.core_running ? "yes" : "no")],
                           ["Last check", h.checked_at], ["Last healthy", h.last_ok_at], ["Watchdog", h.heartbeat_text],
                           ["Sphere", stats.nodes ? stats.nodes + " parts shown" + (stats.frameMs ? ", " + stats.frameMs + " ms a frame" : "") : null],
                           ["3D drawing", stats.mode ? (MODES[stats.mode] || stats.mode) + (stats.fps && stats.mode === "smooth" ? ", " + stats.fps + " frames a second" : "") : null],
                           ["Last local AI reply", localSpeed(g)]]));
    var row = el("div", "g-row");
    var paused = g.engine && g.engine !== "running";
    row.appendChild(UI.btn(paused ? "Start again" : "Stop everything", paused ? "g-btn-primary" : "g-btn-danger",
                           function () { pauseResume(paused ? "resume" : "pause", "all"); }));
    row.appendChild(UI.btn("Back up now", "", function () { request("backup_now"); }));
    row.appendChild(UI.btn("Send a test alert", "", function () { request("test_alert"); }));
    if (!g.connected) Array.prototype.forEach.call(row.children, function (b) { b.disabled = true; });
    box.appendChild(row);
  }

  // ---------------------------------------------------------------- Settings: profiles, backups, alerts, scripts
  var profilesLoaded = false;
  function renderProfiles(target) {
    var box = target || $("profiles-settings");
    if (!box || (profilesLoaded && !target)) return;
    if (!target) profilesLoaded = true;
    api.get("/api/doctor").then(function (d) {
      UI.clear(box);
      var rows = d.profiles || [];
      if (!d.connected || !rows.length) { box.appendChild(el("p", "g-muted", "Profiles show here once Jarvis's engine is connected.")); return; }
      var current = (rows.filter(function (p) { return p.active; })[0] || {}).name;
      var sel = UI.select(rows.map(function (p) { return [p.name, p.name]; }), current);
      box.appendChild(UI.field("Profile", sel, (rows.filter(function (p) { return p.name === current; })[0] || {}).text));
      box.appendChild(UI.btn("Use this profile", "g-btn-primary", function () {
        if (sel.value === current) return UI.toast("That profile is already in use.");
        UI.confirm({ title: "Switch to \"" + sel.value + "\"?", text: (rows.filter(function (p) { return p.name === sel.value; })[0] || {}).text || "",
                     ok: "Switch" }).then(function (yes) {
          if (yes) UI.write("/api/profile", { name: sel.value }).then(function () { profilesLoaded = false; renderProfiles(); refresh(); });
        });
      }));
    }, function () { profilesLoaded = false; });
  }
  function renderBackups(target) {
    var box = target || $("backup-settings");
    if (!box || !st.graph) return;
    UI.clear(box);
    box.appendChild(el("p", "g-muted", "One encrypted backup every night into C:\\JarvisBackup; the newest 14 are kept. Only your key opens them."));
    box.appendChild(UI.btn("Back up now", "g-btn-primary", function () { request("backup_now"); }));
    box.appendChild(el("p", "g-faint", "To restore, close the dashboard and run this in PowerShell:"));
    var scripts = st.graph.scripts || {}, commands = scripts.commands || {};
    if (commands["restore-jarvis.ps1"]) box.appendChild(UI.command(commands["restore-jarvis.ps1"] + " -File C:\\JarvisBackup\\<backup file>.jvbk"));
    else box.appendChild(el("p", "g-muted", scripts.reason || "The scripts are not available in this Jarvis copy."));
  }
  function renderAlerts(target) {
    var box = target || $("alert-settings"), g = st.graph;
    if (!box || !g) return;
    UI.clear(box);
    var s = g.settings || {};
    if (!g.connected || !g.settings) { box.appendChild(el("p", "g-muted", "These show once Jarvis's engine is connected.")); return; }
      if(window.JarvisAvailabilityPanel){window.JarvisAvailabilityPanel(box,s);box.appendChild(UI.btn('Send a test alert','',function(){request('test_alert');}));return;}
      [["quiet_hours", "Quiet hours", "From " + s.quiet_from + " to " + s.quiet_to + " nothing wakes you without a per-item critical exception."],
     ["live_production", "Live-work mode", "Only urgent alerts reach you while it is on."]].forEach(function (x) {
      var row = el("div", "g-row");
      row.appendChild(el("span", "g-grow", x[1] + (s[x[0]] ? ": on" : ": off")));
      row.appendChild(UI.btn(s[x[0]] ? "Switch off" : "Switch on", "g-btn-sm", function () {
        UI.write("/api/alerts/settings", { name: x[0], on: !s[x[0]] }).then(refresh);
      }));
      box.appendChild(row);
      box.appendChild(el("p", "g-faint", x[2]));
    });
    box.appendChild(UI.btn("Send a test alert", "", function () { request("test_alert"); }));
  }
  function renderScripts(target) {
    var box = target || $("script-settings");
    if (!box || !st.graph) return;
    UI.clear(box);
    var scripts = st.graph.scripts || {}, S = scripts.commands || {};
    if (!scripts.folder) { box.appendChild(el("p", "g-muted", scripts.reason || "The scripts are not available in this Jarvis copy.")); return; }
    box.appendChild(el("p", "g-muted", "These change what is installed, so you run them yourself in PowerShell. The installer shows its plan and changes nothing without -Apply."));
    [["Install or upgrade (shows its plan)", S["install-jarvis.ps1"] + " -Tag <tag>"],
     ["Then do it", S["install-jarvis.ps1"] + " -Tag <tag> -Apply"], ["Repair (shows its plan)", S["install-jarvis.ps1"] + " -Repair"],
     ["Deploy a release", S["deploy-jarvis.ps1"] + " -Tag <tag>"], ["Roll back to the previous release", S["rollback-jarvis.ps1"]],
     ["Restore a backup", S["restore-jarvis.ps1"] + " -File C:\\JarvisBackup\\<backup file>.jvbk"],
     ["Check the AI on this PC", S["check-ai.ps1"]]].forEach(function (c) {
      box.appendChild(el("p", "g-faint", c[0]));
      box.appendChild(UI.command(c[1]));
    });
  }
    document.addEventListener('jarvis:availability',refresh);

  function renderAll() {
    renderBoard();
    renderHealth();
    renderAlerts();
    renderBackups();
    renderScripts();
  }
  function renderWorkspace(target) {
    function fill() {
      UI.clear(target);
      [["System health and controls", renderHealth], ["Profiles", renderProfiles], ["Backups and recovery", renderBackups],
       ["Alerts and quiet hours", renderAlerts], ["Local scripts and lifecycle", renderScripts]].forEach(function (item) {
        var section = el("section", "manager-control-section g-card");
        section.appendChild(el("h3", "", item[0]));
        var area = el("div", "manager-control-body");
        section.appendChild(area);
        target.appendChild(section);
        item[1](area);
      });
    }
    if (st.graph) { fill(); return; }
    target.appendChild(el("p", "g-muted", "Loading shared manager state…"));
    api.get("/api/runtime").then(function (g) { st.graph = g; if (target.isConnected) fill(); })
      .catch(function () { UI.clear(target).appendChild(el("p", "g-muted", "Manager settings are unavailable.")); });
  }
  window.JarvisManagerControls = { renderWorkspace: renderWorkspace };
  document.addEventListener("jarvis:drawer", function (e) {
    if (e.detail === "settings") { renderProfiles(); renderBackups(); renderScripts(); renderAlerts(); }
    if (e.detail === "health") { renderHealth(); loadSpeed(); }
  });
  var m = /(?:^#|&)node=([^&]+)/.exec(window.location.hash || "");
  var linkedAgent = "";
  try { linkedAgent = m ? decodeURIComponent(m[1]) : ""; } catch (e) { linkedAgent = ""; }  // a malformed link opens nothing
  if (m && /(?:^#|&)overlay=1(?:&|$)/.test(window.location.hash) && /^agent:[a-z][a-z0-9-]{1,31}$/.test(linkedAgent)) {
    // v1.1.32 (D146): an agent's console needs nothing from the sphere graph, so a link to it opens as soon as the
    // page's scripts are in (it waited for the first graph answer plus 300 ms before); it says itself if the agent is gone.
    var openLinked = function () { if (window.JarvisAgentConsole) window.JarvisAgentConsole.open(linkedAgent); };
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", openLinked);
    else setTimeout(openLinked, 0);
  } else if (m && /(?:^#|&)overlay=1(?:&|$)/.test(window.location.hash)) {
    document.addEventListener("jarvis:graph", function once() {
      document.removeEventListener("jarvis:graph", once);
      setTimeout(function () { open(decodeURIComponent(m[1])); }, 300);
    });
  }
})();
