"""Session 4 (CONNECTION_PLAN slice 10): the claims gate and the task state block.

Jarvis may not tell CJ it DID something unless the F1 task record (D108, schema 43) shows that step
completed, checked in CODE (task_record.run_check), never by the model. Both reply sinks pass through
the gate: chat replies (chat.answer, with this answer's own tool results added as evidence) and agent
answers (agents.write_report, from the record's rows). The state block (state_block) shows CJ where
each task stands, rendered by code from the same record, in plain language with no internal values.

Nested child steps count only under their own records: a step a sub-agent ran backs the sub-agent's
own claims; in the parent's answer it appears only as a plain clarifying line naming who did it.

The gate never deletes the model's words. It appends plain-language corrections ("Not done: ..."),
so CJ always sees both what the model said and what the record actually shows.
"""
import re

MAX_NOTES = 6

# (family, claim regex, noun, "Not done" text). The slice 10 design verbs, plus the risky action
# verbs the step 5 pre-check found uncovered (deleted/trashed, moved, scheduled, notified, wrote;
# replied/forwarded fold into the send family because only CJ's click delivers anything).
FAMILIES = (
    ("sent", r"\b(?:sent|resent|replied|forwarded)\b", "send",
     "nothing was sent, replied to or forwarded in this run; Jarvis sends only after CJ clicks a send card"
     " (a trusted-list email waits 2 minutes for Undo and is sent later, not in this run)"),
    ("archived", r"\barchived\b", "archive", "no message was archived in this run"),
    ("deleted", r"\b(?:deleted|trashed)\b", "delete",
     "nothing was deleted or trashed in this run; Gmail Spam and Trash moves need CJ's click"),
    ("moved", r"\bmoved\b", "move", "no message was moved in this run"),
    ("labelled", r"\b(?:re)?labell?ed\b", "label change", "no label was changed in this run"),
    ("created", r"\b(?:created|drafted)\b", "creation", "nothing was created in this run"),
    ("queued", r"\bqueued\b", "queued task", "no task was queued in this run"),
    ("scheduled", r"\bscheduled\b", "schedule change", "no schedule was set in this run"),
    ("notified", r"\bnotified\b", "notification", "no notification was sent in this run"),
    ("wrote", r"\bwrote\b", "write", "no file was written in this run"),
    ("ran", r"\bran\b", "run", "no tool step ran in this run"),
    ("searched", r"\bsearched\b", "search", "no search ran in this run"),
)
PATTERNS = {f[0]: re.compile(f[1], re.IGNORECASE) for f in FAMILIES}
# Words that, right before the verb, make the sentence a denial, not a claim. Checked in a short
# window before the verb, never sentence-wide: "No problem, I sent it" stays a claim (pre-check 1).
NEG_BEFORE = frozenset({"not", "never", "nothing", "none", "cannot", "without", "unable"})
NEG_WINDOW = 3
_CLAUSE_BREAK = re.compile(r",|;|:|\bbut\b|\band\b|\bwhile\b|\bthen\b", re.IGNORECASE)
_SENTENCES = re.compile(r"[^.!?\n]+")


def _hay(item):
    return ("%s %s" % (item.get("tool") or "", item.get("op") or "")).lower()


def _gmail_proposal(item):
    """Gmail trash and mark_spam only make an exact preview plus an approval card (D96): they are
    proposals, never completed deletes (r6: the s4/full-codebase claims findings)."""
    from . import db
    return item.get("tool") == "gmail" and item.get("op") in db.GMAIL_PROPOSE_OPS


# Families whose claims name one affected item; a claim that names an identifier is backed only by a
# step whose code-checked evidence shows that identifier was affected (r6: the wrong-target finding).
ITEM_FAMILIES = ("archived", "deleted", "moved", "labelled")
# r7: a list after the noun ("messages A2, B2 and C2") names every listed id, not only the first.
# Only the noun is consumed, so "message A2 and message B2" still finds B2 after the second noun.
_NOUN = re.compile(r"\b(?:message|thread|email|mail|draft|card)s?\s+", re.IGNORECASE)
_LIST_TOK = re.compile(r"\s*(?:,\s*and\b|,|\band\b|&)?\s*([A-Za-z0-9_\-]{1,40})")


