/* About confirmation on a project page (D26; D33 part 7). Vanilla JS.
   app.js calls window.JarvisAboutControls for a project whose About line comes from Jarvis's own
   drafts file. "Confirm" and "Edit" are POSTs to /api/about with the page token; the server writes
   ONLY JARVIS-ENGINE\10_DOCS\PROJECT_ABOUT.json, and only when this dashboard runs from the
   development checkout. Every piece of text is inserted with textContent or an input's value. */
(function () {
  "use strict";

  var TOKEN = (document.querySelector('meta[name="jarvis-token"]') || { getAttribute: function () { return ""; } })
    .getAttribute("content");

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  function toast(text, isError) {  // v1.1.28 (D137): the one legacy toast (app.js): its X, Esc, one timer
    window.JarvisToast(text, isError, 6000);
  }

  function send(project, action, text, buttons) {
    buttons.forEach(function (b) { b.disabled = true; });
    fetch("/api/about", { method: "POST", cache: "no-store",
      headers: { "Content-Type": "application/json", "X-Jarvis-Token": TOKEN },
      body: JSON.stringify({ project: project, action: action, text: text }) })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (res) {
        toast(res.ok ? res.j.message : res.j.error, !res.ok);
        var refresh = document.getElementById("refresh");
        if (res.ok && refresh) refresh.click();
      })
      .catch(function () { toast("Couldn't reach Jarvis. Is the page's server still running?", true); })
      .then(function () { buttons.forEach(function (b) { b.disabled = false; }); });
  }

  window.JarvisAboutControls = function (box, project, about) {
    var row = el("div", "appr-actions about-actions");
    var buttons = [];
    if (about.draft) {
      var ok = el("button", "btn", "Confirm this description");
      ok.type = "button";
      buttons.push(ok);
      ok.addEventListener("click", function () { send(project, "confirm", null, buttons); });
      row.appendChild(ok);
    }
    var edit = el("button", "btn", "Edit");
    edit.type = "button";
    buttons.push(edit);
    edit.addEventListener("click", function () {
      var input = el("textarea", "about-edit");
      input.maxLength = 400;
      input.value = about.text;
      var save = el("button", "btn", "Save and confirm");
      save.type = "button";
      buttons.push(save);
      save.addEventListener("click", function () { send(project, "edit", input.value, buttons); });
      row.textContent = "";
      row.appendChild(input);
      row.appendChild(save);
    });
    row.appendChild(edit);
    box.appendChild(row);
  };
})();
