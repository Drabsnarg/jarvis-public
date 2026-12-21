// D38 / D42: the Settings drawer's AI brain panel (also the AI brain node's Settings tab), and the
// Agents panel (D44, filled by agents.js). Every value comes from GET /api/brain/status; every
// change is one POST (/api/brain or /api/local) with the page's token, checked and logged by the
// server. All text goes in with textContent (never as markup).
(function () {
  "use strict";
  var api = window.JarvisApi;
  if (!api) return;
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  function say(box, text) {
    var p = box.querySelector(".brain-msg");
    if (p) p.textContent = text;
  }
  var MODE_WORDS = { auto: "Use local AI first — Recommended", claude_first: "Claude first, then Groq, then local AI", local: "Use only local AI", free: "Use only free online AI", claude: "Use only Claude", off: "Turn AI off" };
  var MODE_HELP = { auto: "Jarvis tries the permitted AI choices in order. Private information stays with local AI or an approved private provider.",
    claude_first: "Claude (your subscription) answers first; if it refuses, is at its daily limit, times out or fails, Groq (public work only, never mail) and then local AI answer. Mail text goes only to Claude or local AI.",
    local: "Answers stay on this PC. If local AI is unavailable, Jarvis explains why instead of switching providers.",
    free: "Only public information may go to a free online service. Private requests will be unavailable.",
    claude: "Use Claude for permitted requests. Its daily limit and account setup still apply.",
    off: "Jarvis will not ask an AI model. Local read-only tools remain available." };
  var LANE_WORDS = { chat: "Chat", agents: "Your agents", agents_public: "Agents working on public information",
    research: "Research", general: "General tasks", prospecting: "Prospecting" };
  var STATE_WORDS = { setup_required: "Finish setup", provider_pending: "Waiting for setup", consent_required: "Connect your account",
    connected: "Connected", disconnected: "Disconnected", not_configured: "Not set up", adapter_error: "Connection needs attention",
    disabled: "Off", active: "On", pending: "Waiting for setup", expired: "Reconnect your account",
    // v1.1.26 r2: undo outcomes read back from Gmail
    inexact: "Undo not exact (Gmail labels differ; you can try again)", gone: "Gone: Gmail no longer has this message",
    undo_refused: "Undo refused: the saved record is damaged; nothing was changed" };
  function humanState(value) { return STATE_WORDS[value] || String(value || "Unknown").replace(/_/g, " ").replace(/\b\w/g, function (c) { return c.toUpperCase(); }); }
  window.JarvisSettingLabels = { state: humanState, mode: function (m) { return MODE_WORDS[m] || humanState(m); } };
  (function appearance() {
    var select = document.getElementById("appearance-size"), help = document.getElementById("appearance-help");
    if (!select) return;
    var descriptions = { comfortable: "Comfortable keeps text and controls easy to read on a typical desktop.",
      compact: "Compact fits more information on screen while keeping important labels readable.",
      large: "Large text increases type and control size for easier reading." };
    var saved = "comfortable";
    try { saved = localStorage.getItem("jarvis-interface-size") || saved; } catch (e) { /* local storage unavailable */ }
    if (!descriptions[saved]) saved = "comfortable";
    function apply(value) {
      document.documentElement.setAttribute("data-density", value);
      select.value = value;
      help.textContent = descriptions[value];
    }
    apply(saved);
    select.addEventListener("change", function () {
      var value = descriptions[select.value] ? select.value : "comfortable";
      apply(value);
      try { localStorage.setItem("jarvis-interface-size", value); } catch (e) { /* current page still updates */ }
    });
  })();
  // v1.1.28 (D137): Centerpiece: Sphere (default) or the Drabsnarg D in 3D. Saved on this device; <html
  // data-centerpiece> carries it and sphere.js watches that attribute, so it switches live, without a restart.
  // A link can pick it for stills (#centerpiece=d).
  (function centerpiece() {
    var radios = Array.prototype.slice.call(document.querySelectorAll('input[name="centerpiece"]'));
    var saved = "sphere";
    try { saved = localStorage.getItem("jarvis-centerpiece") || saved; } catch (e) { /* local storage unavailable */ }
    var linked = /(?:^#|&)centerpiece=(sphere|d)(?:&|$)/.exec(window.location.hash || "");
    if (linked) saved = linked[1];
    if (saved !== "d") saved = "sphere";
    function apply(value) {
      document.documentElement.setAttribute("data-centerpiece", value);
      radios.forEach(function (r) { r.checked = r.value === value; });
    }
    apply(saved);
    radios.forEach(function (r) {
      r.addEventListener("change", function () {
        if (!r.checked) return;
        var value = r.value === "d" ? "d" : "sphere";
        apply(value);
        try { localStorage.setItem("jarvis-centerpiece", value); } catch (e) { /* current page still updates */ }
      });
    });
  })();

  function send(box, path, body) {
    say(box, "Saving…");
    api.post(path, body).then(function (r) {
      if (r.ok) { render(box); }
      else say(box, (r.data && r.data.error) || "That wasn't saved.");
    }).catch(function () { say(box, "The local server didn't answer, so nothing was changed."); });
  }

  function render(box) {
    api.get("/api/brain/status").then(function (s) { paint(box, s); })
      .catch(function () { box.textContent = ""; box.appendChild(el("p", "muted", "Couldn't reach the local server.")); });
  }

  function paint(box, s) {
    box.textContent = "";
    if (!s.connected) {
      box.appendChild(el("p", "muted", "Jarvis's engine isn't connected to this page, so the AI brain can't be shown or changed."));
      return;
    }
    var head = el("p", "");
    var chip = el("span", "status " + (s.state === "ready" ? "status-active" : s.state === "off" ? "" : "status-paused"));
    chip.appendChild(el("span"));
    chip.appendChild(document.createTextNode(s.state === "ready" ? "ready" : s.state === "off" ? "off" : "can't work right now"));
    head.appendChild(document.createTextNode("How Jarvis chooses AI: " + (MODE_WORDS[s.mode] || humanState(s.mode)) + "  "));
    head.appendChild(chip);
    box.appendChild(head);
    if (s.why) box.appendChild(el("p", "why", s.why));

    box.appendChild(el("h3", "", "How Jarvis chooses AI"));
    box.appendChild(el("p", "muted", "Changes to this choice affect new requests. They do not change an answer already in progress."));
    var row = el("div", "choice-row");
    s.options.forEach(function (o) {
      var b = el("button", "choice", MODE_WORDS[o.mode] || humanState(o.mode));
      b.type = "button";
      b.setAttribute("aria-pressed", o.mode === s.mode ? "true" : "false");
      if (!o.ok && o.mode !== s.mode) { b.disabled = true; b.setAttribute("aria-describedby", "brain-choice-help"); }
      b.addEventListener("click", function () { send(box, "/api/brain", { mode: o.mode }); });
      row.appendChild(b);
    });
    box.appendChild(row);
    var selectedHelp = el("p", "why", MODE_HELP[s.mode] || "");
    selectedHelp.id = "brain-choice-help";
    box.appendChild(selectedHelp);
    s.options.filter(function (o) { return !o.ok; }).forEach(function (o) {
      box.appendChild(el("p", "why", (MODE_WORDS[o.mode] || humanState(o.mode)) + " is unavailable: " + o.why));
    });
    box.appendChild(el("p", "why", "A choice of one kind never falls back to another: if it fails you see why, and one warning is sent. " +
                                   "Private work never goes to the free cloud services, whatever is chosen."));

    box.appendChild(el("h3", "", "Local AI on this PC"));
    box.appendChild(el("p", "muted", "Turn local AI on to use models installed on this computer. This takes effect for new requests."));
    var lrow = el("div", "choice-row");
    var lb = el("button", "btn", s.local_on ? "Turn local AI off" : "Turn local AI on");
    lb.type = "button";
    lb.addEventListener("click", function () { send(box, "/api/local", { on: !s.local_on }); });
    lrow.appendChild(lb);
    lrow.appendChild(el("span", "muted", s.local_on ? " Local AI is on." : " Local AI is off."));
    box.appendChild(lrow);

    // v1.1.23 item 3 (D122): the local model manager. CJ only; each model is digest-pinned when added.
    var lm = s.local_models;
    if (lm) {
      box.appendChild(el("h3", "", "Local models"));
      box.appendChild(el("p", "muted", "Local calls use " + (lm.effective || "the settings file's model") +
        ". If the chosen model is missing or its files changed, Jarvis uses " + lm.fallback + "."));
      (lm.models || []).forEach(function (m) {
        var row = el("div", "choice-row");
        var fit = (m.fit && m.fit.text) || "not tested yet";
        var ctx = (m.ctx && m.ctx.num_ctx) ? (" · context " + m.ctx.num_ctx) : "";
        row.appendChild(el("span", "", (m.selected ? "In use: " : "") + m.name + " (" + m.state + ") · " + fit + ctx));
        function act(op, label, extra) {
          var b = el("button", "btn", label);
          b.type = "button";
          b.addEventListener("click", function () {
            var body = { local_model_op: op, name: m.name };
            if (extra) { for (var k in extra) { body[k] = extra[k]; } }
            send(box, "/api/brain", body);
          });
          row.appendChild(b);
        }
        if (m.state === "ok" && !m.selected) act("switch", "Use this model");
        if (m.state === "changed") act("reapprove", "Approve its new files");
        act("test", "Test");
        act("fit", "Re-check fit");
        if (!m.fallback && !m.selected) {
          act("remove", "Remove from list");
          act("remove", "Remove and delete files", { delete_files: true });
        }
        if (m.fit && m.fit.gpu_pct !== null && m.fit.gpu_pct < 100) {
          box.appendChild(el("p", "why", m.name + ": " + m.fit.text + "."));
        }
        box.appendChild(row);
      });
      var arow = el("div", "choice-row");
      var name = el("input");
      name.setAttribute("aria-label", "Ollama model name to add");
      name.placeholder = "model name, for example qwen3:14b";
      var add = el("button", "btn", "Add model");
      add.type = "button";
      add.addEventListener("click", function () {
        if (!name.value.trim()) { say(box, "Type an Ollama model name first."); return; }
        send(box, "/api/brain", { local_model_op: "add", name: name.value.trim() });
      });
      arow.appendChild(name); arow.appendChild(add);
      box.appendChild(arow);
      if (lm.pull) box.appendChild(el("p", "muted", "Last add: " + lm.pull.name + " " + lm.pull.state +
        (lm.pull.why ? " (" + lm.pull.why + ")" : "")));
    }

    var advanced = el("details", "settings-advanced");
    advanced.appendChild(el("summary", "", "Advanced settings"));
    advanced.appendChild(el("p", "why", "These choices affect model performance, limits and individual types of work."));
    advanced.appendChild(el("label", "", "Local model installed on this PC"));
    var sel = el("select");
    sel.setAttribute("aria-label", "Local model");
    var first = el("option", "", "From the settings file (" + (s.config_model || "none") + ")");
    first.value = "";
    sel.appendChild(first);
    (s.ollama.models || []).forEach(function (m) {
      var o = el("option", "", m);
      o.value = m;
      if (m === s.local_model_chosen) o.selected = true;
      sel.appendChild(o);
    });
    if (!(s.ollama.ok && (s.ollama.models || []).length)) {
      sel.disabled = true;
      var w = { local_off: "Turn local AI on first; Jarvis then asks Ollama for its models about once a minute.",
                not_checked: "Jarvis hasn't asked Ollama yet; it asks about once a minute while local AI is on." };
      advanced.appendChild(sel);
      advanced.appendChild(el("p", "why", w[s.ollama.why] || "Start Ollama on this PC, then check that a model is installed."));
    } else {
      sel.addEventListener("change", function () { send(box, "/api/brain", { local_model: sel.value || null }); });
      advanced.appendChild(sel);
    }

    if (s.local_options) localOptions(advanced, s);

    // v1.1.23 (D121): one daily limit per subscription lane; 0 = off (the default)
    [["claude_cap", "Claude's daily limit (your Claude subscription; 0 = off)"],
     ["codex_cap", "Codex's daily limit (your ChatGPT sign-in; 0 = off)"]].forEach(function (lane) {
      advanced.appendChild(el("label", "", lane[1]));
      var crow = el("div", "choice-row");
      var num = el("input");
      num.type = "number"; num.min = "0"; num.max = "500"; num.step = "1"; num.value = String(s[lane[0]] || 0);
      num.setAttribute("aria-label", lane[1]);
      num.style.maxWidth = "110px";
      var save = el("button", "btn", "Save");
      save.type = "button";
      save.addEventListener("click", function () {
        var n = parseInt(num.value, 10);
        if (!(n >= 0 && n <= 500)) { say(box, "The daily limit must be a whole number from 0 to 500."); return; }
        var body = {}; body[lane[0]] = n;
        send(box, "/api/brain", body);
      });
      crow.appendChild(num); crow.appendChild(save);
      advanced.appendChild(crow);
    });

    advanced.appendChild(el("label", "", "AI choice for each type of work"));
    (s.lanes || []).forEach(function (ln) {
      var line = el("div", "kvline");
      line.appendChild(el("span", "", (LANE_WORDS[ln.lane] || humanState(ln.lane)) + " — " + (ln.enabled ? "available" : "turned off") + (ln.data_class === "public" ? ", public information" : ", private information")));
      var ls = el("select");
      ls.setAttribute("aria-label", "AI choice for " + (LANE_WORDS[ln.lane] || humanState(ln.lane)));
      var inh = el("option", "", "Same as all of Jarvis");
      inh.value = "inherit";
      ls.appendChild(inh);
      Object.keys(MODE_WORDS).forEach(function (m) {
        var o = el("option", "", MODE_WORDS[m]);
        o.value = m;
        if (m === "free" && ln.free_refused) { o.disabled = true; o.textContent += " (unavailable for private information)"; }
        if (ln.own_mode === m) o.selected = true;
        ls.appendChild(o);
      });
      ls.addEventListener("change", function () { send(box, "/api/brain", { mode: ls.value, lane: ln.lane }); });
      line.appendChild(ls);
      advanced.appendChild(line);
    });
    advanced.appendChild(el("p", "why", "A type of work must be enabled before its AI choice takes effect. Private information cannot go to a free online service."));
    // v1.1.31 (D144 / D145): the order each job really uses now (from /api/brain/status "jobs"; labels only)
    if (s.jobs && s.jobs.length) {
      advanced.appendChild(el("label", "", "Which AI answers each job, in order"));
      s.jobs.forEach(function (j) {
        advanced.appendChild(el("div", "kvline", j.job + ": " + (j.chain.length ? j.chain.join(" → ") : "no AI may answer") +
          " (" + (MODE_WORDS[j.mode] || j.mode) + ")"));
      });
      if (s.jobs[0].notes && s.jobs[0].notes.length) advanced.appendChild(el("p", "why", s.jobs[0].notes.join(" ")));
    }
    box.appendChild(advanced);
    box.appendChild(el("p", "brain-msg why", ""));
  }

  // A109-01: the local model's own settings. Thinking is off unless turned on per model. D50: its
  // budget is added to the answer's as ONE combined reply budget (Ollama has one limit for both). Each change is one POST /api/brain {local_option, value[, model]}.
  function localOptions(box, s) {
    var lo = s.local_options, b = lo.budgets, model = s.local_model;
    box.appendChild(el("label", "", "Local model settings"));
    var card = el("div", "local-opts");
    function opt(name, value, extra) { send(box, "/api/brain", Object.assign({ local_option: name, value: value }, extra || {})); }
    function line(label, control, hint) {
      var r = el("div", "kvline");
      r.appendChild(el("span", "", label));
      r.appendChild(control);
      card.appendChild(r);
      if (hint) card.appendChild(el("p", "why", hint));
    }
    function choose(pairs, value, label, onPick) {
      var sel = el("select");
      sel.setAttribute("aria-label", label);
      pairs.forEach(function (p) { var o = el("option", "", p[1]); o.value = p[0]; if (p[0] === value) o.selected = true; sel.appendChild(o); });
      sel.addEventListener("change", function () { onPick(sel.value); });
      return sel;
    }
    function number(value, range, label, onSave) {
      var wrap = el("span", "num-save");
      var n = el("input");
      n.type = "number"; n.min = String(range[0]); n.max = String(range[1]); n.value = String(value);
      n.setAttribute("aria-label", label);
      var bt = el("button", "btn", "Save");
      bt.type = "button";
      bt.addEventListener("click", function () {
        var v = parseInt(n.value, 10);
        if (!(v >= range[0] && v <= range[1])) { say(box, label + " must be a whole number from " + range[0] + " to " + range[1] + "."); return; }
        onSave(v);
      });
      wrap.appendChild(n); wrap.appendChild(bt);
      return wrap;
    }
    var thinkOn = !!(model && lo.think[model]);
    if (model) {
      var presets=el('div','choice-row');[['fast','Fast: answer without thinking'],['thorough','Thorough: allow thinking']].forEach(function(x){var button=el('button','btn',x[1]);button.onclick=function(){send(box,'/api/brain',{preset:x[0],model:model});};presets.appendChild(button);});card.appendChild(presets);
      card.appendChild(el('p','why','Fast disables thinking. Thorough allows a 4096-token thinking allowance in the shared reply budget. More tokens do not guarantee a better answer; no automatic regeneration.'));
      line("Let " + model + " think", choose([["off", "Off (answers straight away)"], ["on", "On (thinks first)"]], thinkOn ? "on" : "off",
           "Let the model think", function (v) { opt("think", v === "on", { model: model }); }),
           "Off by default. When on, the thinking and the answer share one reply budget (the answer budget plus the thinking budget). " +
           "Long thinking can leave a short or empty answer; Jarvis then says so and offers to answer without thinking. " +
           "Its thinking is never shown as the answer.");
    }
    line("Thinking budget (tokens, added to the shared reply budget)", number(lo.think_budget, lo.think_budget_range, "The thinking budget", function (v) { opt("think_budget", v); }));
    card.appendChild(el("p", "why budgets", "Budgets: Jarvis Chat replies " +
      (thinkOn ? "within one shared budget of " + (b.chat + lo.think_budget) + " tokens (" + b.chat + " answer + " + lo.think_budget +
                 " thinking), shared by the thinking and the answer" : "up to " + b.chat + " tokens (thinking off)") +
      "; agents " + b.agent_default + " by default, up to " + b.agent_local_max + " on local AI and " + b.agent_cloud_max +
      " on cloud or Claude; with thinking on, their thinking budget is added to that one shared budget."));
    line("Keep the local model loaded", choose(lo.keep_alive_choices.map(function (c) { return [c.value, c.label.split(" (")[0].split(":")[0]]; }),
         lo.keep_alive, "Keep the local model loaded", function (v) { opt("keep_alive", v); }),
         (lo.keep_alive_choices.filter(function (c) { return c.value === lo.keep_alive; })[0] || {}).label +
         ". Your graphics card is shared: a loaded model holds its memory, so other AI tools or games get less.");
    line("Chat sends the last", number(lo.chat_turns, lo.chat_turns_range, "Chat turns", function (v) { opt("chat_turns", v); }),
         "messages (fewer = faster answers; the newest message always goes).");
    var models = [["", "Same as the chat's model"]].concat((s.ollama.models || []).map(function (m) { return [m, m]; }));
    line("Routine model for agents", choose(models, lo.routine_model || "", "Routine model for agents",
         function (v) { opt("routine_model", v || null); }), "Agents use this local model; Jarvis Chat keeps the one above.");
    line("Keep the model's thinking", choose([["off", "No (never stored or logged)"], ["on", "Yes, keep it apart from the answer"]],
         lo.keep_thinking ? "on" : "off", "Keep the model's thinking", function (v) { opt("keep_thinking", v === "on"); }));
    var sp = lo.last_speed;
    card.appendChild(el("p", "why", sp && sp.tokens_per_s !== null ? "Last local reply: " + sp.tokens_per_s + " tokens a second" +
      (sp.load_ms !== null ? ", model load " + (sp.load_ms / 1000).toFixed(1) + " s" : "") + (sp.model ? " (" + sp.model + ")" : "") + "." :
      "No local reply yet, so there is no speed to show."));
    box.appendChild(card);
  }

  window.JarvisBrainPanel = function (container) {
    var box = el("div", "settings-card");
    box.appendChild(el("p", "muted", "Loading…"));
    container.appendChild(box);
    render(box);
  };

  var target = document.getElementById("brain-settings");
  var gmailUndoEnabled = true;
  function connections(targetBox){
    var box=targetBox||document.getElementById('connections-settings'),UI=window.UI;if(!box || !UI)return;
    api.get('/api/gmail').then(function(data){
      if(data.release_disabled){UI.clear(box);box.appendChild(el('p','muted',data.error));return;}
      UI.clear(box);box.appendChild(el('h3','','Gmail'));
      box.appendChild(el('p','muted','Connect with Google Desktop OAuth for bounded metadata review. Provider mutations are disabled until CJ reviews and accepts an exact proposed action. Jarvis never sends mail to anyone but you without your click, never permanently deletes messages, and never empties Trash.'));
      box.appendChild(el('p','muted','If Google Desktop OAuth is not configured, enter the client ID and secret from your Google Cloud Desktop app. The secret and tokens are stored in Windows Credential Manager and are never shown again.'));
      function form(account){
        var card=el('div','settings-card'),label=UI.input(account.label || '',{maxlength:'80'}),client=UI.input(account.client_id || '',{maxlength:'256'}),secret=UI.input('',{type:'password',autocomplete:'new-password',maxlength:'2048'}),msg=el('p','muted','Status: '+humanState(account.status || 'pending')+'.');
        card.appendChild(el('h4','',account.label || 'Gmail account'));
        card.appendChild(UI.field('Account label',label));card.appendChild(UI.field('Google Desktop client ID',client));
        card.appendChild(UI.field(account.client_configured?'Replace Google Desktop client secret (blank keeps the saved secret)':'Google Desktop client secret',secret));
        card.appendChild(UI.btn('Save Gmail account','btn',function(){UI.write('/api/gmail',{action:'save_client',account_id:account.id||null,revision:account.revision||0,label:label.value,client_id:client.value.trim(),client_secret:secret.value}).then(function(r){if(r.ok)connections(box);});}));
        card.appendChild(msg);
        if(account.email)card.appendChild(el('p','muted','Google account: '+account.email));
        if(account.connection)card.appendChild(el('p','muted','Connection: '+humanState(account.connection)));
        if(account.permissions&&account.permissions.length)card.appendChild(el('p','muted',(account.status==='connected'?'Granted permission: ':'Requested permission: ')+account.permissions.map(function(p){return p==='gmail.modify'?'Review and organize Gmail messages':p==='calendar.events'?'View and manage Calendar events':humanState(p);}).join(', ')));
        if(account.id&&account.credential_error)card.appendChild(el('p','muted','Windows Credential Manager is unavailable. Jarvis did not read or change this account’s credentials.'));
        else if(account.id&&!account.client_configured)card.appendChild(el('p','muted','Setup needed: create or provide a Google Cloud OAuth client configured as a Desktop app, then save its client ID and secret here. Jarvis requests only gmail.modify.'));
        if(account.id){
          card.appendChild(UI.btn('Connect Gmail','btn',function(){UI.write('/api/gmail',{action:'connect',account_id:account.id}).then(function(r){msg.textContent=(r.data&&r.data.message)||'Finish Google authorization in your browser.';});}));
          card.appendChild(UI.btn('Reconnect','btn',function(){UI.write('/api/gmail',{action:'reconnect',account_id:account.id}).then(function(r){msg.textContent=(r.data&&r.data.message)||'Finish Google authorization in your browser.';});}));
          card.appendChild(UI.btn('Test Connection','btn',function(){UI.write('/api/gmail',{action:'test',account_id:account.id}).then(function(r){msg.textContent=r.ok?'Connected as '+r.data.account+'.':((r.data&&r.data.error)||'Connection test failed.');});}));
          card.appendChild(UI.btn('Disconnect','btn',function(){UI.write('/api/gmail',{action:'disconnect',account_id:account.id}).then(function(){connections(box);});}));
          var calendar=account.calendar||{state:'not_configured',reason:'',permission_on:false,email:''};
          var calCard=el('div','settings-card');
          calCard.appendChild(el('h4','','Google Calendar'));
          calCard.appendChild(el('p','muted','Status: '+humanState(calendar.state)+(calendar.email?' · '+calendar.email:'')));
          if(calendar.reason&&calendar.state!=='connected')calCard.appendChild(el('p','muted',calendar.reason));
          calCard.appendChild(el('p','muted','Calendar uses its own Google consent (calendar events only) and its own saved authorization in Windows Credential Manager, so connecting or disconnecting it never touches Gmail.'));
          calCard.appendChild(UI.btn(calendar.state==='connected'?'Reconnect Calendar':'Connect Calendar','btn',function(){
            UI.write('/api/gmail',{action:calendar.state==='connected'?'reconnect_calendar':'connect_calendar',account_id:account.id}).then(function(r){msg.textContent=(r.data&&r.data.message)||'Finish Google authorization in your browser.';});}));
          if(calendar.state==='connected')calCard.appendChild(UI.btn('Disconnect Calendar','btn',function(){
            UI.write('/api/gmail',{action:'disconnect_calendar',account_id:account.id}).then(function(){connections(box);});}));
          card.appendChild(calCard);
          if(account.status==='connected')renderTriage(card,account,msg);
          api.get('/api/gmail/history?account_id='+encodeURIComponent(account.id)).then(function(h){(h.operations||[]).forEach(function(op){renderOperation(card,account,op);});}).catch(function(){});
        }
        box.appendChild(card);
      }
      (data.accounts || []).forEach(form);var add=el('details');add.appendChild(el('summary','','Add Gmail account'));var previous=box;box=add;form({});box=previous;box.appendChild(add);
      renderGmailPreferences(box,data.preferences||{});renderMailRules(box,data.mail_rules);renderAutoSend(box);renderProviderCredentials(box);
    }).catch(function(){box.textContent='Connection setup is unavailable.';}).then(function(){privateAccess(!targetBox||targetBox.id==='connections-settings'?document.getElementById('private-access-host'):targetBox);});
  }

  // D159: CJ's "Mail rules move mail" switch (CJ-only: this page's token-checked POST to /api/gmail, actor cj_gui; local
  // dashboard only, the private-access proxy refuses this route). Off by default. A confirm card (X, Esc, a click outside =
  // Cancel: nothing changes) states what it does. The card also shows plainly why nothing is moving and the last pass
  // (ids and rule numbers only, never senders or subjects). The inbox-watcher agent stays a stop for it.
  function renderMailRules(box,m){
    var UI=window.UI,card=el('div','settings-card mail-rules');card.appendChild(el('h4','','Mail rules move mail'));box.appendChild(card);
    if(!m){card.appendChild(el('p','muted','Mail rule status is unavailable.'));return;}
    var on=el('input'),limit=UI.input(String(m.per_run||10),{type:'number',min:'1',max:'25'}),note=el('p','muted','');
    on.type='checkbox';on.checked=!!m.enabled;
    card.appendChild(el('p','muted','When this is on, Jarvis checks your newest Inbox mail every few minutes and applies the rules you confirmed in chat (/rule): it can put a JARVIS label on a message, take it out of the Inbox (archive) or mark it read. It never deletes, trashes, marks spam, forwards, replies or sends. Only mail that arrives after you turn this on is touched, each message at most once, and every move can be undone in Gmail Review. No AI is used to choose the mail. It stops whenever Jarvis is paused or the inbox-watcher agent is paused or stopped.'));
    card.appendChild(UI.field('Move mail by my confirmed rules',on));
    card.appendChild(UI.field('Most messages moved per pass (1–25)',limit));
    var status=el('p','muted',m.moving?'Right now: mail rules are running.':'Right now nothing is moving: '+(m.why_not||[]).join(' '));card.appendChild(status);
    if(m.last){var last=el('details');last.appendChild(el('summary','','Last pass: '+new Date(m.last.at*1000).toLocaleString()));last.appendChild(el('pre','',m.last.text));card.appendChild(last);}
    else card.appendChild(el('p','muted','No pass has run yet.'));
    function save(){UI.write('/api/gmail',{action:'mail_rules_switch',enabled:on.checked,per_run:Number(limit.value)}).then(function(r){note.textContent=r.ok?((r.data&&r.data.message)||'Saved.'):((r.data&&r.data.error)||'Not saved; nothing changed.');if(r.ok&&r.data&&r.data.mail_rules){m=r.data.mail_rules;status.textContent=m.moving?'Right now: mail rules are running.':'Right now nothing is moving: '+(m.why_not||[]).join(' ');}else{on.checked=!!m.enabled;}});}
    card.appendChild(UI.btn('Save mail rules','btn',function(){
      if(on.checked!==!!m.enabled){
        UI.confirm({title:on.checked?'Turn on mail rules?':'Turn off mail rules?',
          text:on.checked?'Jarvis will label, archive or mark read the NEW mail that matches the rules you confirmed, at most '+Number(limit.value)+' messages per pass. It never deletes, trashes, marks spam, forwards, replies or sends. Each move can be undone in Gmail Review.':'Jarvis will stop applying your mail rules. Mail already moved stays where it is; Undo stays in Gmail Review.',
          ok:on.checked?'Turn on':'Turn off',danger:on.checked}).then(function(yes){if(yes)save();else on.checked=!!m.enabled;});
        return;}
      save();}));
    card.appendChild(note);
  }

  // v1.1.36 (D153): CJ's "Auto-send to me" switch (CJ-only: this page's token-checked POST, actor cj_gui). Jarvis may
  // email ONLY CJ's own Gmail address (the signed-in account, read from Gmail at send time) without a click; every
  // other send still waits for CJ's click on a send card. No daily cap; a per-run sanity limit.
  function renderAutoSend(box){
    var UI=window.UI,card=el('div','settings-card auto-send');card.appendChild(el('h4','','Auto-send to me'));box.appendChild(card);
    api.get('/api/send').then(function(d){
      var s=d.auto_send||{enabled:true,per_run:5},on=el('input'),limit=UI.input(String(s.per_run),{type:'number',min:'1',max:'50'}),note=el('p','muted','');
      on.type='checkbox';on.checked=!!s.enabled;
      card.appendChild(el('p','muted','When this is on, Jarvis may email your own Gmail address (the signed-in account) without asking, for example the inbox watcher’s important-mail notice. It never emails anyone else on its own: every other send waits for your click. There is no daily cap, only a limit per agent run.'));
      card.appendChild(UI.field('Auto-send to me (your own address only)',on));
      card.appendChild(UI.field('Most emails per agent run (1–50)',limit));
      card.appendChild(UI.btn('Save auto-send','btn',function(){UI.write('/api/send',{action:'auto_send_settings',enabled:on.checked,per_run:Number(limit.value)}).then(function(r){note.textContent=r.ok?((r.data&&r.data.message)||'Saved.'):((r.data&&r.data.error)||'Not saved; nothing changed.');});}));
      card.appendChild(note);
    }).catch(function(){card.appendChild(el('p','muted','Auto-send settings are unavailable.'));});
  }

  function renderGmailPreferences(box,p){
    var UI=window.UI,card=el('details','settings-card'),limit=UI.input(String(p.scan_limit||10),{type:'number',min:'1',max:'25'}),confidence=UI.input(String(p.confidence_threshold==null?0.9:p.confidence_threshold),{type:'number',min:'0',max:'1',step:'0.05'}),confirm=el('input'),undo=el('input');
    gmailUndoEnabled=p.undo_enabled!==false;
    card.appendChild(el('summary','','Advanced Gmail review controls'));confirm.type='checkbox';confirm.checked=true;confirm.disabled=true;undo.type='checkbox';undo.checked=p.undo_enabled!==false;
    card.appendChild(UI.field('Maximum messages per scan (1–25)',limit));card.appendChild(UI.field('Minimum confidence for a Trash proposal (0–1)',confidence));card.appendChild(UI.field('Require confirmation before moving to Trash (always on)',confirm));card.appendChild(UI.field('Show Undo controls for supported Trash operations',undo));
    card.appendChild(UI.btn('Save Gmail preferences','btn',function(){UI.write('/api/gmail',{action:'preferences',values:{scan_limit:Number(limit.value),confidence_threshold:Number(confidence.value),confirm_before_trash:true,undo_enabled:undo.checked}}).then(function(r){if(r.ok)UI.toast('Gmail preferences saved.');});}));box.appendChild(card);
  }

  function renderTriage(card,account,msg){
    var UI=window.UI,results=el('div','settings-card'),selected=[];
    function showRows(candidates){selected=[];UI.clear(results);results.appendChild(el('p','muted','Metadata-only classification. No message bodies are loaded; scanning does not change Gmail. Choose a fixed proposed action and preview it; nothing changes until you confirm the exact preview.'));var threadCounts={};(candidates||[]).forEach(function(m){var key=m.thread_id||m.id;threadCounts[key]=(threadCounts[key]||0)+1;});(candidates||[]).forEach(function(m){var row=el('label','settings-card'),c=el('input'),detail=el('p','muted',m.classification+' · confidence '+m.confidence+' · '+m.reason),thread=el('p','muted','Thread · '+threadCounts[m.thread_id||m.id]+' scanned message(s)');c.type='checkbox';c.value=m.id;row.appendChild(c);row.appendChild(document.createTextNode(' '+m.sender+' · '+m.subject));row.appendChild(detail);row.appendChild(thread);results.appendChild(row);var action=el('select','g-select');action.dataset.messageAction=m.id;[['none','Review only'],['label: JARVIS/Important','Label · Important'],['label: JARVIS/Receipt','Label · Receipt'],['label: JARVIS/Newsletter','Label · Newsletter'],['label: JARVIS/Notification','Label · Notification'],['label: JARVIS/Spam','Label · Spam'],['archive','Archive'],['mark_spam','Move to Spam'],['trash','Trash']].forEach(function(pair){var o=el('option','',pair[1]);o.value=pair[0];o.selected=pair[0]===(m.proposed_action==='trash'?'trash':'none');action.appendChild(o);});results.appendChild(UI.field('Preview action for '+m.subject,action));results.appendChild(UI.btn('Preview follow-up task','btn',function(){previewFollowUp(m,account,msg);}));});if(!results.parentNode)card.appendChild(results);results.appendChild(UI.btn('Preview selected messages','btn',function(){var ids=Array.prototype.slice.call(results.querySelectorAll('input:checked')).map(function(x){return x.value;});if(!ids.length){msg.textContent='Select at least one message.';return;}var actions={};Array.from(results.querySelectorAll('select[data-message-action]')).forEach(function(s){if(ids.indexOf(s.dataset.messageAction)>=0)actions[s.dataset.messageAction]=s.value;});UI.write('/api/gmail',{action:'preview',account_id:account.id,ordered_ids:ids,actions:actions}).then(function(pv){if(!pv.ok){msg.textContent=(pv.data&&pv.data.error)||'Preview failed.';return;}selected=pv.data.proposal;renderProposal(results,account,selected,msg);});}));}
    function poll(id){window.JarvisApi.get('/api/gmail/scan?account_id='+encodeURIComponent(account.id)+'&scan_id='+encodeURIComponent(id)).then(function(s){msg.textContent='Gmail scan '+humanState(s.stage||s.status)+': '+String(s.scanned||0)+' of '+String(s.total||'?')+' messages checked.';if(s.status==='complete'){showRows(s.candidates||[]);msg.textContent='Scan complete. No messages were changed.';return;}if(s.status==='cancelled'||s.status==='interrupted'||s.status==='error'){if(s.candidates&&s.candidates.length)showRows(s.candidates);msg.textContent=s.explanation||'Scan stopped. No messages were changed.';return;}setTimeout(function(){poll(id);},350);}).catch(function(){msg.textContent='Scan status is unavailable. Reopen Gmail Review to recover the last saved scan.';});}
    card.appendChild(UI.btn('Scan Gmail','btn',function(){msg.textContent='Starting a bounded scan…';UI.write('/api/gmail',{action:'scan_start',account_id:account.id}).then(function(r){if(!r.ok){msg.textContent=(r.data&&r.data.error)||'Scan could not start.';return;}var id=r.data.scan_id,stop=UI.btn('Cancel scan','btn',function(){UI.write('/api/gmail',{action:'cancel_scan',account_id:account.id,scan_id:id}).then(function(){msg.textContent='Cancellation requested…';});});card.appendChild(stop);poll(id);});}));
    card.appendChild(UI.btn('Restore last scan','btn',function(){window.JarvisApi.get('/api/gmail/scan?account_id='+encodeURIComponent(account.id)).then(function(s){if(s.status==='empty'){msg.textContent='No saved scan is available.';return;}if(s.candidates&&s.candidates.length)showRows(s.candidates);msg.textContent=s.status==='complete'?'Restored the last completed scan.':(s.explanation||'Restored partial scan results: '+s.status+'.');}).catch(function(){msg.textContent='Saved scan recovery is unavailable.';});}));
    card.appendChild(results);  // the scan results sit right under the scan controls, before the rule editors
  }

  function previewFollowUp(message,account,msg){
    var subject=String(message.subject||'').slice(0,160),thread=String(message.thread_id||message.id||'').slice(0,128);
    var title='Follow up: '+(subject||'review Gmail item').slice(0,190),notes='Review the selected Gmail item from '+String(message.sender||'unknown sender').slice(0,120)+'. Subject: '+subject+'. Source thread: '+thread+'.';
    window.UI.confirm({title:'Preview local follow-up task',text:'Task title: '+title+'\nNotes: '+notes+'\nThis creates a local JARVIS task only. Gmail will not be changed.',ok:'Create local task'}).then(function(yes){if(!yes)return;window.JarvisApi.post('/api/personal-tasks',{action:'create',title:title,notes:notes,source_type:'manual',source_reference:'gmail-thread:'+thread,priority:'normal',timezone:'local'}).then(function(r){if(!r.ok)throw Error(r.data.error||'Local task was not created.');msg.textContent=r.data.result&&r.data.result.duplicate?'A matching task already exists.':'Follow-up task created locally. Gmail was not changed.';}).catch(function(e){msg.textContent=e.message||'Local task failed; Gmail was not changed.';});});
  }

  function renderProposal(box,account,p,msg,heading){
    var UI=window.UI,proposal=el('div','settings-card');proposal.appendChild(el('h4','',(heading||'Selected Gmail action preview')+' · '+p.entries.length+' message(s)'));
    (p.entries||[]).forEach(function(e){proposal.appendChild(el('p','muted',e.message.sender+' · '+e.message.subject+' · '+e.operation+' · '+e.message.reason));if(e.message.classification==='receipt'){var amount=(e.message.subject||'').match(/\b(?:USD|EUR|GBP|CAD|AUD)?\s?[$€£]\s?\d[\d,.]*/i);proposal.appendChild(el('p','muted','Receipt metadata preview (subject only): '+(amount?amount[0].trim():'no amount found in subject')));}var targets=unsubscribeTargets(e.message.unsubscribe);if(targets.length)proposal.appendChild(el('p','muted','Unsubscribe destination preview only · not opened: '+targets.join(' · ')));});
    var expires=new Date((p.expires||0)*1000);
    proposal.appendChild(el('p','muted','This preview is bound to the exact account, message order and message state, and expires at '+expires.toLocaleTimeString()+'. Nothing has changed yet. Spam and Trash moves can be undone below; Gmail empties Spam and Trash by itself after about 30 days. Nothing is ever deleted permanently.'));
    var result=el('p','muted','');
    proposal.appendChild(UI.btn('Confirm these exact changes','btn',function(){
      var lines=(p.entries||[]).map(function(e){return '• '+e.message.sender+' · '+e.message.subject+' → '+e.operation;}).join('\n');
      UI.confirm({title:'Change '+p.entries.length+' Gmail message(s)?',text:'Account: '+p.account+'\n'+lines+'\nThis runs once. You can undo it afterwards from the history below.',ok:'Confirm changes'}).then(function(yes){
        if(!yes)return;result.textContent='Applying…';
        UI.write('/api/gmail',{action:'confirm',account_id:account.id,proposal_id:p.proposal_id,digest:p.digest,ordered_ids:p.ordered_ids,account:p.account}).then(function(r){
          if(!r.ok){result.textContent=(r.data&&r.data.error)||'Gmail refused the confirmation. Nothing was changed.';return;}
          var op=r.data.operation||{};result.textContent='Done: '+(op.results||[]).map(function(x){return x.id+' '+humanState(x.status);}).join(', ')+'. Undo is in the history below.';
          if(msg)msg.textContent='Changes applied. Reopen Gmail Review to see them in the history with Undo.';
        });
      });
    }));
    proposal.appendChild(result);
    box.appendChild(proposal);
  }

  function unsubscribeTargets(value){if(typeof value!=='string'||value.length>2048)return[];var matches=value.match(/<([^<>]{1,500})>/g)||[value],out=[];matches.forEach(function(item){var target=item.replace(/^<|>$/g,'').trim();if(/^(https?:\/\/|mailto:)[^\s<>]{1,500}$/i.test(target)&&out.indexOf(target)<0)out.push(target);});return out.slice(0,4);}

  var UNDOABLE_STATES=['trashed','trashed_reconciled','uncertain','untrash_uncertain','archived','archived_reconciled','labeled','labeled_reconciled','unlabeled','unlabeled_reconciled','marked_read','marked_read_reconciled','marked_unread','marked_unread_reconciled','marked_spam','marked_spam_reconciled','moved_spam','moved_spam_reconciled','revert_uncertain','inexact'];
  function renderOperation(box,account,op){
    var UI=window.UI,row=el('div','settings-card'),when=op.created?new Date(op.created*1000).toLocaleString():'';
    var who=op.kind==='agent'?('Changed by agent '+op.agent+': '+op.op+(op.label?' '+op.label:'')):'Confirmed by you';
    row.appendChild(el('h4','',who+' · '+when));
    row.appendChild(el('p','muted','Operation '+op.operation_id));
    var note=el('p','muted','');
    // v1.1.42 design review L4 (D169, replaces D137's confirm card): one Undo rule everywhere. Undo only reverses what
    // was done, so it acts at once, with no confirm; the note below says what changed when Gmail answers.
    // design review r2 L-r2-2: one press only: this operation's Undo buttons are disabled while it runs and stay disabled
    // once it is done (reopen Gmail Review for the new state); a failure turns them back on.
    function lockUndo(on){Array.prototype.forEach.call(row.querySelectorAll('button'),function(b){b.disabled=on;});}
    function undo(ids){
      var body=ids?{action:'undo_messages',account_id:account.id,operation_id:op.operation_id,proposal_digest:op.proposal_digest,message_ids:ids}:{action:'undo',account_id:account.id,operation_id:op.operation_id,proposal_digest:op.proposal_digest};
      note.textContent='Undoing…';lockUndo(true);
      UI.write('/api/gmail',body).then(function(r){if(!r.ok){lockUndo(false);note.textContent=(r.data&&r.data.error)||'Undo failed; nothing else was changed.';return;}note.textContent='Undone: '+((r.data.operation||{}).results||[]).filter(function(x){return !ids||ids.indexOf(x.id)>=0;}).map(function(x){return x.id+' '+humanState(x.status);}).join(', ')+'.';});
    }
    (op.results||[]).forEach(function(r){
      // v1.1.26 r2: sender/subject come live from Gmail (never from the journal); r.gone = Gmail no longer has it
      var line=el('p','muted',(r.gone?'No longer in Gmail · ':'')+(r.sender?r.sender+' · ':'')+(r.subject?r.subject+' · ':'')+(r.action||'')+' · '+humanState(r.status)+(r.difference?' ('+r.difference+')':'')+' · '+r.id);
      if(gmailUndoEnabled&&UNDOABLE_STATES.indexOf(r.status)>=0)line.appendChild(UI.btn('Undo this message','btn g-btn-sm',function(){undo([r.id]);}));
      row.appendChild(line);
    });
    var canUndo=(op.results||[]).some(function(r){return UNDOABLE_STATES.indexOf(r.status)>=0;});
    // v1.1.42 (D169): an agent may move mail to Trash by itself when CJ turned that switch on; Gmail empties Trash after 30 days
    if((op.results||[]).some(function(r){return r.action==='trash';}))row.appendChild(el('p','muted','Moved to Gmail Trash, not deleted. Gmail empties Trash after 30 days, so Undo works for 30 days.'));
    if(canUndo&&gmailUndoEnabled)row.appendChild(UI.btn('Undo the whole batch','btn g-btn-sm',function(){undo(null);}));
    // v1.1.26 (D128): every batch one agent run made, newest first (each message back to its journaled labels)
    if(canUndo&&gmailUndoEnabled&&op.kind==='agent'&&typeof op.task_id==='number')row.appendChild(UI.btn('Undo this whole run','btn g-btn-sm',undoRun));
    function undoRun(){
      note.textContent='Undoing the run…';lockUndo(true);
      UI.write('/api/gmail',{action:'undo_run',account_id:account.id,agent:op.agent,task_id:op.task_id}).then(function(r){if(!r.ok){lockUndo(false);note.textContent=(r.data&&r.data.error)||'Undo failed; nothing else was changed.';return;}note.textContent='Run undone: '+((r.data.operations||[]).length)+' batch(es).';});
    }
    row.appendChild(note);
    box.appendChild(row);
  }

  function renderWatchRules(box){
    var UI=window.UI,card=el('details','settings-card');card.appendChild(el('summary','','Inbox-watcher rules (what counts as important mail)'));box.appendChild(card);
    api.get('/api/gmail/watch-rules').then(function(data){
      var rules=data&&data.rules;if(!rules){card.appendChild(el('p','g-muted','The rules are unavailable right now.'));return;}
      card.appendChild(el('p','g-muted','The inbox-watcher agent only notifies you about mail matching these rules, and only in Jarvis notifications and the PC tray. Urgency comes only from the Urgent boxes here, never from what an email says. In review mode it notifies nothing and lists in its report what it would have sent.'));
      var mode=el('select','g-input');[['review','Review mode: report only, no notifications'],['live','Live: send notifications']].forEach(function(x){var o=el('option','',x[1]);o.value=x[0];o.selected=rules.mode===x[0];mode.appendChild(o);});card.appendChild(UI.field('Mode',mode));
      function flags(label,r){var wrap=el('div','settings-card'),on=el('input'),urgent=el('input');on.type='checkbox';on.checked=!!r.enabled;urgent.type='checkbox';urgent.checked=!!r.urgent;wrap.appendChild(el('h4','',label));wrap.appendChild(UI.field('On',on));wrap.appendChild(UI.field('Urgent (notify during quiet hours, remind every 15 minutes up to 8 times)',urgent));card.appendChild(wrap);return {wrap:wrap,on:on,urgent:urgent};}
      var vip=flags('VIP senders',rules.vip),vipList=el('textarea','g-input');vipList.rows=4;vipList.value=(rules.vip.senders||[]).join('\n');vipList.setAttribute('aria-label','VIP senders, one address or @domain per line');vip.wrap.appendChild(UI.field('One address or @domain per line',vipList));
      var thread=flags('Replies in threads you wrote in',rules.cj_thread),invite=flags('Calendar invites',rules.calendar_invite),groups={};
      [['bills','Bills'],['security','Security'],['account','Account'],['deadlines','Deadlines']].forEach(function(g){var f=flags('Keywords · '+g[1],rules.keywords[g[0]]),words=el('textarea','g-input');words.rows=2;words.value=(rules.keywords[g[0]].words||[]).join(', ');words.setAttribute('aria-label',g[1]+' keywords, comma separated');f.wrap.appendChild(UI.field('Words or phrases, comma separated',words));f.words=words;groups[g[0]]=f;});
      var note=el('p','g-muted','');
      card.appendChild(UI.btn('Save inbox-watcher rules','btn',function(){
        var kw={};Object.keys(groups).forEach(function(k){var f=groups[k];kw[k]={enabled:f.on.checked,urgent:f.urgent.checked,words:f.words.value.split(',').map(function(w){return w.trim();}).filter(Boolean)};});
        var values={mode:mode.value,vip:{enabled:vip.on.checked,urgent:vip.urgent.checked,senders:vipList.value.split(/\s*\n\s*/).map(function(x){return x.trim();}).filter(Boolean)},cj_thread:{enabled:thread.on.checked,urgent:thread.urgent.checked},calendar_invite:{enabled:invite.on.checked,urgent:invite.urgent.checked},keywords:kw};
        UI.write('/api/gmail',{action:'watch_rules',values:values}).then(function(r){note.textContent=r.ok?'Saved.':((r.data&&r.data.error)||'Not saved.');});
      }));
      card.appendChild(note);
    }).catch(function(){card.appendChild(el('p','g-muted','The rules are unavailable right now.'));});
  }

  function renderProviderCredentials(box){
    var UI=window.UI,card=el('div','settings-card');card.appendChild(el('h3','','API Credentials'));card.appendChild(el('p','muted','Save credentials for future provider adapters. Existing secrets are never returned to this screen. Test checks that the saved value can be read from Windows Credential Manager; it does not make a provider API call.'));
    var list=el('div');card.appendChild(list);var provider=UI.input('',{maxlength:'64',placeholder:'Provider name'}),label=UI.input('',{maxlength:'80',placeholder:'Account label'}),secret=UI.input('',{type:'password',autocomplete:'new-password',maxlength:'2560'});
    card.appendChild(UI.field('Provider',provider));card.appendChild(UI.field('Account label',label));card.appendChild(UI.field('API key or token',secret));
    card.appendChild(UI.btn('Save credential','btn',function(){UI.write('/api/provider-credentials',{action:'save',values:{id:null,provider:provider.value,label:label.value,secret:secret.value}}).then(function(r){if(r.ok){secret.value='';load();}});}));
    function load(){api.get('/api/provider-credentials').then(function(data){UI.clear(list);if(data.reason){list.appendChild(el('p','muted',data.reason));return;}(data.credentials||[]).forEach(function(x){var item=el('div','settings-card');item.appendChild(el('p','',x.provider+' · '+x.label+' · '+(x.masked||'not configured')));item.appendChild(UI.btn('Replace','btn',function(){provider.value=x.provider;label.value=x.label;secret.value='';secret.focus();card.dataset.replaceId=x.id;}));item.appendChild(UI.btn('Test','btn',function(){UI.write('/api/provider-credentials',{action:'test',id:x.id});}));item.appendChild(UI.btn('Remove','btn',function(){UI.write('/api/provider-credentials',{action:'remove',id:x.id}).then(function(){load();});}));list.appendChild(item);});}).catch(function(){list.textContent='Windows Credential Manager could not be reached.';});}
    var save=card.querySelector('button');
    card.appendChild(UI.btn('Save replacement','btn',function(){var id=card.dataset.replaceId||null;UI.write('/api/provider-credentials',{action:'save',values:{id:id,provider:provider.value,label:label.value,secret:secret.value}}).then(function(r){if(r.ok){secret.value='';delete card.dataset.replaceId;load();}});}));
    load();box.appendChild(card);
  }

  function gmailReview(box){
    var UI=window.UI;if(!box||!UI)return;UI.clear(box);
    api.get('/api/gmail').then(function(data){
      if(!data.connected){box.appendChild(el('p','g-warning','Gmail status is unavailable. Try again from this local dashboard.'));return;}
      var accounts=(data.accounts||[]).filter(function(a){return a.status==='connected';});
      if(!accounts.length){box.appendChild(el('p','g-muted','No connected Gmail account is available for review. Connect Gmail in Settings → Accounts & Connectors.'));box.appendChild(UI.btn('Open connector settings','btn',function(){if(window.JarvisDrawer)window.JarvisDrawer('settings');var d=document.querySelector('details.fold[data-fold="set-connectors"]');if(d)d.open=true;}));return;}
      var choose=el('select','g-input');choose.setAttribute('aria-label','Gmail account for review');accounts.forEach(function(a,i){var o=el('option','',(a.label||'Gmail account '+(i+1))+' · connected');o.value=a.id;choose.appendChild(o);});box.appendChild(choose);
      var workspace=el('div','');box.appendChild(workspace);
      function show(){UI.clear(workspace);var account=accounts.find(function(a){return a.id===choose.value;})||accounts[0],msg=el('p','g-muted','Ready. Scan will read at most '+String(data.preferences&&data.preferences.scan_limit||10)+' messages.');workspace.appendChild(msg);workspace.appendChild(el('p','g-muted','Review classifications and confidence. Sender and subject appear only in this local review. Message bodies are not loaded. Scan is read-only; each proposed change needs its own preview and confirmation.'));renderTriage(workspace,account,msg);renderSenderRules(workspace,account);renderWatchRules(workspace);var waiting=el('div','');workspace.appendChild(waiting);api.get('/api/gmail/proposals?account_id='+encodeURIComponent(account.id)).then(function(w){if((w.proposals||[]).length)waiting.appendChild(el('h3','g-title','Waiting for your confirmation'));(w.proposals||[]).forEach(function(p){renderProposal(waiting,account,p,msg,'Proposed change');});}).catch(function(){waiting.appendChild(el('p','g-muted','Waiting proposals are temporarily unavailable.'));});var history=el('div','');workspace.appendChild(history);history.appendChild(el('h3','g-title','Changes made by agents and by you (newest first)'));api.get('/api/gmail/history?account_id='+encodeURIComponent(account.id)).then(function(h){if(!(h.operations||[]).length)history.appendChild(el('p','g-muted','No changes yet.'));(h.operations||[]).forEach(function(op){renderOperation(history,account,op);});}).catch(function(){history.appendChild(el('p','g-muted','Operation history is temporarily unavailable.'));});}
      choose.addEventListener('change',show);show();
    }).catch(function(){box.textContent='Gmail Review is unavailable. Retry from the dashboard; no message was changed.';});
  }
  function renderSenderRules(box,account){
    var UI=window.UI,rules=account.sender_rules||{allowlist:[],blocklist:[],never_spam:[]},card=el('section','settings-card');
    card.appendChild(el('h3','g-title','Sender rules (this account only)'));
    [['allowlist','Always keep'],['blocklist','Mark blocked (no action)'],['never_spam','Never classify as spam']].forEach(function(pair){var list=el('div','');list.appendChild(el('h4','',pair[1]));var values=rules[pair[0]]||[];if(!values.length)list.appendChild(el('p','g-muted','None'));values.forEach(function(address){var row=el('p','g-muted',address+' ');row.appendChild(UI.btn('Remove','btn g-btn-sm',function(){var next=JSON.parse(JSON.stringify(rules));next[pair[0]]=values.filter(function(x){return x!==address;});save(next);}));list.appendChild(row);});card.appendChild(list);});
    var address=UI.input('',{type:'email',maxlength:'254',placeholder:'sender@example.com'}),kind=el('select','g-input');[['allowlist','Always keep'],['blocklist','Mark blocked, no action'],['never_spam','Never spam']].forEach(function(x){var o=el('option','',x[1]);o.value=x[0];kind.appendChild(o);});card.appendChild(UI.field('Sender email',address));card.appendChild(UI.field('Rule',kind));card.appendChild(UI.btn('Save sender rule','btn',function(){var value=address.value.trim().toLowerCase();if(!value){address.focus();return;}var next=JSON.parse(JSON.stringify(rules));next[kind.value]=Array.from(new Set((next[kind.value]||[]).concat([value])));save(next);}));
    function save(next){UI.write('/api/gmail',{action:'sender_rules',account_id:account.id,values:next}).then(function(r){if(r.ok){account.sender_rules=next;UI.clear(card);renderSenderRules(box,account);}else UI.toast((r.data&&r.data.error)||'Sender rule was not saved.',true);});}
    box.appendChild(card);
  }
  function calendarPanel(box){
    var UI=window.UI;if(!box||!UI)return;UI.clear(box);
    api.get('/api/calendar').then(function(data){
      if(!data.connected){box.appendChild(el('p','g-warning','Calendar status is unavailable. Retry from the local dashboard.'));return;}
      if(data.reason&&data.state!=='current'&&data.state!=='empty'&&!(data.events||[]).length){
        box.appendChild(el('p','g-muted',data.reason));
        box.appendChild(UI.btn('Open connector settings','btn',function(){if(window.JarvisDrawer)window.JarvisDrawer('settings');var d=document.querySelector('details.fold[data-fold="set-connectors"]');if(d)d.open=true;}));return;
      }
      if(data.state==='consent_required'||data.state==='provider_pending'){
        box.appendChild(el('p','g-muted','Calendar requires its own Google consent. Open Settings, Accounts & Connectors, and press Connect Calendar.'));
        box.appendChild(UI.btn('Open connector settings','btn',function(){if(window.JarvisDrawer)window.JarvisDrawer('settings');var d=document.querySelector('details.fold[data-fold="set-connectors"]');if(d)d.open=true;}));return;
      }
      var events=data.events||[];if(!events.length)box.appendChild(el('p','g-muted','No events in the selected seven-day window. Calendar: '+humanState(data.state)+'.'));
      events.slice(0,50).forEach(function(event){var row=el('article','settings-card');row.appendChild(el('h3','',event.title));row.appendChild(el('p','g-muted',event.start+' – '+event.end+' · '+event.timezone));row.appendChild(el('p','g-muted','Source: '+humanState(event.source)+' · '+humanState(event.state)+(event.conflict?' · overlaps another event':'')));row.appendChild(el('button','g-btn g-btn-sm','Open event'));row.lastChild.disabled=true;box.appendChild(row);});
      var form=el('details','settings-card');form.appendChild(el('summary','','Propose a Calendar event'));var title=UI.input('',{maxlength:'200'}),start=UI.input('',{type:'datetime-local'}),end=UI.input('',{type:'datetime-local'}),zone=UI.input(Intl.DateTimeFormat().resolvedOptions().timeZone||'UTC',{maxlength:'64'}),location=UI.input('',{maxlength:'500'}),guests=UI.input('',{maxlength:'1200'}),description=el('textarea','g-input'),reminder=UI.input('10',{type:'number',min:'0',max:'10080'}),notify=el('input');description.maxLength=4000;notify.type='checkbox';notify.checked=false;
      form.appendChild(UI.field('Title',title));form.appendChild(UI.field('Start (local time)',start));form.appendChild(UI.field('End (local time)',end));form.appendChild(UI.field('Timezone',zone));form.appendChild(UI.field('Location',location));form.appendChild(UI.field('Guest emails (comma separated)',guests));form.appendChild(UI.field('Description',description));form.appendChild(UI.field('Reminder minutes before',reminder));form.appendChild(UI.field('Google may notify guests',notify));
      form.appendChild(UI.btn('Preview event','btn',function(){var a=new Date(start.value),b=new Date(end.value);if(!title.value.trim()||isNaN(a)||isNaN(b)){UI.toast('Enter an event title and valid start and end.',true);return;}var event={title:title.value,start:a.toISOString(),end:b.toISOString(),timezone:zone.value,location:location.value,guests:guests.value.split(',').map(function(x){return x.trim();}).filter(Boolean),description:description.value,reminders:[Number(reminder.value)],notify_guests:notify.checked};UI.write('/api/calendar',{action:'preview',operation:'create',event:event}).then(function(r){if(r.ok)calendarProposal(box,r.data.proposal);else UI.toast((r.data&&r.data.error)||'Calendar preview is unavailable.',true);});}));box.appendChild(form);
    }).catch(function(){box.textContent='Calendar is unavailable. No event was changed.';});
  }
  function calendarProposal(box,p){
    var UI=window.UI,preview=el('section','settings-card');preview.appendChild(el('h3','g-title','Exact Calendar preview'));
    [['Account',p.account],['Calendar',p.calendar],['Title',p.event.title],['Time',p.event.start+' – '+p.event.end+' ('+p.event.timezone+')'],['Location',p.event.location||'None'],['Guests',(p.event.guests||[]).join(', ')||'None'],['Description',p.event.description||'None'],['Reminders',(p.event.reminders||[]).join(', ')+' minutes'],['Google will notify guests',p.notify_guests?'Yes':'No']].forEach(function(pair){preview.appendChild(el('p','g-muted',pair[0]+': '+pair[1]));});
    preview.appendChild(UI.btn('Confirm this Calendar event','btn',function(){UI.confirm({title:'Create this exact event?',text:'Account: '+p.account+' → '+p.calendar+'. Google guest notifications: '+(p.notify_guests?'Yes':'No')+'.',ok:'Create event'}).then(function(yes){if(!yes)return;UI.write('/api/calendar',{action:'confirm',proposal_id:p.id,digest:p.digest}).then(function(r){if(r.ok){preview.appendChild(el('p','g-muted','Event created.'));preview.appendChild(UI.btn('Undo event','btn g-btn-sm',function(){UI.write('/api/calendar',{action:'undo'}).then(function(){calendarPanel(box);});}));}else UI.toast((r.data&&r.data.error)||'Calendar confirmation failed.',true);});});}));box.appendChild(preview);  /* v1.1.28: UI.confirm (X/Esc/outside = cancel), not window.confirm */
  }
  document.addEventListener('jarvis:drawer',function(e){if(e.detail==='calendar')calendarPanel(document.getElementById('calendar-panel'));});
  window.JarvisGmailReviewPanel=function(container){gmailReview(container||document.getElementById('gmail-review-panel'));};
  document.addEventListener('jarvis:drawer',function(e){if(e.detail==='gmail')gmailReview(document.getElementById('gmail-review-panel'));});
  window.JarvisConnectionsPanel = function (container) { connections(container); };
  function privateAccess(targetBox){
    var parent=targetBox||document.getElementById('connections-settings'),UI=window.UI;if(!parent||!UI)return;
    api.get('/api/private-access').then(function(data){
      if(data.release_disabled)return;
      var old=parent.querySelector('#private-access-settings');if(old)old.remove();
      var box=el('section');box.id='private-access-settings';parent.appendChild(box);
      box.appendChild(el('h3','','Private phone access'));
      box.appendChild(el('p','muted',data.status));  // v1.1.42 design review L5: a plain sentence, shown as written
      box.appendChild(el('p','muted','In Tailscale, Serve must point at the port below. From the phone: Stop, Undo, chat and turning things off work at once (an area or a new freedom, an agent\'s pause, kill switch or tool, a task, the mail-rules switch, the prospecting team); turning off "Auto-send to me" and anything else asks for your Jarvis password. Sign-in settings, keys, backups, programs, folders and account connections stay at this PC. Phone sessions last 12 hours. Saving signs every phone out at once.'));
      if(data.listener)box.appendChild(el('p','muted',data.listener.error||(data.listener.running?'Phone access is listening on this PC, port '+data.listener.port+'.':'Phone access is stopped.')));
      var enabled=el('input');enabled.type='checkbox';enabled.checked=data.enabled;
      var origin=UI.input(data.origin),port=UI.input(String(data.port)),password=UI.input('');port.type='number';password.type='password';password.autocomplete='new-password';password.minLength=16;password.maxLength=128;
      box.appendChild(UI.field('Turn on phone access',enabled));box.appendChild(UI.field('Your Tailscale address (starts with https, ends in .ts.net)',origin));box.appendChild(UI.field('Port for phone access (not the dashboard\'s port)',port));box.appendChild(UI.field(data.password_configured?'New Jarvis password (leave blank to keep the current one; saving signs every phone out)':'Set your Jarvis password (at least 16 characters)',password));
      box.appendChild(UI.btn('Save private access settings','btn',function(){UI.write('/api/private-access',{action:'save',values:{enabled:enabled.checked,origin:origin.value,port:Number(port.value),password:password.value,revision:data.revision}}).then(function(){privateAccess(parent);});}));
      if(location.protocol==='https:' && location.hostname.endsWith('.ts.net'))box.appendChild(UI.btn('Sign out','btn',function(){UI.write('/logout',{}).then(function(){location.assign('/login');});}));
    });
  }
  document.addEventListener("jarvis:drawer", function (e) {
    if (e.detail === "settings" && target){render(target);connections();}
  });
})();
