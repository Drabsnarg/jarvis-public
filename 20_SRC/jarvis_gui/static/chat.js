// D48: Jarvis Chat, the main chat (its own side tab). CJ's message is saved by the dashboard and
// Jarvis's core answers it from Jarvis's own data, through the one AI wrapper (local first). While AI
// can't answer, a plain note says so above the box. A drafted agent or task shows as a card with one
// Confirm button (it asks first); nothing is made until then. The history stays in Jarvis's database
// and "Clear history" removes it (it asks first). Every write is one token-protected POST /api/chat.
// A109-01: a local answer streams: while one is waiting the page polls quickly and shows the text so
// far in a live bubble (answer text only; the server never sends the thinking there), with a Cancel
// button. The stored reply still arrives as one message. Kept thinking (only when CJ turned that on)
// shows folded under its reply, apart from the answer.
(function () {
  "use strict";
  var UI = window.UI, api = window.JarvisApi;
  function mount(box) {
  if (!UI || !api || !box) return function () {};
  var el = UI.el, st = { last: 0, waiting: 0, open: false, timer: null, busy: false };

  UI.clear(box);
  box.appendChild(UI.btn('Create an agent with guided questions','g-btn',function(){UI.write('/api/chat',{action:'send',text:'/agent new'}).then(reload);}));
  var note = el("p", "chat-note", "");
  note.hidden = true;
  var list = el("div", "chat-list");
  list.setAttribute("role", "log");
  list.setAttribute("aria-live", "polite");
  var thinking = el("div", "chat-thinking");
  var thinkingText = el("span", "g-faint", "Jarvis is working on it…");
  var stop = UI.btn("Cancel", "g-btn-sm g-btn-ghost chat-cancel", function () {
    if (!st.pendingId) return;
    stop.disabled = true;
    UI.write("/api/chat", { action: "cancel", id: st.pendingId }, "Stopping the answer.").then(function () { stop.disabled = false; poll(); });
  });
  thinking.appendChild(thinkingText);
  thinking.appendChild(stop);
  thinking.hidden = true;
  var live = el("div", "chat-msg chat-jarvis chat-live");
  var liveText = el("p", "chat-text", "");
  live.appendChild(liveText);
  live.appendChild(el("span", "chat-when", "Jarvis · writing…"));
  live.hidden = true;
  var input = UI.input("", { multiline: true, maxlength: "2000", placeholder: "Ask Jarvis about its health, alerts, approvals or agents" });
  input.className += " chat-input";
  input.setAttribute("aria-label", "Message to Jarvis");
  var send = UI.btn("Send", "g-btn-primary");
  var row = el("div", "g-row chat-compose");
  var brief = UI.btn("Daily brief", "g-btn-sm g-btn-ghost");
  brief.type = "button";
  brief.addEventListener("click", function () { input.value = "/brief"; submit(); });
  var more = UI.menu("More \u25be", [{ label: "Clear history", danger: true, run: clearAll }], "g-btn-sm g-btn-ghost");
  more.firstChild.setAttribute("aria-label", "More chat actions");
  row.appendChild(more);
  row.appendChild(brief);
  row.appendChild(send);
  box.appendChild(note);
  box.appendChild(list);
  box.appendChild(live);
  box.appendChild(thinking);
  box.appendChild(input);
  box.appendChild(row);

  function localWhen(ts) {  // the stored time is UTC; shown in this PC's own time
    var d = new Date(ts);
    if (isNaN(d.getTime())) return String(ts).replace("T", " ").slice(5, 16);
    return d.toLocaleDateString([], { month: "short", day: "numeric" }) + " " + d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }
  function bubble(m) {
    var b = el("div", "chat-msg " + (m.role === "user" ? "chat-me" : "chat-jarvis") + (m.state === "refused" ? " chat-off" : ""));
    b.setAttribute("data-id", String(m.id));
    b.appendChild(el("p", "chat-text", m.text));
    var who = m.role === "user" ? "You" : "Jarvis";
    var attr = m.role !== "user" && st.attr && st.attr[String(m.id)];
    if (attr && (attr.provider || attr.model)) who += " · " + (attr.provider || "") + (attr.model ? " (" + attr.model + ")" : "");
    b.appendChild(el("span", "chat-when", who + " · " + localWhen(m.ts)));
    var used = m.role !== "user" && st.memUsed && st.memUsed[String(m.id)];  // v1.1.38 (F2): fact ids only
    if (used && used.length) b.appendChild(el("span", "chat-memory g-faint", "Memory used: " + used.map(function (i) { return "#" + i; }).join(", ")));
    var found = m.role !== "user" && st.research && st.research[String(m.id)];  // D159: Research Desk's own checked report
    if (found && window.JarvisResearch) window.JarvisResearch.renderCited(b, found, "chat-");
    if (m.draft && m.draft_state) b.appendChild(draftCard(m));
    return b;
  }
  function draftCard(m) {
    var d = m.draft, c = el("div", "g-card chat-draft");
    if (d.no_card) return noCardDone(m, c);  // v1.1.42 (D169): made at once by CJ's switch, with Undo
    if (d.kind === "no_think") return noThinkCard(m, c);
    if (d.kind === "gmail_send") return gmailSendCard(m, c);
    if (d.kind === "gmail_actions") return gmailActionsCard(m, c);
    if (d.kind === "mail_rule" || d.kind === "mail_rescue") return mailTriageCard(m, c);  // D159
    if (d.kind === "calendar_op") return calendarOpCard(m, c);
    if (d.kind === "web_query") return webQueryCard(m, c);
    var isAgent = d.kind === "agent";
    c.appendChild(el("h4", "", isAgent ? "Draft: a new agent \"" + d.spec.name + "\"" : d.research ? "Checked web research" : "Draft: a task for " + d.agent));
    c.appendChild(el("p", "g-muted", isAgent ? (d.spec.purpose || "") : d.text));
    if (isAgent && d.spec.instructions) c.appendChild(el("p", "g-faint", d.spec.instructions.slice(0, 400)));
    if(isAgent){var config=el('details');config.appendChild(el('summary','','Review complete configuration'));config.appendChild(el('pre','',JSON.stringify(d.spec,null,2)));c.appendChild(config);}
    // v1.1.20 (row 28): the exact tools this agent gets when CJ confirms, from Jarvis, never from the model
    var tools = isAgent && Array.isArray(d.grants) ? d.grants : [];
    if (isAgent) c.appendChild(el("p", "g-muted", tools.length ? "Tools it gets when you confirm: " + tools.map(function (g) {
      var s = g.scope || {}, extra = s.follow_search_results ? " (pages its own search found)" : (s.ops ? " (" + s.ops.join(", ") + ")" : "");
      return g.tool + extra; }).join("; ") : "Tools it gets when you confirm: none (AI use only)."));
    if (m.draft_state !== "waiting") {
      c.appendChild(UI.chip({ done: "made", dismissed: "dismissed", refused: "not valid" }[m.draft_state] || m.draft_state));
      return c;
    }
    var r = el("div", "g-row");
    r.appendChild(UI.btn("Confirm", "g-btn-primary g-btn-sm", function () {
      UI.confirm({ title: isAgent ? "Make the agent \"" + d.spec.name + "\"?" : d.research ? "Start this research?" : "Give this task to " + d.agent + "?",
                   text: isAgent ? (tools.length ? "It is made with these words and gets exactly the tools listed on this card. You can revoke any of them later." :
                                                   "It is made with these words and may use AI (local by default). It gets no other tools until you grant them.") :
                         d.research ? "It searches the public web and reads pages, using your Quick research limits. The report comes back here." :
                         "It goes into " + d.agent + "'s queue and runs when its turn comes.",
                   ok: isAgent ? "Make it" : d.research ? "Start" : "Queue it" }).then(function (y) {
        if (y) UI.write("/api/chat", { action: "confirm", id: m.id }).then(reload);
      });
    }));
    r.appendChild(UI.btn("Dismiss", "g-btn-ghost g-btn-sm", function () { UI.write("/api/chat", { action: "dismiss", id: m.id }).then(reload); }));
    c.appendChild(r);
    return c;
  }

  // v1.1.42 (D169): no second card. The reply already says what was made; one Undo click takes it back.
  function noCardDone(m, c) {
    var d = m.draft;
    if (d.no_card.undone) {
      c.appendChild(UI.chip("undone"));
      return c;
    }
    c.appendChild(UI.chip("made"));
    var r = el("div", "g-row");
    r.appendChild(UI.btn("Undo", "btn g-btn-sm", function () {  // design review L4: every Undo looks the same, no confirm
      UI.write("/api/chat", { action: "undo", id: m.id }).then(reload);
    }));
    c.appendChild(r);
    return c;
  }

  // Gmail: a previewed send or action batch waits as a card. Only CJ's Confirm here executes it,
  // bound to the exact preview; the model's words never count as confirmation.
  function gmailChip(m, c) {
    c.appendChild(UI.chip({ done: "confirmed", dismissed: "dismissed", refused: "not valid" }[m.draft_state] || m.draft_state));
    return c;
  }
  function gmailSendCard(m, c) {
    var d = m.draft;
    c.appendChild(el("h4", "", "Review before sending (" + (d.mode === "new" ? "new message" : d.mode === "reply_all" ? "reply to all" : "reply") + ")"));
    c.appendChild(el("p", "g-muted", "From account: " + d.account));
    c.appendChild(el("p", "g-muted", "To: " + (d.to || []).join(", ")));
    if ((d.cc || []).length) c.appendChild(el("p", "g-muted", "Cc: " + d.cc.join(", ")));
    if ((d.bcc || []).length) c.appendChild(el("p", "g-muted", "Bcc: " + d.bcc.join(", ")));
    c.appendChild(el("p", "g-muted", "Subject: " + d.subject));
    var body = el("details");
    body.setAttribute("open", "");
    body.appendChild(el("summary", "", "Complete message text"));
    body.appendChild(el("pre", "chat-mailbody", d.body));
    c.appendChild(body);
    c.appendChild(el("p", "g-faint", "Attachments: " + ((d.attachments || []).length ? d.attachments.join(", ") : "none")));
    if (d.source) c.appendChild(el("p", "g-faint", "Replying in the conversation \"" + (d.source.subject || "") + "\" with " + (d.source.sender || "")));
    if (m.draft_state !== "waiting") return gmailChip(m, c);
    var r = el("div", "g-row");
    r.appendChild(UI.btn("Confirm and send", "g-btn-primary g-btn-sm", function () {
      UI.confirm({ title: "Send this email now?", text: "It goes to " + (d.to || []).join(", ") +
                   ((d.cc || []).length ? " (cc " + d.cc.join(", ") + ")" : "") + " from " + d.account +
                   ". This exact text is sent; the preview expires if anything changes.", ok: "Send it" })
        .then(function (y) { if (y) UI.write("/api/chat", { action: "confirm", id: m.id }).then(reload); });
    }));
    r.appendChild(UI.btn("Dismiss", "g-btn-ghost g-btn-sm", function () { UI.write("/api/chat", { action: "dismiss", id: m.id }).then(reload); }));
    c.appendChild(r);
    return c;
  }
  function gmailActionsCard(m, c) {
    var d = m.draft;
    c.appendChild(el("h4", "", "Review these Gmail changes (" + d.entries.length + " message" + (d.entries.length === 1 ? "" : "s") + ")"));
    c.appendChild(el("p", "g-muted", "Account: " + d.account));
    d.entries.forEach(function (e) {
      c.appendChild(el("p", "g-faint", e.action + " — " + e.sender + ": \"" + e.subject + "\" (" + e.id + ")"));
    });
    c.appendChild(el("p", "g-faint", "Moves to Trash can be undone from Gmail Review. Nothing is ever deleted permanently."));
    if (m.draft_state !== "waiting") return gmailChip(m, c);
    var r = el("div", "g-row");
    r.appendChild(UI.btn("Confirm changes", "g-btn-primary g-btn-sm", function () {
      UI.confirm({ title: "Apply these " + d.entries.length + " Gmail change" + (d.entries.length === 1 ? "" : "s") + "?",
                   text: "Exactly the listed messages change, on " + d.account + ". The preview expires if any of them changed.",
                   ok: "Apply them", danger: d.affected_count > 0 })
        .then(function (y) { if (y) UI.write("/api/chat", { action: "confirm", id: m.id }).then(reload); });
    }));
    r.appendChild(UI.btn("Dismiss", "g-btn-ghost g-btn-sm", function () { UI.write("/api/chat", { action: "dismiss", id: m.id }).then(reload); }));
    c.appendChild(r);
    return c;
  }

  // D159: a plain-English mail rule (shown back as the structured rule) or a rescue list waits as a card; only CJ's
  // Confirm saves the rule or puts the listed mail back. The text is written by Jarvis's code, never the model.
  function mailTriageCard(m, c) {
    var d = m.draft, rule = d.kind === "mail_rule";
    c.appendChild(el("h4", "", rule ? "Review this mail rule" : "Review these messages to put back (" + d.count + ")"));
    (d.lines || []).forEach(function (t) { c.appendChild(el("p", "g-faint", t)); });
    if (m.draft_state !== "waiting") return gmailChip(m, c);
    var r = el("div", "g-row");
    r.appendChild(UI.btn(rule ? "Save this rule" : "Put them back", "g-btn-primary g-btn-sm", function () {
      UI.confirm({ title: rule ? "Save this rule?" : "Put these " + d.count + " messages back?",
                   text: rule ? "Exactly the rule shown is saved. No mail is changed." : "Exactly the listed messages are restored. Nothing is deleted.",
                   ok: rule ? "Save it" : "Put them back" })
        .then(function (y) { if (y) UI.write("/api/chat", { action: "confirm", id: m.id }).then(reload); });
    }));
    r.appendChild(UI.btn("Dismiss", "g-btn-ghost g-btn-sm", function () { UI.write("/api/chat", { action: "dismiss", id: m.id }).then(reload); }));
    c.appendChild(r);
    return c;
  }

  // Calendar: a previewed create/change/cancel waits as a card; only CJ's Confirm applies it.
  function calendarOpCard(m, c) {
    var d = m.draft, e = d.event || {}, o = d.original;
    var word = { create: "Create an event", edit: "Change an event", cancel: "Cancel an event" }[d.action] || d.action;
    c.appendChild(el("h4", "", "Review before applying: " + word));
    c.appendChild(el("p", "g-muted", "Google account: " + d.account + " · calendar: " + (d.calendar || "primary")));
    function lines(label, ev) {
      if (!ev) return;
      c.appendChild(el("p", "g-muted", label + " — " + (ev.title || "")));
      c.appendChild(el("p", "g-faint", (ev.start || "") + " to " + (ev.end || "") + " (" + (ev.timezone || "") + ")"));
      if (ev.location) c.appendChild(el("p", "g-faint", "Where: " + ev.location));
      c.appendChild(el("p", "g-faint", "Guests: " + ((ev.guests || []).join(", ") || "none") +
        " · Google notifies guests: " + (ev.notify_guests ? "YES" : "no")));
      if (ev.description) c.appendChild(el("p", "g-faint", "Notes: " + String(ev.description).slice(0, 300)));
      if (ev.reminders && ev.reminders.length) c.appendChild(el("p", "g-faint", "Reminders: " + ev.reminders.join(", ") + " minutes before"));
    }
    if (o) lines("Now", o);
    lines(d.action === "cancel" ? "Would be cancelled" : (o ? "Proposed" : "Proposed event"), d.action === "cancel" ? o : e);
    c.appendChild(el("p", "g-faint", "The preview expires if the event changes, the account changes, or after a few minutes. Repeating series are never changed."));
    if (m.draft_state !== "waiting") return gmailChip(m, c);
    var r = el("div", "g-row");
    r.appendChild(UI.btn("Confirm", "g-btn-primary g-btn-sm", function () {
      UI.confirm({ title: word + " on " + d.account + "?", text: "Exactly what the card shows happens, nothing else." +
                   ((d.action !== "cancel" && e.notify_guests) || (d.action === "cancel" && o && o.notify_guests) ?
                    " Google WILL email the listed guests." : " Guests are not emailed."),
                   ok: "Apply it", danger: d.action === "cancel" })
        .then(function (y) { if (y) UI.write("/api/chat", { action: "confirm", id: m.id }).then(reload); });
    }));
    r.appendChild(UI.btn("Dismiss", "g-btn-ghost g-btn-sm", function () { UI.write("/api/chat", { action: "dismiss", id: m.id }).then(reload); }));
    c.appendChild(r);
    return c;
  }

  // D50: the thinking and the answer share one reply budget. When the thinking left no answer (or cut
  // it off), one click asks the same question again as a new call with thinking off. Never automatic.
  // D100: a search query with personal detail waits here. Only CJ's click sends that exact text, once.
  function webQueryCard(m, c) {
    c.appendChild(el("h4", "", "Send this to the search engine?"));
    c.appendChild(el("pre", "", d_query(m)));
    if (m.draft_state !== "waiting") {
      c.appendChild(UI.chip(m.draft_state === "done" ? "sent for search" : "not sent"));
      return c;
    }
    var r = el("div", "g-row");
    r.appendChild(UI.btn("Send it", "g-btn-primary g-btn-sm", function () {
      UI.write("/api/chat", { action: "confirm", id: m.id }).then(reload);
    }));
    r.appendChild(UI.btn("Don't send", "g-btn-ghost g-btn-sm", function () { UI.write("/api/chat", { action: "dismiss", id: m.id }).then(reload); }));
    c.appendChild(el("p", "g-faint", "This exact text goes to your search provider, once. Nothing has been sent yet."));
    c.appendChild(r);
    return c;
  }
  function d_query(m) { return String((m.draft && m.draft.query) || ""); }
  function noThinkCard(m, c) {
    if (m.draft_state !== "waiting") {
      c.appendChild(UI.chip(m.draft_state === "done" ? "asked again without thinking" : "dismissed"));
      return c;
    }
    var r = el("div", "g-row");
    r.appendChild(UI.btn("Answer without thinking", "g-btn-primary g-btn-sm", function () {
      UI.write("/api/chat", { action: "confirm", id: m.id }).then(reload);
    }));
    r.appendChild(UI.btn("Dismiss", "g-btn-ghost g-btn-sm", function () { UI.write("/api/chat", { action: "dismiss", id: m.id }).then(reload); }));
    c.appendChild(el("p", "g-faint", "Asks the same question again, once, with thinking off and the normal answer budget."));
    c.appendChild(r);
    return c;
  }

  function apply(d, fresh) {
    if (!d.connected) {
      note.textContent = "Jarvis's engine isn't connected to this page.";
      note.hidden = false;
      return;
    }
    if (fresh) { UI.clear(list); st.last = 0; st.ready = true; st.research = {}; }
    st.attr = d.attribution || st.attr || {};
    st.research = Object.assign(st.research || {}, d.research || {});
    st.memUsed = Object.assign(st.memUsed || {}, d.memory_used || {});
    (d.messages || []).forEach(function (m) {
      if (m.id <= st.last) return;  // already shown (a poll and a reload can overlap)
      var b = bubble(m);
      if (m.role === "user" && m.state === "pending") b.setAttribute("data-pending", "1");
      if (m.reply_to) {  // its question was answered: no longer waiting
        var q = list.querySelector('.chat-msg[data-id="' + m.reply_to + '"]');
        if (q) q.removeAttribute("data-pending");
      }
      list.appendChild(b);
      if(!fresh && m.role==='jarvis' && m.state==='done')document.dispatchEvent(new CustomEvent('jarvis:reply',{detail:{id:m.id,text:m.text}}));
      st.last = m.id;
    });
    if (fresh && !(d.messages || []).length) list.appendChild(el("p", "g-muted chat-empty", "Ask Jarvis how it's doing, what's waiting for you, or to draft an agent."));
    note.textContent = d.ai_note || "";
    note.hidden = !d.ai_note;
    st.waiting = d.waiting || 0;
    st.pendingId = st.waiting ? pendingId(d) : 0;
    thinking.hidden = !st.waiting;
    var s = st.waiting && d.streaming && d.streaming.text ? d.streaming : null;
    live.hidden = !s;
    if (s) { liveText.textContent = s.text; thinkingText.textContent = "Jarvis is answering…"; }
    else thinkingText.textContent = "Jarvis is working on it…";
    if (d.thinking) showThinking(d.thinking);
    if ((d.messages || []).length || s) list.scrollTop = list.scrollHeight;
    if (st.waiting) schedule();  // the quick poll while an answer is coming
  }
  function pendingId(d) {
    if (d.streaming && d.streaming.reply_to) return d.streaming.reply_to;
    var mine = list.querySelectorAll(".chat-me[data-pending]");
    return mine.length ? parseInt(mine[mine.length - 1].getAttribute("data-id"), 10) : st.pendingId || 0;
  }
  function showThinking(t) {
    var b = list.querySelector('.chat-msg[data-id="' + t.id + '"]');
    if (!b || b.querySelector(".chat-thought")) return;
    var det = el("details", "chat-thought");
    det.appendChild(el("summary", "", "The model's thinking (kept because you turned that on)"));
    det.appendChild(el("p", "g-faint", t.text));
    b.appendChild(det);
  }
  function poll() {
    if (st.busy || !st.ready) return;
    st.busy = true;
    api.get("/api/chat?after=" + st.last).then(function (d) { st.busy = false; apply(d, false); },
                                                 function () { st.busy = false; });
  }
  function reload() {
    st.ready = false;
    api.get("/api/chat?after=0").then(function (d) { apply(d, true); }, function () { st.ready = true; });
  }
  function schedule() {
    clearTimeout(st.timer);
    st.timer = setTimeout(function () { if (!document.hidden) poll(); schedule(); }, st.waiting ? 600 : st.open ? 2000 : 15000);
  }
  function submit() {
    var text = input.value.trim();
    if (!text) return;
    send.disabled = true;
    UI.write("/api/chat", { action: "send", text: text }, "Sent.").then(function (r) {
      send.disabled = false;
      if (r.ok) { input.value = ""; poll(); }
    });
  }
  function clearAll() {
    UI.confirm({ title: "Clear the chat history?", text: "Every message here is deleted from Jarvis's database. Agents and tasks you made stay.",
                 ok: "Clear it", danger: true }).then(function (y) { if (y) UI.write("/api/chat", { action: "clear" }).then(reload); });
  }
  send.addEventListener("click", submit);
  input.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); }
  });
  function onDrawer(e) {
    st.open = e.detail === "chat";
    if (st.open) { poll(); setTimeout(function () { input.focus(); }, 50); }
  }
  document.addEventListener("jarvis:drawer", onDrawer);
  reload();
  schedule();
  return function () { clearTimeout(st.timer); document.removeEventListener("jarvis:drawer", onDrawer); };
  }
  window.JarvisChat = { mount: mount };
  mount(document.getElementById("chat"));
})();
