// D44: CJ's own agents in the dashboard. Settings > Agents: make one, edit it (every save is a new
// version), roll back, pause or resume, and see the command that runs it (the page itself never
// calls a model). Notifications > Agent results: each result with thumbs up or down and a note
// (that feedback becomes part of the agent's next version). Data: GET /api/agents/list; every change
// is one POST /api/agents with the page's token, checked and logged by the server. Text only, through
// textContent.
(function () {
  "use strict";
  var api = window.JarvisApi;
  if (!api) return;
  var setBox = document.getElementById("agents-settings");
  var resBox = document.getElementById("agent-results");
  var MODELS = [["local", "Local (this PC)"], ["auto", "Auto"], ["claude_first", "Claude first (then Groq, then local)"], ["free", "Free cloud (public work only)"], ["claude", "Claude"]];
  var CLASSES = [["sensitive", "Private"], ["public", "Public"]];
  var openName = null;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  function select(options, value, label) {
    var s = el("select");
    s.setAttribute("aria-label", label);
    options.forEach(function (o) { var x = el("option", "", o[1]); x.value = o[0]; if (o[0] === value) x.selected = true; s.appendChild(x); });
    return s;
  }
  function field(box, label, input) { box.appendChild(el("label", "", label)); box.appendChild(input); return input; }
  function msg(box, text) { var p = box.querySelector(".agent-msg"); if (p) p.textContent = text; }

  function send(box, body) {
    msg(box, "Saving…");
    return api.post("/api/agents", body).then(function (r) {
      if (r.ok) { paint(r.data.state); return true; }
      msg(box, (r.data && r.data.error) || "That wasn't saved.");
      return false;
    }).catch(function () { msg(box, "The local server didn't answer, so nothing was changed."); return false; });
  }

  function load() {
    api.get("/api/agents/list").then(paint).catch(function () {
      if (setBox) { setBox.textContent = ""; setBox.appendChild(el("p", "muted", "Couldn't reach the local server.")); }
    });
  }

  function specForm(box, a, onSave, saveLabel) {
    var name = null;
    if (!a) name = field(box, "Name (small letters, digits, dashes)", el("input"));
    if (name) { name.type = "text"; name.maxLength = 32; }
    var purpose = field(box, "What it is for", el("input"));
    purpose.type = "text"; purpose.maxLength = 300; purpose.value = a ? a.purpose : "";
    var ins = field(box, "Its instructions (what it should always do)", el("textarea"));
    ins.rows = 6; ins.maxLength = 8000; ins.value = a ? a.instructions : "";
    var model = field(box, "Which AI it uses", select(MODELS, a ? a.model : "local", "Which AI it uses"));
    var cls = field(box, "Its data", select(CLASSES, a ? a.data_class : "sensitive", "Its data"));
    var runs = field(box, "Runs a day, at most", el("input"));
    runs.type = "number"; runs.min = "0"; runs.max = "50"; runs.value = String(a ? a.caps.runs_per_day : 5);
    var row = el("div", "choice-row");
    var b = el("button", "btn btn-primary", saveLabel);
    b.type = "button";
    b.addEventListener("click", function () {
      var spec = { purpose: purpose.value, instructions: ins.value, model: model.value, data_class: cls.value,
                   caps: { runs_per_day: parseInt(runs.value, 10) } };
      if (name) spec.name = name.value.trim();
      onSave(spec);
    });
    row.appendChild(b);
    box.appendChild(row);
  }

  function agentCard(a) {
    var card = el("div", "settings-card agent-card");
    var head = el("div", "kvline");
    head.appendChild(el("span", "", a.name + " · version " + a.version));
    var chip = el("span", "status " + (a.paused ? "status-paused" : "status-active"));
    chip.appendChild(el("span"));
    chip.appendChild(document.createTextNode(a.paused ? "paused" : "ready, on demand"));
    head.appendChild(chip);
    card.appendChild(head);
    card.appendChild(el("p", "muted", a.purpose || "(no purpose yet)"));
    var row = el("div", "choice-row");
    var edit = el("button", "btn", openName === a.name ? "Close" : "Edit / train");
    edit.type = "button";
    edit.addEventListener("click", function () { openName = openName === a.name ? null : a.name; load(); });
    var pz = el("button", "btn", a.paused ? "Resume" : "Pause");
    pz.type = "button";
    pz.addEventListener("click", function () { send(card, { action: "pause", name: a.name, paused: !a.paused }); });
    row.appendChild(edit); row.appendChild(pz);
    card.appendChild(row);
    card.appendChild(el("p", "why", "Run it: " + a.run_command));
    if (openName === a.name) {
      specForm(card, a, function (spec) { send(card, { action: "edit", name: a.name, spec: spec, version: a.version }); }, "Save as a new version");
      card.appendChild(el("label", "", "Knowledge notes"));
      card.appendChild(el("p", "muted", (a.knowledge || []).length ? a.knowledge.join(", ") :
        "None. Add a note with: jarvis agent knowledge " + a.name + " <your .md or .txt file> (it is checked for secrets first)."));
      card.appendChild(el("label", "", "Versions"));
      (a.history || []).slice().reverse().forEach(function (h) {
        var line = el("div", "kvline");
        line.appendChild(el("span", "", "v" + h.version + " " + h.state + " · " + h.detail));
        if (h.state === "done" && h.version !== a.version) {
          var rb = el("button", "btn", "Roll back to this");
          rb.type = "button";
          rb.addEventListener("click", function () { send(card, { action: "rollback", name: a.name, version: h.version }); });
          line.appendChild(rb);
        } else line.appendChild(el("span", "muted", h.version === a.version ? "in use" : ""));
        card.appendChild(line);
      });
    }
    card.appendChild(el("p", "agent-msg why", ""));
    return card;
  }

  function resultCard(a, r) {
    var card = el("div", "settings-card agent-card");
    card.appendChild(el("div", "eyebrow", a.name + " · " + r.file));
    var pre = el("pre", "agent-result");
    pre.textContent = r.text;
    card.appendChild(pre);
    var note = el("input");
    note.type = "text"; note.maxLength = 500; note.placeholder = "A short note (what was good or what to change)";
    note.setAttribute("aria-label", "Your note on this result");
    card.appendChild(note);
    var row = el("div", "choice-row");
    [[true, "Thumbs up"], [false, "Thumbs down"]].forEach(function (g) {
      var b = el("button", "btn", g[1]);
      b.type = "button";
      b.addEventListener("click", function () {
        send(card, { action: "feedback", name: a.name, good: g[0], note: note.value, result: r.file });
      });
      row.appendChild(b);
    });
    card.appendChild(row);
    card.appendChild(el("p", "agent-msg why", ""));
    return card;
  }

  function paint(d) {
    if (setBox) {
      setBox.textContent = "";
      if (!d.connected) {
        setBox.appendChild(el("p", "muted", "Jarvis's engine isn't connected to this page, so agents can't be shown or made."));
      } else {
        setBox.appendChild(el("p", "muted", "Your own helpers: instructions, examples and notes. An agent never sends, posts, buys, " +
                                            "browses, runs code or changes files; its answers wait for you in Notifications."));
        var pz = el("div", "choice-row");
        var grp = (d.agents || []).some(function (a) { return a.group_paused; });
        var gb = el("button", "btn", grp ? "Resume every agent" : "Pause every agent");
        gb.type = "button";
        gb.addEventListener("click", function () { send(setBox, { action: "pause", name: "*", paused: !grp }); });
        if ((d.agents || []).length) pz.appendChild(gb);
        setBox.appendChild(pz);
        (d.agents || []).forEach(function (a) { if (!a.broken) setBox.appendChild(agentCard(a)); });
        var nw = el("details", "fold");
        nw.appendChild(el("summary", "fold-head", "Make a new agent"));
        var form = el("div", "settings-card");
        specForm(form, null, function (spec) { send(form, { action: "create", spec: spec }); }, "Make it");
        form.appendChild(el("p", "agent-msg why", ""));
        nw.appendChild(form);
        setBox.appendChild(nw);
        setBox.appendChild(el("p", "agent-msg why", ""));
      }
    }
    var waiting = 0;
    if (resBox) {
      resBox.textContent = "";
      (d.agents || []).forEach(function (a) {
        var rated = {};
        (a.rated || []).forEach(function (f) { rated[f] = true; });
        (a.results || []).forEach(function (r) {  // a result waits for CJ until he gives it a thumb
          if (rated[r.file]) return;
          waiting++;
          resBox.appendChild(resultCard(a, r));
        });
      });
      resBox.hidden = waiting === 0;
    }
    document.dispatchEvent(new CustomEvent("jarvis:agents", { detail: { results: waiting } }));
  }

  // a Pause / Resume row for one agent (kept for callers outside the agent console)
  window.JarvisAgentControls = function (box, name, paused) {
    var row = el("div", "actions");
    var b = el("button", "btn", paused ? "Resume " + name : "Pause " + name);
    b.type = "button";
    b.addEventListener("click", function () {
      api.post("/api/agents", { action: "pause", name: name, paused: !paused }).then(function (r) {
        box.appendChild(el("p", "why", r.ok ? (paused ? "Resumed." : "Paused.") : ((r.data && r.data.error) || "Not changed.")));
        load();
      });
    });
    row.appendChild(b);
    box.appendChild(row);
  };

  document.addEventListener("jarvis:drawer", function (e) { if (e.detail === "settings" || e.detail === "notify") load(); });
  load();
  setInterval(load, 60000);
})();
