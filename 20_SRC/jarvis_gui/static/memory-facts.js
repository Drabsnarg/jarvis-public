/* v1.1.38 (F2): the "Memory facts" page (Settings). CJ's own clicks on this PC: approve, edit, reject or close a fact,
   add one himself. Nothing loads until the fold is opened. Every write is a POST to /api/memory/facts through UI.write,
   which sends the page token header. Fact text comes from CJ or from an agent, so it goes in with textContent only
   and is shown as plain text. */
(function () {
  "use strict";
  var box = document.getElementById("memory-facts-panel");
  if (!box) return;
  var view = "current", query = "", note = "", data = null;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  function when(sec) {
    var d = typeof sec === "number" ? new Date(sec * 1000) : null;
    return d && !isNaN(d.getTime()) ? d.toLocaleString() : "";
  }
  function statusWord(s) { return s === "accepted" ? "Approved" : s === "proposed" ? "Waiting for you" : s === "closed" ? "Closed" : s === "rejected" ? "Rejected" : String(s || ""); }
  var DECISION = { add: "Add", update: "Update", "delete": "Delete", noop: "No-op: already known" };

  function post(body) {
    return window.UI.write("/api/memory/facts", body).then(function (r) {
      note = r.ok ? ((r.data && r.data.message) || "") : ((r.data && r.data.error) || "That didn't work.");
      if (r.ok) load(); else drawNote();
      return r;
    });
  }
  function drawNote() { var n = box.querySelector(".mf-note"); if (n) n.textContent = note; }
  function line(label, text) {
    var p = el("p", "g-muted");
    p.appendChild(el("strong", "", label + ": "));
    p.appendChild(document.createTextNode(text === null || text === undefined ? "" : String(text)));
    return p;
  }

  function editRow(f, label, build) {
    var area = window.UI.input(f.text, { multiline: true, rows: "3", maxlength: "1000", "aria-label": "Fact text" });
    var row = el("div", "g-stack");
    row.appendChild(area);
    row.appendChild(window.UI.btn(label, "g-btn-primary g-btn-sm", function () { post(build(area.value)); }));
    return row;
  }

  function card(f) {
    var c = el("div", "g-card mf-card");
    c.setAttribute("data-fact", String(f.id));
    c.appendChild(el("h4", "", "#" + f.id + " · " + statusWord(f.status)));
    c.appendChild(el("p", "mf-text", f.text));
    if (f.status === "proposed") {
      c.appendChild(el("span", "g-chip mf-decision", DECISION[f.decision] || String(f.decision || "")));
      if (f.proposed_text && f.proposed_text !== f.text) c.appendChild(line("Proposed", f.proposed_text));
      c.appendChild(line("Source", f.source)); c.appendChild(line("Proposed by", f.proposer));
      c.appendChild(line("Origin", f.origin_ref || ""));
      if (f.target_id) c.appendChild(line("Fact #" + f.target_id + " (" + statusWord(f.target_status) + ")", f.target_text));
      var row = el("div", "g-row");
      if (f.decision === "noop") {
        row.appendChild(window.UI.btn("Add anyway", "g-btn-primary g-btn-sm", function () { post({ action: "add_anyway", id: f.id, digest: f.digest }); }));
      } else {
        row.appendChild(window.UI.btn("Approve", "g-btn-primary g-btn-sm", function () { post({ action: "approve", id: f.id, digest: f.digest }); }));
        row.appendChild(window.UI.btn("Edit and approve", "g-btn-sm", function () {
          var ed = c.querySelector(".mf-editor");
          if (ed) { ed.remove(); return; }
          ed = editRow(f, "Approve my wording", function (t) { return { action: "approve_edit", id: f.id, digest: f.digest, text: t }; });
          ed.className += " mf-editor"; c.appendChild(ed);
        }));
      }
      row.appendChild(window.UI.btn("Reject", "g-btn-danger g-btn-sm", function () { post({ action: "reject", id: f.id, digest: f.digest }); }));
      c.appendChild(row);
    } else {
      c.appendChild(line("Valid from", when(f.valid_from)));
      c.appendChild(line("Valid to", f.valid_to ? when(f.valid_to) : (f.status === "accepted" ? "still current" : "")));
      c.appendChild(line("Source", f.source + (f.proposer ? " · " + f.proposer : "")));
      if (typeof f.used === "number") c.appendChild(line("Used in answers", f.used));
      if (view === "current" && f.status === "accepted" && !f.valid_to) {
        var r2 = el("div", "g-row");
        r2.appendChild(window.UI.btn("Edit", "g-btn-sm", function () {
          var ed = c.querySelector(".mf-editor");
          if (ed) { ed.remove(); return; }
          ed = editRow(f, "Save as new fact", function (t) { return { action: "edit", id: f.id, digest: f.digest, text: t }; });
          ed.className += " mf-editor"; c.appendChild(ed);
        }));
        r2.appendChild(window.UI.btn("Close", "g-btn-danger g-btn-sm", function () { post({ action: "close", id: f.id, digest: f.digest }); }));
        c.appendChild(r2);
      }
    }
    return c;
  }

  function addBox() {
    var wrap = el("div", "settings-card");
    wrap.appendChild(el("h4", "", "Add a fact"));
    var area = window.UI.input("", { multiline: true, rows: "3", maxlength: "1000", "aria-label": "New fact" });
    wrap.appendChild(area);
    wrap.appendChild(window.UI.btn("Add fact", "g-btn-primary", function () {
      if (!area.value.trim()) return;
      post({ action: "add", text: area.value });
    }));
    return wrap;
  }

  function draw() {
    box.textContent = "";
    box.appendChild(el("p", "g-muted", "Facts Jarvis may use as private notes. Only you approve them. Closed or replaced facts stay in History."));
    var n = el("p", "mf-note g-muted", note);
    n.setAttribute("aria-live", "polite");
    box.appendChild(n);
    if (!data || data.connected === false) { box.appendChild(el("p", "g-muted", "Jarvis is not connected, so memory facts cannot be shown.")); return; }
    var tabs = el("div", "g-row");
    [["pending", "Waiting for you" + (data.pending_count ? " (" + data.pending_count + ")" : "")], ["current", "Approved"], ["history", "History"]].forEach(function (t) {
      tabs.appendChild(window.UI.btn(t[1], view === t[0] ? "g-btn-primary g-btn-sm" : "g-btn-sm", function () { view = t[0]; load(); }));
    });
    box.appendChild(tabs);
    var search = window.UI.input(query, { maxlength: "200", placeholder: "Search facts", "aria-label": "Search facts" });
    var srow = el("div", "g-row");
    srow.appendChild(search);
    srow.appendChild(window.UI.btn("Search", "g-btn-sm", function () { query = search.value.trim(); load(); }));
    box.appendChild(srow);
    var facts = data.facts || [];
    if (!facts.length) box.appendChild(el("p", "g-muted", view === "pending" ? "Nothing is waiting for you." : "No facts here."));
    facts.forEach(function (f) { box.appendChild(card(f)); });
    box.appendChild(addBox());
  }

  function load() {
    var url = "/api/memory/facts?view=" + encodeURIComponent(view) + (query ? "&q=" + encodeURIComponent(query) : "");
    window.JarvisApi.get(url).then(function (d) { data = d; draw(); }, function () {
      box.textContent = "";
      box.appendChild(el("p", "g-muted", "Memory facts are unavailable: the dashboard did not answer."));
    });
  }
  var fold = box.closest ? box.closest("details") : null;
  if (fold) fold.addEventListener("toggle", function () { if (fold.open) load(); });
  document.addEventListener("jarvis:drawer", function (e) { if (e.detail === "settings" && fold && fold.open) load(); });
})();
