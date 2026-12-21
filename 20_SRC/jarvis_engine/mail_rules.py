"""D159: plain-English mail rules. CJ writes a sentence; code turns it into ONE structured rule, shows it back, and saves
exactly what was shown only after CJ confirms.

Boundaries (D105 taint rules):
- The only entrance is CJ's own typed "/rule <sentence>" in chat (chat.send, no model). No chat tool, agent tool or grant
  can propose, confirm, edit or remove a rule, and text from a mail can never reach this module. confirm() and remove()
  refuse every actor but CJ's, and refuse a caller that says mail text is in its run (mail_tainted).
- The parser is deterministic. A model may only PROPOSE the structured form for a sentence the parser could not read
  (propose_with_model), on a private lane (local or the Claude subscription) because the sentence is CJ's own mail wish;
  its output goes through the same validator and the same show-back, and what CJ confirms is the structured form he saw.
- A rule can only label with a JARVIS/<name> label, take mail out of the Inbox (archive) or mark it read. Never delete,
  Trash, Spam, forward, reply or send: such a sentence is refused. A sender must be an address or a domain; a display name
  is refused (the sender controls it, so a name match could hide mail).
- Nothing HERE changes mail. Saved rules are data. mail_rule_runner (a background core job, behind CJ's own switch "Mail rules
  move mail", default OFF) is the only code that applies them, to new mail only.
"""
import hashlib
import json
import re
import secrets
import time

from . import control

KEY = "mailrules:v1"
PROPOSAL_PREFIX = "mailrules:proposal:"
MAX_RULES = 50
TTL = 3600
LABEL = re.compile(r"^JARVIS/[A-Za-z0-9][A-Za-z0-9 _-]{0,39}$")
_ADDR = r"[a-z0-9._%+'-]{1,64}@[a-z0-9.-]{1,120}\.[a-z]{2,24}"
_DOMAIN = r"@?[a-z0-9-]{1,63}(?:\.[a-z0-9-]{1,63})*\.[a-z]{2,24}"
ADDRESS = re.compile("^" + _ADDR + "$")
DOMAIN = re.compile("^@[a-z0-9.-]{1,120}\\.[a-z]{2,24}$")
CATEGORIES = {"newsletter": "newsletter-style mail", "receipt": "receipts and order mail"}
OPS = ("label", "archive", "mark_read")
FORBIDDEN = re.compile(r"\b(delete[sd]?|trash(?:ed)?|bin|spam|junk|forward(?:s|ed)?|send(?:s)?|repl(?:y|ies)|auto-?repl(?:y|ies)|"
                       r"unsubscribe|block|remove|erase|destroy)\b")
COMPLEX = re.compile(r"\b(except|unless|but|not|never|don't|dont|only if|otherwise|if)\b")
SKIP_WORDS = ("inbox", "archive", "read", "spam", "trash", "jarvis")


class RuleRefused(ValueError):
    """A rule could not be made or saved. .code is a short stable reason; str() is plain English for CJ."""

    def __init__(self, code, message=None):
        super().__init__(message or code)
        self.code = code


MESSAGES = {
    "not_cj": "Only you can write or confirm a mail rule.",
    "untrusted_mail_cannot_create_rule": "Mail text is in this conversation, so a rule cannot be made here. Clear the chat and type the rule again.",
    "empty": "Say what the rule should do, for example: anything from @school.org goes to JARVIS/School.",
    "forbidden_action": "A mail rule can only label, archive or mark mail read. It never deletes, trashes, marks spam, "
                        "forwards, replies or sends.",
    "too_complex": "Say one simple rule at a time, without exceptions or conditions like unless, not or if.",
    "sender_needs_address": "Tell me the sender as an address or a domain, for example: from @school.org or from "
                            "office@school.org. A name alone is refused because the sender chooses it.",
    "no_condition": "Say which mail it applies to: from an address or @domain, a subject that contains a phrase, or "
                    "newsletters or receipts.",
    "no_action": "Say what to do: go to JARVIS/<name>, skip the inbox, or mark it read.",
    "bad_label": "The label has to be JARVIS/<name> (letters, numbers, space, - or _).",
    "unparsed": "I could not read that as a rule.",
    "already_saved": "You already have this rule.",
    "too_many": "You already have the maximum of %d rules." % MAX_RULES,
    "unknown_proposal": "That rule proposal is gone or expired. Write the rule again.",
    "changed": "The rule changed since it was shown. Write it again.",
    "bad_rule": "That is not a valid rule.",
    "no_such_rule": "There is no rule with that number.",
    "model_lane": "A model may only propose a rule on a private lane (local or the Claude subscription).",
}


