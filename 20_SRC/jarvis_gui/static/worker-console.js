// One persistent console for the prospecting fixed workflows and optional AI copy step.
// Text is always a DOM text node or textarea value. Every save includes the reviewed revision.
(function () {
  "use strict";
  var UI = window.UI, api = window.JarvisApi;
  if (!UI || !api) return;
  var el = UI.el;
  var IDS = ["prospecting-manager", "site-finder", "sample-maker"];
  function pilotControls(p){
    var box=el('div','g-card');p.appendChild(box);
    api.get('/api/pilot').then(function(s){
      if(s.release_disabled){box.appendChild(el('p','g-muted',s.error));return;}
      box.appendChild(el('h4','','Supervised pilot source'));
      box.appendChild(el('p','g-muted','Configure a SearXNG-compatible HTTPS JSON endpoint you may use. No search runs when saving. No browser, sign-in, terms acceptance or outreach sending.'));
      var endpoint=UI.input(s.endpoint || ''),limit=UI.input(String(s.max_day || 20)),domains=UI.input((s.candidate_domains || []).join('\n'),{multiline:true});limit.type='number';limit.min='1';limit.max='20';
      box.appendChild(UI.field('HTTPS search endpoint',endpoint));box.appendChild(UI.field('Candidates per home day (maximum 20)',limit));box.appendChild(UI.field('Optional candidate-domain restriction, one lowercase domain per line. Blank allows public HTTPS results from this scoped search only.',domains));
      var enabled=el('input'),review=el('input');enabled.type=review.type='checkbox';enabled.checked=!!s.enabled;review.checked=!!s.access_reviewed;
      box.appendChild(UI.field('Enable scoped search/page reads',enabled));box.appendChild(UI.field('I reviewed endpoint access restrictions and have permission to use it; saving accepts no website terms',review));
      box.appendChild(el('p','g-faint','Candidates attempted today: '+s.used_today+'. '+s.planning+' '+s.browsing));
      box.appendChild(UI.btn('Save pilot source','g-btn-primary',function(){UI.write('/api/pilot',{enabled:enabled.checked,endpoint:endpoint.value.trim(),access_reviewed:review.checked,max_day:Number(limit.value),candidate_domains:domains.value.split('\n').map(function(x){return x.trim();}).filter(Boolean)});}));
    });
  }
  var LABELS = { areas: "Search areas (one per line)", categories: "Business categories (one per line)",
    search_every_h: "Hours between searches", max_results: "Results per search (not a daily limit)",
    weak_score: "Flag at this score or higher", slow_ms: "Slow-page threshold in milliseconds",
    instructions: "AI introduction guidance", examples: "Style examples (one per line)", ai_step: "Use optional AI introduction" };

  function open(node) {
    var tab = "overview";
    var dlg = UI.dialog({ eyebrow: "Worker management", title: node, build: function (body) {
      body.appendChild(el("p", "g-muted", "Loading worker configuration…"));
    } });
    function load() {
      return api.get("/api/workers/detail?node=" + encodeURIComponent(node)).then(function (d) {
        if (!d.connected) {
          UI.clear(dlg.body).appendChild(el("p", "g-muted", d.error || "Jarvis's engine isn't connected."));
          return;
        }
        render(d);
      }, function () { UI.clear(dlg.body).appendChild(el("p", "g-muted", "The local dashboard didn't answer.")); });
    }
    function write(path, body) { return UI.write(path, body).then(function (r) { if (r.ok) load(); return r; }); }
    function render(d) {
      var body = UI.clear(dlg.body), m = d.metadata;
      body.appendChild(el("h3", "", m.title));
      body.appendChild(el("p", "g-muted", m.uses_ai ? "Fixed workflow with an optional AI copy step" : "Fixed workflow · no AI model"));
      var state = d.lifecycle!=='active' ? d.lifecycle : !d.team_enabled ? "Team off" : d.paused ? "Paused" : !d.core_alive ? "Core not running" :
        d.runtime_status ? d.runtime_status[0] : "Not running";
      body.appendChild(UI.chip(state));
      UI.tabs(body, [{ id: "overview", label: "Overview" }, { id: "config", label: "Instructions & settings" },
        { id: "permissions", label: "Tools & schedule" }, { id: "jobs", label: "Queue & history" },
        { id: "versions", label: "Versions" },{id:'lifecycle',label:'Lifecycle & copies'}, { id: "activity", label: "Activity" }], function (id, p) {
        tab = id;
        if (id === "overview") {
          p.appendChild(UI.kv([["Purpose", m.purpose], ["Inputs", m.inputs], ["Outputs", m.outputs]]));
          p.appendChild(el("p", "", m.limits));
          p.appendChild(UI.btn(d.paused ? "Resume this worker" : "Pause this worker", "", function () {
            write("/api/runtime/" + (d.paused ? "resume" : "pause"), { target: node });
          }));
          if (node === "prospecting-manager") {
            p.appendChild(UI.btn(d.team_enabled ? "Switch team off" : "Switch team on", "", function () {
              UI.confirm({ title: d.team_enabled ? "Stop the team?" : "Enable the configured team?",
                text: "Queued work stays. Search and AI remain unconfigured. Nothing is sent or published.", ok: "Confirm" }).then(function (yes) {
                if (yes) write("/api/control", { action: "team", on: !d.team_enabled });
              });
            }));
            IDS.slice(1).forEach(function (child) {
              p.appendChild(UI.btn("Open " + child, "", function () { open(child); }));
            });
          }
        } else if (id === "config") {
          p.appendChild(el("h4", "", "Effective fixed rules"));
          p.appendChild(el("p", "", m.rules));
          p.appendChild(el("p", "g-faint", "Saves are versioned and apply at the next planning pass/search/build. Existing queued search arguments and completed results stay unchanged. Editing instructions/examples is not model-weight training."));
          var inputs = {};
          m.fields.forEach(function (key) {
            var value = d.values[key], input;
            if (typeof value === "boolean") { input = el("input"); input.type = "checkbox"; input.checked = value; }
            else {
              input = UI.input(Array.isArray(value) ? value.join("\n") : String(value),
                { multiline: Array.isArray(value) || key === "instructions" });
              if (typeof value === "number") { input.type = "number"; input.step = "1"; }
              if (key === "instructions") { input.maxLength = 8000; input.style.minHeight = "180px"; }
            }
            inputs[key] = input;
            p.appendChild(UI.field(LABELS[key] || key, input));
          });
          var save = UI.btn("Save new version", "g-btn-primary", function () {
            var values = {};
            m.fields.forEach(function (key) {
              var original = d.values[key], input = inputs[key];
              values[key] = typeof original === "boolean" ? input.checked : typeof original === "number" ? Number(input.value) :
                Array.isArray(original) ? input.value.split("\n").map(function (s) { return s.trim(); }).filter(Boolean) : input.value;
            });
            save.disabled = true;
            write("/api/workers", { action: "save", node: node, version: d.version, values: values }).then(
              function () { save.disabled = false; }, function () { save.disabled = false; });
          });
          p.appendChild(save);
          p.appendChild(UI.btn("Reload saved values", "", load));
        } else if (id === "permissions") {
          if(node==='site-finder')pilotControls(p);
          p.appendChild(UI.kv([["Data class", d.limits.data_class], ["Inherited AI cap", d.limits.ai_calls_per_day],
            ["Writable folders", d.limits.write_folders.join(", ") || "none"], ["Schedule", d.schedule.mode]]));
          p.appendChild(el("p", "g-muted", d.schedule.note));
          p.appendChild(el("p", "g-muted", "No sending, publishing, commands, account connections or additional permissions are enabled by this editor."));
          if (d.model) p.appendChild(UI.kv([["AI lane", d.model.lane], ["Lane enabled", String(d.model.enabled)],
            ["Configured provider order", d.model.chain.join(" → ")], ["Production adapter", "Unconfigured"]]));
          p.appendChild(el('p','g-faint',d.lifecycle_effects));
        } else if (id === "jobs") {
          p.appendChild(el("p", "g-faint", "Up to 100 orders: current work first, then waiting work and recent history. Each worker runs serially. Progress is the recorded order state, not a percentage estimate."));
          var orders = d.orders || [];
          if (!orders.length) p.appendChild(el("p", "g-muted", "No work orders recorded."));
          orders.forEach(function (o) {
            var c = el("div", "g-card");
            c.appendChild(el("h4", "", "Job " + o.id + " · " + o.kind + " · " + o.state));
            c.appendChild(el("p", "g-muted", JSON.stringify(o.args)));
            c.appendChild(el("p", "", "Attempts: " + o.attempts + " · Result: " + (o.result || "pending")));
            p.appendChild(c);
          });
        } else if(id==='lifecycle') {
          p.appendChild(el('p','g-muted',d.lifecycle_effects));
          function lifecycle(action){
            UI.confirm({title:action+' '+node+'?',text:d.lifecycle_effects,ok:'Confirm '+action}).then(function(yes){if(yes)write('/api/workers',{action:action,node:node,version:d.version,expected_state:d.lifecycle});});
          }
          if(d.lifecycle!=='active')p.appendChild(UI.btn('Recover paused','',function(){lifecycle('recover');}));
          if(d.lifecycle!=='archived')p.appendChild(UI.btn('Archive','',function(){lifecycle('archive');}));
          if(d.lifecycle!=='trashed')p.appendChild(UI.btn('Move to recoverable trash','',function(){lifecycle('trash');}));
          p.appendChild(UI.btn('Export configuration','',function(){UI.write('/api/workers',{action:'export',node:node,version:d.version}).then(function(r){if(!r.ok)return;var a=el('a'),u=URL.createObjectURL(new Blob([JSON.stringify(r.data.state.export,null,2)],{type:'application/json'}));a.href=u;a.download=node+'-configuration.json';a.click();setTimeout(function(){URL.revokeObjectURL(u);},1000);});}));
          var label=UI.input('Copy of '+node);p.appendChild(UI.field('Inactive configuration copy label',label));
          p.appendChild(UI.btn('Duplicate configuration','',function(){write('/api/workers',{action:'duplicate',node:node,version:d.version,label:label.value});}));
          (d.presets || []).forEach(function(copy){
            var c=el('div','g-card');c.appendChild(el('h4','',copy.label));c.appendChild(el('pre','',JSON.stringify(copy.configuration.values,null,2)));
            c.appendChild(UI.btn('Apply reviewed settings as new version','',function(){UI.confirm({title:'Apply configuration copy?',text:'Only the displayed settings are copied. Worker identity, links, jobs, permissions, enabled/paused state and lifecycle stay as they are.',ok:'Apply settings'}).then(function(yes){if(yes)write('/api/workers',{action:'apply_copy',node:node,version:d.version,preset_id:copy.id});});}));p.appendChild(c);
          });
        } else if (id === "versions") {
          p.appendChild(el("p", "g-muted", "Current version " + d.version + (d.version ? "" : " (configuration defaults)") + ". Restoring makes a new revision; prior revisions remain."));
          (d.history || []).forEach(function (h) {
            var c = el("div", "g-card");
            c.appendChild(el("h4", "", "Version " + h.version + " · " + h.at + " · " + h.actor));
            c.appendChild(el("pre", "", JSON.stringify(h.values, null, 2)));
            if (h.version !== d.version) c.appendChild(UI.btn("Restore as new version", "", function () {
              UI.confirm({ title: "Restore version " + h.version + "?", text: "This replaces the editable settings for subsequent work. It grants no new permissions.", ok: "Restore" }).then(function (yes) {
                if (yes) write("/api/workers", { action: "restore", node: node, version: d.version, restore_version: h.version });
              });
            }));
            p.appendChild(c);
          });
        } else {
          (d.activity || []).forEach(function (a) { p.appendChild(el("p", "g-muted", a.ts + " · " + a.code + " · " + a.detail)); });
        }
      }, tab);
    }
    load();
  }
  window.JarvisWorkerConsole = { open: open, supports: function (node) { return IDS.indexOf(node) >= 0; } };
})();
