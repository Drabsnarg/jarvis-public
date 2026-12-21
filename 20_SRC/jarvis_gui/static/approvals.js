/* Jarvis approvals panel (STEP5_DESIGN section 8). Vanilla JS, no library.
   Reads /api/approvals every 30 s. One card per item: the business, why its site was flagged, the
   sample page in a sandboxed frame (the server also forbids every script in it), its screenshots,
   the draft text, and Approve / Reject. A decision is a POST to /api/approvals/decide with the page
   token and the item's check code exactly as shown, so a changed item is refused; the server logs
   it as CJ (cj_gui). Approving only marks an item approved: nothing is ever sent from here.
   Every piece of text is inserted with textContent. */
(function () {
  "use strict";

  var REFRESH_MS = 30000;
  var TOKEN = (document.querySelector('meta[name="jarvis-token"]') || { getAttribute: function () { return ""; } })
    .getAttribute("content");
  function mount(container) {
  var st = { data: null, busy: false, open: {} }, timer = null, disposed = false;

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  function when(iso) {
    if (!iso) return "";
    var d = new Date(iso);
    return isNaN(d.getTime()) ? "" : d.toLocaleString();
  }
  function toast(text, isError) {  // v1.1.28 (D137): the one legacy toast (app.js): its X, Esc, one timer
    window.JarvisToast(text, isError, 6000);
  }

  function decide(item, decision, buttons) {
    buttons.forEach(function (b) { b.disabled = true; });
    fetch("/api/approvals/decide", { method: "POST", cache: "no-store",
      headers: { "Content-Type": "application/json", "X-Jarvis-Token": TOKEN },
      body: JSON.stringify({ id: item.id, decision: decision, sha256: item.sha256 }) })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (res) { toast(res.ok ? res.j.message : res.j.error, !res.ok); load(); })
      .catch(function () { toast("Couldn't reach Jarvis. Is the page's server still running?", true); })
      .then(function () { setTimeout(function () { buttons.forEach(function (b) { b.disabled = false; }); }, 1000); });
  }

  function load() {
    if (disposed || st.busy) return;
    st.busy = true;
    fetch("/api/approvals", { cache: "no-store" })
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(function (d) { if (disposed) return; st.data = d; render(); })
      .catch(function () { if (disposed) return; st.data = null; render(); })
      .then(function () { st.busy = false; });
  }

  function card(item) {
    var c = el("article", "appr-card appr-" + item.state);
    var head = el("div", "appr-head");
    head.appendChild(el("h3", "appr-name", item.name || "(no name)"));
    head.appendChild(el("span", "pill appr-state", item.state_text));
    c.appendChild(head);
    var meta = [item.category, item.area].filter(function (x) { return x; }).join(" in ");
    c.appendChild(el("p", "muted appr-meta", (meta ? meta + " · " : "") + (item.website || "")));
    if (item.why && item.why.length) {
      c.appendChild(el("p", "appr-label", "Why its website was flagged:"));
      var ul = el("ul", "appr-why");
      item.why.forEach(function (w) { ul.appendChild(el("li", "", w)); });
      c.appendChild(ul);
    }
    var det = el("details", "appr-details");
    det.open = !!st.open[item.id];
    det.addEventListener("toggle", function () {
      st.open[item.id] = det.open;
      if (det.open) fill(det, item);
    });
    det.appendChild(el("summary", "", item.kind === "idea" ? "Read the brief" : "See the sample and the draft"));
    if (det.open) fill(det, item);
    c.appendChild(det);
    if (item.can_decide || item.can_reject) {
      var row = el("div", "appr-actions");
      var buttons = [];
      if (item.can_decide) {
        var ok = el("button", "btn btn-approve", "Approve");
        ok.type = "button";
        buttons.push(ok);
        row.appendChild(ok);
        ok.addEventListener("click", function () { decide(item, "approve", buttons); });
      }
      var no = el("button", "btn btn-reject", "Reject");
      no.type = "button";
      buttons.push(no);
      row.appendChild(no);
      no.addEventListener("click", function () { decide(item, "reject", buttons); });
      row.appendChild(el("span", "muted appr-code", "Check code " + item.review_code +
        (item.expires ? " · decide by " + when(item.expires) : "")));
      c.appendChild(row);
    } else if (item.decided_by) {
      c.appendChild(el("p", "muted", "Decided " + when(item.decided_at) + " from the " +
        (item.decided_by === "cj_gui" ? "dashboard" : "command line") + "."));
    }
    return c;
  }

  function fill(det, item) {
    if (det.querySelector(".appr-body")) return;
    var body = el("div", "appr-body");
    if (item.page) {
      body.appendChild(el("p", "appr-label", "The sample page (shown safely: nothing in it can run):"));
      var frame = document.createElement("iframe");
      frame.className = "appr-frame";
      frame.setAttribute("sandbox", "");
      frame.setAttribute("referrerpolicy", "no-referrer");
      frame.setAttribute("title", "Sample site for " + (item.name || "this business"));
      frame.src = "/api/approvals/sample?id=" + encodeURIComponent(item.id);
      body.appendChild(frame);
    }
    if (item.shots) {
      var shots = el("div", "appr-shots");
      for (var n = 0; n < item.shots; n++) {
        var img = document.createElement("img");
        img.className = "appr-shot";
        img.alt = "Screenshot " + (n + 1) + " of the sample";
        img.src = "/api/approvals/shot?id=" + encodeURIComponent(item.id) + "&n=" + n;
        shots.appendChild(img);
      }
      body.appendChild(shots);
    }
    if (item.kind === "idea") {
      body.appendChild(el("p", "appr-label", "The brief (a note for you; approving it does nothing else):"));
    } else {
      body.appendChild(el("p", "appr-label", "The draft (text only; you would send it yourself after filling in the brackets):"));
      body.appendChild(el("p", "appr-subject", "Subject: " + item.draft_subject));
    }
    body.appendChild(el("pre", "appr-draft", item.draft_body));
    if (item.intro_from === "ai") body.appendChild(el("p", "muted", "The sample's short introduction was written by an AI service."));
    det.appendChild(body);
  }

  function render() {
    var box = container || $("approvals");
    if (!box) return;
    box.textContent = "";
    var d = st.data;
    box.hidden = false;
    var head = el("div", "jbox-head");
    head.appendChild(el("h2", "jbox-title", "Approvals"));
    box.appendChild(head);
    if (!d || !d.connected) {
      box.appendChild(el("p", "muted", (d && d.reason) || "Jarvis's engine isn't connected to this page."));
      return;
    }
    var waiting = (d.counts && d.counts.ready_for_review) || 0;
    box.appendChild(el("p", "appr-summary", waiting ? waiting + (waiting === 1 ? " website sample is" : " website samples are") +
      " waiting for your review." : "Nothing is waiting for your review."));
    box.appendChild(el("p", "muted", d.note));
    var list = el("div", "appr-list");
    (d.items || []).forEach(function (item) { list.appendChild(card(item)); });
    box.appendChild(list);
  }

  load();
  timer = setInterval(load, REFRESH_MS);
  return function () { disposed = true; clearInterval(timer); };
  }
  window.JarvisApprovals = { mount: mount };
  mount(document.getElementById("approvals"));
})();