def _id_like(tok):
    """Identifier-shaped: letters and digits mixed, a long number, or a single capital reference
    ('message B'); never plain words, pronouns ('I'), articles ('A'), counts or small ordinals
    ('message 2 of 5') - builder self-review #1."""
    if len(tok) == 1:
        return tok.isupper() and tok not in ("I", "A")
    if tok.isdigit():
        return len(tok) >= 6
    return any(c.isdigit() for c in tok)


def _targets(sentence, known_ids):
    """Identifiers the sentence names: any token that is a known affected/read id, or an id-shaped
    token right after a word like 'message'. Plain words such as 'the lunch message' name no
    identifier, so family-level evidence still backs them."""
    out = set()
    for tok in re.findall(r"[A-Za-z0-9_\-]+", sentence):
        if len(tok) >= 2 and tok in known_ids:
            out.add(tok)
    for m in _NOUN.finditer(sentence):
        pos = m.end()
        while True:  # the first token, then each separated id; stop at the first non-id
            t = _LIST_TOK.match(sentence, pos)
            if t is None or not _id_like(t.group(1)):
                break
            out.add(t.group(1))
            pos = t.end()
    return out


def _all_ids(items):
    return {str(i) for it in items for i in (it.get("ids") or ())}


def _matches(family, items):
    """Completed evidence that backs one claim family. `items` are dicts {tool, op, ...} from PASSED
    record steps or this answer's ok tool results."""
    for it in items:
        hay = _hay(it)
        if family == "sent":
            ok = (it.get("op") == "send" or it.get("tool") == "send")  # no such tool exists today: fail closed
        elif family == "archived":
            ok = "archive" in hay
        elif family == "deleted":
            # a proposal is not a delete; gmail trash/mark_spam ARE the propose ops (D96)
            ok = ("delete" in hay or "trash" in hay) and "propose" not in hay and not _gmail_proposal(it)
        elif family == "moved":
            ok = "archive" in hay or "move" in hay
        elif family == "labelled":
            ok = it.get("op") in ("label", "unlabel") or "label" in (it.get("tool") or "")
        elif family == "created":
            ok = "create" in hay or "draft" in hay
        elif family == "queued":
            ok = "queue" in hay or it.get("tool") == "create_task" or it.get("op") == "create_task"
        elif family == "scheduled":
            ok = "schedule" in hay
        elif family == "notified":
            ok = "notify" in hay
        elif family == "wrote":
            ok = "write" in hay or "draft" in hay
        elif family == "ran":
            ok = it.get("tool") not in (None, "use_ai", "answer")
        else:  # searched
            ok = "search" in hay
        if ok:
            return it
    return None


def _pending_matches(family, pending):
    """A proposal card waiting for CJ's click. It backs `created` only when the card IS a draft
    (send, draft or task kinds: the draft itself was really made); for `sent`, `deleted` and
    `queued` it changes the wording to name CJ's click; it backs nothing else (r6: any pending
    kind backed `created`, and a pending task card silently backed `queued`)."""
    kinds = " ".join(str(k) for k in pending).lower()
    if family == "sent":
        return "send" in kinds
    if family == "deleted":
        return "trash" in kinds or "spam" in kinds
    if family == "queued":
        return "task" in kinds
    if family == "created":
        # a card the run really made backs "created": drafts AND gmail proposal cards; a bare
        # approval kind alone does not (full-codebase P3-F4 probe)
        return any(k in kinds for k in ("send", "draft", "task", "propose", "trash", "spam"))
    return False


