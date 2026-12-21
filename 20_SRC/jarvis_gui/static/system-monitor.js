/* One reference-counted monitor controller for navigation, dashboard and Holosphere. */
(function () {
  "use strict";
  var UI = window.UI, api = window.JarvisApi, el = UI.el;
  var listeners = [], timer = null, pending = false, state = null, failure = "", graph = null;
  var notifiedWarnings = new Set();
  function emit() { listeners.slice().forEach(function (fn) { fn(); }); }
  function schedule() {
    clearTimeout(timer); timer = null;
    if (listeners.length && !document.hidden) timer = setTimeout(refresh, ((state && state.settings.refresh_s) || 5) * 1000);
  }
  function refresh() {
    if (pending || !listeners.length || document.hidden) return;
    clearTimeout(timer); timer = null; pending = true;
    var abort = new AbortController(), timeout = setTimeout(function () { abort.abort(); }, 8000);
    var token = document.querySelector('meta[name="jarvis-token"]');
    fetch(api.url("/api/system-monitor"), {cache: "no-store", signal: abort.signal,
      headers: {"X-Jarvis-Token": token ? token.content : ""}}).then(function (r) {
      if (!r.ok) throw Error("Monitor unavailable (HTTP " + r.status + ").");
      return r.json();
    }).then(function (data) { state = data; failure = ""; }, function (err) {
      failure = "Monitor could not refresh. Retained readings may be stale. " + err.message;
    }).finally(function () { clearTimeout(timeout); pending = false; emit(); schedule(); });
  }
  function format(m) {
    if (!m || m.value === null || !Number.isFinite(m.value)) return "Unavailable";
    var n = m.value;
    if (m.unit === "bytes" || m.unit === "bytes/s") {
      var units = ["B", "KiB", "MiB", "GiB", "TiB"], i = 0;
      while (n >= 1024 && i < 4) { n /= 1024; i++; }
      return n.toFixed(1) + " " + units[i] + (m.unit === "bytes/s" ? "/s" : "");
    }
    if (m.unit === "s") return (n / 3600).toFixed(1) + " hours";
    return n.toFixed(m.unit === "count" ? 0 : 1) + " " + m.unit;
  }
  function metricCard(key, metric) {
    var card = el("section", "g-card monitor-metric");
    card.appendChild(el("h4", "", key.replace(/_/g, " ").replace(/ bytes| percent| bps| mhz| ms| c$/, "")));
    card.appendChild(el("strong", "", format(metric)));
    if (metric && metric.value !== null && metric.unit === "%") {
      var gauge = el("meter"); gauge.min = 0; gauge.max = 100; gauge.value = metric.value;
      gauge.low = state.settings[key === "memory_percent" ? "memory_elevated" : "cpu_elevated"];
      gauge.high = state.settings.critical; gauge.optimum = 0;
      gauge.setAttribute("aria-label", key.replace(/_/g, " ")); card.appendChild(gauge);
    }
    if (!metric || metric.value === null) card.appendChild(el("p", "g-faint", metric && metric.reason || "Not supplied by this collector."));
    return card;
  }
  function warningCards(parent) {
    var warnings = state && Array.isArray(state.warnings) ? state.warnings : [];
    var wrap = el("section", "g-card"); wrap.appendChild(el("h3", "", "Actionable warnings"));
    if (!warnings.length) wrap.appendChild(el("p", "g-muted", state && state.state === "current" ? "No current system or JARVIS warnings." : "Warnings are unavailable until current telemetry and service health are available."));
    warnings.forEach(function (warning) {
      var row = el("div", "g-row"); row.appendChild(el("p", warning.severity === "critical" ? "g-error" : "g-muted", warning.message + " · " + warning.timestamp));
      row.appendChild(UI.btn(warning.action === "monitor" ? "Open System Monitor" : "Open Health", "g-btn-sm", function () {
        if (window.JarvisDrawer) window.JarvisDrawer(warning.action === "monitor" ? "monitor" : "health");
      })); wrap.appendChild(row);
      if (state.settings.notifications && window.Notification && Notification.permission === "granted" && !notifiedWarnings.has(warning.key)) {
        try { new Notification("Jarvis system warning", {body: warning.message, tag: "jarvis-monitor-" + warning.key}); } catch (e) {}
      }
      notifiedWarnings.add(warning.key);
    });
    var current = new Set(warnings.map(function (warning) { return warning.key; }));
    notifiedWarnings.forEach(function (key) { if (!current.has(key)) notifiedWarnings.delete(key); });
    parent.appendChild(wrap);
  }
  function trend(parent, points, key, title) {
    var box = el("section", "g-card"); box.appendChild(el("h4", "", title));
    var valid = points.filter(function (p) { return Number.isFinite(p[key]); });
    if (valid.length < 2) box.appendChild(el("p", "g-muted", "Waiting for two available samples."));
    else {
      var svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("viewBox", "0 0 400 100"); svg.setAttribute("role", "img");
      svg.setAttribute("aria-label", title + "; 0 to 100 percent, recent retained samples");
      var start = points[0].at, span = Math.max(1, points[points.length - 1].at - start), segment = [];
      function line() {
        if (segment.length) {
          var path = document.createElementNS(svg.namespaceURI, "polyline");
          path.setAttribute("points", segment.join(" ")); svg.appendChild(path); segment = [];
        }
      }
      points.forEach(function (p, i) {
        if (i && p.at - points[i - 1].at > state.settings.refresh_s * 3) line();
        if (Number.isFinite(p[key])) segment.push(((p.at - start) / span * 400).toFixed(2) + "," + (100 - p[key]).toFixed(2));
        else line();
      }); line(); box.appendChild(svg);
      box.appendChild(el("p", "g-faint", "0–100% · " + ((points[points.length - 1].at - start) / 60).toFixed(1) + " minutes retained. Gaps indicate missing samples."));
    }
    parent.appendChild(box);
  }
  function mount(parent) {
    var box = el("div", "system-monitor"), status = el("p", "g-muted", "Loading System Monitor…");
    parent.appendChild(box); box.appendChild(el("h2", "", "System Monitor")); box.appendChild(status);
    var controls = el("div", "g-row"), refreshButton = UI.btn("Refresh monitor", "", refresh);
    controls.appendChild(refreshButton); box.appendChild(controls);
    var prefs = el("details", "g-card"); prefs.appendChild(el("summary", "", "Monitor preferences & privacy"));
    prefs.appendChild(el("p", "g-muted", "Read-only local Windows monitoring. No process command lines, private files, termination, shell commands or telemetry uploads. Sampling runs only while enabled and the dashboard is open; charts stay in bounded memory."));
    var fields = {}, saved = false, message = el("p", "g-muted");
    var enabled = el("input", "g-input"); enabled.type = "checkbox"; enabled.setAttribute("aria-label", "Enable local host monitoring"); fields.enabled = enabled;
    prefs.appendChild(UI.field("Enable local host monitoring", enabled));
    var notifications = el("input", "g-input"); notifications.type = "checkbox"; notifications.setAttribute("aria-label", "Show local system notifications"); fields.notifications = notifications;
    prefs.appendChild(UI.field("Show local notifications while the dashboard is open", notifications));
    [["refresh_s", "Refresh interval (2–60 seconds)", 2, 60], ["history_limit", "History samples (10–360)", 10, 360],
     ["cpu_elevated", "Elevated CPU (%)", 50, 94], ["memory_elevated", "Elevated memory (%)", 50, 94],
     ["disk_low_percent", "Low disk space threshold (%)", 5, 25], ["critical", "Critical threshold (%)", 95, 100],
     ["sustained_s", "Sustained CPU window (60–900 seconds)", 60, 900]].forEach(function (f) {
      var input = el("input", "g-input"); input.type = "number"; input.min = f[2]; input.max = f[3]; input.step = 1;
      input.setAttribute("aria-label", f[1]); fields[f[0]] = input; prefs.appendChild(UI.field(f[1], input));
    });
    var save = UI.btn("Save monitor preferences", "g-btn-primary", function () {
      var body = {};
      if (Object.keys(fields).some(function (k) {
        if (fields[k].type === "checkbox") { body[k] = fields[k].checked; return false; }
        body[k] = Number(fields[k].value); return !fields[k].value || !fields[k].checkValidity();
      })) {
        message.textContent = "Enter whole numbers within the displayed limits. Nothing was saved."; return;
      }
      if (body.notifications && window.Notification && Notification.permission === "default") {
        Notification.requestPermission().catch(function () {});
      }
      save.disabled = true; message.textContent = "Saving…";
      api.post("/api/system-monitor/settings", body).then(function (r) {
        if (!r.ok) throw Error((r.data || {}).error || "Settings were not saved.");
        message.textContent = "Monitor preferences saved.";
        if (state) state.settings = r.data.settings;
        document.dispatchEvent(new CustomEvent("jarvis:monitor-settings", {detail:r.data.settings}));
        refresh();
      }).catch(function (err) { message.textContent = err.message; }).finally(function () { save.disabled = false; });
    });
    prefs.appendChild(save); prefs.appendChild(message); box.appendChild(prefs);
    var overview = el("div"), windows = el("section", "g-card"), jobs = el("section", "g-card");
    box.appendChild(overview); box.appendChild(windows); box.appendChild(jobs);
    windows.appendChild(el("h3", "", "Windows activity"));
    var filter = UI.input(""), sort = el("select", "g-select"), processList = el("div", "monitor-scroll");
    filter.placeholder = "Filter application names"; filter.setAttribute("aria-label", "Filter processes");
    [["cpu_percent", "Highest CPU first"], ["memory_bytes", "Highest memory first"], ["name", "Application name"]].forEach(function (v) {
      var option = el("option", "", v[1]); option.value = v[0]; sort.appendChild(option);
    }); sort.setAttribute("aria-label", "Sort processes"); windows.appendChild(filter); windows.appendChild(sort); windows.appendChild(processList);
    function processes() {
      UI.clear(processList);
      var data = state ? state.processes : [], query = filter.value.toLowerCase();
      var rows = data.filter(function (p) { return p.name.toLowerCase().indexOf(query) >= 0; }).sort(function (a, b) {
        return sort.value === "name" ? a.name.localeCompare(b.name) : ((b[sort.value] || {}).value ?? -1) - ((a[sort.value] || {}).value ?? -1);
      });
      processList.appendChild(el("p", "g-muted", "Process count: " + format(state && state.metrics.process_count) + " · " + rows.length + " visible (maximum 500)."));
      if (!rows.length) { processList.appendChild(el("p", "g-muted", query ? "No matching applications." : "Unavailable: no process readings were supplied. Protected or unsupported processes may be omitted.")); return; }
      var table = el("table"), head = el("tr");
      ["Application", "PID", "CPU (% of total capacity)", "Memory"].forEach(function (label) { head.appendChild(el("th", "", label)); }); table.appendChild(head);
      rows.forEach(function (p) { var row = el("tr"); [p.name, p.pid, format(p.cpu_percent), format(p.memory_bytes)].forEach(function (text) { row.appendChild(el("td", "", text)); }); table.appendChild(row); });
      processList.appendChild(table);
    }
    filter.addEventListener("input", processes); sort.addEventListener("change", processes);
    function renderJobs() {
      UI.clear(jobs); jobs.appendChild(el("h3", "", "JARVIS activity"));
      jobs.appendChild(el("p", "g-faint", "Internal runtime records, separate from Windows processes. Process exit codes do not verify task success. CPU/memory per agent or job: Unavailable; no owned-process attribution is provided."));
      var activity = state && state.activity;
      if (activity && activity.connected) {
        jobs.appendChild(el("p", "", "JARVIS queue records: " + activity.counts.running + " running jobs, " + activity.counts.queued + " queued jobs, " + activity.running_agents + " running agents, " + activity.counts.failed + " failed jobs in total (" + (activity.counts.failed_24h ?? 0) + " in the last 24 h, " + (activity.counts.failed_7d ?? 0) + " in the last 7 days)."));
        jobs.appendChild(el("p", "g-muted", activity.note));
        if (!activity.jobs.length) jobs.appendChild(el("p", "g-muted", "No agent tasks or worker orders recorded."));
        activity.jobs.forEach(function (job) {
          var item = el("details"); item.appendChild(el("summary", "", job.owner + " · " + job.kind + " #" + job.id + " · " + job.state));
          item.appendChild(el("p", "", job.description));
          item.appendChild(el("p", "g-muted", "Execution duration: " + (job.duration_s === null ? "Unavailable; no reliable start time." : job.duration_s.toFixed(0) + " seconds (from recorded timestamps).")));
          item.appendChild(UI.btn("Open workspace", "g-btn-sm", function () { window.JarvisOverlay.open(job.node); })); jobs.appendChild(item);
        });
      }
      if (!graph || !graph.connected) { jobs.appendChild(el("p", "g-muted", "Runtime service graph unavailable; queue records above are independently loaded.")); return; }
      var nodes = (graph.nodes || []).filter(function (n) { return ["job", "agent", "user_agent", "service"].indexOf(n.kind) >= 0; });
      var running = nodes.filter(function (n) { return /^(running|answering)$/.test(n.state); });
      jobs.appendChild(el("p", "", "Scheduled-job graph: " + running.filter(function (n) { return n.kind === "job"; }).length + " running scheduled jobs. Custom-agent activity is counted from the task queue above."));
      if (!nodes.length) jobs.appendChild(el("p", "g-muted", "No runtime activity records."));
      nodes.forEach(function (n) {
        var detail = el("details"), use = (n.tabs || {}).use || {}, sup = (n.tabs || {}).supervise || {};
        detail.appendChild(el("summary", "", (n.label || n.id) + " · " + n.kind + " · " + n.state));
        detail.appendChild(el("p", "", use.summary || use.what || "Current task description unavailable."));
        detail.appendChild(el("p", "g-muted", "Execution duration: Unavailable; runtime does not expose a reliable current-task start time. Held runtime requests: " + (sup.held ?? "Unavailable") + ". Failed or paused states are shown as recorded; stalls are not inferred from missing telemetry."));
        detail.appendChild(UI.btn("Open workspace", "g-btn-sm", function () { window.JarvisOverlay.open(n.id); })); jobs.appendChild(detail);
      });
      var more = el("details"); more.appendChild(el("summary", "", "Manager tasks and recorded runtime stats"));
      more.appendChild(el("pre", "workspace-data", JSON.stringify({tasks:graph.tasks || [], nodes:nodes.map(function(n){return {id:n.id,stats:(n.tabs || {}).stats || {}};})}, null, 2))); jobs.appendChild(more);
    }
    function draw() {
      refreshButton.disabled = pending;
      if (!state) { status.textContent = failure || "Loading System Monitor…"; return; }
      if (!saved) { Object.keys(fields).forEach(function (k) { if (fields[k].type === "checkbox") fields[k].checked = !!state.settings[k]; else fields[k].value = state.settings[k]; }); saved = true; }
      status.textContent = [failure, state.error, state.source.toUpperCase(), state.stale ? "STALE DATA" : "", state.reason,
        state.sampled_at ? "Last sample at " + state.sampled_at : "No successful sample.",
        state.state === "disabled" ? "MONITORING DISABLED" : state.state.toUpperCase()].filter(Boolean).join(" · ");
      var previousDetails = overview.querySelector("details"), expanded = previousDetails && previousDetails.open;
      UI.clear(overview);
      warningCards(overview);
      var health = state.health || {components: []}, healthCard = el("section", "g-card"); healthCard.appendChild(el("h3", "", "JARVIS component health"));
      healthCard.appendChild(el("p", "g-muted", (health.state || "unavailable").toUpperCase() + " · " + (health.timestamp || health.reason || "No health timestamp")));
      (health.components || []).forEach(function (component) { healthCard.appendChild(el("p", "", component.name + " · " + component.state + " · " + component.detail)); });
      overview.appendChild(healthCard);
      (state.explanations || []).forEach(function (text) { overview.appendChild(el("p", "g-muted", text)); });
      var grid = el("div", "monitor-grid"); overview.appendChild(grid);
      ["cpu_percent", "memory_percent", "gpu_percent", "disk_active_percent"].forEach(function (k) { grid.appendChild(metricCard(k, state.metrics[k])); });
      var trends = el("div", "monitor-grid"); overview.appendChild(trends);
      trend(trends, state.history, "cpu", "Recent CPU utilization"); trend(trends, state.history, "memory", "Recent memory utilization");
      var tech = el("details", "g-card"); tech.appendChild(el("summary", "", "Hardware & technical details"));
      tech.open = !!expanded;
      tech.appendChild(el("p", "", "Operating system: " + state.os));
      var metrics = el("div", "monitor-grid");
      Object.keys(state.metrics).filter(function (k) { return ["cpu_percent", "memory_percent", "gpu_percent", "disk_active_percent"].indexOf(k) < 0; }).forEach(function (k) { metrics.appendChild(metricCard(k, state.metrics[k])); });
      state.cores.forEach(function (m, i) { metrics.appendChild(metricCard("CPU core " + i, m)); });
      if (!state.cores.length) metrics.appendChild(el("p", "g-muted", "Per-core CPU: Unavailable; collector supplied no core readings."));
      tech.appendChild(metrics);
      (state.disks || []).forEach(function (disk) {
        var percent = disk.total_bytes ? (disk.free_bytes / disk.total_bytes * 100) : null;
        tech.appendChild(el("p", "", disk.name + " · " + format({value:disk.free_bytes,unit:"bytes"}) + " free of " +
          format({value:disk.total_bytes,unit:"bytes"}) + (percent === null ? "" : " (" + percent.toFixed(1) + "% free)")));
      });
      tech.appendChild(el("p", "g-muted", state.interfaces.length ? state.interfaces.map(function (n) { return n.name + ": " + n.status; }).join(" · ") : "Network interface status: Unavailable; collector supplied no interface readings."));
      overview.appendChild(tech); processes(); renderJobs();
    }
    function settingsChanged(e) { Object.keys(fields).forEach(function (k) { if (fields[k].type === "checkbox") fields[k].checked = !!e.detail[k]; else fields[k].value = e.detail[k]; }); }
    document.addEventListener("jarvis:monitor-settings", settingsChanged);
    listeners.push(draw); draw(); refresh();
    var disposed = false;
    return function () {
      if (disposed) return; disposed = true;
      listeners = listeners.filter(function (fn) { return fn !== draw; });
      document.removeEventListener("jarvis:monitor-settings", settingsChanged);
      if (!listeners.length) { clearTimeout(timer); timer = null; }
      box.remove();
    };
  }
  document.addEventListener("jarvis:graph", function (e) { graph = e.detail; emit(); });
  document.addEventListener("visibilitychange", function () { if (document.hidden) { clearTimeout(timer); timer = null; } else refresh(); });
  var drawerDispose = null;
  document.addEventListener("jarvis:drawer", function (e) {
    if (drawerDispose) { drawerDispose(); drawerDispose = null; }
    if (e.detail === "monitor") drawerDispose = mount(document.getElementById("monitor-drawer"));
  });
  var dashboardDispose = null;
  // v1.1.28 (D137): the floating panel is a layer: a visible X (top right), Esc when it is top-most, focus back
  function closeDashboard() {
    var panel = document.getElementById("dashboard-monitor"), button = document.getElementById("dashboard-monitor-tab");
    if (!dashboardDispose) return;
    dashboardDispose(); dashboardDispose = null; panel.hidden = true; button.setAttribute("aria-selected", "false");
    var x = panel.querySelector(":scope > .g-x");
    if (x) x.remove();
    UI.layerClosed(panel);
  }
  document.getElementById("dashboard-monitor-tab").addEventListener("click", function () {
    var panel = document.getElementById("dashboard-monitor"), button = document.getElementById("dashboard-monitor-tab");
    if (dashboardDispose) { closeDashboard(); return; }
    panel.hidden = false;
    panel.appendChild(UI.xButton("Close the System Monitor", closeDashboard));
    dashboardDispose = mount(panel);
    button.setAttribute("aria-selected", "true");
    UI.layerOpen(panel, closeDashboard, { kind: "monitor", opener: button });
  });
  window.JarvisSystemMonitor = { mount: mount, refresh: refresh, format: format,
    subscribers: function () { return listeners.length; } };
})();