// v1.1.20 s3 item 6: Send cards. An agent can only PROPOSE a send; each card shows the exact account,
// every recipient, the subject, the complete body, attachments, the digest and the expiry. Only CJ's click
// here sends that one card, once. All text is textContent, never markup.
(function () {
  "use strict";
  var api = window.JarvisApi;
  var box = document.getElementById("send-cards");
  if (!api || !box) return;
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  // v1.1.28 (D137, CJ's live test 2026-11-25): the list refreshed only on page load or after a click here, so a card an
  // agent proposed while the page was open never showed. Now: when the Agents tab opens, then every SEND_POLL_MS while
  // it is open and the window is visible. It repaints only when the cards changed (never under CJ's pointer otherwise).
  var SEND_POLL_MS = 15000, shown = null, poll = null;
  function signature(d) {
    return JSON.stringify([((d && d.cards) || []).map(function (c) { return [c.id, c.state, c.digest]; }),
      ((d && d.auto_sends) || []).map(function (a) { return [a.ts, a.status]; })]);
  }
  function render(force) {
    api.get("/api/send").then(function (d) {
      var sig = signature(d);
      if (force === true || sig !== shown) { shown = sig; paint(d); }
    }).catch(function () { shown = null; box.textContent = ""; box.appendChild(el("p", "muted", "Couldn't reach the local server.")); });
  }
  function agentsOpen() {
    var g = document.querySelector('.drawer-group[data-group="agents"]'), d = document.getElementById("drawer");
    return !!(g && d && !g.hidden && !d.hidden);
  }
  document.addEventListener("jarvis:drawer", function (e) {
    clearInterval(poll);
    poll = null;
    if (e.detail !== "agents") return;
    render();
    poll = setInterval(function () { if (!document.hidden && agentsOpen()) render(); }, SEND_POLL_MS);
  });
  window.JarvisSendCards = { refresh: function () { render(true); } };
  function act(body) { var again = function () { render(true); }; return window.UI.write("/api/send", body).then(again, again); }
  // v1.1.36 (D153): the emails Jarvis sent to CJ's OWN address on its own (time, agent, task, subject; never the body).
  function autoSends(d) {
    var rows = (d && d.auto_sends) || [];
    var sec = el("section", "settings-card auto-sends");
    sec.appendChild(el("h4", "", "Sent to you automatically"));
    if (!rows.length) { sec.appendChild(el("p", "g-muted", "Nothing yet. Jarvis emails only your own address on its own, and only while Auto-send to me is on (Settings, Gmail).")); }
    rows.forEach(function (a) {
      sec.appendChild(el("p", "", new Date(a.ts).toLocaleString() + " · " + a.agent + (a.task_id != null ? " · task " + a.task_id : "") +
        " · " + a.subject + (a.status === "sent" ? "" : " (" + a.status + ")")));
    });
    box.appendChild(sec);
  }
  function paint(d) {
    box.textContent = "";
    var cards = (d && d.cards) || [];
    if (!cards.length) { box.appendChild(el("p", "g-muted", "No send cards. Agents can only propose; nothing goes to anyone but you without your click here.")); autoSends(d); return; }
    cards.forEach(function (c) {
      var p = c.preview || {};
      var card = el("section", "settings-card send-card");
      card.appendChild(el("h4", "", (c.state === "pending" ? "Waiting for you: " : c.state + ": ") + (p.subject || "")));
      card.appendChild(el("p", "g-faint", "Proposed by " + c.agent + " · account " + (p.account || "") +
        " · expires " + new Date(c.expires * 1000).toLocaleString()));
      [["To", p.to], ["Cc", p.cc], ["Bcc", p.bcc]].forEach(function (x) { card.appendChild(el("p", "", x[0] + ": " + ((x[1] || []).join(", ") || "none"))); });
      card.appendChild(el("p", "", "Attachments: " + ((p.attachments || []).length ? p.attachments.join(", ") : "none")));
      card.appendChild(el("pre", "g-pre", p.body || ""));
      card.appendChild(el("p", "g-faint", "Digest " + c.digest));
      if (c.state === "pending") {
        var row = el("div", "g-row");
        row.appendChild(window.UI.btn("Send this exact message", "g-btn-sm g-btn-send", function () {
          window.UI.confirm({ title: "Send to " + (p.to || []).join(", ") + "?", text: "This sends exactly the message shown, once.", ok: "Send it", send: true })
            .then(function (y) { if (y) act({ action: "confirm", id: c.id, digest: c.digest }); });
        }));
        row.appendChild(window.UI.btn("Don't send", "g-btn-sm g-btn-ghost", function () { act({ action: "reject", id: c.id }); }));
        card.appendChild(row);
      }
      box.appendChild(card);
    });
    autoSends(d);
  }
  render();
})();
