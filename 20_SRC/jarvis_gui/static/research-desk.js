(function () {
  "use strict";
  var api = window.JarvisApi, UI = window.UI;
  if (!api || !UI) return;
  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) { var node = document.createElement(tag); if (cls) node.className = cls; if (text != null) node.textContent = text; return node; }
  function status(text) { $("research-status").textContent = text; }
  function link(url, label) { var node = el("a", "", label); node.href = url; node.target = "_blank"; node.rel = "noopener noreferrer"; return node; }
  function post(action, values) { return api.post("/api/research", { action: action, values: values }).then(function (reply) {
    if (!reply.ok) { status((reply.data && reply.data.error) || "Research is unavailable. Check your search provider and try again."); return null; }
    return reply.data;
  }).catch(function () { status("The local server did not answer. No research was saved."); return null; }); }
  // D100r1: what CJ types here is sent as typed (an accidental secret is refused by the server).
  function renderSources(box, rows) {
    UI.clear(box);
    if (!rows.length) { box.appendChild(el("p", "g-muted", "No public results were returned. Try a more specific question.")); return; }
    rows.forEach(function (item) {
      var card = el("article", "settings-card");
      card.appendChild(link(item.url, item.title));
      card.appendChild(el("p", "g-muted", item.snippet || "Open the source to read its claim."));
      card.appendChild(el("p", "why", "Public web content · untrusted information"));
      box.appendChild(card);
    });
  }
  // v1.1.29 (D140): Quick / Deep cited research. Every web-derived string is set as text, never as markup.
  var PHASES = { planning: "planning the searches", searching: "searching", reading: "reading pages", writing: "writing the answer",
    checking: "checking each claim against its quote", "sub-agent": "a sub-agent is researching one part" };
  var STATES = { done: "Done", no_answer: "No answer: the AI did not reply usably", no_sources: "No page could be read",
    no_supported_claims: "No claim passed the citation checks" };
  var WHY = { quote_not_on_page: "quote not found on the page", unknown_excerpt: "cites an excerpt that was not given",
    quote_too_short: "quote too short to check", quote_too_long: "quote too long", no_source: "no source named", no_quote: "no quote",
    // v1.1.29 fix round (D141 item 2): the local support check (cited_research.WHY_TEXT has the same words)
    quote_does_not_support_claim: "quote does not support claim", support_not_checked: "support could not be checked" };
  var pollTimer = null;
  function modeName(mode) { return mode === "deep" ? "Deep" : "Quick"; }
  function runLine(run) {
    if (run.state === "queued") return "Waiting to start";
    if (run.state === "running") {
      var p = run.progress || {}, caps = p.caps || {};
      return "Running: " + (PHASES[p.phase] || "starting") + (p.caps ? " · searches " + p.searches + " of " + caps.searches +
        " · pages " + p.fetches + " of " + caps.fetches + " · AI calls " + p.ai_calls + " of " + caps.ai_calls : "");
    }
    var words = { done: "Finished", cancelled: "Cancelled", dropped: "Stopped (Jarvis or the agent was paused)",
      failed: "Stopped", refused: "Not run" }[run.state] || run.state;
    return words + (run.why && run.state !== "done" ? " (" + run.why + ")" : "") + (run.report_id ? " · the report is under Saved reports" : "");
  }
  function renderRuns(runs) {
    var box = $("research-runs"); UI.clear(box); var active = false;
    (runs || []).slice(0, 5).forEach(function (run) {
      var card = el("article", "settings-card research-run");
      card.appendChild(el("h4", "", modeName(run.mode) + " research: " + run.question));
      card.appendChild(el("p", "g-muted", runLine(run)));
      if (run.state === "queued" || run.state === "running") {
        active = true;
        var stop = el("button", "g-btn", "Cancel"); stop.type = "button";
        stop.addEventListener("click", function () { stop.disabled = true; post("cancel", { task_id: run.id }).then(function (result) {
          if (result) { status("Research cancelled. Nothing more will be searched or read."); load(); } else stop.disabled = false; }); });
        card.appendChild(stop);
      }
      box.appendChild(card);
    });
    return active;
  }
  function schedule(active) {
    if (pollTimer) { clearTimeout(pollTimer); pollTimer = null; }
    var group = document.querySelector('.drawer-group[data-group="research"]');
    if (active && group && !group.hidden) pollTimer = setTimeout(load, 2000);
  }
  function start(mode) {
    var question = $("research-question").value.trim();
    if (!question) { status("Type a public question first."); return; }
    status(modeName(mode) + " research is starting…");
    post("start", { question: question, mode: mode }).then(function (result) {
      if (result) { status(modeName(mode) + " research started. Progress shows below; the report appears under Saved reports."); load(); }
    });
  }
  // D159: the date the page gives itself; nothing for a report saved before dates were kept
  function dateLabel(c) {
    if (!("published" in c) && !("updated" in c)) return "";
    var parts = []; if (c.published) parts.push("published " + c.published); if (c.updated) parts.push("updated " + c.updated);
    return " · " + (parts.join(", ") || "no date given");
  }
  function renderCited(box, report, where) {  // where: a prefix, so the chat's copy has its own link targets
    var anchor = (where || "") + "cite-" + report.id + "-";
    var card = el("article", "settings-card research-cited");
    card.appendChild(el("h3", "", report.question));
    card.appendChild(el("p", "g-muted", modeName(report.mode) + " research · " + report.generated_at + " · " + (STATES[report.state] || report.state)));
    var who = (report.answered_by || []).map(function (a) { return a.provider + " (" + a.model + ")"; }).join(", ") || "no AI answer";
    card.appendChild(el("p", "why", "Answered by: " + who));
    var checker = (report.checked_by || []).map(function (a) { return a.provider + " (" + a.model + ")"; }).join(", ");
    if (checker) card.appendChild(el("p", "why", "Support checked by: " + checker));
    card.appendChild(el("p", "why", report.confidence));
    if ((report.conflicts || []).length) card.appendChild(el("p", "why", report.conflicting_evidence));
    (report.date_warnings || []).forEach(function (w) { card.appendChild(el("p", "research-unchecked", "Warning: " + w.text)); });
    var any = false;
    (report.sections || []).forEach(function (section) {
      // v1.1.35 (D152 item 1): a section a sub-agent researched names it
      if (report.mode === "deep") card.appendChild(el("h4", "", section.heading + (section.by ? " (by sub-agent " + section.by + ")" : "")));
      var para = el("p", "research-answer");
      (section.claims || []).forEach(function (claim) {
        any = true;
        para.appendChild(document.createTextNode(claim.text + " "));
        var ref = el("a", "research-cite", "[" + claim.citation + "]"); ref.href = "#" + anchor + claim.citation;
        para.appendChild(ref);
        // v1.1.35 (D152 item 3): the support check never reached this claim: shown, marked, not counted as verified
        if (claim.unchecked) para.appendChild(el("span", "research-unchecked", " (unchecked: support could not be checked)"));
        para.appendChild(document.createTextNode(" "));
      });
      if (!(section.claims || []).length && section.note) para.textContent = section.note;
      card.appendChild(para);
    });
    if (!any) card.appendChild(el("p", "", report.conclusion));
    card.appendChild(el("h4", "", report.checked_by ? "Citations (each quote was found on its page and checked to support its claim)"
      : "Citations (each quote was found on its page)"));
    var list = el("ol", "research-citations");
    (report.citations || []).forEach(function (cite) {
      var item = el("li"); item.id = anchor + cite.n;
      item.appendChild(el("span", "research-quote", "[" + cite.n + "] “" + cite.quote + "” — " + (cite.verified === false ? "(unchecked) " : "")));
      item.appendChild(link(cite.url, cite.title)); item.appendChild(document.createTextNode(dateLabel(cite))); list.appendChild(item);
    });
    card.appendChild(list);
    var pages = el("details", "research-sources"); pages.appendChild(el("summary", "", "Pages read in this run (" + (report.sources || []).length + ")"));
    (report.sources || []).forEach(function (source) {
      var row = el("p", "g-muted"); row.appendChild(document.createTextNode(source.n + ". "));
      row.appendChild(link(source.url, source.title));
      row.appendChild(document.createTextNode(" · " + (source.state === "ok" ? "fetched " + source.fetched_at + " in " + source.fetch_ms + " ms"
        : source.state + " (" + source.fetched_at + ")")));
      pages.appendChild(row);
    });
    card.appendChild(pages);
    if ((report.unsupported || []).length) {
      var bad = el("details", "research-unsupported");
      bad.appendChild(el("summary", "", "Unsupported claims removed from the answer (" + report.unsupported.length + ")"));
      report.unsupported.forEach(function (claim) { bad.appendChild(el("p", "g-muted", claim.text + " — " + (WHY[claim.why] || claim.why) +
        (claim.quote ? " (the AI's quote: “" + claim.quote + "”)" : ""))); });
      card.appendChild(bad);
    }
    (report.children || []).forEach(function (kid) {  // v1.1.35 (D152 item 1): who researched which part, on what budget
      var ku = kid.used || {}, kc = kid.caps || {};
      card.appendChild(el("p", "why", "Sub-agent " + kid.agent + " (child of " + kid.parent + ") researched “" + kid.heading + "”: " +
        (kid.ok ? "done" : "stopped (" + kid.why + ")") + " · searches " + ku.searches + " of " + kc.searches + ", pages " + ku.fetches +
        " of " + kc.fetches + ", AI calls " + ku.ai_calls + " of " + kc.ai_calls + " (counted in this run's budget) · grants: " +
        (kid.grants || []).map(function (g) { return g.tool + " " + g.per_hour + "/h"; }).join(", ")));
    });
    var used = report.used || {}, caps = report.caps || {};
    card.appendChild(el("p", "why", "Used: searches " + used.searches + " of " + caps.searches + ", pages " + used.fetches + " of " + caps.fetches +
      ", AI calls " + used.ai_calls + " of " + caps.ai_calls + ((report.stopped_at || []).length ? "; stopped at the cap for " + report.stopped_at.join(", ") : "") + "."));
    box.appendChild(card);
  }
  window.JarvisResearch = { renderCited: renderCited };  // D159: the chat shows the same checked report
  function renderReport(box, report) {
    if (report.kind === "cited") { renderCited(box, report); return; }
    var card = el("article", "settings-card");
    card.appendChild(el("h3", "", report.question));
    card.appendChild(el("p", "g-muted", "Generated " + report.generated_at + " · " + report.search_provider));
    (report.sourced_facts || []).forEach(function (fact) {
      var paragraph = el("p", "", fact.claim + " — "); paragraph.appendChild(link(fact.source, "Source")); card.appendChild(paragraph);
    });
    card.appendChild(el("p", "why", "Inference: " + report.model_inference));
    card.appendChild(el("p", "why", "Conflicting evidence: " + report.conflicting_evidence));
    card.appendChild(el("p", "why", "Confidence: " + report.confidence));
    card.appendChild(el("p", "", report.conclusion));
    (report.suggested_next_actions || []).forEach(function (suggestion) { card.appendChild(el("p", "g-muted", "Suggested next action: " + suggestion)); });
    box.appendChild(card);
  }
  function builtin(state, current) {
    var box = $("research-builtin");
    if (!box) { box = el("div", "settings-card"); box.id = "research-builtin"; $("research-endpoint").parentNode.insertBefore(box, $("research-endpoint").parentNode.querySelector("label")); }
    UI.clear(box);
    if (!state) return;
    var words = { running: "running", starting: "starting", stopped: "stopped", degraded: "not working", not_installed: "not installed" };
    box.appendChild(el("h4", "", "Jarvis's built-in search (SearXNG " + state.commit + ", " + state.license + ")"));
    box.appendChild(el("p", "g-muted", "State: " + (words[state.state] || state.state) + " on " + state.endpoint + (state.reason ? ". " + state.reason : ".")));
    if (state.installed && current !== state.endpoint) {
      box.appendChild(UI.btn("Use the built-in search", "g-btn", function () { post("use_builtin", {}).then(function (result) { if (result) load(); }); }));
    } else if (current === state.endpoint) {
      box.appendChild(el("p", "g-muted", "Research Desk and research agents use the built-in search."));
    }
  }
  function load() {
    return api.get("/api/research").then(function (data) {
      if (!data.connected) { status("Research Desk is unavailable because the local engine is disconnected."); return; }
      var configured = data.settings && data.settings.state === "ready";
      status(configured ? "SearXNG is configured. Search public pages or save a cited report." : "Search is not configured. Add a public SearXNG address under Advanced settings. Saved reports remain available.");
      $("research-endpoint").value = data.settings.endpoint || "";
      builtin(data.builtin, data.settings.endpoint || "");
      var reports = $("research-reports"); UI.clear(reports);
      (data.reports || []).forEach(function (report) { renderReport(reports, report); });
      if (!(data.reports || []).length) reports.appendChild(el("p", "g-muted", "No reports saved yet."));
      var watches = $("research-watchlists"); UI.clear(watches);
      (data.watchlists || []).forEach(function (watch) {
        var card = el("article", "settings-card"); card.appendChild(el("h4", "", watch.topic));
        card.appendChild(el("p", "g-muted", "Exact public query: " + watch.query_preview));
        card.appendChild(el("p", "why", watch.cadence + " · " + (watch.enabled ? "On" : "Off") + (watch.next_due ? " · Next check " + watch.next_due : "")));
        var button = el("button", "g-btn", watch.enabled ? "Turn off" : "Enable watchlist"); button.type = "button";
        button.addEventListener("click", function () { post("set_watchlist", { id: watch.id, enabled: !watch.enabled }).then(function (result) { if (result) load(); }); });
        card.appendChild(button); watches.appendChild(card);
      });
      if (!(data.watchlists || []).length) watches.appendChild(el("p", "g-muted", "No watchlists yet. They stay off when created."));
      var modes = data.modes || {};
      if (modes.quick && modes.deep) {
        $("research-modes").textContent = "Quick research: up to " + modes.quick.searches + " searches and " + modes.quick.fetches +
          " pages, a short answer. Deep research: up to " + modes.deep.searches + " searches and " + modes.deep.fetches +
          " pages, a report in sections. Every claim quotes its page, and code checks each quote on that page.";
      }
      schedule(renderRuns(data.cited));
    }).catch(function () { status("Research Desk is unavailable while the local server is offline."); });
  }
  $("research-quick").addEventListener("click", function () { start("quick"); });
  $("research-deep").addEventListener("click", function () { start("deep"); });
  $("research-form").addEventListener("submit", function (event) {
    event.preventDefault(); status("Searching public sources…");
    post("search", { question: $("research-question").value, count: 8 }).then(function (result) {
      if (result) { renderSources($("research-results"), result.results || []); status("Search complete. Review each source before relying on its claims."); }
    });
  });
  $("research-report").addEventListener("click", function () {
    status("Saving search notes…"); post("report", { question: $("research-question").value }).then(function (result) {
      if (result) { UI.clear($("research-results")); renderReport($("research-results"), result.report); status("Search notes saved locally (no AI, no page read). Source excerpts are untrusted information."); load(); }
    });
  });
  $("research-fetch-form").addEventListener("submit", function (event) {
    event.preventDefault(); status("Reading the public page…");
    post("fetch", { url: $("research-fetch-url").value.trim() }).then(function (page) {
      if (!page) return;
      var box = $("research-fetch-result"); UI.clear(box);
      var card = el("article", "settings-card");
      card.appendChild(link(page.url, "Open original page"));
      card.appendChild(el("p", "why", "Untrusted public web text · read only"));
      card.appendChild(el("p", "g-muted", page.text || "This page contained no readable text."));
      box.appendChild(card); status("Page text is ready. Check the original before relying on a claim.");
    });
  });
  $("research-endpoint-save").addEventListener("click", function () { post("configure", { endpoint: $("research-endpoint").value.trim() }).then(function (result) { if (result) load(); }); });
  $("research-watch-form").addEventListener("submit", function (event) {
    event.preventDefault(); post("add_watchlist", { topic: $("research-watch-topic").value, query: $("research-watch-query").value,
      cadence: $("research-watch-cadence").value }).then(function (result) { if (result) { status("Watchlist saved off. Enable it when ready."); load(); } });
  });
  document.addEventListener("jarvis:drawer", function (event) { if (event.detail === "research") load(); });
})();
