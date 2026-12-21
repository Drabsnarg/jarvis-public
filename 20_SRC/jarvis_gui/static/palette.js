// A109: the command palette (Ctrl+K, or the "Jump to" button). Type to jump to any part of the
// sphere, open an agent or a side tab or a Settings section, or run one of the engine actions this
// page already offers. It only calls what the page's own buttons call: every write still goes through
// the same token-protected route, and the risky ones (pause, resume, backup, test alert) still ask
// first in the same confirm dialog. Nothing here is stored. "/" anywhere outside a text box opens
// Jarvis Chat with the cursor in its box. All text goes in with textContent.
(function () {
  "use strict";
  var UI = window.UI, core = window.JarvisSphereCore;
  if (!UI || !core) return;
  var el = UI.el;
  var st = { open: false, items: [], shown: [], at: 0, back: null, settings: null };
  function itemGroup(x) {
    var k=x.kind||"";if(k==="Task")return"tasks";if(k==="Notification")return"notifications";if(k==="Health")return"health";
    if(k.indexOf("Local")===0)return"context";if(k==="Connector"||k==="Gmail")return"connectors";if(k==="Settings")return"settings";
    if(k==="Action"||k==="Create")return"actions";return"pages";
  }
  var ACTIONS = [
    ["daily-brief", "Daily Operations Brief", "morning gmail calendar tasks commitments alerts", function () { drawer("situation"); document.dispatchEvent(new CustomEvent("jarvis:situation-view", { detail: "morning" })); }],
    ["today", "Today", "tasks board personal tasks morning", function () { drawer("situation"); document.dispatchEvent(new CustomEvent("jarvis:situation-view", { detail: "morning" })); }],
    ["now", "Now", "next move actionable", function () { drawer("situation"); document.dispatchEvent(new CustomEvent("jarvis:situation-view", { detail: "now" })); }],
    ["evening", "Evening", "completed unfinished tomorrow", function () { drawer("situation"); document.dispatchEvent(new CustomEvent("jarvis:situation-view", { detail: "evening" })); }],
    ["weekly-reality", "Weekly Reality", "weekly completed overdue unanswered deadlines review", function () { drawer("situation"); document.dispatchEvent(new CustomEvent("jarvis:situation-view", { detail: "weekly" })); }],
    ["idea-execution", "Idea to Execution", "idea captured researching validated planned building released measured", function () { drawer("situation"); document.getElementById("idea-title").focus(); }],
    ["contacts", "Contact Memory", "people contacts organization follow-up interaction", function () { drawer("situation"); setTimeout(function(){var p=document.getElementById("contact-panel");if(p)p.scrollIntoView({block:"start"});document.getElementById("contact-name").focus();},50); }],
    ["reply-drafts", "Reply Draft Center", "draft local edit reply tone recipient", function () { drawer("gmail"); setTimeout(function(){var p=document.getElementById("reply-drafts-panel");if(p)p.scrollIntoView({block:"start"});},50); }],
    ["gmail", "Gmail Review", "gmail email connectors messages", function () { drawer("gmail"); }],
    ["calendar", "Calendar", "agenda meetings calendar", function () { drawer("calendar"); }],
    ["search", "Search", "find tasks notifications local context", function () { drawer("search"); document.dispatchEvent(new CustomEvent("jarvis:search-open")); }],
    ["research", "Research Desk", "public web search cited reports watchlists", function () { drawer("research"); }],
    ["monitor", "Monitor", "health system storage warnings", function () { drawer("health"); }],
    ["backup", "Backup and Recovery", "verify restore recovery backup", function () { drawer("backup"); }],
    ["files", "File Inbox", "downloads organize review files", function () { drawer("files"); }],
    ["automation", "Automation Recipes", "recipes suggestions dry run", function () { drawer("automation"); }],
    ["settings", "Settings", "preferences connectors", function () { drawer("settings"); }],
    ["capture", "Capture something…", "idea task commitment contact observation expense problem remember jot note", function () { if(window.JarvisCapture)window.JarvisCapture.open(input&&input.value);else UI.toast("Capture is loading. Try again."); }],
    ["owe", "What do I owe?", "commitment promise task follow up", function () { openCommitments("owed"); }],
    ["waiting-on", "Who am I waiting on?", "commitment response person follow up", function () { openCommitments("waiting"); }],
    ["palette-settings", "Command palette settings", "shortcut history startup favorites groups", openSettings]
  ];

  var TABS = [["chat", "Jarvis Chat"], ["situation", "The Situation"], ["research", "Research Desk"], ["notify", "Notifications"], ["board", "Board"], ["agents", "Agents"],
              ["settings", "Settings"], ["health", "Health"]];
  var SECTIONS = [["set-connectors", "Accounts and connectors"], ["set-brain", "AI brains"], ["set-providers", "AI providers and accounts"], ["set-appearance", "Appearance"], ["set-calls", "AI calls"], ["set-memory", "Memory"], ["set-skills", "Skills"],
                  ["set-profiles", "Profiles"], ["set-backups", "Backups"], ["set-alerts", "Alerts and quiet hours"],
                  ["set-scripts", "Scripts you run yourself"]];

  function drawer(name) { if (window.JarvisDrawer) window.JarvisDrawer(name); }
  function openCommitments(view) { drawer("situation"); setTimeout(function(){document.dispatchEvent(new CustomEvent("jarvis:commitment-view",{detail:view}));},50); }
  function section(fold) {
    drawer("settings");
    var d = document.querySelector('details.fold[data-fold="' + fold + '"]');
    if (d) { if (d.closest('[data-fold="set-advanced"]')) d.closest('[data-fold="set-advanced"]').open = true;
      d.open = true; setTimeout(function () { d.scrollIntoView({ block: "start" }); }, 30); }
  }
  function click(id) { var b = document.getElementById(id); if (b) b.click(); }

  function build() {
    var out = [], sp = window.JarvisSphere, g = sp && sp.graph && sp.graph(), acts = window.JarvisActions;
    var nodes = (g && g.sphere && g.sphere.nodes) || [];
    nodes.forEach(function (n) {
      var agent = String(n.id).indexOf("agent:") === 0;
      out.push({ id: "sphere:" + String(n.id).slice(0,96), kind: agent ? "Agent" : n.group ? "Group" : "Part", label: (agent ? "Open agent " : "Open ") + n.label,
                 hint: core.WORD[n.visual] || "", keywords: n.id,
                 run: function () { if (window.JarvisOverlay) window.JarvisOverlay.open(n.id); } });
      if (!agent && sp && sp.show) {
        out.push({ kind: "Go to", label: "Show " + n.label + " on the sphere", keywords: n.id, run: function () { sp.show(n.id); } });
      }
    });
    TABS.forEach(function (t) { out.push({ id:"page:"+t[0],kind: "Side tab", label: t[1], run: function () { drawer(t[0]); } }); });
    SECTIONS.forEach(function (s) { out.push({ id:"setting:"+s[0],kind: "Settings", label: "Settings: " + s[1], run: function () { section(s[0]); } }); });
    ACTIONS.forEach(function (a) { out.push({ id:a[0],kind: "Open", label: "Open " + a[1], keywords: a[2], run: a[3] }); });
    out.push({ id:"create-task",kind: "Create", label: "Create a personal task…", keywords: "task new add", run: createTask });
    out.push({ id:"recenter",kind: "View", label: "Recenter the view", keywords: "reset camera home", run: function () { if (sp && sp.recenter) sp.recenter(); } });
    out.push({ id:"edit-layout",kind: "View", label: "Edit layout", keywords: "move arrange", run: function () { if (sp && sp.setEditing) sp.setEditing(true); } });
    out.push({ id:"theme",kind: "View", label: "Switch theme (light or dark)", keywords: "dark light", run: function () { click("theme"); } });
    out.push({ id:"refresh",kind: "Action", label: "Refresh everything now", run: function () { click("refresh"); } });
    if (acts) {
      var risky = [["pause-all","Stop everything", function () { acts.pauseResume("pause", "all"); }],
                   ["resume-all","Start again", function () { acts.pauseResume("resume", "all"); }],
                   ["backup-now","Back up now", function () { acts.request("backup_now"); }],
                   ["test-alert","Send a test alert", function () { acts.request("test_alert"); }]];
      risky.forEach(function (r) { out.push({ id:r[0],kind: "Action", label: r[1], hint: "asks first", risk: true, run: r[2] }); });
    }
    return out;
  }
  function addLocalResults() {
    if (!window.JarvisApi) return;
    var generation = st.generation = (st.generation || 0) + 1;
    Promise.all([window.JarvisApi.get("/api/personal-tasks?view=all"), window.JarvisApi.get("/api/notifications"), window.JarvisApi.get("/api/system-monitor"), window.JarvisApi.get("/api/connections"), window.JarvisApi.get("/api/local-context"), window.JarvisApi.get("/api/gmail"),window.JarvisApi.get("/api/command-palette"),window.JarvisApi.get("/api/local-context/results?source=recent_files")]).then(function (rs) {
      if (!st.open || st.generation !== generation) return;
      var extra = [], tasks = rs[0].tasks || [], notes = rs[1].items || [];
      if(!rs[0].connected)extra.push({kind:"Task",label:"Personal tasks unavailable",keywords:"offline unavailable",run:function(){drawer("board");}});
      if(!rs[1].connected)extra.push({kind:"Notification",label:"Notifications unavailable",keywords:"offline unavailable",run:function(){drawer("notify");}});
      tasks.filter(function(t){return t.status==="open"||t.status==="snoozed";}).slice(0, 40).forEach(function (t) { extra.push({kind:"Task",label:String(t.title||"Task").slice(0,200),keywords:"personal task " + (t.status||""),run:function(){drawer("board");document.dispatchEvent(new CustomEvent("jarvis:tasks-view",{detail:"today"}));}}); });
      notes.slice(0, 40).forEach(function (n) { extra.push({kind:"Notification",label:String(n.title||"Notification").slice(0,200),keywords:String(n.category||"")+" "+String(n.source||""),run:function(){drawer("notify");}}); });
      var mon=rs[2]||{}, warnings=mon.warnings||[];
      if(mon.state==="unavailable"||mon.state==="error")extra.push({kind:"Health",label:"System health unavailable",keywords:"offline error",run:function(){drawer("health");}});
      warnings.slice(0,20).forEach(function(w){extra.push({kind:"Health",label:String(w.title||w.code||"System warning").slice(0,160),keywords:String(w.explanation||w.message||"").slice(0,120),run:function(){drawer("health");}});});
      var accounts=rs[3].accounts||[];
      if(!rs[3].accounts)extra.push({kind:"Connector",label:"Connector status unavailable",keywords:"offline error",run:function(){drawer("settings");}});
      accounts.slice(0,10).forEach(function(a){extra.push({kind:"Connector",label:String(a.label||a.provider||"Account")+" · "+String(a.status||"unknown"),keywords:String(a.provider||"")+" connector account",run:function(){drawer("settings");}});});
      var ctx=rs[4]||{}, sources=ctx.settings&&ctx.settings.sources||{};
      if(!ctx.connected)extra.push({kind:"Local Context",label:"Local Context unavailable",keywords:"offline error",run:function(){drawer("settings");}});
      if(ctx.connected) Object.keys(sources).filter(function(k){return sources[k];}).slice(0,12).forEach(function(k){extra.push({kind:"Local Context",label:"Local Context · "+k,keywords:"permitted source context",run:function(){drawer("settings");var d=document.querySelector('details.fold[data-fold="set-local-context"]');if(d)d.open=true;}});});
      var files=rs[7].data||[];files.slice(0,30).forEach(function(f){extra.push({kind:"Local file",label:String(f.name||"File").slice(0,160),keywords:String(f.source||"")+" "+String(f.modified_at||""),run:function(){drawer("settings");var d=document.querySelector('details.fold[data-fold="set-local-context"]');if(d)d.open=true;}});});
      var gmail=rs[5]||{};
      if(gmail.connected) (gmail.accounts||[]).slice(0,10).forEach(function(a){extra.push({kind:"Gmail",label:"Gmail · "+String(a.status||"unknown"),keywords:"gmail connector review",run:function(){drawer("settings");var d=document.querySelector('details.fold[data-fold="set-connectors"]');if(d)d.open=true;}});});
      st.settings=rs[6].settings||st.settings||{};
      var fixed=build();(st.settings.favorites||[]).forEach(function(id){var a=fixed.find(function(x){return x.id===id;});if(a)extra.unshift(Object.assign({},a,{kind:"Favorite"}));});
      (st.settings.recent||[]).slice(0,10).forEach(function(id){var a=fixed.find(function(x){return x.id===id;});if(a)extra.unshift(Object.assign({},a,{kind:"Recent"}));});
      st.items = st.items.concat(extra); render();
    }).catch(function () { if(st.open && st.generation===generation){st.items.push({kind:"Health",label:"Search sources unavailable",keywords:"offline retry",run:function(){drawer("health");}});render();} });
  }

  function record(id) {
    if (!window.JarvisApi || !id) return Promise.resolve();
    return window.JarvisApi.post("/api/command-palette", {action:"record",action_id:id}).then(function(r){if(r.ok)st.settings=r.data.settings;else throw Error("Recent action was not saved.");}).catch(function(e){if(UI.toast)UI.toast(e.message);});
  }
  function openSettings() {
    if (!window.JarvisApi) return;
    window.JarvisApi.get("/api/command-palette").then(function(r){
      if(!r.connected) throw Error("Palette settings are unavailable.");
      var s=r.settings||{}, d=UI.dialog({title:"Command palette settings",eyebrow:"Saved on this PC",build:function(body,dlg){
        var shortcut=el("input","g-input");shortcut.value=s.shortcut||"Ctrl+Alt+Space";shortcut.maxLength=40;shortcut.setAttribute("aria-label","Global shortcut");
        body.appendChild(el("label","g-field","Global shortcut"));body.lastChild.appendChild(shortcut);
        body.appendChild(el("p","g-muted","Use modifiers and one key, for example Ctrl+Alt+Space. If Windows reports a conflict, the tray menu remains available. Shortcut status: "+(s.shortcut_state||"unknown")+"."));
        var history=el("input");history.type="checkbox";history.checked=s.history_enabled!==false;var hl=el("label","g-field","Remember recent actions");hl.appendChild(history);body.appendChild(hl);
        var startup=el("select","g-select");[["dashboard","Open dashboard at startup"],["palette","Open palette at startup"]].forEach(function(x){var o=el("option","",x[1]);o.value=x[0];o.selected=(s.startup||"dashboard")===x[0];startup.appendChild(o);});body.appendChild(startup);
        body.appendChild(el("p","g-eyebrow","Action groups"));
        var groupBox=el("div","g-row"), groupNames=["actions","pages","settings","tasks","notifications","health","context","connectors"];
        groupNames.forEach(function(g){var cb=el("input");cb.type="checkbox";cb.value=g;cb.checked=(s.groups||[]).indexOf(g)>=0;var label=el("label","g-field",g);label.appendChild(cb);groupBox.appendChild(label);});body.appendChild(groupBox);
        body.appendChild(el("p","g-muted","Favorites: "+((s.favorites||[]).length)+" · Recent actions: "+((s.recent||[]).length)+"."));
        body.appendChild(UI.btn("Save settings","g-btn-primary",function(){
          var selected=Array.prototype.map.call(groupBox.querySelectorAll("input:checked"),function(c){return c.value;});
          var next={shortcut:shortcut.value.trim(),history_enabled:history.checked,startup:startup.value,groups:selected,favorites:s.favorites||[],recent:s.recent||[]};
          window.JarvisApi.post("/api/command-palette",{action:"save",settings:next}).then(function(x){if(!x.ok)throw Error(x.data.error||"Settings were not saved.");st.settings=x.data.settings;dlg.close();if(st.open)render();UI.toast("Palette settings saved.");}).catch(function(e){UI.toast(e.message);});
        }));
      }});return d;
    }).catch(function(e){UI.toast(e.message);});
  }

  function createTask() {
    var title = input && input.value.trim();
    title = title.replace(/^(?:create|add|new)\s+(?:a\s+)?task\s*[:\-]?\s*/i, "").trim();
    if (!title || /^(?:create|add|new)\s+(?:a\s+)?task$/i.test(title)) {  // v1.1.28: UI.ask, not window.prompt
      UI.ask({ title: "New personal task", fields: [{ label: "Task title", value: "" }], ok: "Next" }).then(function (v) {
        if (v && v[0].trim()) confirmTask(v[0].trim());
      });
      return;
    }
    confirmTask(title);
  }
  function confirmTask(title) {
    title = title.slice(0, 200);
    UI.confirm({ title: "Create this personal task?", text: "Task title: “" + title + "”. This saves one local task on this PC.", ok: "Create task" }).then(function (yes) {
      if (!yes) return;
      window.JarvisApi.post("/api/personal-tasks", {action:"create",title:title,notes:"",due_utc:null,timezone:Intl.DateTimeFormat().resolvedOptions().timeZone||"local",priority:"normal",source_type:"manual"}).then(function (r) {
        if (!r.ok) throw Error((r.data && r.data.error) || "Task could not be created.");
        if (window.UI && UI.toast) UI.toast("Task created.");
        drawer("board");
      }).catch(function (e) { if (window.UI && UI.toast) UI.toast(e.message); });
    });
  }

  var scrim = null, box = null, input = null, list = null;
  function render() {
    var groups=st.settings&&Array.isArray(st.settings.groups)?st.settings.groups:null;
    var needle=/^(?:create|add|new)\s+(?:a\s+)?task\b/i.test(input.value.trim())?"create task":input.value;
    st.shown = core.rank(st.items.filter(function(x){return !groups||groups.indexOf(itemGroup(x))>=0;}), needle, 40);
    if (st.at >= st.shown.length) st.at = Math.max(0, st.shown.length - 1);
    UI.clear(list);
    if (!st.shown.length) { input.removeAttribute("aria-activedescendant"); list.appendChild(el("li", "pal-empty", "Nothing matches. Try another word; Jarvis knows plenty, just not that one.")); return; }
    st.shown.forEach(function (it, i) {
      var li = el("li", "pal-item");
      li.id = "pal-opt-" + i;
      li.setAttribute("role", "option");
      li.setAttribute("aria-selected", i === st.at ? "true" : "false");
      li.appendChild(el("span", "pal-kind", it.kind));
      li.appendChild(el("span", "", it.label));
      if(it.id && st.settings && (st.settings.favorites||[]).indexOf(it.id)>=0) li.appendChild(el("span","pal-hint","★ Favorite"));
      if (it.hint) li.appendChild(el("span", "pal-hint" + (it.risk ? " pal-risk" : ""), it.hint));
      li.addEventListener("mousemove", function () { if (st.at !== i) { st.at = i; mark(); } });
      li.addEventListener("click", function () { run(i); });
      list.appendChild(li);
    });
    input.setAttribute("aria-activedescendant", "pal-opt-" + st.at);
  }
  function mark() {
    Array.prototype.forEach.call(list.children, function (li, i) { li.setAttribute("aria-selected", i === st.at ? "true" : "false"); });
    var cur = list.children[st.at];
    if (cur && cur.scrollIntoView) cur.scrollIntoView({ block: "nearest" });
    input.setAttribute("aria-activedescendant", "pal-opt-" + st.at);
  }
  function run(i) {
    var it = st.shown[i];
    close(false);
    if (it) {
      record(it.id).then(function(){it.run();});
    }
  }
  function open(query) {
    if (st.open || (UI.top && UI.top())) return;
    st.open = true;
    st.back = document.activeElement;
    st.items = build();
    st.at = 0;
    scrim = el("div", "pal-scrim");
    scrim.addEventListener("click", function () { close(true); });
    box = el("div", "pal g-panel");
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-modal", "true");
    box.setAttribute("aria-label", "Jump to anything");
    input = el("input", "g-input pal-input");
    input.type = "text";
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-expanded", "true");
    input.setAttribute("aria-controls", "pal-list");
    input.setAttribute("aria-label", "Type a part, an agent, a setting or an action");
    input.placeholder = "Search, or type: create task …";
    input.maxLength = 100;
    input.value = query || "";
    list = el("ul", "pal-list");
    list.id = "pal-list";
    list.setAttribute("role", "listbox");
    var foot = el("div", "pal-foot");
    ["↑↓ to choose", "Enter to go", "Ctrl+F to favorite", "Esc to close"].forEach(function (t) { foot.appendChild(el("span", "", t)); });
    var head = el("div", "pal-head");  // v1.1.28 (D137): the input and a visible X, top right
    head.appendChild(input);
    head.appendChild(UI.xButton("Close Jump to", function () { close(true); }));
    box.appendChild(head);
    box.appendChild(list);
    box.appendChild(foot);
    scrim.setAttribute("data-overlay", "backdrop");
    document.body.appendChild(scrim);
    document.body.appendChild(box);
    UI.layerOpen(box, function () { close(true); }, { kind: "palette", opener: st.back });
    input.addEventListener("input", function () { st.at = 0; render(); });
    input.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") { e.preventDefault(); st.at = Math.min(st.shown.length - 1, st.at + 1); mark(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); st.at = Math.max(0, st.at - 1); mark(); }
      else if (e.key === "Enter") { e.preventDefault(); run(st.at); }
      else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(true); }
      else if ((e.key === "f" || e.key === "F") && (e.ctrlKey || e.metaKey) && !e.altKey) { e.preventDefault(); toggleFavorite(); }
      else if (e.key === "Tab") { e.preventDefault(); close(true); } // Return focus to the opener; no hidden focus trap.
    });
    render();
    input.focus();
    addLocalResults();
  }
  function toggleFavorite() {
    var item=st.shown[st.at];if(!item||!item.id||!window.JarvisApi)return;
    var s=st.settings||{}, fav=(s.favorites||[]).slice(), i=fav.indexOf(item.id);
    if(i>=0)fav.splice(i,1);else if(fav.length<30)fav.push(item.id);else {UI.toast("Favorite limit reached.");return;}
    s.favorites=fav;window.JarvisApi.post("/api/command-palette",{action:"save",settings:{favorites:fav}}).then(function(r){if(!r.ok)throw Error(r.data.error||"Favorite was not saved.");st.settings=r.data.settings;render();}).catch(function(e){UI.toast(e.message);});
  }
  function close(restore) {
    if (!st.open) return;
    st.open = false;
    [scrim, box].forEach(function (n) { if (n && n.parentNode) n.parentNode.removeChild(n); });
    UI.layerClosed(box, !restore);  // restore: focus back to the opener and the scroll under it
    if (restore && st.back && st.back.focus && document.activeElement !== st.back) st.back.focus();
  }
  window.JarvisPalette = { open: open, close: close, items: build };

  function typing(t) {
    return t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT" || t.isContentEditable);
  }
  document.addEventListener("keydown", function (e) {
    if ((e.ctrlKey || e.metaKey) && !e.altKey && (e.key === "k" || e.key === "K")) {
      e.preventDefault();
      if (st.open) close(true); else open("");
      return;
    }
    if (e.key === "/" && !e.ctrlKey && !e.metaKey && !e.altKey && !typing(e.target) && !st.open && !(UI.top && UI.top())) {
      e.preventDefault();
      drawer("chat");
      setTimeout(function () { var c = document.querySelector("#chat .chat-input"); if (c) c.focus(); }, 60);
    }
  });
  document.addEventListener("keydown", function(e) {
    if (!st.open && !typing(e.target) && !e.ctrlKey && !e.metaKey && !e.altKey && e.key === "k") {
      e.preventDefault(); open("");
    }
  });
  document.addEventListener("jarvis:graph", function () {
    if (st.open) { st.items = build(); render(); }
  });
  var btn = document.getElementById("palette-open");
  if (btn) btn.addEventListener("click", function () { open(""); });
  var m = /(?:^#|&)palette=([^&]*)/.exec(window.location.hash || "");  // a link can open it (for stills)
  if (m) {
    var q = "";
    try { q = decodeURIComponent(m[1]); } catch (e) { q = ""; }  // A109C (P34-06): a malformed link opens it empty
    setTimeout(function () { open(q); }, 1200);
  }
})();
