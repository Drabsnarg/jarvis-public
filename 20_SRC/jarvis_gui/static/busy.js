/* v1.1.22 item 4 (D117): "Busy with X - Cancel" and the stopwatch numbers.
   Polls GET /api/busy (read-only). Cancel uses the existing paths only: an agent task through
   /api/agents {action: "task_cancel"}, a chat answer through /api/chat {action: "cancel"}. */
(function () {
  "use strict";
  var bar = null;
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }
  function secs(ms) { return ms === undefined || ms === null ? "-" : (ms / 1000).toFixed(1) + " s"; }
  function ensure() {
    if (bar) return bar;
    bar = el("div", "busy-bar g-card");
    bar.setAttribute("role", "status");
    // v1.1.28 (D137): placed by brand.css (bottom left, under the drawers): it sat on top of the colour legend
    document.body.appendChild(bar);
    return bar;
  }
  function cancelBtn(item) {
    var b = el("button", "g-btn g-btn-danger", "Cancel");
    b.style.marginLeft = "8px";
    b.addEventListener("click", function () {
      b.disabled = true;
      var c = item.cancel;
      // c.body is {action: "task_cancel", id} for an agent task, or {action: "cancel", id} for a chat answer
      window.UI.write(c.api, c.body, "Cancelling.").then(refresh);
    });
    return b;
  }
  function row(text, item) {
    var r = el("div", "busy-row");
    r.appendChild(el("span", "", text));
    if (item && item.cancel) r.appendChild(cancelBtn(item));
    return r;
  }
  function render(d) {
    var b = ensure();
    while (b.firstChild) b.removeChild(b.firstChild);
    var items = [];
    (d.tasks || []).forEach(function (t) { items.push(row("Busy with " + t.what + (t.since_s !== null ? " (" + t.since_s + " s)" : ""), t)); });
    if (d.chat) items.push(row("Busy with " + d.chat.what + " (" + (d.chat.since_s || 0) + " s)", d.chat));
    (d.model_calls || []).forEach(function (c) {
      items.push(row("Model busy: " + c.what + (c.since_s !== null ? " (" + c.since_s + " s)" : "")));
    });
    var p = d.perf || {};
    var line = "Speed (median): chat first answer " + secs((p.chat_first_token_ms || {}).p50) +
               " - chat wait for the model " + secs((p.chat_queue_wait_ms || {}).p50) +
               " - model busy per call " + secs((p.model_busy_ms || {}).p50);
    b.hidden = false;  // always shown: the speed line when idle, plus what runs (with Cancel) when busy
    if (!items.length) b.appendChild(el("div", "g-faint", "Idle: nothing is running. The model is enjoying the quiet. " + line));
    items.forEach(function (i) { b.appendChild(i); });
    if (items.length) b.appendChild(el("div", "g-faint", line));
  }
  function refresh() {
    if (!window.JarvisApi) return;
    window.JarvisApi.get("/api/busy").then(render, function () {});
  }
  window.JarvisBusy = { refresh: refresh };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", refresh); else refresh();
  setInterval(refresh, 4000);
})();