def _refuse(code, extra=""):
    return RuleRefused(code, MESSAGES.get(code, code) + extra)


# ---------------------------------------------------------------- storage (engine_state)
def _get(conn, key):
    r = conn.execute("SELECT value FROM engine_state WHERE key = ?", (key,)).fetchone()
    return r[0] if r else None


def _put(conn, key, value):
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) ON CONFLICT(key) DO UPDATE SET "
                 "value = excluded.value, ts = excluded.ts", (key, value))


def _store(conn):
    try:
        raw = json.loads(_get(conn, KEY) or "{}")
    except ValueError:
        raw = {}
    rules = []
    for r in raw.get("rules", []) if isinstance(raw, dict) else []:
        try:
            rules.append(dict(clean(r), id=r["id"]))
        except (RuleRefused, KeyError, TypeError):
            continue  # a damaged stored rule is never used
    removed = raw.get("removed", []) if isinstance(raw, dict) and isinstance(raw.get("removed"), list) else []
    stamps = raw.get("confirmed", {}) if isinstance(raw, dict) and isinstance(raw.get("confirmed"), dict) else {}
    return {"rules": rules, "next": int(raw.get("next", 1)) if isinstance(raw, dict) and isinstance(raw.get("next"), int) else 1,
            "removed": [x for x in removed if isinstance(x, dict)][-100:],
            "confirmed": {k: v for k, v in stamps.items() if isinstance(k, str) and type(v) in (int, float)}}


def rules(conn):
    """CJ's saved routing rules, each {"id", "when", "do", "text"}."""
    return _store(conn)["rules"]


def confirmed_at(conn, rule_id):
    """Epoch seconds when CJ confirmed this rule (the floor the rule runner uses for "new mail"), or None when unknown
    (a rule saved before this was recorded): the runner then uses only its own switch time."""
    return _store(conn)["confirmed"].get(rule_id)


def removed(conn):
    """Tombstones of rules CJ removed: {"id", "when", "do", "removed_at"} (a signal the rescue pass may one day use)."""
    return _store(conn)["removed"]


# ---------------------------------------------------------------- the structured shape
def clean(raw):
    """Validate a structured rule (id is not part of it): {"when": {...}, "do": [...], "text": str}. Returns a fresh dict."""
    if not isinstance(raw, dict) or not {"when", "do", "text"} <= set(raw) or set(raw) - {"when", "do", "text", "id"}:
        raise _refuse("bad_rule")
    when, do, text = raw["when"], raw["do"], raw["text"]
    if not isinstance(when, dict) or not when or set(when) - {"sender", "domain", "subject_contains", "category"}:
        raise _refuse("bad_rule")
    out_when = {}
    if "sender" in when:
        s = when["sender"].strip().lower() if isinstance(when["sender"], str) else ""
        if not ADDRESS.fullmatch(s):
            raise _refuse("sender_needs_address")
        out_when["sender"] = s
    if "domain" in when:
        d = when["domain"].strip().lower() if isinstance(when["domain"], str) else ""
        if not DOMAIN.fullmatch(d):
            raise _refuse("sender_needs_address")
        out_when["domain"] = d
    if "subject_contains" in when:
        w = " ".join(when["subject_contains"].split()).lower() if isinstance(when["subject_contains"], str) else ""
        if not 2 <= len(w) <= 40 or any(ord(c) < 32 for c in w):
            raise _refuse("bad_rule")
        out_when["subject_contains"] = w
    if "category" in when:
        if when["category"] not in CATEGORIES:
            raise _refuse("bad_rule")
        out_when["category"] = when["category"]
    if "category" in out_when and ({"sender", "domain"} & set(out_when) or "subject_contains" in out_when):
        raise _refuse("bad_rule")
    if "sender" in out_when and "domain" in out_when:
        raise _refuse("bad_rule")
    if not isinstance(do, list) or not 1 <= len(do) <= 3:
        raise _refuse("bad_rule")
    out_do, seen = [], set()
    for step in do:
        if not isinstance(step, dict) or step.get("op") not in OPS or step["op"] in seen:
            raise _refuse("bad_rule")
        seen.add(step["op"])
        if step["op"] == "label":
            if set(step) != {"op", "label"} or not isinstance(step["label"], str) or not LABEL.fullmatch(step["label"]):
                raise _refuse("bad_label")
            out_do.append({"op": "label", "label": step["label"]})
        else:
            if set(step) != {"op"}:
                raise _refuse("bad_rule")
            out_do.append({"op": step["op"]})
    out_do.sort(key=lambda s: OPS.index(s["op"]))
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 300 or any(ord(c) < 32 for c in text):
        raise _refuse("bad_rule")
    return {"when": out_when, "do": out_do, "text": text.strip()}


