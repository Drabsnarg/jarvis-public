/* Jarvis AI calls panel (D10; D33 part 3). Vanilla JS, no library, read-only.
   Reads /api/calls every 30 s: the call log grouped by lane and AI service, today and all time
   (attempts, answers, failures, refusals, speed, tokens, cost). Real rows only; with none it says
   so. The log never holds a prompt or a reply, so none can be shown. Text via textContent only. */
(function () {
  "use strict";

  var REFRESH_MS = 30000;
  var st = { busy: false, data: null };

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }

  function table(rows) {
    var t = el("table", "calls-table");
    var head = el("tr");
    ["Lane", "AI service", "Tries", "Answered", "Failed", "Refused before trying", "Average time", "Tokens", "Cost"]
      .forEach(function (h) { head.appendChild(el("th", "", h)); });
    t.appendChild(head);
    rows.forEach(function (r) {
      var tr = el("tr");
      var refused = Object.keys(r.refused_by || {}).map(function (k) { return k.replace(/_/g, " ") + " " + r.refused_by[k]; })
        .join(", ");
      [r.lane, r.provider || "(none reached)", r.attempts || 0, r.ok || 0, r.failed || 0,
       (r.refusals || 0) + (refused ? " (" + refused + ")" : ""),
       r.avg_latency_ms === null || r.avg_latency_ms === undefined ? "-" : r.avg_latency_ms + " ms",
       (r.tokens_in || 0) + (r.tokens_out || 0), "$" + Number(r.cost_usd || 0).toFixed(4)]
        .forEach(function (v) { tr.appendChild(el("td", "", String(v))); });
      t.appendChild(tr);
    });
    return t;
  }

  // v1.1.35 (D152 item 2): the route-reason codes (trace.ROUTE_REASONS) in plain words; an unknown code shows as itself
  var REASON_TEXT = {
    privacy_email: "an email address in the text", privacy_phone: "a phone number in the text",
    privacy_card: "a card number in the text", privacy_ssn: "an SSN in the text", privacy_account: "an account number in the text",
    privacy_address: "a street address in the text", privacy_home_address: "a home address in the text",
    privacy_contact_name: "a saved contact's name in the text", privacy_personal_name: "a person's name with private words",
    privacy_personal_context: "personal words (first person + family, health or money)", privacy_not_text: "not text",
    secret: "a secret in the text", secret_local: "a secret in the text (kept on this PC)", mail_taint: "mail text",
    mail_not_allowed: "mail text may not go there", origin: "unknown author", permission: "permission check",
    public_web_mismatch: "web excerpts did not match", spend_limit: "spending limit", no_key: "no key saved",
    provider_cap: "its daily budget is used", local_busy: "the local model was busy", paused: "Jarvis paused",
    lane_cap: "Claude's daily cap is used", cap_full: "the daily cap is used", lane_off: "the lane is off",
    provider_off: "switched off", offline_only: "offline-only mode", local_off: "local AI is off",
    brain_mode: "the brain setting", brain_off: "the brain is off", data_class: "the data class",
    private_route: "private research route", provider_missing: "not set up", no_paid_fallback: "no paid fallback",
    config: "configuration", other: "other" };
  function reasonText(code) { return REASON_TEXT[code] || String(code || "").replace(/_/g, " "); }

  // v1.1.31 (D144 / D145): one row per recent call: the lane, who answered, the queue wait and the model time, and
  // every AI tried or skipped before it (labels and numbers only). v1.1.35: why the call left its first choice.
  function recentTable(rows) {
    var t = el("table", "calls-table");
    var head = el("tr");
    ["When", "Lane", "Answered by", "Waited", "Model time", "Fell back from", "Why it left"].forEach(function (h) { head.appendChild(el("th", "", h)); });
    t.appendChild(head);
    rows.forEach(function (r) {
      var tr = el("tr");
      var fb = (r.fallbacks || []).map(function (f) { return f.provider + " (" + (f.reason ? reasonText(f.reason) : String(f.outcome || "").replace(/_/g, " ")) + ")"; }).join(", ");
      var why = r.left ? r.left.provider + ": " + reasonText(r.left.reason) : "-";
      [String(r.at || "").replace("T", " ").slice(0, 19), r.lane,
       r.answered_by ? r.answered_by + (r.model ? " · " + r.model : "") : "no answer (" + String(r.outcome || "").replace(/_/g, " ") + ")",
       r.wait_ms === null || r.wait_ms === undefined ? "-" : r.wait_ms + " ms",
       r.model_ms === null || r.model_ms === undefined ? "-" : r.model_ms + " ms", fb || "-", why]
        .forEach(function (v) { tr.appendChild(el("td", "", String(v))); });
      t.appendChild(tr);
    });
    return t;
  }

  function render() {
    var box = $("calls");
    if (!box) return;
    box.textContent = "";
    box.hidden = false;
    var det = el("details", "calls-details");
    det.appendChild(el("summary", "jbox-title", "AI calls"));
    var d = st.data;
    if (!d || !d.connected) {
      det.appendChild(el("p", "muted", (d && d.reason) || "Jarvis's engine isn't connected to this page."));
    } else if (!d.all || !d.all.length) {
      det.appendChild(el("p", "muted", d.empty_text || "No AI calls yet. The meter reads zero."));
    } else {
      det.appendChild(el("p", "appr-label", "Today"));
      det.appendChild(d.today && d.today.length ? table(d.today) : el("p", "muted", "None today."));
      det.appendChild(el("p", "appr-label", "All time"));
      det.appendChild(table(d.all));
      if (d.recent && d.recent.length) {
        det.appendChild(el("p", "appr-label", "Recent AI calls"));
        det.appendChild(recentTable(d.recent));
      }
    }
    box.appendChild(det);
  }

  function load() {
    if (st.busy) return;
    st.busy = true;
    fetch("/api/calls", { cache: "no-store" })
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(function (d) { st.data = d; render(); })
      .catch(function () { st.data = null; render(); })
      .then(function () { st.busy = false; });
  }

  load();
  setInterval(load, REFRESH_MS);
})();
