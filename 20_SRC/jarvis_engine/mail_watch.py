"""v1.1.20 inbox-watcher: CJ's mail rules and how a matched message reaches him (D57, D58, D103).

The rules are CJ's, stored here and edited only by CJ (dashboard, Settings): named VIP senders (empty
until CJ fills them), replies in a thread CJ wrote in, keyword groups (bills, security, account,
deadlines) and calendar invites. Matching is plain code over the message's sender, subject and
snippet; the local model only JUDGES which of the matched messages deserve a notice and names the
rule, and agent_tools.notify_cj checks that the named rule really matched. Urgency comes only from
the rule's own "urgent" switch, never from anything the email says.

A notice goes ONLY to Jarvis's own notification center and the PC tray (D103), never email or phone:
- review mode (the default): nothing is delivered; the run report lists what would have been;
- quiet hours (CJ's availability setting, default 23:00-05:30 home time): held for one digest when
  quiet hours end, except a notice from an urgent rule;
- each message is notified once; within 15 minutes a second message from the same sender under the
  same rule joins the first notification instead of making a new one;
- an urgent notice is repeated every 15 minutes, at most 8 times, until CJ reads or dismisses it.
tick() (the core's agents tick) releases the digest and the reminders. Nothing here reads or changes
mail.
"""
import copy
import datetime as dt
import json
import re

from . import availability, control, notifications

KEY = "mailwatch:rules"
SOURCE = "inbox-watcher"
DEDUPE_S = 15 * 60
REMIND_S = 15 * 60
REMIND_MAX = 8
KEEP_S = 30 * 86400
GROUPS = ("bills", "security", "account", "deadlines")
LABELS = {"vip": "VIP sender", "cj_thread": "Reply in your thread", "kw:bills": "Bills", "kw:security": "Security",
          "kw:account": "Account", "kw:deadlines": "Deadlines", "calendar_invite": "Calendar invite"}
