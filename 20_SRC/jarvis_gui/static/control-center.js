/* v1.1.40 (D166): the Control Center (Settings). CJ turns each area of what Jarvis does by itself on or off, stops
   everything, and sees every change. Writes are POSTs through UI.write (the page token header). From the phone the
   server lets areas off and Stop through at once; turning on and Start again ask for the password (v1.1.41).
   All API text goes in with textContent.
   v1.1.42 (D169): the "New freedoms" fold (/api/freedoms): the three switches (each sentence is freedoms.WHAT, from the
   server), the trusted list (Add / Remove) and held trusted-list emails with Undo. From the phone, Turn off, Remove and
   Undo go through at once; Turn on and Add ask for the password. Existing helpers and classes only. */
(function () {
  "use strict";
  var box = document.getElementById("control-center-panel");
  if (!box) return;
  var data = null, note = "", fr = null, frNote = "", frOpen = false;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  var NAMES = { mail: "Mail", sending: "Sending", research: "Web research", agents: "Agents", ai: "Claude and Codex use",
                calendar: "Calendar", tools: "MCP tools" };

  function setArea(area, level) {
    return window.UI.write("/api/autonomy", { area: area, level: level }).then(function (r) {
      if (r.ok && r.data && r.data.areas) { data = r.data; note = NAMES[area] + " is now " + level + "."; }
      else note = (r.data && r.data.error) || "Not changed.";
      draw();
    });
  }
  // v1.1.42 design review M1/M4/L1 (D169): the same words and the same red confirm as the Jarvis menu's Stop everything
  function stopAll() {
    window.UI.confirm({ title: "Stop everything?",
      text: "Jarvis stops all its own work within a second. Nothing starts again until you press Start again (on the phone it asks for your Jarvis password). Alerts to you still go out.",
      ok: "Stop everything", danger: true }).then(function (yes) {
      if (!yes) return;
      window.UI.write("/api/runtime/pause", { target: "all" }).then(function (r) {
        note = r.ok ? "Stopped. Jarvis does nothing by itself until you start it again." : ((r.data && r.data.error) || "Not stopped.");
        drawNote();
      });
    });
  }
  function startAll() {
    window.UI.confirm({ title: "Start again?", text: "Jarvis starts again everything Stop everything stopped, within a second.",
      ok: "Start again" }).then(function (yes) {
      if (!yes) return;
      window.UI.write("/api/runtime/resume", { target: "all" }).then(function (r) {
        note = r.ok ? "Started again." : ((r.data && r.data.error) || "Not started.");
        drawNote();
      });
    });
  }
  // design review r2 M-new-3: the name with what On allows as a muted line under it (3 columns fit a phone's drawer)
  function nameCell(name, what) {
    var c = el("td");
    c.appendChild(el("div", "", name));
    c.appendChild(el("div", "g-muted", what));
    return c;
  }
  function drawNote() {
    var n = box.querySelector(".acc-note");
    if (n) n.textContent = note;
  }

  function draw() {
    box.textContent = "";
    box.appendChild(el("p", "g-muted", "Turn off anything you don't want Jarvis doing by itself: agents, schedules, watchlists and mail rules. Off never stops you: your own clicks and what you ask for in chat still work."));
    var n = el("p", "acc-note g-muted", note);
    n.setAttribute("aria-live", "polite");
    box.appendChild(n);
    if (!data || data.connected === false) { box.appendChild(el("p", "g-muted", "Jarvis is not connected, so the Control Center cannot be shown.")); return; }

    var stop = el("div", "acc-stop");
    stop.appendChild(window.UI.btn("Stop everything", "g-btn-danger", stopAll));
    stop.appendChild(window.UI.btn("Start again", "g-btn-primary", startAll));
    box.appendChild(stop);

    box.appendChild(el("h4", "", "Areas"));
    var t = el("table", "calls-table"), h = el("tr");
    ["Area", "Now", ""].forEach(function (x) { h.appendChild(el("th", "", x)); });
    t.appendChild(h);
    (data.areas || []).forEach(function (a) {
      var row = el("tr");
      row.appendChild(nameCell(NAMES[a.name] || a.name, a.what));
      // design review L2: a chip; the state that differs from the usual (an area Off, a freedom On) is amber in both tables
      var now = el("td");
      now.appendChild(window.UI.chip(a.level === "on" ? "On" : "Off", a.level === "on" ? "" : "warn"));
      row.appendChild(now);
      var c = el("td");
      c.appendChild(window.UI.btn(a.level === "on" ? "Turn off" : "Turn on", "btn", function () {
        setArea(a.name, a.level === "on" ? "off" : "on");
      }));
      row.appendChild(c);
      t.appendChild(row);
    });
    box.appendChild(t);

    addFreedomsFold();

    box.appendChild(el("h4", "", "Always asks you (no switch)"));
    var ul = el("ul");
    (data.locked || []).forEach(function (x) { ul.appendChild(el("li", "", x)); });
    box.appendChild(ul);

    box.appendChild(el("h4", "", "Changes"));
    if (!(data.history || []).length) box.appendChild(el("p", "g-muted", "No changes yet."));
    else {
      var ht = el("table", "calls-table"), hh = el("tr");
      ["When", "From", "Change"].forEach(function (x) { hh.appendChild(el("th", "", x)); });
      ht.appendChild(hh);
      data.history.forEach(function (r) {
        var row = el("tr");
        row.appendChild(el("td", "", r.at));
        row.appendChild(el("td", "", r.device));
        row.appendChild(el("td", "", r.change));
        ht.appendChild(row);
      });
      box.appendChild(ht);
    }
  }

  // ------------------------------------------------------------ v1.1.42 (D169): New freedoms
  var FR_NAMES = { trusted_send: "Email my trusted list", trash_alone: "Move mail to Trash", chat_no_card: "Skip the confirm card in chat" };
  var STATES = { held: "Waiting (Undo possible)", undone: "Undone", sending: "Sending", sent: "Sent", uncertain: "Not sure it was sent",
                 refused: "Not sent" };
  function frWrite(body, done) {
    return window.UI.write("/api/freedoms", body).then(function (r) {
      if (r.ok && r.data && r.data.switches) { fr = r.data; frNote = done; }
      else frNote = (r.data && r.data.error) || "Not changed.";
      drawFreedoms();
    });
  }
  function loadFreedoms() {
    window.JarvisApi.get("/api/freedoms").then(function (d) { fr = d; drawFreedoms(); }, function () {
      fr = null; frNote = "New freedoms are unavailable: the dashboard did not answer."; drawFreedoms();
    });
  }
  function drawFreedoms() {
    var fb = box.querySelector(".acc-freedoms");
    if (!fb) return;
    fb.textContent = "";
    var n = el("p", "g-muted", frNote);
    n.setAttribute("aria-live", "polite");
    fb.appendChild(n);
    if (!fr || fr.connected === false) { fb.appendChild(el("p", "g-muted", "Jarvis is not connected, so these cannot be shown.")); return; }
    fb.appendChild(el("p", "g-muted", "Each one is off until you turn it on. Off never stops you."));
    var t = el("table", "calls-table"), h = el("tr");
    ["Freedom", "Now", ""].forEach(function (x) { h.appendChild(el("th", "", x)); });
    t.appendChild(h);
    (fr.switches || []).forEach(function (s) {
      var row = el("tr");
      row.appendChild(nameCell(FR_NAMES[s.name] || s.name, s.what));
      var now = el("td");
      now.appendChild(window.UI.chip(s.on ? "On" : "Off", s.on ? "warn" : ""));
      row.appendChild(now);
      var c = el("td");
      c.appendChild(window.UI.btn(s.on ? "Turn off" : "Turn on", "btn", function () {
        var name = FR_NAMES[s.name] || s.name;
        var go = function () { frWrite({ action: "set_switch", "switch": s.name, on: !s.on }, name + " is now " + (s.on ? "off." : "on.")); };
        if (s.on) return go();  // design review L3: Turn off stays one click; Turn on asks first, like other switch-ons
        window.UI.confirm({ title: "Turn on " + name + "?", text: s.what, ok: "Turn on" }).then(function (yes) { if (yes) go(); });
      }));
      row.appendChild(c);
      t.appendChild(row);
    });
    fb.appendChild(t);

    fb.appendChild(el("h4", "", "Trusted list"));
    fb.appendChild(el("p", "g-muted", "Exact addresses only, at most " + fr.max_trusted + ". Used only while \"" +
      (FR_NAMES.trusted_send) + "\" is on."));
    if (!(fr.trusted || []).length) fb.appendChild(el("p", "g-muted", "Nobody yet."));
    else {
      var lt = el("table", "calls-table");
      fr.trusted.forEach(function (a) {
        var row = el("tr");
        row.appendChild(el("td", "", a));
        var c = el("td");
        c.appendChild(window.UI.btn("Remove", "btn", function () {
          frWrite({ action: "set_trusted", address: a, add: false }, a + " was removed.");
        }));
        row.appendChild(c);
        lt.appendChild(row);
      });
      fb.appendChild(lt);
    }
    var addr = window.UI.input("", { type: "email", maxlength: "254", autocomplete: "off", "aria-label": "Address to add" });
    var add = el("div", "acc-stop");
    add.appendChild(window.UI.field("Address", addr, "One plain address, all lowercase."));
    add.appendChild(window.UI.btn("Add", "btn", function () {
      var v = (addr.value || "").trim();
      if (!v) { frNote = "Type an address first."; drawFreedoms(); return; }
      frWrite({ action: "set_trusted", address: v, add: true }, v + " was added.");
    }));
    fb.appendChild(add);

    fb.appendChild(el("h4", "", "Emails to your trusted list"));
    // plan audit r7 L4: say what stops a waiting email, and what does not
    fb.appendChild(el("p", "g-muted", "A waiting email is stopped for good by Undo, Stop everything, turning \"" + FR_NAMES.trusted_send +
      "\" off, removing the address, turning Agents, Mail or Sending off, stopping Jarvis with its stop command or installing a new version, or pausing, " +
      "stopping or changing that agent. " +
      "\"Auto-send to me\" does not affect it."));
    if (!(fr.held || []).length) fb.appendChild(el("p", "g-muted", "None yet."));
    else {
      var ht = el("table", "calls-table acc-held"), hh = el("tr");
      // design review M3: Undo is the first column, so it is in view without scrolling sideways
      ["", "State", "To", "Email"].forEach(function (x) { hh.appendChild(el("th", "", x)); });
      ht.appendChild(hh);
      fr.held.forEach(function (r) {
        var row = el("tr");
        var c = el("td");
        if (r.state === "held") c.appendChild(window.UI.btn("Undo", "btn g-btn-sm", function () {
          frWrite({ action: "undo", id: r.id }, "Undone: that email will not be sent.");
        }));
        row.appendChild(c);
        var st = el("td");
        st.appendChild(r.state === "uncertain" ? window.UI.chip(STATES[r.state], "warn") : document.createTextNode(STATES[r.state] || r.state));
        if (r.why && r.state !== "undone") st.appendChild(document.createTextNode(" (" + r.why + ")"));
        row.appendChild(st);
        row.appendChild(el("td", "", r.to_addr));
        var mail = el("td");  // subject, then the start of the text and when it was made, as muted lines (4 columns fit a phone)
        mail.appendChild(el("div", "", r.subject));
        mail.appendChild(el("div", "g-muted", r.preview));
        mail.appendChild(el("div", "g-muted", "Created " + r.created));
        row.appendChild(mail);
        ht.appendChild(row);
      });
      fb.appendChild(ht);
    }
  }
  function addFreedomsFold() {
    var d = el("details", "fold");
    d.setAttribute("data-fold", "set-new-freedoms");
    d.appendChild(el("summary", "fold-head", "New freedoms"));
    d.appendChild(el("section", "settings-card acc-freedoms"));
    if (frOpen) d.open = true;
    d.addEventListener("toggle", function () { frOpen = d.open; if (d.open) loadFreedoms(); });
    box.appendChild(d);
    if (frOpen) { if (fr) drawFreedoms(); else loadFreedoms(); }
  }

  function load() {
    window.JarvisApi.get("/api/autonomy").then(function (d) { data = d; draw(); }, function () {
      box.textContent = "";
      box.appendChild(el("p", "g-muted", "The Control Center is unavailable: the dashboard did not answer."));
    });
  }
  var fold = box.closest ? box.closest("details") : null;
  if (fold) fold.addEventListener("toggle", function () { if (fold.open) load(); });
  else load();
  document.addEventListener("jarvis:drawer", function (e) { if (e.detail === "settings" && fold && fold.open) load(); });
})();
