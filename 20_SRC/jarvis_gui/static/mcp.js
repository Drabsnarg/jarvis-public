/* v1.1.37 (D154): the "MCP servers" page (Settings). CJ's own clicks on this PC: add or remove a server, check its
   tools, mark it private-OK, approve tools, grant one tool to one agent. Every write is a POST to /api/mcp through
   UI.write, which sends the page token header. Every piece of API text goes in with textContent / createElement;
   a server's tool text is untrusted and is only ever shown as plain text. */
(function () {
  "use strict";
  var box = document.getElementById("mcp-panel");
  if (!box) return;
  var APPROVABLE = { read: 1, send: 1, delete: 1, spend: 1 };
  var data = null, note = "", loaded = false;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  function cell(row, text, cls) { var c = el("td", cls || "", text); row.appendChild(c); return c; }
  function table(heads) {
    var t = el("table", "calls-table"), h = el("tr");
    heads.forEach(function (x) { h.appendChild(el("th", "", x)); });
    t.appendChild(h);
    return t;
  }
  function when(iso) {
    var d = iso ? new Date(iso) : null;
    return d && !isNaN(d.getTime()) ? d.toLocaleString() : "";
  }
  function post(body) {
    return window.UI.write("/api/mcp", body).then(function (r) {
      if (r.ok && r.data && r.data.servers) { data = r.data; note = r.data.message || ""; draw(); }
      else { note = (r.data && r.data.error) || "That didn't work."; drawNote(); }
      return r;
    });
  }
  function act(label, cls, body, confirmText) {
    return window.UI.btn(label, cls, function () {
      if (confirmText && !window.confirm(confirmText)) return;
      post(body);
    });
  }
  function drawNote() { var n = box.querySelector(".mcp-note"); if (n) n.textContent = note; }

  function serversTable() {
    var t = table(["Name", "Transport", "Target", "Private-OK", "Timeout (s)", "State", ""]);
    (data.servers || []).forEach(function (s) {
      var r = el("tr"), last = el("td");
      cell(r, s.name); cell(r, s.transport); cell(r, s.target);
      cell(r, s.private_ok ? "Yes" : "No"); cell(r, String(s.timeout)); cell(r, s.state);
      if (s.state === "active") {
        last.appendChild(act("Check tools", "", { action: "refresh", name: s.name }));
        last.appendChild(act(s.private_ok ? "Private-OK: turn off" : "Private-OK: turn on", "",
          { action: "private_ok", name: s.name, value: !s.private_ok },
          s.private_ok ? "" : "Allow private data to reach " + s.name + "? Its tools could then see private job, memory or file text."));
        last.appendChild(act("Remove", "g-btn-danger", { action: "remove_server", name: s.name },
          "Remove " + s.name + "? It stays listed as removed and its tools stop working."));
      }
      r.appendChild(last);
      t.appendChild(r);
    });
    return t;
  }

  function toolsSection(s) {
    var wrap = el("div", "settings-card"), tools = (data.tools || []).filter(function (x) { return x.server === s.name; });
    wrap.appendChild(el("h4", "", "Tools of " + s.name));
    if (!tools.length) { wrap.appendChild(el("p", "g-muted", "No tools listed yet. Use Check tools.")); return wrap; }
    wrap.appendChild(el("p", "g-muted", "Text from the server (untrusted): shown as plain text only. Read it before you approve."));
    var t = table(["Tool", "Title", "Kind", "Status", "Description: text from the server (untrusted)", ""]);
    tools.forEach(function (x) {
      var r = el("tr", x.status === "changed" ? "mcp-changed" : ""), last = el("td");
      cell(r, x.name); cell(r, x.title || ""); cell(r, x.kind); cell(r, x.status);
      var d = cell(r, x.description || "");
      d.style.whiteSpace = "normal"; d.style.maxWidth = "36em";
      if (x.status === "changed") {
        var w = el("strong", "", "Changed since you approved it: blocked until you approve again");
        w.style.display = "block"; w.style.color = "var(--danger, #b00020)";
        d.insertBefore(w, d.firstChild);
        r.style.outline = "2px solid var(--danger, #b00020)";
      }
      if (x.status === "new" || x.status === "changed") {
        if (APPROVABLE[x.kind]) last.appendChild(act("Approve", "g-btn-primary", { action: "approve", name: s.name, tools: [x.name], digests: (function () { var d = {}; d[x.name] = x.digest; return d; })() }));
        else last.appendChild(el("span", "g-muted", "Never allowed"));
      } else if (!APPROVABLE[x.kind]) {
        last.appendChild(el("span", "g-muted", "Never allowed"));
      }
      r.appendChild(last);
      t.appendChild(r);
    });
    wrap.appendChild(t);
    return wrap;
  }

  function field(label, input) { return window.UI.field(label, input); }

  function grantsSection() {
    var wrap = el("div", "settings-card");
    wrap.appendChild(el("h4", "", "Grants to agents"));
    wrap.appendChild(el("p", "g-muted", "Only approved read tools can be granted. Each grant has its own hourly and daily limit."));
    var t = table(["Agent", "Server / tool", "Per hour", "Per day", ""]);
    (data.grants || []).forEach(function (g) {
      var r = el("tr"), last = el("td");
      cell(r, g.agent); cell(r, g.server + " / " + g.tool);
      cell(r, g.per_hour === null || g.per_hour === undefined ? "" : String(g.per_hour));
      cell(r, g.per_day === null || g.per_day === undefined ? "" : String(g.per_day));
      last.appendChild(act("Revoke", "g-btn-danger", { action: "revoke", agent: g.agent, server: g.server, tool: g.tool },
        "Revoke " + g.server + "/" + g.tool + " from " + g.agent + "?"));
      r.appendChild(last);
      t.appendChild(r);
    });
    wrap.appendChild(t);
    var agent = window.UI.input("", { maxlength: "40" }), srv = window.UI.input("", { maxlength: "40" }),
        tool = window.UI.input("", { maxlength: "80" }), ph = window.UI.input("", { type: "number", min: "1" }),
        pd = window.UI.input("", { type: "number", min: "1" });
    var form = el("div", "g-stack");
    form.appendChild(el("h5", "", "Grant a tool"));
    form.appendChild(field("Agent", agent)); form.appendChild(field("Server", srv)); form.appendChild(field("Tool", tool));
    form.appendChild(field("Per hour (blank = default)", ph)); form.appendChild(field("Per day (blank = default)", pd));
    form.appendChild(window.UI.btn("Grant", "g-btn-primary", function () {
      function num(i) { return i.value.trim() === "" ? null : Number(i.value); }
      post({ action: "grant", agent: agent.value.trim(), server: srv.value.trim(), tool: tool.value.trim(),
             per_hour: num(ph), per_day: num(pd) });
    }));
    wrap.appendChild(form);
    return wrap;
  }

  function callsSection() {
    var wrap = el("div", "settings-card");
    wrap.appendChild(el("h4", "", "Recent calls"));
    wrap.appendChild(el("p", "g-muted", "Timing and result codes only; arguments and results are never stored here."));
    var t = table(["Time", "Agent", "Server / tool", "OK", "Code", "ms", "Lane"]);
    (data.calls || []).forEach(function (c) {
      var r = el("tr");
      cell(r, when(c.ts)); cell(r, c.agent); cell(r, c.server + " / " + c.tool);
      cell(r, c.ok ? "Yes" : "No"); cell(r, c.why || ""); cell(r, String(Math.round(c.ms || 0))); cell(r, c.lane || "");
      t.appendChild(r);
    });
    wrap.appendChild(t);
    return wrap;
  }

  function addForm() {
    var wrap = el("div", "settings-card");
    wrap.appendChild(el("h4", "", "Add server"));
    wrap.appendChild(el("p", "g-muted", "A program on this PC (full path to the .exe, no shell) or a local http://127.0.0.1 address. Nothing starts until you press Check tools."));
    var name = window.UI.input("", { maxlength: "40" }),
        transport = window.UI.select([["stdio", "stdio (a program on this PC)"], ["http", "http (loopback address)"]], "stdio"),
        target = window.UI.input("", { maxlength: "500" }),
        args = window.UI.input("", { multiline: true, rows: "3" }),
        timeout = window.UI.input("30", { type: "number", min: "1", max: "120" });
    var form = el("div", "g-stack");
    form.appendChild(field("Name (lowercase letters, digits, dashes)", name));
    form.appendChild(field("Transport", transport));
    form.appendChild(field("Command (full path) or URL", target));
    form.appendChild(field("Arguments, one per line (stdio only)", args));
    form.appendChild(field("Timeout in seconds (1 to 120)", timeout));
    form.appendChild(window.UI.btn("Add server", "g-btn-primary", function () {
      var spec = { name: name.value.trim(), transport: transport.value, timeout: Number(timeout.value) };
      if (transport.value === "http") spec.url = target.value.trim();
      else {
        spec.command = target.value.trim();
        spec.args = args.value.split("\n").map(function (x) { return x.replace(/\r$/, ""); }).filter(function (x) { return x !== ""; });
      }
      post({ action: "add_server", spec: spec });
    }));
    wrap.appendChild(form);
    return wrap;
  }

  function draw() {
    box.textContent = "";
    box.appendChild(el("p", "g-muted", "MCP servers give agents extra read-only tools. Every tool starts blocked: you approve it, then grant it to one agent. These are your clicks on this PC only."));
    var n = el("p", "mcp-note g-muted", note);
    n.setAttribute("aria-live", "polite");
    box.appendChild(n);
    if (!data || data.connected === false) { box.appendChild(el("p", "g-muted", "Jarvis is not connected, so MCP servers cannot be shown.")); return; }
    box.appendChild(el("h4", "", "Servers"));
    box.appendChild(serversTable());
    (data.servers || []).filter(function (s) { return s.state === "active"; }).forEach(function (s) { box.appendChild(toolsSection(s)); });
    box.appendChild(grantsSection());
    box.appendChild(callsSection());
    box.appendChild(addForm());
  }

  function load() {
    window.JarvisApi.get("/api/mcp").then(function (d) { data = d; loaded = true; draw(); }, function () {
      box.textContent = "";
      box.appendChild(el("p", "g-muted", "MCP servers are unavailable: the dashboard did not answer."));
    });
  }
  var fold = box.closest ? box.closest("details") : null;
  if (fold) fold.addEventListener("toggle", function () { if (fold.open) load(); });
  else load();
  document.addEventListener("jarvis:drawer", function (e) { if (e.detail === "settings" && fold && fold.open) load(); });
})();