RULE_IDS = tuple(LABELS)
DEFAULT_RULES = {
    "mode": "review",
    "vip": {"enabled": True, "urgent": False, "senders": []},
    "cj_thread": {"enabled": True, "urgent": False},
    "keywords": {
        "bills": {"enabled": True, "urgent": False,
                  "words": ["bill", "invoice", "payment due", "amount due", "past due", "balance due", "statement",
                            "autopay"]},
        "security": {"enabled": True, "urgent": True,
                     "words": ["security alert", "new sign-in", "sign-in attempt", "password", "verification code",
                               "2-step", "two-factor", "suspicious", "unusual activity", "new device"]},
        "account": {"enabled": True, "urgent": False,
                    "words": ["your account", "account suspended", "account locked", "account update",
                              "subscription", "renewal", "account closed"]},
        "deadlines": {"enabled": True, "urgent": False,
                      "words": ["deadline", "due date", "due by", "expires", "expiring", "final notice", "last day",
                                "rsvp by"]},
    },
    "calendar_invite": {"enabled": True, "urgent": False},
}
_ADDRESS = re.compile(r"[A-Za-z0-9._%+'-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_SENDER_RULE = re.compile(r"^(?:[a-z0-9._%+'-]{1,64}@)?[a-z0-9.-]{1,120}\.[a-z]{2,24}$|^@[a-z0-9.-]{1,120}\.[a-z]{2,24}$")
_INVITE = re.compile(r"^\s*(?:updated\s+)?invitation(?:\s+from\b|\s*:)", re.I)


def _get(conn, key, default=None):
    raw = availability._get(conn, key)
    if raw is None:
        return copy.deepcopy(default)
    try:
        return json.loads(raw)
    except ValueError:
        return copy.deepcopy(default)


def _put(conn, key, value):
    availability._put(conn, key, json.dumps(value, sort_keys=True))


# ---------------------------------------------------------------- CJ's rules
def rules(conn):
    """CJ's current rules (the defaults until he saves his own)."""
    stored = _get(conn, KEY)
    try:
        return _clean(stored) if stored is not None else copy.deepcopy(DEFAULT_RULES)
    except ValueError:
        return copy.deepcopy(DEFAULT_RULES)  # a damaged stored value is never used


def _flag(value):
    if type(value) is not bool:
        raise ValueError("Each rule's on and urgent switches are true or false")
    return value


def _clean(raw):
    if not isinstance(raw, dict) or set(raw) != set(DEFAULT_RULES):
        raise ValueError("Send every rule: mode, vip, cj_thread, keywords, calendar_invite")
    if raw["mode"] not in ("review", "live"):
        raise ValueError("Mode is review or live")
    out = {"mode": raw["mode"]}
    vip = raw["vip"]
    if not isinstance(vip, dict) or set(vip) != {"enabled", "urgent", "senders"} or not isinstance(vip["senders"], list) \
            or len(vip["senders"]) > 100:
        raise ValueError("VIP senders are a list of at most 100 addresses or @domains")
    senders = []
    for s in vip["senders"]:
        s = s.strip().lower() if isinstance(s, str) else ""
        if not _SENDER_RULE.fullmatch(s):
            raise ValueError("A VIP sender is an address like name@example.com or a domain like @example.com")
        if s not in senders:
            senders.append(s)
    out["vip"] = {"enabled": _flag(vip["enabled"]), "urgent": _flag(vip["urgent"]), "senders": sorted(senders)}
    for name in ("cj_thread", "calendar_invite"):
        r = raw[name]
        if not isinstance(r, dict) or set(r) != {"enabled", "urgent"}:
            raise ValueError("Rule %s has on and urgent switches" % name)
        out[name] = {"enabled": _flag(r["enabled"]), "urgent": _flag(r["urgent"])}
    kw = raw["keywords"]
    if not isinstance(kw, dict) or set(kw) != set(GROUPS):
        raise ValueError("Keyword groups are bills, security, account and deadlines")
    out["keywords"] = {}
    for g in GROUPS:
        r = kw[g]
        if not isinstance(r, dict) or set(r) != {"enabled", "urgent", "words"} or not isinstance(r["words"], list) \
                or not 1 <= len(r["words"]) <= 40:
            raise ValueError("Each keyword group has 1 to 40 words")
        words = []
        for w in r["words"]:
            w = " ".join(w.split()).lower() if isinstance(w, str) else ""
            if not 2 <= len(w) <= 40 or any(ord(c) < 32 for c in w):
                raise ValueError("A keyword is 2 to 40 characters")
            if w not in words:
                words.append(w)
        out["keywords"][g] = {"enabled": _flag(r["enabled"]), "urgent": _flag(r["urgent"]), "words": words}
    return out


def save_rules(conn, log, values, actor):
    """CJ saves his rules (the whole set, checked). Agents and the model can never call this."""
    if actor not in control.CJ_ACTORS:
        raise ValueError("Only CJ edits the inbox-watcher rules")
    clean = _clean(values)
    _put(conn, KEY, clean)
    log.write("setting", "jarvis", actor, code="mailwatch_rules_saved",
              detail="mode=%s,vip=%d" % (clean["mode"], len(clean["vip"]["senders"])))
    return clean


def rule_setting(rule_set, rule_id):
    if rule_id.startswith("kw:"):
        return rule_set["keywords"].get(rule_id[3:])
    return rule_set.get(rule_id)


def urgent(rule_set, rule_id):
    r = rule_setting(rule_set, rule_id)
    return bool(r and r["urgent"])


# ---------------------------------------------------------------- matching (code, never the model)
def _address(value):
    m = _ADDRESS.search(value or "")
    return m.group(0).lower() if m else ""


def _has(text, phrase):
    return re.search(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", text) is not None


def match(row, rule_set, account_email, thread_rows=()):
    """The ids of CJ's enabled rules this message matches, in a fixed order. Uses the sender, the
    subject and Gmail's snippet only; a thread is needed for the cj_thread rule."""
    sender = _address(row.get("sender"))
    me = (account_email or "").lower()
    text = ((row.get("subject") or "") + " \n " + (row.get("snippet") or "")).casefold()
    out = []
    vip = rule_set["vip"]
    if vip["enabled"] and sender and any(sender == s or (s.startswith("@") and sender.endswith(s)) for s in vip["senders"]):
        out.append("vip")
    if rule_set["cj_thread"]["enabled"] and sender and sender != me and any(
            r.get("id") != row.get("id") and ("SENT" in (r.get("labels") or []) or (me and _address(r.get("sender")) == me))
            for r in thread_rows or ()):
        out.append("cj_thread")
    for g in GROUPS:
        r = rule_set["keywords"][g]
        if r["enabled"] and any(_has(text, w) for w in r["words"]):
            out.append("kw:" + g)
    if rule_set["calendar_invite"]["enabled"] and _INVITE.match(row.get("subject") or ""):
        out.append("calendar_invite")
    return out


# ---------------------------------------------------------------- delivery
def _epoch(now):
    return now.timestamp() if isinstance(now, dt.datetime) else float(now)


def quiet(conn, now):
    return availability.quiet(conn, _epoch(now))


def _toast(conn, heading, title):
    queue = _get(conn, "mailwatch:toasts", [])
    queue.append({"heading": heading[:60], "title": title[:200]})
    _put(conn, "mailwatch:toasts", queue[-20:])


def deliver(conn, notice, *, now, mode):
    """One notice for one message: {"outcome": review | duplicate | held | aggregated | notified, ...}.
    `notice` = {message_id, sender, subject, rule, urgent}."""
    if mode != "live":
        return {"outcome": "review"}
    when = _epoch(now)
    seen_key = "mailwatch:notified:" + notice["message_id"]
    if availability._get(conn, seen_key) is not None:
        return {"outcome": "duplicate"}
    label = LABELS[notice["rule"]]
    sender, subject = notice["sender"] or "(unknown sender)", notice["subject"] or "(no subject)"
    if quiet(conn, when) and not notice["urgent"]:
        held = _get(conn, "mailwatch:held", [])
        held.append({"sender": sender, "subject": subject, "rule": label, "ts": when})
        _put(conn, "mailwatch:held", held[-200:])
        _put(conn, seen_key, {"ts": when, "held": True})
        return {"outcome": "held"}
    recent_key = "mailwatch:recent:%s:%s" % (notice["rule"], _address(sender) or sender[:80])
    recent = _get(conn, recent_key)
    if recent and when - recent["ts"] < DEDUPE_S:
        row = conn.execute("SELECT explanation FROM notification WHERE id=? AND dismissed_at IS NULL",
                           (recent["nid"],)).fetchone()
        if row:
            recent["count"] += 1
            base = row[0].split(" (and ")[0]
            explanation = "%s (and %d more from this sender under this rule: %s)" % (base, recent["count"], subject[:120])
            conn.execute("UPDATE notification SET explanation=?, duplicate_count=duplicate_count+1, last_seen_at=? "
                         "WHERE id=?", (explanation[:1000], notifications._iso(when), recent["nid"]))
            _put(conn, recent_key, recent)
            _put(conn, seen_key, {"ts": when, "nid": recent["nid"]})
            return {"outcome": "aggregated", "notification": recent["nid"]}
    explanation = "From %s. Matched your rule: %s.%s" % (
        sender, label, " Urgent by your rule; Jarvis will remind you every 15 minutes until you read it." if notice["urgent"] else "")
    made = notifications.emit(conn, priority="high" if notice["urgent"] else "normal", category="mail", source=SOURCE,
                              source_key="mail:" + notice["message_id"], title=("%s: %s" % (label, subject))[:240],
                              explanation=explanation[:1000], now=when, rate_limit=False)
    nid = made["id"]
    _put(conn, seen_key, {"ts": when, "nid": nid})
    _put(conn, recent_key, {"ts": when, "nid": nid, "count": 0})
    _toast(conn, "Mail: " + label, "%s: %s" % (sender, subject))
    if notice["urgent"]:
        pending = _get(conn, "mailwatch:urgent", {})
        pending[nid] = {"count": 0, "last": when, "heading": "Mail: " + label, "title": "%s: %s" % (sender, subject)}
        _put(conn, "mailwatch:urgent", pending)
    return {"outcome": "notified", "notification": nid}


def tick(conn, now):
    """The core's periodic pass: release the held digest once quiet hours end, repeat urgent notices,
    forget old per-message marks. Returns {"digest": notification id or None, "reminders": n}."""
    when = _epoch(now)
    out = {"digest": None, "reminders": 0}
    held = _get(conn, "mailwatch:held", [])
    if held and not quiet(conn, when):
        lines = ["%s: %s (%s)" % (h["sender"], h["subject"], h["rule"]) for h in held[:20]]
        more = len(held) - len(lines)
        explanation = "While quiet hours were on: " + "; ".join(lines) + (" (and %d more)" % more if more else "")
        made = notifications.emit(conn, priority="normal", category="mail", source=SOURCE,
                                  source_key="digest:%d" % int(when), title="Mail held overnight: %d message%s" % (
                                      len(held), "" if len(held) == 1 else "s"),
                                  explanation=explanation[:1000], now=when, rate_limit=False)
        _put(conn, "mailwatch:held", [])
        _toast(conn, "Mail digest", "%d message%s held during quiet hours" % (len(held), "" if len(held) == 1 else "s"))
        out["digest"] = made["id"]
    pending = _get(conn, "mailwatch:urgent", {})
    before = json.dumps(pending, sort_keys=True)
    for nid in list(pending):
        p = pending[nid]
        row = conn.execute("SELECT read_at, dismissed_at, source_state FROM notification WHERE id=?", (nid,)).fetchone()
        if not row or row[0] or row[1] or row[2] == "resolved" or p["count"] >= REMIND_MAX:
            del pending[nid]
            continue
        if when - p["last"] >= REMIND_S:
            conn.execute("UPDATE notification SET duplicate_count=duplicate_count+1, last_seen_at=? WHERE id=?",
                         (notifications._iso(when), nid))
            p["count"] += 1
            p["last"] = when
            _toast(conn, p["heading"] + " (reminder %d of %d)" % (p["count"], REMIND_MAX), p["title"])
            out["reminders"] += 1
            if p["count"] >= REMIND_MAX:
                del pending[nid]
    if json.dumps(pending, sort_keys=True) != before:
        _put(conn, "mailwatch:urgent", pending)
    if when - (_get(conn, "mailwatch:pruned", 0) or 0) < 3600:
        return out
    _put(conn, "mailwatch:pruned", when)
    cutoff = when - KEEP_S
    for key, raw in conn.execute("SELECT key, value FROM engine_state WHERE key LIKE 'mailwatch:notified:%' "
                                 "OR key LIKE 'mailwatch:recent:%'").fetchall():
        try:
            if json.loads(raw).get("ts", 0) < cutoff:
                conn.execute("DELETE FROM engine_state WHERE key=?", (key,))
        except (ValueError, AttributeError):
            conn.execute("DELETE FROM engine_state WHERE key=?", (key,))
    return out


def claim_toast(conn, now):
    """At most one tray toast for the tray's next tick ([] when none): {"heading", "title"}."""
    queue = _get(conn, "mailwatch:toasts", [])
    if not queue:
        return []
    first = queue.pop(0)
    _put(conn, "mailwatch:toasts", queue)
    return [first]