def digest(rule):
    body = {k: rule[k] for k in ("when", "do", "text")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def describe(rule):
    """The exact words shown to CJ, written by code from the structured rule (never from the sentence)."""
    w = rule["when"]
    parts = []
    if "sender" in w:
        parts.append("is from the address %s" % w["sender"])
    if "domain" in w:
        parts.append("is from anyone at %s" % w["domain"])
    if "subject_contains" in w:
        parts.append('has "%s" in the subject' % w["subject_contains"])
    if "category" in w:
        parts.append("looks like %s (Jarvis's own newsletter/receipt check)" % CATEGORIES[w["category"]])
    acts = []
    for s in rule["do"]:
        acts.append({"label": "put the label %s on it" % s.get("label"), "archive": "take it out of the Inbox (archive)",
                     "mark_read": "mark it read"}[s["op"]])
    return ("When a message " + " and ".join(parts) + ", Jarvis will " + "; ".join(acts) +
            ". It never deletes, trashes, marks spam, forwards, replies or sends. Every change can be undone.")


# ---------------------------------------------------------------- deterministic parser
_SENDER = re.compile(r"\bfrom\s+(?:the\s+)?(?:address\s+|domain\s+|sender\s+)?(\S+)")
_SUBJECT = re.compile(r"\bsubject\s+(?:line\s+)?(?:contains|has|includes|mentions|says|with)\s+"
                      r"(?:\"([^\"]{2,40})\"|'([^']{2,40})'|“([^”]{2,40})”|"
                      r"([a-z0-9][a-z0-9 ._-]{1,38}?)(?=\s+(?:goes|go|to|should|skip|skips|get|gets|are|is|and|will|then|mark|"
                      r"archive|label)\b|[,.;]|$))")
_SUBJECT2 = re.compile(r"\b(?:with|having)\s+(?:\"([^\"]{2,40})\"|'([^']{2,40})')\s+in\s+(?:the\s+)?subject")
_JARVIS_LABEL = re.compile(r"\bJARVIS/([A-Za-z0-9][A-Za-z0-9_-]{0,39})", re.I)
_LABEL_WORD = re.compile(r"\b(?:goes?\s+to|go\s+to|label(?:l?ed)?(?:\s+(?:it|them))?(?:\s+as)?|put(?:\s+(?:it|them))?\s+"
                         r"(?:in|into|under)|file(?:\s+(?:it|them))?\s+(?:in|under)|move(?:\s+(?:it|them))?\s+to)\s+"
                         r"(?:the\s+)?([a-z0-9][a-z0-9_-]{0,39})\b", re.I)
_ARCHIVE = re.compile(r"\bskip(?:s|ping)?\s+(?:the\s+)?inbox\b|\barchive[sd]?\b|\bout\s+of\s+(?:the\s+)?inbox\b|"
                      r"\bbypass(?:es)?\s+(?:the\s+)?inbox\b")
_MARKREAD = re.compile(r"\bmark(?:s|ed)?(?:\s+(?:it|them))?\s+(?:as\s+)?read\b|\bmark\s+read\b")


def parse(sentence):
    """One sentence -> a structured rule {"when", "do", "text"}, or RuleRefused. Deterministic; reads only CJ's sentence."""
    if not isinstance(sentence, str) or not sentence.strip():
        raise _refuse("empty")
    text = " ".join(sentence.split())
    if len(text) > 300:
        raise _refuse("unparsed", " It is too long; keep a rule to one short sentence.")
    low = text.casefold()
    low = low.replace("’", "'")
    bad = FORBIDDEN.search(low)
    if bad:
        raise _refuse("forbidden_action", " (%s)" % bad.group(1))
    if COMPLEX.search(low):
        raise _refuse("too_complex")
    when = {}
    m = _SENDER.search(low)
    if m:
        token = m.group(1).strip(".,;:!?\"'()")
        if ADDRESS.fullmatch(token):
            when["sender"] = token
        elif re.fullmatch(_DOMAIN, token) and (token.startswith("@") or token.count(".") >= 1) and not token.startswith("jarvis/"):
            when["domain"] = token if token.startswith("@") else "@" + token
        else:
            raise _refuse("sender_needs_address")
    sm = _SUBJECT.search(low) or _SUBJECT2.search(low)
    if sm:
        when["subject_contains"] = next(g for g in sm.groups() if g).strip()
    if not when:
        cats = {c for c, pat in (("newsletter", r"\bnewsletters?\b"), ("receipt", r"\breceipts?\b")) if re.search(pat, low)}
        if len(cats) == 1:
            when["category"] = cats.pop()
    if not when:
        raise _refuse("no_condition")
    do = []
    lm = _JARVIS_LABEL.search(text)
    if lm:
        do.append({"op": "label", "label": "JARVIS/" + lm.group(1)})
    else:
        wm = _LABEL_WORD.search(text)
        if wm and wm.group(1).lower() not in SKIP_WORDS:
            token = wm.group(1)
            do.append({"op": "label", "label": "JARVIS/" + (token[:1].upper() + token[1:] if token.islower() else token)})
    if _ARCHIVE.search(low):
        do.append({"op": "archive"})
    if _MARKREAD.search(low):
        do.append({"op": "mark_read"})
    if not do:
        raise _refuse("no_action")
    return clean({"when": when, "do": do, "text": text})


# ---------------------------------------------------------------- propose -> show -> confirm
def _guard(actor, mail_tainted):
    if actor not in control.CJ_ACTORS:
        raise _refuse("not_cj")
    if mail_tainted:
        raise _refuse("untrusted_mail_cannot_create_rule")


def _same(a, b):
    return a["when"] == b["when"] and a["do"] == b["do"]


def _proposal(conn, rule, source, now):
    store = _store(conn)
    if len(store["rules"]) >= MAX_RULES:
        raise _refuse("too_many")
    if any(_same(r, rule) for r in store["rules"]):
        raise _refuse("already_saved")
    pid = secrets.token_hex(8)
    card = {"kind": "mail_rule", "proposal_id": pid, "rule": rule, "digest": digest(rule), "source": source,
            "lines": [describe(rule), "Your words: " + rule["text"],
                      "Nothing is saved until you confirm. " + switch_words(conn)]}
    _put(conn, PROPOSAL_PREFIX + pid, json.dumps({"rule": rule, "digest": card["digest"], "expires": now + TTL,
                                                  "source": source}, sort_keys=True))
    return card


def propose(conn, sentence, actor, mail_tainted=False, now=None):
    """CJ's sentence -> a proposal card (shown back, NOT saved). Raises RuleRefused (code + plain reason)."""
    _guard(actor, mail_tainted)
    return _proposal(conn, parse(sentence), "words", time.time() if now is None else now)


def propose_with_model(conn, sentence, actor, proposer, lane_private, mail_tainted=False, now=None):
    """For a sentence parse() could not read: an injected `proposer(sentence) -> dict` may PROPOSE the structured form. It
    must run on a private lane (lane_private is True only for local or the Claude subscription: mail wishes are private).
    The output passes clean() like any rule and is shown back marked as model-proposed; only CJ's confirm saves it.
    No provider is wired here: the caller supplies the proposer."""
    _guard(actor, mail_tainted)
    if lane_private is not True:
        raise _refuse("model_lane")
    try:
        return _proposal(conn, parse(sentence), "words", time.time() if now is None else now)
    except RuleRefused as ex:
        if ex.code not in ("unparsed", "no_condition", "no_action"):
            raise
    try:
        raw = proposer(sentence)
        rule = clean({"when": raw["when"], "do": raw["do"], "text": " ".join(str(sentence).split())[:300]})
    except RuleRefused:
        raise
    except Exception:
        raise _refuse("unparsed") from None
    return _proposal(conn, rule, "model", time.time() if now is None else now)


def confirm(conn, log, proposal_id, digest_value, actor, mail_tainted=False, now=None):
    """CJ confirms the exact proposal he was shown: the stored structured rule is re-validated and saved once; its digest
    must equal the one shown. Returns the saved rule (with its id)."""
    _guard(actor, mail_tainted)
    raw = _get(conn, PROPOSAL_PREFIX + str(proposal_id))
    if raw is None:
        raise _refuse("unknown_proposal")
    prop = json.loads(raw)
    when = time.time() if now is None else now
    if when >= prop["expires"]:
        conn.execute("DELETE FROM engine_state WHERE key = ?", (PROPOSAL_PREFIX + str(proposal_id),))
        raise _refuse("unknown_proposal")
    rule = clean(prop["rule"])
    if digest(rule) != prop["digest"] or digest_value != prop["digest"]:
        raise _refuse("changed")
    store = _store(conn)
    if len(store["rules"]) >= MAX_RULES:
        raise _refuse("too_many")
    if any(_same(r, rule) for r in store["rules"]):
        raise _refuse("already_saved")
    saved = dict(rule, id="r%d" % store["next"])
    store["rules"].append(saved)
    store["confirmed"][saved["id"]] = float(when)  # not rounded down: a message from just before it is not new
    store["next"] += 1
    _put(conn, KEY, json.dumps(store, sort_keys=True))
    conn.execute("DELETE FROM engine_state WHERE key = ?", (PROPOSAL_PREFIX + str(proposal_id),))
    log.write("setting", "jarvis", actor, code="mail_rule_saved", detail="id=%s,source=%s" % (saved["id"], prop.get("source")))
    return saved


def remove(conn, log, rule_id, actor, mail_tainted=False, now=None):
    """CJ removes one rule (a tombstone is kept). Never touches mail."""
    _guard(actor, mail_tainted)
    store = _store(conn)
    hit = next((r for r in store["rules"] if r["id"] == rule_id), None)
    if hit is None:
        raise _refuse("no_such_rule")
    store["rules"] = [r for r in store["rules"] if r["id"] != rule_id]
    store["removed"].append({"id": hit["id"], "when": hit["when"], "do": hit["do"],
                             "removed_at": int(time.time() if now is None else now)})
    _put(conn, KEY, json.dumps(store, sort_keys=True))
    log.write("setting", "jarvis", actor, code="mail_rule_removed", detail="id=%s" % rule_id)
    return hit


# ---------------------------------------------------------------- matching (pure; for a later, separately approved runner)
def _address_of(sender):
    m = re.search(_ADDR, (sender or "").lower())
    return m.group(0) if m else ""


def matches(rule, message, classification=None):
    """True when a message row {"sender", "subject"} satisfies the rule's conditions. No effect."""
    w = rule["when"]
    addr = _address_of(message.get("sender"))
    if "sender" in w and addr != w["sender"]:
        return False
    if "domain" in w and not (addr and addr.endswith(w["domain"]) and addr.split("@")[-1] == w["domain"][1:]):
        return False
    if "subject_contains" in w and w["subject_contains"] not in (message.get("subject") or "").casefold():
        return False
    if "category" in w and classification != w["category"]:
        return False
    return True


def switch_words(conn):
    """Plain words on whether saved rules move mail right now: it depends on CJ's own switch (default off), read live."""
    try:
        from . import mail_rule_runner
        on = mail_rule_runner.settings(conn)["enabled"]
    except Exception:
        on = False
    if on:
        return ("The mail-rules switch is ON: new mail that matches a saved rule is labelled, archived or marked read within "
                "a few minutes, and every move can be undone in Gmail Review.")
    return "The mail-rules switch is OFF, so saved rules do not move any mail until you turn it on in Settings."


def list_text(conn):
    rs = rules(conn)
    if not rs:
        return "You have no mail rules. Write one like: /rule anything from @school.org goes to JARVIS/School"
    return "Your mail rules (%s):\n" % switch_words(conn) + "\n".join(
        "%s: %s" % (r["id"], describe(r)) for r in rs)
