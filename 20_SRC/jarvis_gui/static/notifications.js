/* Shared, local Notification Center. Each button acts on one explicit notification. */
(function () {
  "use strict";
  var root = document.getElementById("notification-center");
  if (!root) return;
  var token = (document.querySelector('meta[name="jarvis-token"]') || {}).content || "";
  var busy = false, connected = false, data = null;
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  }
  function when(value) {
    var d = new Date(value);
    return isNaN(d.getTime()) ? "Unknown time" : d.toLocaleString();
  }
  function openSource(item) {
    var hash = item.source === "personal_tasks" ? "#drawer=board" :
      item.source === "system_monitor" ? "#drawer=monitor" :
      item.source === "local_context" ? "#drawer=settings" : "#drawer=settings";
    var destination = item.source === "personal_tasks" ? "board" : item.source === "system_monitor" ? "monitor" : "settings";
    if (item.source === "calendar") { if (window.JarvisPalette) window.JarvisPalette.open("calendar"); return; }
    if (window.JarvisDrawer) window.JarvisDrawer(destination); else window.location.hash = hash;
    if (item.source === "local_context") {
      var fold = document.querySelector('[data-fold="set-local-context"]');
      if (fold) fold.open = true;
    }
  }
  function post(body) {
    return fetch("/api/notifications", { method: "POST", cache: "no-store",
      headers: { "Content-Type": "application/json", "X-Jarvis-Token": token },
      body: JSON.stringify(body) }).then(function (r) {
      return r.json().then(function (j) { if (!r.ok) throw new Error(j.error || "Notification action failed."); return j; });
    }).then(load).catch(function (e) { root.replaceChildren(el("p", "g-muted", e.message || "Notification storage is unavailable.")); });
  }
  function button(text, label, fn) {
    var b = el("button", "g-btn g-btn-sm", text);
    b.type = "button";
    b.setAttribute("aria-label", label);
    b.addEventListener("click", fn);
    return b;
  }
  function render() {
    root.replaceChildren();
    if (!connected) {
      root.appendChild(el("p", "g-muted", data && data.state === "error" ? "Notification storage reported an error." : "Notifications are unavailable while the engine is offline."));
      return;
    }
    var items = (data && data.items) || [];
    var count = document.getElementById("notification-count");
    if (count) count.textContent = data.unread ? data.unread + " unread" : "";
    document.dispatchEvent(new CustomEvent("jarvis:notifications", { detail: { unread: data.unread || 0, connected: true } }));
    var read = items.filter(function (x) { return !!x.read_at; });
    if (read.length) root.appendChild(button("Dismiss all read", "Dismiss all read notifications", function () { post({ action: "dismiss_all_read" }); }));
    var cfg = data.settings || {}, prefs = el("details", "notification-settings");
    var summary = el("summary", "", "Quiet hours and retention");
    prefs.appendChild(summary);
    var form = el("div", "g-stack");
    [["Quiet hours start", "quiet_start"], ["Quiet hours end", "quiet_end"]].forEach(function (field) {
      var label = el("label", "g-field", field[0]), input = document.createElement("input");
      input.type = "time"; input.value = cfg[field[1]] || "22:00"; input.setAttribute("aria-label", field[0]);
      label.appendChild(input); label._input = input; form.appendChild(label);
    });
    var retention = document.createElement("input"); retention.type = "number"; retention.min = "1"; retention.max = "3650";
    retention.value = cfg.retention_days || 90; retention.setAttribute("aria-label", "Notification retention days");
    var retentionLabel = el("label", "g-field", "Retain resolved and dismissed notifications (days)"); retentionLabel.appendChild(retention); form.appendChild(retentionLabel);
    form.appendChild(button("Save notification settings", "Save notification quiet hours and retention", function () {
      post({ action: "settings", settings: { quiet_start: form.children[0]._input.value,
        quiet_end: form.children[1]._input.value, retention_days: Number(retention.value) } });
    }));
    prefs.appendChild(form); root.appendChild(prefs);
    if (!items.length) { root.appendChild(el("p", "g-muted", data.state === "empty" ? "No notifications. You are up to date." : "No current notifications.")); return; }
    items.forEach(function (item) {
      var card = el("article", "g-card notification-card" + (item.unread ? " notification-unread" : ""));
      var head = el("div", "g-row");
      head.appendChild(el("strong", "", item.title));
      head.appendChild(el("span", "g-muted", item.priority + " · " + item.category)); card.appendChild(head);
      card.appendChild(el("p", "", item.explanation));
      card.appendChild(el("p", "g-muted", item.source + " · " + when(item.timestamp) + " · " + item.state + " · " + (item.unread ? "unread" : item.read_at ? "read" : "resolved")));
      if (item.snoozed_until && item.snoozed_until > new Date().toISOString()) card.appendChild(el("p", "g-muted", "Snoozed until " + when(item.snoozed_until)));
      if (item.duplicate_count > 1) card.appendChild(el("p", "g-muted", "Repeated " + item.duplicate_count + " times; duplicates were grouped."));
      var actions = el("div", "g-row notification-actions");
      actions.appendChild(button("Open Source", "Open source for " + item.title, function () { openSource(item); }));
      if (item.unread) actions.appendChild(button("Mark Read", "Mark " + item.title + " read", function () { post({ action: "read", id: item.id }); }));
      if (item.state !== "resolved") actions.appendChild(button("Snooze 1 hour", "Snooze " + item.title + " for one hour", function () {
        post({ action: "snooze", id: item.id, until_utc: new Date(Date.now() + 3600000).toISOString() });
      }));
      actions.appendChild(button("Dismiss", "Dismiss " + item.title, function () { post({ action: "dismiss", id: item.id }); }));
      card.appendChild(actions); root.appendChild(card);
    });
  }
  function load() {
    if (busy) return;
    busy = true;
    fetch("/api/notifications", { cache: "no-store" }).then(function (r) { if (!r.ok) throw new Error("Unavailable"); return r.json(); })
      .then(function (j) { data = j; connected = j.connected === true; render(); })
      .catch(function () { data = { state: "unavailable" }; connected = false; render(); })
      .then(function () { busy = false; });
  }
  document.addEventListener("jarvis:drawer", function (e) { if (e.detail === "notify") load(); });
  document.addEventListener("jarvis:notifications-refresh", load);
  setInterval(load, 30000);
  load();
})();