def _verb_hits(sentence):
    """[(start, family, positive)] for every verb occurrence, in sentence order. `positive` is
    False when a denial word sits right before it. Every occurrence is checked: a negated first
    verb must not hide a later positive claim in the same sentence (r6: "I never sent A, but I
    sent B."). Denied occurrences still bound their neighbours' local text (r7)."""
    hits = []
    for family, pattern in PATTERNS.items():
        for hit in pattern.finditer(sentence):
            before = re.findall(r"[a-z']+", sentence[:hit.start()].lower())[-NEG_WINDOW:]
            denied = any(w in NEG_BEFORE or w.endswith("n't") for w in before)
            hits.append((hit.start(), family, not denied))
    return sorted(hits)


def find_claims(text):
    """[(family, local text)] for each DOING claim in the text. A claim is skipped only when a
    denial word sits in the few words right before the verb (pre-check item 1: a 'no' or 'will'
    elsewhere in the sentence must not mask it).

    Item families (archive, delete, move, label) yield EVERY positive verb occurrence with its own
    local text: from the verb to the next verb occurrence of any family, denied or not (the
    sentence's first verb also keeps the words before it, for "message A2 was archived"). Each
    occurrence's targets are then checked on their own, so one completed item cannot back another
    (r7: the A2/B2 finding; also across sentences). No named target is orphaned: text in a
    non-item verb's span ("I searched the inbox and message B2 was ...") carries forward to the
    next item verb; a denied item verb's span carries only what follows its last clause break, so
    "never archived A2, but message B2 was archived" still asks about B2 while "never archived A2,
    but I archived B2" does not ask about A2. Other families stay one claim per family: their notes
    are family-level."""
    return [(family, local) for family, local, _sentence, _owned in _claims(text)]


def _claims(text):
    """find_claims with two more fields per claim: the whole sentence, and the text of the
    sentence's item spans (denied or positive) - the ids named there are 'owned' by an item verb.
    An item claim whose own text names no id is checked against the sentence's ids that no item
    span owns (r7, advisor probe A: "I archived the message sent by your bank, message B2")."""
    seen, out = set(), []
    for m in _SENTENCES.finditer(text or ""):
        sentence = m.group(0)
        hits = _verb_hits(sentence)
        owned = " ".join(sentence[0 if i == 0 else s:(hits[i + 1][0] if i + 1 < len(hits) else len(sentence))]
                         for i, (s, f, _p) in enumerate(hits) if f in ITEM_FAMILIES)
        carry = ""
        for i, (start, family, positive) in enumerate(hits):
            stop = hits[i + 1][0] if i + 1 < len(hits) else len(sentence)
            span = sentence[0 if i == 0 else start:stop]
            if family in ITEM_FAMILIES:
                tail = carry + " " + span
                if positive:
                    out.append((family, tail.strip(), sentence, owned))
                # what follows the span's last clause break may be the next item claim's subject
                # ("I labelled A2 and message B2 was archived"): it is ALSO carried (copied, so this
                # claim still checks it too: a conservative extra note, never a false pass)
                cuts = list(_CLAUSE_BREAK.finditer(tail))
                carry = tail[cuts[-1].end():] if cuts else ""
                continue
            carry += " " + span  # a non-item verb's objects may be the next item claim's subject
            if not positive:
                continue
            if family not in seen:
                seen.add(family)
                out.append((family, sentence.strip(), sentence, ""))
    return out


