/* Jarvis Doctor tile and profile switch (D33 part 2; 10_DOCS/FULLRUN_DESIGN.md part 2).
   Vanilla JS, no library. Reads /api/doctor every 30 s: the same plain report as
   `jarvis doctor --report`, and the profiles. Switching is a POST to /api/profile with the page
   token; the server logs it as CJ (cj_gui) and the running core applies it. No profile turns on
   the website team or any AI service. Every piece of text is inserted with textContent. */
(function () {
  "use strict";

  var REFRESH_MS = 30000;
  var TOKEN = (document.querySelector('meta[name="jarvis-token"]') || { getAttribute: function () { return ""; } })
    .getAttribute("content");
  var st = { data: null, busy: false };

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

  function useProfile(name, button) {
    button.disabled = true;
    fetch("/api/profile", { method: "POST", cache: "no-store",
      headers: { "Content-Type": "application/json", "X-Jarvis-Token": TOKEN }, body: JSON.stringify({ name: name }) })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (res) { toast(res.ok ? res.j.message : res.j.error, !res.ok); load(); })
      .catch(function () { toast("Couldn't reach Jarvis. Is the page's server still running?", true); })
      .then(function () { setTimeout(function () { button.disabled = false; }, 1000); });
  }

  function load() {
    if (st.busy) return;
    st.busy = true;
    fetch("/api/doctor", { cache: "no-store" })
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(function (d) { st.data = d; render(); })
      .catch(function () { st.data = null; render(); })
      .then(function () { st.busy = false; });
  }

  function render() {
    var box = $("doctor");
    if (!box) return;
    box.textContent = "";
    box.hidden = false;
    var d = st.data;
    var det = el("details", "doctor-details");
    det.appendChild(el("summary", "jbox-title", "Doctor: how Jarvis is doing"));
    if (!d || !d.connected) {
      det.appendChild(el("p", "muted", (d && d.reason) || "Jarvis's engine isn't connected to this page."));
      box.appendChild(det);
      return;
    }
    var dl = el("dl", "kv doctor-lines");
    (d.lines || []).forEach(function (l) {
      dl.appendChild(el("dt", "", l.section));
      dl.appendChild(el("dd", "", l.text));
    });
    det.appendChild(dl);
    var row = el("div", "doctor-profiles");
    row.appendChild(el("span", "appr-label", "Profile:"));
    (d.profiles || []).forEach(function (p) {
      var b = el("button", "btn" + (p.active ? " btn-active" : ""), p.name);
      b.type = "button";
      b.title = p.text;
      b.setAttribute("aria-pressed", p.active ? "true" : "false");
      if (!p.active) b.addEventListener("click", function () { useProfile(p.name, b); });
      row.appendChild(b);
    });
    det.appendChild(row);
    box.appendChild(det);
  }

  load();
  setInterval(load, REFRESH_MS);
})();
