/* Holosphere workspaces compose the existing Board, Chat, agent and worker controllers.
   No workspace keeps its own copy of Jarvis data. */
(function () {
  "use strict";
  var UI = window.UI, api = window.JarvisApi;
  if (!UI || !api) return;
  var el = UI.el;

  function dataBlock(parent, title, value) {
    var d = el("details", "g-card");
    d.appendChild(el("summary", "", title));
    var pre = el("pre", "workspace-data", JSON.stringify(value, null, 2));
    d.appendChild(pre);
    parent.appendChild(d);
  }
  function error(parent, text) { UI.clear(parent).appendChild(el("p", "g-muted", text)); }
  function project(id) {
    var disposeChat = null;
    UI.dialog({ eyebrow: "Holosphere · project", title: id, onClose: function () { if (disposeChat) disposeChat(); }, build: function (body) {
      var intro = el("p", "g-muted", "Project workspace · Board data, Chat history and runtime records use Jarvis's existing APIs and persisted state.");
      body.appendChild(intro);
      UI.tabs(body, [
        { id: "board", label: "Board" }, { id: "chat", label: "Chat" },
        { id: "work", label: "Jobs & agents" }, { id: "settings", label: "Settings & access" }
      ], function (tab, panel) {
        if (disposeChat) { disposeChat(); disposeChat = null; }
        if (tab === "board") {
          panel.appendChild(el("p", "g-faint", "This is the same project renderer and workspace snapshot used by the Board."));
          window.JarvisBoardWorkspace.renderProject(id, panel).catch(function (e) { error(panel, e.message || "Project details are unavailable."); });
        } else if (tab === "chat") {
          panel.appendChild(el("p", "g-faint", "Jarvis Chat is shared across projects; this release has no separate project conversation store."));
          var chat = el("div", "workspace-chat"); panel.appendChild(chat);
          if (window.JarvisChat) disposeChat = window.JarvisChat.mount(chat);
          else error(panel, "Jarvis Chat is unavailable.");
        } else if (tab === "work") {
          panel.appendChild(el("p", "g-faint", "Current live manager records. Project dispatch remains disabled in this release; no project task or grant is fabricated."));
          Promise.all([api.get("/api/runtime"), api.get("/api/agents/list")]).then(function (values) {
            if (!panel.isConnected) return;
            dataBlock(panel, "Jobs, queues, approvals and runtime", values[0]);
            var list = values[1].agents || values[1].items || [];
            var title = el("h3", "", "Registered agents"); panel.appendChild(title);
            if (!list.length) panel.appendChild(el("p", "g-muted", "No agents are registered."));
            list.forEach(function (a) {
              var row = el("div", "g-row"); row.appendChild(el("span", "g-grow", a.name || a.id || "Agent"));
              row.appendChild(UI.btn("Open manager", "g-btn-sm", function () { if (window.JarvisAgentConsole) window.JarvisAgentConsole.open(a.id || a.name); }));
              panel.appendChild(row);
            });
          }).catch(function () { error(panel, "Live jobs and agent records could not be loaded."); });
        } else {
          panel.appendChild(el("h3", "", "Project configuration and permissions"));
          panel.appendChild(el("p", "g-muted", "Project identity, canonical source location, status, notes and activity are shown in the Board tab from the shared workspace snapshot."));
          panel.appendChild(el("p", "g-muted", "This release exposes no project-local settings or grant editor API. Project dispatch and project-scoped tool grants remain disabled; existing global permissions are not inherited here."));
          if (window.JarvisBoardWorkspace) {
            var actions = el("div", "g-row");
            actions.appendChild(window.JarvisBoardWorkspace.terminalButton(id));
            panel.appendChild(actions);
          }
        }
      });
    }});
  }

  function manager() {
    var disposeView = null;
    UI.dialog({ eyebrow: "Holosphere · central manager", title: "Jarvis", onClose: function () { if (disposeView) disposeView(); }, build: function (body) {
      UI.tabs(body, [
        { id: "health", label: "Health & controls" }, { id: "monitor", label: "System Monitor" }, { id: "settings", label: "AI & model" },
        { id: "chat", label: "Chat" }, { id: "agents", label: "Agents" },
        { id: "workers", label: "Workers & services" }, { id: "approvals", label: "Approvals" },
        { id: "knowledge", label: "Memory & skills" }, { id: "records", label: "Queues & diagnostics" }
      ], function (tab, panel) {
        if (disposeView) { disposeView(); disposeView = null; }
        if (tab === "health") {
          if (window.JarvisManagerControls) window.JarvisManagerControls.renderWorkspace(panel);
          else error(panel, "Manager controls are unavailable.");
        } else if (tab === "monitor") {
          if (window.JarvisSystemMonitor) disposeView = window.JarvisSystemMonitor.mount(panel);
          else error(panel, "System Monitor is unavailable.");
        } else if (tab === "settings") {
          panel.appendChild(el("p", "g-muted", "Model and local-AI controls are the existing shared Settings controller."));
          if (window.JarvisBrainPanel) window.JarvisBrainPanel(panel);
          else error(panel, "The AI settings controller is unavailable.");
          var connectionBox = el("section", "manager-control-section g-card");
          connectionBox.appendChild(el("h3", "", "Connectors and permissions"));
          panel.appendChild(connectionBox);
          if (window.JarvisConnectionsPanel) window.JarvisConnectionsPanel(connectionBox);
          panel.appendChild(el("p", "g-faint", "Private access requires local setup, a Jarvis password and Tailscale Serve. Google, voice, sending and external automation remain disabled."));
        } else if (tab === "chat") {
          var chat = el("div", "workspace-chat"); panel.appendChild(chat);
          if (window.JarvisChat) disposeView = window.JarvisChat.mount(chat);
          else error(panel, "Jarvis Chat is unavailable.");
        } else if (tab === "agents") {
          panel.appendChild(UI.btn("Create agent", "g-btn-primary", function () { if (window.JarvisAgentConsole) window.JarvisAgentConsole.create(); }));
          api.get("/api/agents/list").then(function (d) {
            if (!panel.isConnected) return;
            var list = d.agents || d.items || [];
            if (!list.length) panel.appendChild(el("p", "g-muted", "No custom agents are registered."));
            list.forEach(function (a) {
              var row = el("div", "g-row"); row.appendChild(el("span", "g-grow", a.name || a.id));
              row.appendChild(UI.btn("Manage", "g-btn-sm", function () { if (window.JarvisAgentConsole) window.JarvisAgentConsole.open(a.id || a.name); }));
              panel.appendChild(row);
            });
          }).catch(function () { error(panel, "Agent registry is unavailable."); });
        } else if (tab === "workers") {
          api.get("/api/runtime").then(function (g) {
            if (!panel.isConnected) return;
            panel.appendChild(el("p", "g-muted", "Fixed workers and services from the live runtime graph. Fixed services keep their real capabilities; they do not get AI model selectors."));
            (g.nodes || []).filter(function (n) { return n.kind === "service" || n.kind === "job"; }).forEach(function (n) {
              var row = el("div", "g-row"); row.appendChild(el("span", "g-grow", (n.label || n.id) + " · " + (n.state || "unknown")));
              row.appendChild(UI.btn("Manage", "g-btn-sm", function () { if (window.JarvisOverlay) window.JarvisOverlay.open(n.id); }));
              panel.appendChild(row);
            });
          }).catch(function () { error(panel, "Worker and service registry is unavailable."); });
        } else if (tab === "approvals") {
          if (window.JarvisApprovals) disposeView = window.JarvisApprovals.mount(panel);
          else error(panel, "Approvals are unavailable.");
        } else if (tab === "knowledge") {
          var memory = el("section", "manager-control-section g-card"), skills = el("section", "manager-control-section g-card");
          memory.appendChild(el("h3", "", "Memory")); skills.appendChild(el("h3", "", "Skills"));
          panel.appendChild(memory); panel.appendChild(skills);
          var cleanups = [];
          if (window.JarvisMemory) cleanups.push(window.JarvisMemory.mount(memory));
          if (window.JarvisSkills) cleanups.push(window.JarvisSkills.mount(skills));
          disposeView = function () { cleanups.forEach(function (fn) { if (fn) fn(); }); };
        } else {
          panel.appendChild(el("p", "g-muted", "Live manager queues, event history and Doctor results from the shared APIs."));
          Promise.all([api.get("/api/runtime"), api.get("/api/doctor")]).then(function (values) {
            if (!panel.isConnected) return;
            var g = values[0], d = values[1];
            dataBlock(panel, "Runtime state, jobs, queues and approvals", g);
            return api.get("/api/runtime/events?after=" + Math.max(0, Number(g.last_event_id || 0) - 50)).then(function (historyData) {
              if (!panel.isConnected) return;
              var history = el("section", "g-card"); history.appendChild(el("h3", "", "Recent event history"));
              var events = historyData.events || [];
              if (!events.length) history.appendChild(el("p", "g-muted", "No recent runtime events."));
              events.forEach(function (event) {
                history.appendChild(el("p", "g-faint", [event.ts, event.kind, event.node, event.actor, event.code, event.detail]
                  .filter(Boolean).join(" · ")));
              });
              panel.appendChild(history);
              var doctor = el("section", "g-card"); doctor.appendChild(el("h3", "", "Doctor diagnostics"));
              if (!d.connected) doctor.appendChild(el("p", "g-muted", d.reason || "Doctor is unavailable."));
              (d.lines || []).forEach(function (line) { doctor.appendChild(el("p", "g-faint", line.section + " · " + line.text)); });
              panel.appendChild(doctor);
            });
          }).catch(function () { error(panel, "Runtime history and diagnostic records could not be loaded."); });
          panel.appendChild(el("p", "g-faint", "Tool grants, schedules and lifecycle remain managed by each existing agent or worker console. Integrations that are unfinished remain disabled."));
        }
      });
    }});
  }
  window.JarvisHolosphereWorkspaces = { openProject: project, openManager: manager };
})();
