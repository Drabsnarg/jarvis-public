"""D159: the rescue pass. Lists mail Jarvis moved (to Spam, to a JARVIS label, out of the Inbox) in the last N days that
looks "probably wanted", and proposes putting it back on ONE card. Proposing changes nothing.

Candidates come only from the triage journal (agent operations Jarvis itself made: move_spam, label, archive), never from
a search of Gmail's Spam folder. A candidate must still be where Jarvis put it (still in Spam / still labelled / still out
of the Inbox) and carry at least one "probably wanted" signal, read live from Gmail metadata:
  - own: the sender is CJ's own address;
  - replied: CJ has sent mail to that address before (a Sent search);
  - protected: the sender is on CJ's own allow or never-spam list.
Not available, said plainly: "sender in contacts" (contact records hold no email address, only a name, so a match would
be spoofable) and "a rule since removed" (no rule moves mail yet, so no moved mail names a rule).

Confirm (CJ's click through chat.confirm) undoes exactly the listed message ids through the existing journaled undo
(Triage.untrash_operation with only_ids): the same exact label restore as Undo in Gmail Review, every row written to the
triage journal. Nothing is deleted or trashed. A message already back, gone or changed is skipped. A rescued message has no
redo of its own: if it was wrongly rescued, CJ moves it again by hand.
"""
import hashlib
import json
import re
import time

from . import gmail_triage

DEFAULT_DAYS = 7
MAX_DAYS = 60
MAX_IDS = 25
TTL = 3600
MOVED = {"moved_spam": "Spam", "archived": "the Archive", "labeled": "a JARVIS label"}
_ADDR = re.compile(r"[a-z0-9._%+'-]{1,64}@[a-z0-9.-]{1,120}\.[a-z]{2,24}")


class RescueRefused(ValueError):
    pass


def _address(sender):
    m = _ADDR.search((sender or "").lower())
    return m.group(0) if m else ""


def _digest(entries):
    return hashlib.sha256(json.dumps(entries, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def propose(svc, days=DEFAULT_DAYS, now=None, account_id=None):
    """A card {"kind": "mail_rescue", ...} (or None when nothing qualifies). Read-only: no modify, no journal write."""
    if type(days) is not int or not 1 <= days <= MAX_DAYS:
        raise RescueRefused("Days must be 1 to %d." % MAX_DAYS)
    triage = getattr(svc, "triage", None)
    if triage is None:
        raise RescueRefused("Mail changes are not available on this connection.")
    when = time.time() if now is None else now
    account = svc.identity()
    rules = svc.sender_rules if isinstance(svc.sender_rules, dict) else {}
    protected = set(rules.get("allowlist", [])) | set(rules.get("never_spam", []))
    replied = {}
    labels = {}
    entries, lines, total = [], [], 0
    ops = sorted((o for o in triage.operations.values()
                  if o.get("kind") == "agent" and o.get("account") == account and o.get("op") in ("move_spam", "label", "archive")
                  and o.get("created", 0) >= when - days * 86400),
                 key=lambda o: (o.get("created", 0), o.get("operation_id", "")), reverse=True)
    for op in ops:
        picked = []
        for result in op.get("results") or []:
            if result.get("status") not in MOVED or total + len(picked) >= MAX_IDS:
                continue
            ident = result.get("id")
            try:
                snap = gmail_triage._snapshot(svc.transport.get(gmail_triage._id(ident)))
            except Exception:
                continue  # gone or unreadable: never proposed
            have = set(snap["labels"])
            if op["op"] == "move_spam" and not ("SPAM" in have and "INBOX" not in have):
                continue
            if op["op"] == "archive" and "INBOX" in have:
                continue
            if op["op"] == "label":
                if result.get("label_id") not in have:
                    continue
            addr = _address(snap["sender"])
            if not addr:
                continue
            signals = []
            if addr == account:
                signals.append("it is from your own address")
            if addr in protected:
                signals.append("you put this sender on your allow list")
            if addr not in replied:
                try:
                    found = svc.search({"to": addr, "in_folder": "sent"}, limit=1)
                    replied[addr] = bool(found.get("messages"))
                except Exception:
                    replied[addr] = False
            if replied[addr]:
                signals.append("you have written to this sender before")
            if not signals:
                continue
            picked.append((ident, snap, signals))
        if picked:
            total += len(picked)
            entries.append({"operation_id": op["operation_id"], "proposal_digest": op["proposal_digest"],
                            "ids": [p[0] for p in picked], "was": op["op"] if op["op"] != "label" else "label: %s" % op.get("label")})
            for ident, snap, signals in picked:
                lines.append("%s: \"%s\" (moved to %s; %s)" % (snap["sender"], snap["subject"], MOVED[
                    next(r for r in op["results"] if r["id"] == ident)["status"]], "; ".join(signals)))
    if not entries:
        return None
    return {"kind": "mail_rescue", "account": account, "account_id": account_id, "entries": entries, "lines": lines,
            "count": total, "digest": _digest(entries), "expires": when + TTL, "days": days}


def confirm(svc, card, now=None):
    """CJ's click: undo exactly the card's ids through the existing journaled undo. Returns {"results": [...]}."""
    if not isinstance(card, dict) or card.get("kind") != "mail_rescue":
        raise RescueRefused("Not a rescue card.")
    if _digest(card.get("entries")) != card.get("digest"):
        raise RescueRefused("The rescue list changed. Ask for a fresh one.")
    if (time.time() if now is None else now) >= card["expires"]:
        raise RescueRefused("The rescue list expired. Ask for a fresh one.")
    triage = getattr(svc, "triage", None)
    if triage is None:
        raise RescueRefused("Mail changes are not available on this connection.")
    account = svc.identity()
    if account != card.get("account"):
        raise RescueRefused("The connected Google account changed.")
    out = []
    for e in card["entries"]:
        res = triage.untrash_operation(account, e["operation_id"], e["proposal_digest"], only_ids=list(e["ids"]))
        out.extend({"id": r["id"], "status": r["status"]} for r in res["results"] if r["id"] in e["ids"])
    return {"results": out}


def card_lines(card):
    head = "I found %d message%s Jarvis moved in the last %d days that you probably want back:" % (
        card["count"], "" if card["count"] == 1 else "s", card["days"])
    return [head] + card["lines"] + ["Confirm puts back exactly these. Nothing is deleted. Nothing moves until you confirm."]