def gate(text, own, others=(), refused=(), pending=()):
    """(text unchanged, plain-language notes). A claim backed by this agent's own completed step is
    let through; one backed only by another agent's step gets a line naming who did it; an attempted
    but refused tool is said to be refused; anything else is 'Not done'."""
    found = []  # (family, note) in text order; every claim is checked before the cap applies
    known = _all_ids(list(own) + list(others))

    def add(note):
        if all(n != note for _f, n in found):  # an item family can repeat; its family-level note is said once
            found.append((family, note))

    for family, local, sentence, owned in _claims(text):
        noun = next(f[2] for f in FAMILIES if f[0] == family)
        missing = next(f[3] for f in FAMILIES if f[0] == family)
        mine = _matches(family, own)
        if mine is not None:
            if family not in ITEM_FAMILIES:
                continue
            backed = _all_ids(it for it in own if _matches(family, (it,)) is not None)
            targets = _targets(local, known)
            if not targets:
                # names no id itself ("I archived the message sent by your bank, message B2"): the
                # sentence's ids that no item verb owns are its targets (advisor probe A)
                targets = _targets(sentence, known) - _targets(owned, known)
            # EVERY identifier this claim names needs its own code-checked evidence (r7): one
            # affected item must not back another named in the same claim
            for target in sorted(targets - backed):
                add("Not done for message %s: the record shows no %s of it." % (target, noun))
        else:
            other = _matches(family, others)
            if other is not None:
                add("Done by sub-agent %s, not by this agent (recorded in the task record): the %s."
                             % (other.get("agent") or "another agent", noun))
            elif family in ("sent", "deleted", "queued") and _pending_matches(family, pending):
                waiting = {"sent": "nothing has been sent", "deleted": "nothing has been deleted or trashed",
                           "queued": "no task is queued yet"}[family]
                add("Not done: %s; a card is waiting for CJ's click." % waiting)
            elif _pending_matches(family, pending):
                continue  # the draft or card itself was really made and waits for CJ
            elif _matches(family, refused):
                add("Not done: the %s was refused, so it did not happen." % noun)
            else:
                add("Not done: %s." % missing)
    return text, _capped(found)


def _capped(found):
    """At most MAX_NOTES notes, but every family that has a note keeps its first one, so a long id
    list cannot crowd out another family's claim (advisor probe B: six archive notes hid 'I sent
    the summary'). Text order is kept."""
    keep, families = set(), set()
    for i, (family, _note) in enumerate(found):
        if family not in families:
            families.add(family)
            keep.add(i)
    for i in range(len(found)):
        if len(keep) >= max(MAX_NOTES, len(families)):
            break
        keep.add(i)
    return [note for i, (_f, note) in enumerate(found) if i in keep]


# ---------------------------------------------------------------- evidence from the F1 task record
def record_items(conn, task_id, agent=None):
    """(own, others): PASSED non-answer steps from the record. With an agent name, its own rows are
    `own` and every other agent's rows are `others` (nested child steps count only under their own
    records). With agent=None (chat speaks for Jarvis as a whole), every passed row is `own`."""
    from . import task_record
    own, others = [], []
    if task_id is None or not task_record.exists(conn, task_id):
        return own, others
    for r in task_record.steps(conn, task_id):
        if r["state"] != "pass" or r["tool"] == "answer":
            continue
        item = {"tool": r["tool"], "op": r["op"], "agent": r["agent"], "ids": _step_ids(r)}
        (own if agent is None or r["agent"] == agent else others).append(item)
    return own, others


def _step_ids(r):
    """The message/thread ids a step's code-checked args name (never model text)."""
    args = r["args"] or {}
    if not isinstance(args, dict):
        return []
    ids = [str(x) for x in args.get("ids") or () if isinstance(x, (str, int))]
    ids += [args[k] for k in ("id", "message_id", "thread_id") if isinstance(args.get(k), str)]
    return ids


def _record_pending(own):
    return [it for it in own if "propose" in _hay(it) or it.get("tool") == "create_approval"
            or _gmail_proposal(it)]


def gate_agent(conn, text, agent, task_id, uses=None):
    """The gate for one agent's answer. Evidence: the record's rows for this run (the source of
    truth) plus, for the legacy loop that keeps no record, this run's own ok tool uses."""
    uses = uses or []
    own, others = record_items(conn, task_id, agent)
    own += [{"tool": u.get("tool"), "op": u.get("op")} for u in uses if u.get("ok")]
    refused = [{"tool": u.get("tool"), "op": u.get("op")} for u in uses if not u.get("ok")]
    text, notes = gate(text, own, others, refused, pending=[_hay(p) for p in _record_pending(own)])
    if not notes:
        return text
    return text + "\n\n## Claims check (written by code from the task record, not by AI)\n\n" + \
        "\n".join("- " + n for n in notes) + "\n"


