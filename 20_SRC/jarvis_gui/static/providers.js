// Settings → AI Brains & Providers. CJ adds hosted AI providers (Anthropic Claude, OpenAI, xAI,
// Gemini, OpenRouter, or a checked custom OpenAI-compatible endpoint), stores each key straight
// into Windows Credential Manager (never shown again), tests the connection, and assigns which
// brain answers each role. Saving a key never shares any content: each role says separately
// whether it may use a hosted provider for private work. Everything is one token-protected POST
// /api/providers; all text is textContent, never markup.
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
  var STATUS_WORDS = { setup_required: "Finish setup", provider_pending: "Waiting for setup",
    consent_required: "Connect your account", disabled: "Off", connected: "Connected",
    disconnected: "Disconnected", error: "Connection needs attention", active: "On" };

  function render(box) {
    api.get("/api/providers").then(function (d) { paint(box, d); })
      .catch(function () { box.textContent = ""; box.appendChild(el("p", "muted", "Couldn't reach the local server.")); });
  }

  function post(box, body, okText) {
    return window.UI.write("/api/providers", body, okText).then(function (r) { render(box); return r; });
  }

  function statusChip(row) {
    var cls = row.status === "connected" ? "status-active" : row.status === "error" ? "status-failed" : "status-paused";
    var chip = el("span", "status " + cls);
    chip.appendChild(el("span"));
    var word = STATUS_WORDS[row.status] || (window.JarvisSettingLabels ? window.JarvisSettingLabels.state(row.status) : "Status unavailable");
    if (row.cooldown) word += " · resting after repeated failures";
    chip.appendChild(document.createTextNode(word));
    return chip;
  }

  function keyField(box, row, card) {
    var UI = window.UI;
    var secret = UI.input("", { type: "password", autocomplete: "new-password", maxlength: "2048",
                                placeholder: row.vault === "saved" ? "New key (replaces the saved one)" : "API key" });
    var saveKey = UI.btn(row.vault === "saved" ? "Replace key" : "Save key", "g-btn-sm", function () {
      if (!secret.value) { UI.toast("Enter the key first.", true); return; }
      post(box, { action: "set_key", id: row.id, secret: secret.value }).then(function () { secret.value = ""; });
      secret.value = "";
    });
    var wrap = el("div", "g-row provider-key");
    wrap.appendChild(secret);
    wrap.appendChild(saveKey);
    card.appendChild(UI.field(row.vault === "saved" ? "API key (saved in Windows Credential Manager; never shown)"
                                                    : "API key (stored only in Windows Credential Manager)", wrap));
  }

  function providerCard(box, row, billing) {
    var UI = window.UI;
    var card = el("section", "settings-card provider-card");
    var head = el("div", "g-row provider-head");
    head.appendChild(el("h4", "", row.name));
    head.appendChild(statusChip(row));
    head.appendChild(el("span", "g-faint", row.local ? "local network" : "hosted"));
    card.appendChild(head);
    if (row.last_failure) card.appendChild(el("p", "why", row.last_failure));
    if (row.last_check && row.last_check.ok) {
      card.appendChild(el("p", "g-faint", "Last successful connection check: " + new Date(row.last_check.at * 1000).toLocaleString() + "."));
    }
    keyField(box, row, card);

    var model = UI.input(row.model || "", { maxlength: "128", placeholder: "model id" });
    if (row.models && row.models.length) {
      var sel = el("select", "g-select");
      sel.setAttribute("aria-label", "Model for " + row.name);
      var manual = el("option", "", "Typed below: " + (row.model || "none"));
      manual.value = "";
      sel.appendChild(manual);
      row.models.forEach(function (m) {
        var o = el("option", "", m);
        o.value = m;
        if (m === row.model) o.selected = true;
        sel.appendChild(o);
      });
      sel.addEventListener("change", function () { if (sel.value) { model.value = sel.value; } });
      card.appendChild(UI.field("Available models (from Test Connection)", sel));
    }
    card.appendChild(UI.field("Model", model));
    card.appendChild(el("p", "g-faint", "Endpoint: " + (row.base_url || "none set") +
                        " · used today: " + row.used_today + " of " + row.budget_day + " calls"));

    var advanced = el("details", "provider-advanced");
    advanced.appendChild(el("summary", "", "Advanced settings: limits and budget"));
    var timeout = UI.input(String(row.timeout_s), { type: "number", min: "5", max: "300" });
    var budget = UI.input(String(row.budget_day), { type: "number", min: "0", max: "5000" });
    var warn = UI.input(String(row.warn_at || 0), { type: "number", min: "0", max: "5000" });
    var maxTokens = UI.input(String(row.max_tokens), { type: "number", min: "256", max: "32768" });
    advanced.appendChild(UI.field("Request timeout (seconds)", timeout));
    advanced.appendChild(UI.field("Daily budget (calls; 0 disables)", budget));
    advanced.appendChild(UI.field("Warn when a day reaches (calls; 0 = no warning)", warn));
    advanced.appendChild(UI.field("Longest answer (tokens)", maxTokens));
    card.appendChild(advanced);

    var row1 = el("div", "g-row provider-actions");
    row1.appendChild(UI.btn("Save changes", "g-btn-sm", function () {
      post(box, { action: "save", values: { id: row.id, model: model.value.trim(), timeout_s: Number(timeout.value),
                                            budget_day: Number(budget.value), warn_at: Number(warn.value),
                                            max_tokens: Number(maxTokens.value) } });
    }));
    row1.appendChild(UI.btn("Test Connection", "g-btn-sm", function () {
      post(box, { action: "test", id: row.id });
    }));
    row1.appendChild(UI.btn(row.enabled ? "Disable" : "Enable", "g-btn-sm", function () {
      post(box, { action: "enable", id: row.id, on: !row.enabled });
    }));
    card.appendChild(row1);

    var row2 = el("div", "g-row provider-actions provider-danger");
    row2.appendChild(UI.btn("Remove provider", "g-btn-sm g-btn-ghost", function () {
      UI.confirm({ title: "Remove " + row.name + "?", text: "Its saved key is deleted from Windows Credential " +
                   "Manager and every role forgets it. Nothing else changes.", ok: "Remove it", danger: true })
        .then(function (y) { if (y) post(box, { action: "remove", id: row.id }); });
    }));
    if (row.docs) {
      var docs = el("a", "g-faint", "Documentation");
      docs.href = row.docs;
      docs.target = "_blank";
      docs.rel = "noopener noreferrer";
      row2.appendChild(docs);
    }
    card.appendChild(row2);
    card.appendChild(el("p", "g-faint", billing));
    return card;
  }

  function addForm(box, presets) {
    var UI = window.UI;
    var fold = el("details", "settings-card");
    fold.appendChild(el("summary", "", "Add a provider"));
    var sel = el("select", "g-select");
    sel.setAttribute("aria-label", "Provider type");
    Object.keys(presets).forEach(function (k) {
      var o = el("option", "", presets[k].label);
      o.value = k;
      sel.appendChild(o);
    });
    fold.appendChild(UI.field("Provider", sel));
    var providerHelp = el("p", "why", "Choose an AI service. Adding it does not enable it or share any information.");
    fold.appendChild(providerHelp);
    var base = UI.input("", { maxlength: "300", placeholder: "https://… (custom endpoints only)" });
    var baseField = UI.field("Base URL (custom endpoint only; https, or http on this PC or your LAN)", base);
    fold.appendChild(baseField);
    var ack = el("input");
    ack.type = "checkbox";
    var ackField = UI.field("I trust this internet endpoint with whatever these roles send it", ack);
    fold.appendChild(ackField);
    function sync() {
      var custom = sel.value === "custom";
      baseField.hidden = !custom;
      ackField.hidden = !custom;
      providerHelp.textContent = custom ? "A custom service may receive information from roles you later allow. Check its address and privacy terms before connecting."
        : "After adding this service, save its key, test the connection, then enable it for a role you choose.";
    }
    sel.addEventListener("change", sync);
    sync();
    fold.appendChild(UI.btn("Add provider", "g-btn-sm g-btn-primary", function () {
      var values = { id: null, preset: sel.value };
      if (sel.value === "custom") {
        values.base_url = base.value.trim();
        if (ack.checked) values.acknowledge_remote = true;
      }
      post(box, { action: "save", values: values });
    }));
    fold.appendChild(el("p", "g-faint", "After adding one: save its API key, press Test Connection, then Enable it and pick it for the roles below."));
    return fold;
  }

  function rolesCard(box, d) {
    var UI = window.UI;
    var card = el("section", "settings-card provider-roles");
    card.appendChild(el("h4", "", "Which brain answers each role"));
    card.appendChild(el("p", "g-muted", "Jarvis tries the first available choice, then the next one. Local AI (Ollama) stays the offline fallback. " +
      "“May use hosted AI for private work” is a separate choice per role: without it, only local AI and Claude " +
      "ever see private content, whatever keys exist."));
    // the built-in choices (Local AI, Claude CLI) come from the server, the same list set_role accepts
    var options = [["", "None"]].concat(d.builtin_choices || []).concat(
      (d.providers || []).map(function (p) { return [p.id, p.name]; }));
    Object.keys(d.role_labels).forEach(function (role) {
      var cfg = d.roles[role] || { chain: [], hosted_allowed: false };
      var wrap = el("div", "provider-role-row");
      wrap.appendChild(el("h5", "", d.role_labels[role]));
      var selects = [];
      ["Primary", "Fallback 1", "Fallback 2"].forEach(function (label, i) {
        var sel = el("select", "g-select");
        sel.setAttribute("aria-label", d.role_labels[role] + " " + label);
        options.forEach(function (pair) {
          var o = el("option", "", pair[1]);
          o.value = pair[0];
          if ((cfg.chain[i] || "") === pair[0]) o.selected = true;
          sel.appendChild(o);
        });
        selects.push(sel);
        wrap.appendChild(UI.field(label, sel));
        var help = el("p", "why", "None means Jarvis will not use a " + label.toLowerCase() + " choice for this work.");
        function explain() { help.textContent = sel.value ? (sel.value === "ollama" ? "This choice runs on this PC when local AI is available." :
            sel.value === "claude" ? "This choice runs the Claude command line on this PC, on your Claude subscription." : "This online service may receive requests allowed for this role.")
          : "None means Jarvis will not use a " + label.toLowerCase() + " choice for this work."; }
        sel.addEventListener("change", explain); explain(); wrap.appendChild(help);
      });
      var hosted = el("input");
      hosted.type = "checkbox";
      hosted.checked = !!cfg.hosted_allowed;
      wrap.appendChild(UI.field("May use hosted AI (other than Claude) for private work", hosted));
      wrap.appendChild(UI.btn("Save role", "g-btn-sm", function () {
        var chain = selects.map(function (s) { return s.value; }).filter(Boolean);
        post(box, { action: "set_role", role: role, values: { chain: chain, hosted_allowed: hosted.checked } });
      }));
      card.appendChild(wrap);
    });
    return card;
  }

  function paint(box, d) {
    box.textContent = "";
    if (!d.connected) {
      box.appendChild(el("p", "muted", "Jarvis's engine isn't connected to this page, so providers can't be shown or changed."));
      return;
    }
    box.appendChild(el("p", "g-muted", "Add an AI provider, save its API key (it goes only into Windows Credential " +
      "Manager and is never shown again), test it, enable it, then choose it for the roles below. " + d.billing_note));
    var master = el("div", "g-row provider-actions");
    var localOnly = window.UI.btn(d.local_only ? "Local-only mode is ON — turn it off" : "Local-only mode: off", "g-btn-sm", function () {
      post(box, { action: "local_only", on: !d.local_only });
    });
    var hosted = window.UI.btn(d.hosted_enabled ? "Hosted providers: enabled" : "Hosted providers are OFF — turn them on", "g-btn-sm", function () {
      post(box, { action: "hosted_enabled", on: !d.hosted_enabled });
    });
    master.appendChild(localOnly);
    master.appendChild(hosted);
    box.appendChild(master);
    if (d.local_only) box.appendChild(el("p", "why", "Local-only mode: every hosted provider is cut off; only local AI answers."));
    (d.providers || []).forEach(function (row) { box.appendChild(providerCard(box, row, d.billing_note)); });
    if (!(d.providers || []).length) box.appendChild(el("p", "g-muted", "No providers yet. Add Anthropic Claude below to make Claude a Jarvis brain."));
    box.appendChild(addForm(box, d.presets || {}));
    box.appendChild(rolesCard(box, d));
  }

  var target = document.getElementById("providers-settings");
  window.JarvisProvidersPanel = function (container) { render(container || target); };
  document.addEventListener("jarvis:drawer", function (e) {
    if (e.detail === "settings" && target) render(target);
  });
})();
