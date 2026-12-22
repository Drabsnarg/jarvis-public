/* v1.1.42 part F (D169/D170): Settings > Help. Short plain guides, one per area: what it does, how to use it, how to
   undo it. Static text shipped with the release: no AI call, no data, nothing sent anywhere. A name in [square
   brackets] is a button or control on the page; test_v1142_help checks every one of them exists. Built with the
   existing fold / settings-card pattern and textContent only. Also opened from the phone banner's Help button. */
(function () {
  "use strict";
  var GUIDES = [
    { area: "Chat", lines: [
      "What it does: you type what you want; Jarvis answers, or shows a card for anything that would make or change something.",
      "How to use it: type and press [Send]. On a card, read it, then press its confirm button or [Dismiss]. [Cancel] stops an answer that is still coming.",
      "How to undo it: an agent or mail rule made without a card shows [Undo] under the reply. A dismissed card made nothing.",
      "One Undo rule everywhere (chat, Gmail Review, the Control Center, Calendar, the file inbox): [Undo] acts at once and never asks first, because it only takes back what was done. On the phone too, except the file inbox: a file move can be undone only at the PC." ] },
    { area: "Mail and mail rules", lines: [
      "What it does: Jarvis reads your Gmail, sorts it by your rules and shows what it wants to change before it changes it.",
      "How to use it: open Gmail Review. [Scan Gmail] looks at new mail ([Cancel scan] stops it). Review a preview, then [Confirm these exact changes]. Rules are saved with [Save mail rules].",
      "How to undo it: [Undo this message], [Undo the whole batch] or [Undo this whole run] in Gmail Review. Mail moved to Trash can be put back for 30 days; after that Gmail deletes it for good." ] },
    { area: "Agents", lines: [
      "What it does: agents are helpers that run on a schedule or when something happens, with only the tools you gave them.",
      "How to use it: [New agent] makes one. [Run now] runs it once. Agents propose emails as send cards; only you send.",
      "How to undo it: [Pause] one agent or [Pause every agent]; [Resume] lets it run again." ] },
    { area: "Research", lines: [
      "What it does: Jarvis searches and reads public web pages and saves reports. Web text is treated as untrusted: it can never tell Jarvis to act.",
      "How to use it: open Research and ask a question, or open Read one public page, paste a public address and press [Read page text].",
      "How to undo it: turn the Web research area off in the Control Center ([Turn off]). Saved reports stay until you remove them." ] },
    { area: "Control Center and Stop everything", lines: [
      "What it does: each area (Mail, Sending, Web research, Agents, Claude and Codex use, MCP tools) says what Jarvis may do by itself. Off never stops your own clicks or what you ask in chat.",
      "How to use it: Settings, Control Center. [Turn off] or [Turn on] an area. [Stop everything] (red) stops all of Jarvis's own work within a second; it asks first. The same button is in the top bar's Jarvis menu, Health and Ctrl K.",
      "How to undo it: [Start again] after Stop everything; [Turn on] an area again. Every change is listed with when and from which device." ] },
    { area: "The three new freedoms and the trusted list", lines: [
      "What it does: three switches in the Control Center, all off until you turn them on: emails to people on your trusted list (each waits 2 minutes with Undo first), moving mail Jarvis read to Gmail Trash by itself, and skipping the confirm card for a rule or agent you type in chat.",
      "How to use it: Settings, Control Center, New freedoms: [Turn on] the switch you want (it asks first), then under Trusted list type one exact address you trust and press [Add] (at most 25). A held email shows under Emails to your trusted list; press [Undo] there to stop it in its 2 minutes.",
      "What stops a held email: [Undo], turning the switch off, removing the address from the list ([Remove]), turning off the Agents, Mail or Sending area, [Stop everything], stopping Jarvis with its stop command or installing a new version, or pausing, stopping or taking the Gmail tool away from the agent that wrote it. Auto-send to me ([Save auto-send]) is a different setting: changing it does not stop a held email.",
      "How to undo it: [Turn off] the switch. Trashed mail comes back with Undo in Gmail Review for 30 days." ] },
    { area: "Phone access", lines: [
      "What it does: the Jarvis page on your phone over your private Tailscale address. Stop, Undo, chat and turning things off work at once (an area or a new freedom, an agent's pause, kill switch or tool, a task, the mail-rules switch, the prospecting team); turning off \"Auto-send to me\" and anything else asks for your Jarvis password. Keys, backups, sign-in settings and the file inbox stay at the PC.",
      "The 10-minute password: after you enter your password on the phone, Jarvis remembers it for that phone's session for 10 minutes, counted from when you typed it. In that time cards and approvals you are shown (including a previewed email) can be confirmed without typing it again. Turning anything on, adding to the trusted list, new agents and Start again still ask every time.",
      "The real risk: whoever holds that phone's signed-in session in those 10 minutes can approve the cards it shows. If you put the phone down, press [Forget now].",
      "Where: a one-line bar at the top shows [Forget now] while the 10 minutes run; the Phone menu at its right end holds [Help], [Send my next chat message with my password], [Sign out] and [Sign out everywhere].",
      "How to use it: [Send my next chat message with my password] makes your next chat message count as typed with your password. [Sign out] ends this phone's session; [Sign out everywhere] ends every phone session.",
      "How to undo it: [Forget now] ends the 10 minutes at once; [Sign out everywhere] ends all sessions. Changing phone sign-in settings at the PC signs every phone out." ] },
    { area: "Backups", lines: [
      "What it does: Jarvis backs up its data every day and keeps it on this PC.",
      "How to use it: [Back up now] makes one at once. The Backup page shows each backup and whether it was checked.",
      "How to undo it: restoring a backup is done at the PC only. A restore never sends a held email again: held emails are refused." ] }
  ];
  window.JarvisHelpGuides = GUIDES;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  function line(text) {
    var p = el("p", "g-muted");
    text.split(/(\[[^\]]+\])/).forEach(function (part) {
      if (/^\[[^\]]+\]$/.test(part)) p.appendChild(el("strong", "", part.slice(1, -1)));
      else if (part) p.appendChild(document.createTextNode(part));
    });
    return p;
  }
  function draw(box) {
    if (box.getAttribute("data-drawn") === "1") return;
    box.textContent = "";
    box.appendChild(el("p", "g-muted", "Short guides, one per area. Names in bold are the buttons on the page."));
    GUIDES.forEach(function (g) {
      var d = el("details", "fold");
      d.appendChild(el("summary", "fold-head", g.area));
      g.lines.forEach(function (t) { d.appendChild(line(t)); });
      box.appendChild(d);
    });
    box.setAttribute("data-drawn", "1");
  }
  // design review r2 L-r2-1: open(area) also opens that guide (the phone banner opens "Phone access")
  function open(area) {
    var box = document.getElementById("help-panel");
    if (!box) return;
    if (window.JarvisDrawer) window.JarvisDrawer("settings");
    var fold = box.closest ? box.closest("details") : null;
    if (fold) fold.open = true;
    draw(box);
    var target = box;
    if (area) Array.prototype.forEach.call(box.querySelectorAll("details"), function (d) {
      var s = d.querySelector("summary");
      if (s && s.textContent === area) { d.open = true; target = d; }
    });
    if (target.scrollIntoView) target.scrollIntoView({ block: "start" });
  }
  window.JarvisHelp = { open: open };
  var box = document.getElementById("help-panel");
  if (!box) return;
  var fold = box.closest ? box.closest("details") : null;
  if (fold) fold.addEventListener("toggle", function () { if (fold.open) draw(box); });
  else draw(box);
})();