def gate_chat(conn, text, used, pending_kinds=()):
    """The gate for one chat reply. Evidence: this answer's own tool results, plus completed steps
    from recent task records (the same rows the state block shows)."""
    own = [u for u in used if u.get("ok")]
    refused = [u for u in used if not u.get("ok")]
    # the state block's horizon only: recent records (pre-check item 3 - a months-old archive step
    # must not back a fresh "I archived it" in chat)
    for (tid,) in conn.execute("SELECT task_id FROM task_record WHERE updated >= datetime('now', '-7 days') "
                               "ORDER BY task_id DESC LIMIT 8"):
        rows, _ = record_items(conn, tid, agent=None)
        own.extend(rows)
    text, notes = gate(text, own, refused=refused, pending=list(pending_kinds))
    if not notes:
        return text
    return text + "\n\n(Checked by code against this answer's tool results and the task record:\n" + \
        "\n".join("- " + n for n in notes) + ")"


# ---------------------------------------------------------------- the state block, from the same record
def _plain_why(why):
    from . import agents
    if not why:
        return ""
    if why.startswith(("retry_wait", "waiting_provider")) or why in ("waiting_local", "waiting_shutdown"):
        return "waiting for an AI provider (a daily cap, rate limit or outage); it resumes on its own"
    if why == "waiting_quiet":
        return "waiting for quiet hours to end; it resumes on its own"
    if why == "step_check_failed":
        return "a step's code check did not pass, so the run stopped"
    if why == "uncertain_tool_completion":
        return "it was interrupted during a change; whether that change finished is uncertain, and it was not retried"
    if why == "interrupted":
        return "Jarvis restarted while it was running"
    if why in agents.RUN_WHY:
        return agents.RUN_WHY[why]
    return "it did not finish; its task record has the details"


def state_block(conn, limit=8):
    """Where each recent task stands, written by code from the agent_task row and its F1 record.
    Shown to CJ through chat's facts; the model may quote it but cannot change it."""
    from . import task_record
    lines = []
    rows = conn.execute("SELECT id, agent, state, why FROM agent_task ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    for tid, agent, state, why in rows:
        head = "Task %d (%s): " % (tid, agent)
        rec = task_record.record(conn, tid)
        steps = task_record.steps(conn, tid) if rec is not None else []
        tool_rows = [r for r in steps if r["tool"] != "answer"]
        passed = sum(1 for r in tool_rows if r["state"] == "pass")
        uncertain = next((r for r in tool_rows if r["state"] == "uncertain"), None)
        current = task_record.first_unfinished(steps)
        if rec is not None and rec["state"] == "running" and state not in ("running", "done") and uncertain is None:
            lines.append(head + ("interrupted — it did not finish its last attempt; it resumes from its "
                                 "record at step %d of %d." % (current["step_no"], len(steps)) if current
                                 else "interrupted — it did not finish its last attempt."))
        elif uncertain is not None:
            lines.append(head + "stopped during a change; whether step %d (%s) finished is uncertain. "
                                "It was not retried." % (uncertain["step_no"], uncertain["tool"]))
        elif state == "done":
            lines.append(head + ("done — %d of %d tool steps passed, answer written." % (passed, len(tool_rows))
                                 if tool_rows else "done."))
        elif state == "running":
            lines.append(head + ("running — step %d of %d. After a restart it resumes from its record."
                                 % (current["step_no"], len(steps)) if current else "running."))
        elif state == "queued" and why and (why.startswith(("retry_wait", "waiting")) or "waiting" in why):
            at = (" at step %d of %d; nothing after step %d has happened" %
                  (current["step_no"], len(steps), max(current["step_no"] - 1, 0))) if current else ""
            lines.append(head + "waiting — %s%s." % (_plain_why(why), at))
        elif state == "queued":
            lines.append(head + "queued — not started yet.")
        else:
            lines.append(head + "%s — %s" % (state, _plain_why(why) or "see its task record."))
    return "\n".join(lines) if lines else "No agent tasks yet."
