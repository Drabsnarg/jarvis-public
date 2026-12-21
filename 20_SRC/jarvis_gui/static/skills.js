/* Jarvis Skills panel (D5; D33 part 5). Vanilla JS, no library.
   Reads /api/skills: every imported skill, its state (quarantined, enabled, disabled) and what the
   scan found; "Read SKILL.md" shows the text as plain text (/api/skills?name=...). Enable sends the
   check code of exactly the content shown (POST /api/skills/decide with the page token; logged as
   CJ). Jarvis never runs a skill's files. Every piece of text is inserted with textContent. */
(function () {
  "use strict";

  var REFRESH_MS = 30000;
  var TOKEN = (document.querySelector('meta[name="jarvis-token"]') || { getAttribute: function () { return ""; } })
    .getAttribute("content");
  function mount(container) {
  var st = { busy: false, data: null, open: false, reading: null, text: null }, timer = null, disposed = false;

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  function toast(text, isError) {  // v1.1.28 (D137): the one legacy toast (app.js): its X, Esc, one timer
    window.JarvisToast(text, isError, 6000);
  }

  function decide(s, action, button) {
    button.disabled = true;
    fetch("/api/skills/decide", { method: "POST", cache: "no-store",
      headers: { "Content-Type": "application/json", "X-Jarvis-Token": TOKEN },
      body: JSON.stringify({ name: s.name, action: action, sha256: s.tree_sha256 }) })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (res) { toast(res.ok ? res.j.message : res.j.error, !res.ok); load(); })
      .catch(function () { toast("Couldn't reach Jarvis. Is the page's server still running?", true); })
      .then(function () { setTimeout(function () { button.disabled = false; }, 1000); });
  }

  function load() {
    if (disposed || st.busy) return;
    st.busy = true;
    fetch("/api/skills" + (st.reading ? "?name=" + encodeURIComponent(st.reading) : ""), { cache: "no-store" })
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(function (d) { if (disposed) return; st.data = d; st.text = d.text; render(); })
      .catch(function () { if (disposed) return; st.data = null; render(); })
      .then(function () { st.busy = false; });
  }

  function item(s) {
    var li = el("li", "mem-item");
    li.appendChild(el("div", "mem-title", s.name + " · " + s.state));
    li.appendChild(el("div", "mem-meta", s.description));
    var found = Object.keys(s.findings || {});
    li.appendChild(el("div", "mem-meta", found.length ? "The scan found: " + found.map(function (k) {
      return k.replace(/_/g, " ") + " (" + s.findings[k].slice(0, 3).join(", ") + ")"; }).join("; ")
      : "The scan found nothing to flag."));
    li.appendChild(el("div", "mem-meta", s.files + " file(s), check code " + s.check_code + ", from " + s.source));
    var row = el("div", "appr-actions");
    var read = el("button", "btn", st.reading === s.name ? "Hide SKILL.md" : "Read SKILL.md");
    read.type = "button";
    read.addEventListener("click", function () { st.reading = st.reading === s.name ? null : s.name; load(); });
    row.appendChild(read);
    if (s.state !== "enabled") {
      var on = el("button", "btn", "Enable (I reviewed it)");
      on.type = "button";
      on.addEventListener("click", function () { decide(s, "enable", on); });
      row.appendChild(on);
    }
    if (s.state !== "disabled") {
      var off = el("button", "btn", "Disable");
      off.type = "button";
      off.addEventListener("click", function () { decide(s, "disable", off); });
      row.appendChild(off);
    }
    li.appendChild(row);
    if (st.reading === s.name && st.text !== null && st.text !== undefined) li.appendChild(el("pre", "mem-preview", st.text));
    return li;
  }

  function render() {
    var box = container || $("skills");
    if (!box) return;
    box.textContent = "";
    box.hidden = false;
    var det = el("details", "memory-details");
    det.open = st.open;
    det.addEventListener("toggle", function () { st.open = det.open; });
    var d = st.data;
    var waiting = d && d.skills ? d.skills.filter(function (s) { return s.state === "quarantined"; }).length : 0;
    det.appendChild(el("summary", "jbox-title", "Skills" + (waiting ? " (" + waiting + " in quarantine)" : "")));
    if (!d || !d.connected) {
      det.appendChild(el("p", "muted", (d && d.reason) || "Jarvis's engine isn't connected to this page."));
    } else {
      det.appendChild(el("p", "muted", d.note));
      var create=el('details');create.appendChild(el('summary','','Create an original text skill'));
      var fields={};[['name','Lowercase name'],['description','What it does and when to use it'],['instructions','Instructions and examples (text only)'],['license','License for your original text (optional)']].forEach(function(x){var input=el(x[0]==='instructions'?'textarea':'input');input.setAttribute('aria-label',x[1]);input.placeholder=x[1];fields[x[0]]=input;create.appendChild(input);});
      create.appendChild(el('p','muted','Agent Skills SKILL.md text subset. Save creates a quarantined draft, not executable code or tool permission. Review separately to enable.'));
      var save=el('button','btn','Save to quarantine');save.onclick=function(){var body={};Object.keys(fields).forEach(function(k){body[k]=fields[k].value;});fetch('/api/skills/create',{method:'POST',headers:{'Content-Type':'application/json','X-Jarvis-Token':TOKEN},body:JSON.stringify(body)}).then(function(r){return r.json().then(function(j){toast(r.ok?j.message:j.error,!r.ok);load();});});};create.appendChild(save);det.appendChild(create);
      if (!d.skills.length) det.appendChild(el("p", "muted", "No skills imported yet."));
      var ul = el("ul", "items mem-list");
      d.skills.forEach(function (s) { ul.appendChild(item(s)); });
      det.appendChild(ul);
    }
    box.appendChild(det);
  }

  load();
  timer = setInterval(load, REFRESH_MS);
  return function () { disposed = true; clearInterval(timer); };
  }
  window.JarvisSkills = { mount: mount };
  mount(document.getElementById("skills"));
})();
