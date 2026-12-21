(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var actions = { low_disk: "suggest_file_review", receipt_email: "propose_receipt_task", reply_needed_email: "propose_followup_task", upcoming_meeting: "suggest_prep_reminder", overdue_task: "escalate_local_reminder", connector_failed: "notify_connector", backup_overdue: "notify_backup", new_inbox_file: "suggest_organize_file", morning_evening: "generate_local_brief" };
  var triggers = { low_disk: "Storage is running low", receipt_email: "A receipt arrives", reply_needed_email: "An email may need a reply", upcoming_meeting: "A meeting is coming up", overdue_task: "A task is overdue", connector_failed: "An account connection fails", backup_overdue: "A backup is overdue", new_inbox_file: "A new file reaches the inbox", morning_evening: "Morning or evening check-in" };
  var suggestions = { suggest_file_review: "Suggest a file review", propose_receipt_task: "Suggest a receipt task", propose_followup_task: "Suggest a follow-up task", suggest_prep_reminder: "Suggest meeting preparation", escalate_local_reminder: "Show a local reminder", notify_connector: "Show an account warning", notify_backup: "Show a backup warning", suggest_organize_file: "Suggest organizing the file", generate_local_brief: "Prepare a local brief" };
  var states = { queued: "Waiting to run", running: "Running", completed: "Completed", done: "Completed", failed: "Could not run", skipped: "Skipped" };
  var triggerHelp = { low_disk: "Jarvis suggests a file review when storage runs low.", receipt_email: "Jarvis can suggest a task when a receipt is noticed.", reply_needed_email: "Jarvis can suggest a follow-up task for an email that needs attention.", upcoming_meeting: "Jarvis can suggest preparation before a meeting.", overdue_task: "Jarvis shows a local reminder for overdue work.", connector_failed: "Jarvis shows a warning when an account connection fails.", backup_overdue: "Jarvis shows a warning when a backup is overdue.", new_inbox_file: "Jarvis can suggest organizing a new inbox file.", morning_evening: "Jarvis can prepare a local brief at check-in time." };
  function word(value, map) { return map[value] || String(value || "Unknown").replace(/_/g, " "); }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function post(body) { return window.JarvisApi.post("/api/automations", body); }
  function load() {
    return window.JarvisApi.get("/api/automations").then(function (data) {
      if (data.error) { $("automation-state").textContent = data.error; return; }
      var select = $("automation-trigger"); select.textContent = "";
      (data.triggers || []).forEach(function (trigger) { var option = el("option", "", word(trigger, triggers)); option.value = trigger; select.appendChild(option); });
      $("automation-trigger-help").textContent = triggerHelp[select.value] || "Choose when Jarvis should make a suggestion.";
      var box = $("automation-recipes"); box.textContent = "";
      (data.recipes || []).forEach(function (recipe) {
        var row = el("article", "settings-card");
        row.appendChild(el("h3", "", recipe.name));
        row.appendChild(el("p", "", "When: " + word(recipe.trigger, triggers) + " · Jarvis will: " + word(recipe.action, suggestions)));
        row.appendChild(el("p", "g-muted", (recipe.enabled ? "On" : "Off until you enable it") + " · " + (recipe.next_run || "No run scheduled")));
        if (recipe.last_result) row.appendChild(el("p", "", "Last run: " + word(recipe.last_result.state, states) + " · " + recipe.last_result.detail + " · " + recipe.last_result.created_at));
        var toggle = el("button", "g-btn g-btn-sm", recipe.enabled ? "Pause" : "Enable"); toggle.type = "button";
        toggle.onclick = function () { post({ action: "enable", id: recipe.id, enabled: !recipe.enabled }).then(load); };
        var dry = el("button", "g-btn g-btn-sm", "Try with a sample"); dry.type = "button";
        dry.onclick = function () { post({ action: "dry_run", id: recipe.id, fixture: "Disposable local fixture event" }).then(function (result) {
          var message = result.ok ? "Sample result: " + word(result.data.result.suggested_action, suggestions) + ". No action was taken."
            : (result.data.error || "The sample could not run. Try again after checking the connection.");
          load().then(function () { $("automation-state").textContent = message; });
        }); };
        row.appendChild(toggle); row.appendChild(dry); box.appendChild(row);
      });
      var history = $("automation-history"); history.textContent = "";
      (data.history || []).forEach(function (entry) { history.appendChild(el("p", "g-muted", word(entry.state, states) + " · " + entry.detail + " · " + entry.created_at)); });
      $("automation-state").textContent = (data.recipes || []).length + " recipes. New recipes stay off until you review and enable them.";
    }).catch(function () { $("automation-state").textContent = "Recipes are unavailable while the local server is offline."; });
  }
  $("automation-trigger").addEventListener("change", function () {
    var trigger = $("automation-trigger").value;
    $("automation-name").value = word(trigger, triggers);
    $("automation-name").dataset.action = actions[trigger] || "";
    $("automation-trigger-help").textContent = triggerHelp[trigger] || "Choose when Jarvis should make a suggestion.";
  });
  $("automation-add-form").addEventListener("submit", function (event) {
    event.preventDefault(); var trigger = $("automation-trigger").value;
    post({ action: "add", name: $("automation-name").value, trigger: trigger, suggested_action: actions[trigger] }).then(function (result) {
      $("automation-state").textContent = result.ok ? "Recipe saved off. Review it before enabling." : (result.data.error || "Recipe could not be saved."); load();
    });
  });
  document.addEventListener("jarvis:drawer", function (event) { if (event.detail === "automation") load(); });
})();
