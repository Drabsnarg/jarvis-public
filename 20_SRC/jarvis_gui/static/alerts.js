/* Jarvis alerts panel, health tile, settings and suggested fixes (STEP4_DESIGN section 10).
   Vanilla JS, no library. Reads /api/runtime every 30 s (the same real data as the network view).
   - Health tile: the newest health check and the last watchdog heartbeat, in plain words.
   - Alerts: open ones (and recently acknowledged ones) with the template text; Acknowledge is a
     POST to /api/alerts/ack with the page token; the server logs it as CJ (cj_gui).
   - Quiet hours and live-production mode: POST /api/alerts/settings, token-protected, logged.
   - Suggested fixes (proposed-fix tasks) appear as a "Jarvis" group in the Needs-you inbox, with
     the number of website samples waiting for review in the Approvals panel (Step 5).
   Every piece of text is inserted with textContent. Nothing here sends a message. */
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
  function when(iso) {
    if (!iso) return "never";
    var d = new Date(iso);
    return isNaN(d.getTime()) ? "unknown time" : d.toLocaleString();
  }
  function toast(text, isError) {  // v1.1.28 (D137): the one legacy toast (app.js): its X, Esc, one timer
    window.JarvisToast(text, isError, 5000);
  }

  function post(path, body, button) {
    if (button) button.disabled = true;
    fetch(path, { method: "POST", cache: "no-store", headers: { "Content-Type": "application/json", "X-Jarvis-Token": TOKEN },
                  body: JSON.stringify(body) })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (res) { toast(res.ok ? res.j.message : res.j.error, !res.ok); load();document.dispatchEvent(new CustomEvent('jarvis:availability')); })
      .catch(function () { toast("Couldn't reach Jarvis. Is the page's server still running?", true); })
      .then(function () { if (button) setTimeout(function () { button.disabled = false; }, 1000); });
  }

  function load() {
    if (st.busy) return;
    st.busy = true;
    fetch("/api/runtime", { cache: "no-store" })
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(function (g) { st.data = g; render(); })
      .catch(function () { st.data = null; render(); })
      .then(function () { st.busy = false; });
  }

  // ---------------------------------------------------------------- the section under the inbox
  function render() {
    var box = $("jarvis-box");
    box.textContent = "";
    var g = st.data;
    box.hidden = false;
    var head = el("div", "jbox-head");
    head.appendChild(el("h2", "jbox-title", "Jarvis alerts and health"));
    box.appendChild(head);
    if (!g || !g.connected) {
      box.appendChild(el("p", "muted", (g && g.reason) || "Jarvis's engine isn't connected to this page."));
      st.ready = 0;
      renderTasks([]);
      return;
    }
    st.ready = (g.approvals && g.approvals.ready) || 0;
    box.appendChild(healthTile(g.health));
    box.appendChild(settingsRow(g.settings));
    // Core alert rows are migrated into the shared Notification Center. A second
    // rendered list here would create duplicate notices and divergent read state.
    renderTasks(g.tasks || []);
  }

  function healthTile(h) {
    // S4-09: the colour comes from the server's status only (live core + fresh + OK = green)
    var st = h && h.status === "green" ? "green" : h && h.status === "red" ? "red" : "amber";
    var tile = el("div", "health-tile " + (st === "green" ? "health-ok" : st === "red" ? "health-down" : "health-bad"));
    tile.setAttribute("role", "status");
    tile.appendChild(el("span", "dot dot-" + st));
    var txt = el("div", "health-text");
    txt.appendChild(el("strong", "", h ? h.text : "No health check yet."));
    txt.appendChild(el("span", "muted small", " Last checked: " + when(h && h.checked_at) + ". "));
    if (h && h.last_ok_at && st !== "green") txt.appendChild(el("span", "muted small", " Last healthy check: " + when(h.last_ok_at) + ". "));
    txt.appendChild(el("span", "small", h ? h.heartbeat_text : ""));
    if (h && h.heartbeat_at) txt.appendChild(el("span", "muted small", " (" + when(h.heartbeat_at) + ")"));
    tile.appendChild(txt);
    return tile;
  }

  function settingsRow(s) {
    var row = el("div", "jbox-settings");
    if (!s) return row;
    [["quiet_hours", "Quiet hours (" + s.quiet_from + " to " + s.quiet_to + "): nothing wakes you unless a critical exception is enabled"],
     ["live_production", "Live-production mode: only urgent alerts come through"]].forEach(function (x) {
      var on = !!s[x[0]];
      var b = el("button", "btn btn-toggle" + (on ? " btn-on" : ""), (on ? "On: " : "Off: ") + x[1]);
      b.type = "button";
      b.setAttribute("aria-pressed", on ? "true" : "false");
      b.addEventListener("click", function () { post("/api/alerts/settings", { name: x[0], on: !on }, b); });
      row.appendChild(b);
    });
    row.appendChild(el('p','muted','Available 24/7. Ordinary work pauses during quiet hours; monitoring continues. Backup maintenance remains at 02:00. Run now is an explicit request.'));
    var a=s.availability || {},zone=el('input'),start=el('input'),end=el('input');
    zone.value=a.home_timezone || 'America/New_York';zone.setAttribute('aria-label','Home timezone');
    start.type=end.type='time';start.value=a.quiet_from || '23:00';end.value=a.quiet_to || '05:30';
    start.setAttribute('aria-label','Quiet hours start');end.setAttribute('aria-label','Quiet hours end');
    row.appendChild(zone);row.appendChild(start);row.appendChild(end);
    var save=el('button','btn','Save home quiet hours');save.onclick=function(){post('/api/availability',{action:'configure',values:{home_timezone:zone.value,quiet_from:start.value,quiet_to:end.value}},save);};row.appendChild(save);
    var broad=el('input');broad.type='checkbox';var label=el('label','','Also mute critical notices');label.prepend(broad);row.appendChild(label);
    [['hour','Mute 1 hour'],['morning','Mute until morning'],['manual','Mute until unmuted'],['off','Unmute']].forEach(function(x){var b=el('button','btn',x[1]);b.onclick=function(){post('/api/availability',{action:'mute',choice:x[0],include_critical:broad.checked},b);};row.appendChild(b);});
    if(a.mute)row.appendChild(el('p','muted',(a.mute.until && a.mute.until*1000<=Date.now()?'Expired mute: ':'Active mute: ')+a.mute.choice+'; expires '+(a.mute.until?new Date(a.mute.until*1000).toLocaleString():'when manually unmuted')+'. Critical '+(a.mute.include_critical?'included':'excluded')+'.'));
    var node=el('input');node.placeholder='Item ID for critical wake-up';node.setAttribute('aria-label','Critical wake-up item ID');row.appendChild(node);
    [true,false].forEach(function(on){var b=el('button','btn',on?'Enable critical wake-up':'Disable critical wake-up');b.onclick=function(){post('/api/availability',{action:'wake',node:node.value,on:on},b);};row.appendChild(b);});
    row.appendChild(el('p','muted','Critical wake-up enabled for: '+((a.critical_wake || []).join(', ') || 'none')));
    return row;
  }

  window.JarvisAvailabilityPanel=function(container,settings){container.appendChild(settingsRow(settings));};

  function alertList(list) {
    var wrap = el("div", "jbox-alerts");
    var open = list.filter(function (a) { return a.state === "open"; });
    wrap.appendChild(el("h3", "jbox-sub", open.length ? "Open alerts (" + open.length + ")" : "No open alerts."));
    var ul = el("ul", "alert-list");
    list.forEach(function (a) {
      var li = el("li", "alert-item alert-" + a.level + (a.state !== "open" ? " alert-done" : ""));
      var top = el("div", "alert-top");
      top.appendChild(el("span", "badge badge-" + a.level, a.level === "critical" ? "Urgent" : a.level === "warn" ? "Warning" : "Note"));
      top.appendChild(el("span", "alert-title", a.title));
      top.appendChild(el("span", "muted small", " " + when(a.when) + (a.count > 1 ? " (seen " + a.count + " times)" : "")));
      li.appendChild(top);
      var det = el("details", "alert-details");
      det.appendChild(el("summary", "", "What happened and what to do"));
      det.appendChild(el("pre", "alert-body", a.body));
      li.appendChild(det);
      if (a.state === "open") {
        var b = el("button", "btn", "Acknowledge");
        b.type = "button";
        b.addEventListener("click", function () { post("/api/alerts/ack", { id: a.id }, b); });
        li.appendChild(b);
      } else {
        li.appendChild(el("span", "muted small", "Acknowledged " + (a.acked_by === "cj_phone" ? "from your phone" :
          a.acked_by === "cj_cli" ? "from the command line" : "here") + " at " + when(a.acked_at) + "."));
      }
      ul.appendChild(li);
    });
    wrap.appendChild(ul);
    return wrap;
  }

  // ---------------------------------------------------------------- suggested fixes in the inbox
  function renderTasks(tasks) {
    st.tasks = tasks;
    var grp = $("jarvis-tasks");
    if (!grp) return;
    grp.textContent = "";
    var ready = st.ready || 0;
    grp.hidden = !tasks.length && !ready;
    if (!tasks.length && !ready) return;
    grp.appendChild(el("div", "inbox-project", "Jarvis"));
    var ul = el("ul", "items");
    if (ready) {
      var ali = el("li");
      ali.appendChild(el("span", "item-text", ready + (ready === 1 ? " website sample is" : " website samples are") +
        " waiting for your review in Approvals below. Nothing is sent unless you send it yourself."));
      ul.appendChild(ali);
    }
    tasks.forEach(function (t) {
      var li = el("li");
      li.appendChild(el("span", "item-text", t.title + ". A suggested fix is written below."));
      var det = el("details", "alert-details");
      det.appendChild(el("summary", "", "Suggested fix"));
      det.appendChild(el("pre", "alert-body", t.body));
      li.appendChild(det);
      li.appendChild(el("span", "item-meta item-source", "Jarvis · " + when(t.when)));
      ul.appendChild(li);
    });
    grp.appendChild(ul);
  }

  // app.js calls this each time it rebuilds the inbox, so the Jarvis group is always there
  window.JarvisInboxExtra = function (details) {
    var grp = el("div", "inbox-group");
    grp.id = "jarvis-tasks";
    details.appendChild(grp);
    renderTasks(st.tasks || []);
  };

  load();
  setInterval(load, REFRESH_MS);
})();
