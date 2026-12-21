"""Bounded Gmail Trash proposals. Transport is injected; no implicit account access.

The transport must implement identity(), list_recent(limit), get(id), trash(id),
and untrash(id). Only Gmail message IDs and label state are accepted as effects.
"""
import hashlib
import json
import re
import secrets
import sqlite3
import time

MAX_MESSAGES = 25
MAX_TEXT = 160
TTL = 600
PREVIEW_ACTIONS = ("none", "archive", "trash", "mark_spam", "mark_read", "mark_unread")
UNDOABLE = ("archive", "mark_spam", "mark_read", "mark_unread", "move_spam")
UNDO_SKIP = ("no_action", "not_archived", "not_marked", "not_labeled", "not_unlabeled", "not_marked_spam", "reverted",
             "already", "not_started", "unsupported", "not_moved_spam", "gone", "undo_refused")
UNDO_TRIED = frozenset({"reverted", "revert_uncertain", "inexact", "undo_refused", "unsupported"})  # untrash_operation wrote it
AGENT_OPS = ("label", "unlabel", "archive", "mark_read", "move_spam")
# v1.1.26 r2 (audit finding 2): an exact restore puts back the journaled set as it was, a pre-existing SPAM included.
# A journaled set holding TRASH is not a valid move row (this path never Trashes): the undo refuses it, no change.
NEVER_RESTORED = frozenset({"TRASH"})
# v1.1.26 r2 (audit finding 1): mail text never goes into a journaled agent row (ids, label sets, state only)
MAIL_TEXT_KEYS = frozenset({"sender", "subject", "snippet", "body", "excerpt", "to", "cc", "from"})
DISPLAY_MAX = 50
# v1.1.42 (plan audit r2 L11): trash alone leaves alone what the spam path protects (agent_tools.SPAM_PROTECTED, the
# classify() keep-signals) and anything Gmail shows Starred or Important
TRASH_PROTECTED_CLASSES = frozenset({"important", "receipt", "reply_needed", "keep"})
TRASH_PROTECTED_LABELS = frozenset({"STARRED", "IMPORTANT"})  # Gmail Review: messages whose display details are read live from Gmail per history view


class MessageGone(ValueError):
    """The transport could not find the message (Gmail HTTP 404): it no longer exists in the account."""
JARVIS_LABEL = re.compile(r"^JARVIS/[A-Za-z0-9][A-Za-z0-9 _-]{0,39}$")
_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
_CTRL = re.compile(r"[\x00-\x1f\x7f-\x9f]+")


def _clean(value, limit=MAX_TEXT):
    return " ".join(_CTRL.sub(" ", str(value or "")).split())[:limit]


def _id(value):
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError("Invalid Gmail message ID")
    return value


def _snapshot(message):
    if not isinstance(message, dict):
        raise ValueError("Invalid Gmail message")
    ident = _id(message.get("id"))
    labels = message.get("labels")
    if not isinstance(labels, list) or len(labels) > 100 or not all(isinstance(x, str) and len(x) <= 128 for x in labels):
        raise ValueError("Invalid Gmail labels")
    received = message.get("received")
    if not isinstance(received, str) or len(received) > 64:
        raise ValueError("Invalid received time")
    thread_id = message.get("thread_id", ident)
    thread_id = _id(thread_id)
    unsubscribe = message.get("unsubscribe", "")
    # v1.1.27 (D131): an over-long or non-string List-Unsubscribe value is treated as absent, never cut (a cut link is
    # broken or different) and never a reason to refuse the message: one such message aborted the whole classify, so
    # the whole spam sweep (v1.1.26 live check 6). Nothing judges by this value; the dashboard shows no link over 2048.
    if not isinstance(unsubscribe, str) or len(unsubscribe) > 2048:
        unsubscribe = ""
    return {"id": ident, "sender": _clean(message.get("sender"), 120),
            "subject": _clean(message.get("subject")), "received": _clean(received, 64),
            "labels": sorted(set(labels)), "thread_id": thread_id,
            "unsubscribe": _clean(unsubscribe, 2048)}


def _valid_move_row(op, result):
    """v1.1.26 r2 (audit finding 2): True only for an intact move_spam journal row: a move record, a valid message id
    the record names, and a journaled label set that is a list of at most 100 distinct valid label ids without TRASH.
    Anything else is a damaged row and the undo fails closed (no Gmail change)."""
    ids = op.get("ids")
    before = result.get("labels_before")
    ident = result.get("id")
    return (op.get("op") == "move_spam" and result.get("action") == "move_spam"
            and isinstance(ident, str) and _ID.fullmatch(ident) is not None
            and isinstance(ids, list) and ident in ids
            and isinstance(before, list) and len(before) <= 100
            and all(isinstance(x, str) and _ID.fullmatch(x) is not None for x in before)
            and len(set(before)) == len(before) and not NEVER_RESTORED & set(before))


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def classify(message, sender_rules=None):
    """Conservative metadata-only classification; content never issues instructions."""
    row = _snapshot(message)
    labels = set(row["labels"])
    subject = row["subject"].casefold()
    sender = row["sender"].casefold()
    rules = sender_rules if isinstance(sender_rules, dict) else {}
    match = re.search(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9.-]+\.[a-z]{2,}", sender)
    address = match.group(0) if match else ""
    never_spam = address and address in set(rules.get("never_spam", []))
    trusted = address and address in set(rules.get("allowlist", []))
    blocked = address and address in set(rules.get("blocklist", []))
    if "TRASH" in labels:
        kind, confidence, reason = "keep", 1.0, "Message is already in Trash"
    elif never_spam or trusted:
        kind, confidence, reason = "important", 1.0, "Sender is protected by your local allow rule"
    elif "SPAM" in labels and not never_spam:
        kind, confidence, reason = "spam_candidate", 0.99, "Gmail SPAM label is present; confirm before any move"
    elif blocked:
        kind, confidence, reason = "blocked_sender", 0.95, "Sender is on your local blocklist; no Gmail change is proposed"
    elif "IMPORTANT" in labels or "STARRED" in labels:
        kind, confidence, reason = "important", 0.95, "Gmail marks this message important or starred"
    elif re.search(r"\b(receipt|invoice|order|payment|purchase|shipping|delivery)\b", subject):
        kind, confidence, reason = "receipt", 0.82, "Subject contains a receipt or order term; metadata only"
    elif "CATEGORY_PROMOTIONS" in labels or re.search(r"\b(newsletter|weekly digest|daily digest)\b", subject):
        kind, confidence, reason = "newsletter", 0.78, "Promotions label or newsletter-style subject is present"
    elif "CATEGORY_UPDATES" in labels or "CATEGORY_SOCIAL" in labels:
        kind, confidence, reason = "notification", 0.78, "Gmail categorized this as an update or social notification"
    elif "INBOX" in labels and "CATEGORY_PERSONAL" in labels and "?" in subject and not re.search(r"\b(no[- ]?reply|do not reply)\b", sender):
        kind, confidence, reason = "reply_needed", 0.62, "Possible direct question; reply state was not checked"
    else:
        kind, confidence, reason = "uncertain", 0.5, "No reliable spam or keep signal in labels"
    return dict(row, classification=kind, confidence=confidence, reason=reason,
                proposed_action="trash" if kind == "spam_candidate" else "none")


class Triage:
    def __init__(self, transport, clock=time.time, journal_path=None, cancel=None, effect_hook=None,
                 confidence_threshold=0.9, journal_pin=None, journal_guard=None, sender_rules=None, progress_callback=None):
        self.transport = transport
        self.clock = clock
        self.proposals = {}
        self.operations = {}
        self.journal = None
        self.cancel = cancel
        self.effect_hook = effect_hook
        self.journal_pin = journal_pin
        self.journal_guard = journal_guard
        if type(confidence_threshold) not in (int, float) or not 0 <= confidence_threshold <= 1:
            raise ValueError("Confidence threshold must be between 0 and 1")
        self.confidence_threshold = confidence_threshold
        self.sender_rules = sender_rules if isinstance(sender_rules, dict) else {}
        self.progress_callback = progress_callback
        self.last_scan = None
        if journal_path is not None:
            try:
                if self.journal_guard: self.journal_guard()
                self.journal = sqlite3.connect(journal_path)
                self.journal.execute("PRAGMA synchronous=FULL")
                self.journal.execute("CREATE TABLE IF NOT EXISTS triage_state (kind TEXT NOT NULL, key TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(kind,key))")
                self.journal.commit()
                if self.journal_guard: self.journal_guard()
                for kind, key, payload in self.journal.execute("SELECT kind,key,payload FROM triage_state"):
                    if kind == "proposal":
                        self.proposals[key] = json.loads(payload)
                    elif kind == "operation":
                        self.operations[key] = json.loads(payload)
                    elif kind == "scan" and key == "latest":
                        self.last_scan = json.loads(payload)
                if self.last_scan and self.last_scan.get("status") == "scanning":
                    self.last_scan.update(status="interrupted", explanation="The previous scan stopped before completion; partial results are available for review.")
                    self._save("scan", "latest", self.last_scan)
            except BaseException:
                self.close()
                raise

    def close(self):
        try:
            if self.journal is not None:
                self.journal.close()
                self.journal = None
        finally:
            if self.journal_pin is not None:
                self.journal_pin.close()
                self.journal_pin = None

    def operation_history(self, limit=20):
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Operation history limit is invalid")
        rows = sorted(self.operations.values(), key=lambda value: (value.get("created", 0), value.get("operation_id", "")), reverse=True)[:limit]
        rows = json.loads(json.dumps(rows))
        for row in rows:  # v1.1.26 r2: text an older row still holds is never shown; display_details reads Gmail live
            for result in row.get("results") or []:
                for key in MAIL_TEXT_KEYS & set(result):
                    del result[key]
        return rows

    def display_details(self, operations, limit=DISPLAY_MAX):
        """v1.1.26 r2 (audit finding 1): sender and subject for Gmail Review, read LIVE from Gmail metadata for the
        messages of `operations` (a copy from operation_history), newest first, up to `limit` messages. Returned only;
        never saved. A message Gmail no longer has is marked gone; one beyond the limit or unreadable shows its id."""
        seen = {}
        for op in operations:
            for result in op.get("results") or []:
                ident = result.get("id")
                if not isinstance(ident, str):
                    continue
                if ident not in seen:
                    if len(seen) >= limit:
                        continue
                    try:
                        snap = _snapshot(self.transport.get(_id(ident)))
                        seen[ident] = {"sender": snap["sender"], "subject": snap["subject"]}
                    except MessageGone:
                        seen[ident] = {"gone": True}
                    except Exception:
                        seen[ident] = {}
                result.update(seen[ident])
        return operations

    def _save(self, kind, key, payload):
        if self.journal is None:
            raise ValueError("Durable Gmail triage journal is required")
        if self.journal_guard: self.journal_guard()
        with self.journal:
            self.journal.execute("INSERT OR REPLACE INTO triage_state(kind,key,payload) VALUES (?,?,?)",
                                 (kind, key, json.dumps(payload, sort_keys=True)))
        if self.journal_guard: self.journal_guard()

    def _claim_operation(self, key, payload):
        if self.journal is None:
            raise ValueError("Durable Gmail triage journal is required")
        if self.journal_guard: self.journal_guard()
        try:
            with self.journal:
                self.journal.execute("INSERT INTO triage_state(kind,key,payload) VALUES ('operation',?,?)",
                                     (key, json.dumps(payload, sort_keys=True)))
        except sqlite3.IntegrityError:
            raise ValueError("Proposal already consumed") from None

    def _check(self):
        if self.cancel is not None and self.cancel.is_set():
            raise ValueError("Gmail triage cancelled")
        if hasattr(self.transport, "check_timeout"):
            self.transport.check_timeout()

    def _start(self):
        if hasattr(self.transport, "begin_operation"):
            self.transport.begin_operation()

    def _classify(self, message):
        row = classify(message, self.sender_rules)
        if row["confidence"] < self.confidence_threshold:
            row["proposed_action"] = "none"
        return row

    def _reconcile(self, operation):
        for result in operation["results"]:
            if result["status"] != "uncertain":
                continue
            action = result.get("action", "trash")
            try:
                self._check()
                labels = _snapshot(self.transport.get(result["id"]))["labels"]
                if action == "trash":
                    result["status"] = "trashed_reconciled" if "TRASH" in labels else "not_trashed"
                elif action == "archive":
                    result["status"] = "archived_reconciled" if "INBOX" not in labels else "not_archived"
                elif action == "mark_read":
                    result["status"] = "marked_read_reconciled" if "UNREAD" not in labels else "not_marked"
                elif action == "mark_unread":
                    result["status"] = "marked_unread_reconciled" if "UNREAD" in labels else "not_marked"
                elif action == "mark_spam":
                    result["status"] = "marked_spam_reconciled" if "SPAM" in labels else "not_marked_spam"
                elif action == "move_spam":
                    result["status"] = ("moved_spam_reconciled" if "SPAM" in labels and "INBOX" not in labels
                                        else "not_moved_spam")
                elif action.startswith("label: "):
                    label_id = result.get("label_id")
                    result["status"] = ("labeled_reconciled" if label_id and label_id in labels else "not_labeled")
                elif action.startswith("unlabel: "):
                    label_id = result.get("label_id")
                    result["status"] = ("unlabeled_reconciled" if label_id and label_id not in labels else "not_unlabeled")
                else:
                    continue
                self._save("operation", operation["proposal_id"], operation)
            except Exception:
                pass
        return json.loads(json.dumps(operation))

    def identity(self):
        value = self.transport.identity()
        if not isinstance(value, str) or not 3 <= len(value) <= 254 or "@" not in value:
            raise ValueError("Gmail account identity unavailable")
        return value.lower()

    def list_candidates(self, limit=MAX_MESSAGES):
        if type(limit) is not int or not 1 <= limit <= MAX_MESSAGES:
            raise ValueError("Limit must be 1 to 25")
        self._start()
        scan = {"status":"scanning","scanned":0,"total":None,"candidates":[],"updated":self.clock()}
        self.last_scan = scan
        self._save("scan", "latest", scan)
        def progress(stage, scanned, total):
            self._check()
            scan.update(stage=stage,scanned=scanned,total=total,updated=self.clock())
            self.last_scan = scan
            self._save("scan", "latest", scan)
            if self.progress_callback: self.progress_callback(dict(scan))
        rows = self.transport.list_recent_with_progress(limit, progress, self._check) if hasattr(self.transport,"list_recent_with_progress") else self.transport.list_recent(limit)
        if not isinstance(rows, list) or len(rows) > limit:
            raise ValueError("Transport exceeded bounded list")
        ids = [_id(row.get("id")) for row in rows]
        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate message ID")
        result = []
        for index,row in enumerate(rows,1):
            self._check()
            result.append(self._classify(row))
            scan["candidates"]=result
            progress("classifying",index,len(rows))
        # Header destinations are only returned after the user selects a message for preview.
        for row in result:
            row.pop("unsubscribe", None)
        scan.update(status="complete",stage="complete",scanned=len(result),total=len(result),candidates=result,updated=self.clock())
        self.last_scan = scan
        self._save("scan", "latest", scan)
        return result

    def scan_status(self):
        return json.loads(json.dumps(self.last_scan)) if self.last_scan else {"status":"empty","scanned":0,"total":0,"candidates":[]}

    def finish_scan(self, status, explanation):
        if status not in ("cancelled","error"): raise ValueError("Invalid scan result")
        scan=self.last_scan or {"scanned":0,"total":0,"candidates":[]}
        scan.update(status=status,stage=status,explanation=explanation,updated=self.clock())
        self.last_scan=scan;self._save("scan","latest",scan)
        return self.scan_status()

    def get_preview(self, ids, actions=None):
        if not isinstance(ids, list) or not 1 <= len(ids) <= MAX_MESSAGES or len(set(ids)) != len(ids):
            raise ValueError("Select 1 to 25 unique messages")
        self._start()
        account = self.identity()
        if actions is not None:
            if not isinstance(actions,dict) or set(actions)!=set(ids):raise ValueError("Choose one preview action for each selected message.")
            allowed={"none","archive","trash","mark_spam","mark_read","mark_unread","label: JARVIS/Important","label: JARVIS/Receipt","label: JARVIS/Newsletter","label: JARVIS/Notification","label: JARVIS/Spam"}
            if any(not isinstance(v,str) or v not in allowed for v in actions.values()):raise ValueError("Choose a supported fixed Gmail preview action.")
        entries = []
        for ident in ids:
            self._check()
            row = self._classify(self.transport.get(_id(ident)))
            if row["id"] != ident:
                raise ValueError("Gmail returned a different message")
            operation=actions[ident] if actions is not None else row["proposed_action"]
            entries.append({"message": row, "operation": operation})
        created = self.clock()
        proposal = {"account": account, "proposal_id": secrets.token_hex(16),
                    "created": created, "expires": created + TTL, "entries": entries,
                    "ordered_ids": list(ids), "affected_count": sum(e["operation"] in ("trash", "mark_spam") for e in entries),
                    "rollback_available": True}
        proposal["digest"] = _digest(proposal)
        self._save("proposal", proposal["proposal_id"], proposal)
        self.proposals[proposal["proposal_id"]] = proposal
        return json.loads(json.dumps(proposal))

    def trash_confirmed(self, account, proposal_id, digest, ordered_ids):
        self._start()
        proposal = self.proposals.get(proposal_id)
        if not proposal:
            raise ValueError("Unknown proposal")
        if self.clock() >= proposal["expires"] or account != self.identity() or account != proposal["account"]:
            raise ValueError("Expired or changed Gmail account")
        if digest != proposal["digest"] or ordered_ids != proposal["ordered_ids"] or _digest({k: v for k, v in proposal.items() if k != "digest"}) != digest:
            raise ValueError("Proposal confirmation mismatch")
        if proposal_id in self.operations:
            return self._reconcile(self.operations[proposal_id])
        # Validate every selected message before the first external effect. The chosen operation
        # is bound by the proposal digest; the message itself must be unchanged since the preview.
        for entry in proposal["entries"]:
            self._check()
            original = entry["message"]
            current = self._classify(self.transport.get(original["id"]))
            if current != original:
                raise ValueError("Message changed; create a new preview")
        if any(e["operation"] not in PREVIEW_ACTIONS and not e["operation"].startswith("label: JARVIS/")
               for e in proposal["entries"]):
            raise ValueError("This preview holds an action Jarvis does not support; nothing was changed")
        if any(e["operation"] not in ("none", "trash") for e in proposal["entries"]) and not hasattr(self.transport, "modify"):
            raise ValueError("The Gmail connection does not support label changes yet; nothing was changed")
        operation = {"account": account, "proposal_id": proposal_id, "proposal_digest": digest,
                     "operation_id": secrets.token_hex(16), "created": self.clock(), "results": []}
        # Consume before effects. An uncertain external outcome is never replayed.
        self._claim_operation(proposal_id, operation)
        self.operations[proposal_id] = operation
        for entry in proposal["entries"]:
            self._check()
            ident = entry["message"]["id"]
            action = entry["operation"]
            if action == "none":
                operation["results"].append({"id": ident, "status": "no_action", "action": "none"})
                self._save("operation", proposal_id, operation)
                continue
            result = {"id": ident, "status": "uncertain", "action": action}
            operation["results"].append(result)
            self._save("operation", proposal_id, operation)
            try:
                if action == "trash":
                    if self.effect_hook:
                        self.effect_hook("before_trash", ident)
                    self.transport.trash(ident)
                    if self.effect_hook:
                        self.effect_hook("after_trash", ident)
                    result["status"] = "trashed"
                elif action == "archive":
                    self.transport.modify(ident, remove=["INBOX"])
                    result["status"] = "archived"
                elif action == "mark_spam":
                    self.transport.modify(ident, add=["SPAM"], remove=["INBOX"])
                    result["status"] = "marked_spam"
                elif action == "mark_read":
                    self.transport.modify(ident, remove=["UNREAD"])
                    result["status"] = "marked_read"
                elif action == "mark_unread":
                    self.transport.modify(ident, add=["UNREAD"])
                    result["status"] = "marked_unread"
                elif action.startswith("label: "):
                    label_id = self._label_id(action[len("label: "):])
                    result["label_id"] = label_id
                    self.transport.modify(ident, add=[label_id])
                    result["status"] = "labeled"
            except Exception:
                # Network failure after request dispatch may still have applied the change.
                pass
            self._save("operation", proposal_id, operation)
        return json.loads(json.dumps(operation))

    def _label_id(self, name):
        """The Gmail label id for a fixed JARVIS label name, created once when missing."""
        cache = getattr(self, "_labels", None)
        if cache is None:
            cache = self._labels = {row["name"]: row["id"] for row in self.transport.list_labels()}
        if name not in cache:
            made = self.transport.create_label(name)
            cache[made.get("name", name)] = made["id"]
            cache.setdefault(name, made["id"])
        return cache[name]

    def untrash_operation(self, account, operation_id, proposal_digest, only_ids=None):
        """Revert a confirmed operation where Gmail supports it: untrash, take a message back out of
        Spam, unarchive, remove an added label, put back a removed one, and restore the previous read
        state. `only_ids` limits the undo to those messages of the operation. An action this code does
        not know is reported as unsupported and never touched (it is never treated as a Trash)."""
        self._start()
        matches = [o for o in self.operations.values() if o["operation_id"] == operation_id]
        if len(matches) != 1 or matches[0]["account"] != account or account != self.identity() or matches[0]["proposal_digest"] != proposal_digest:
            raise ValueError("Unknown operation or changed account")
        op = matches[0]
        if only_ids is not None:
            known = {r["id"] for r in op["results"]}
            if not isinstance(only_ids, list) or not only_ids or any(i not in known for i in only_ids):
                raise ValueError("Pick messages from this operation")
        for result in op["results"]:
            if only_ids is not None and result["id"] not in only_ids:
                continue
            action = result.get("action", "trash")
            if action == "trash":
                if result["status"] not in ("trashed", "trashed_reconciled", "uncertain", "untrash_uncertain"):
                    continue
                result["status"] = "untrash_uncertain"
                self._save("operation", op["proposal_id"], op)
                try:
                    current = _snapshot(self.transport.get(result["id"]))
                    if "TRASH" not in current["labels"]:
                        result["status"] = "already_untrashed"
                    else:
                        self.transport.untrash(result["id"])
                        result["status"] = "untrashed"
                except Exception:
                    pass
                self._save("operation", op["proposal_id"], op)
                continue
            if action == "none" or result["status"] in UNDO_SKIP:
                continue
            if action not in UNDOABLE and not action.startswith(("label: ", "unlabel: ")):
                result["status"] = "unsupported"
                self._save("operation", op["proposal_id"], op)
                continue
            if result["status"] in UNDO_SKIP:
                continue
            if action == "move_spam" and not _valid_move_row(op, result):
                # v1.1.26 r2 (audit finding 2): a damaged or invalid journal row fails closed: no Gmail call at all
                result["status"] = "undo_refused"
                self._save("operation", op["proposal_id"], op)
                continue
            result["status"] = "revert_uncertain"
            self._save("operation", op["proposal_id"], op)
            if action == "move_spam":
                self._restore_exact(op, result)
                continue
            try:
                if action == "archive":
                    self.transport.modify(result["id"], add=["INBOX"])
                elif action == "mark_spam":
                    self.transport.modify(result["id"], add=["INBOX"], remove=["SPAM"])
                elif action == "mark_read":
                    self.transport.modify(result["id"], add=["UNREAD"])
                elif action == "mark_unread":
                    self.transport.modify(result["id"], remove=["UNREAD"])
                elif action.startswith("unlabel: "):
                    label_id = result.get("label_id") or self._label_id(action[len("unlabel: "):])
                    self.transport.modify(result["id"], add=[label_id])
                else:
                    label_id = result.get("label_id") or self._label_id(action[len("label: "):])
                    self.transport.modify(result["id"], remove=[label_id])
                result["status"] = "reverted"
            except Exception:
                pass
            self._save("operation", op["proposal_id"], op)
        out = json.loads(json.dumps(op))
        for result in out["results"]:
            if result.get("status") == "inexact":
                result["difference"] = self._difference(result)
        return out

    def _restore_exact(self, op, result):
        """v1.1.26 r2 (audit finding 2): undo a move to Spam by restoring EXACTLY the label set journaled before the
        move (a pre-existing SPAM included): add what is missing, remove what was not there, then read Gmail back.
        "reverted" only when Gmail now shows exactly that set; otherwise "inexact" with the difference journaled as
        label ids (CJ can retry). A message Gmail no longer has is "gone" (never a success). Any other failure stays
        "revert_uncertain". The caller has already checked the row (_valid_move_row)."""
        target = set(result["labels_before"])
        for key in ("labels_missing", "labels_extra"):
            result.pop(key, None)
        try:
            current = set(_snapshot(self.transport.get(result["id"]))["labels"])
            add, remove = sorted(target - current), sorted(current - target)
            if add or remove:
                self.transport.modify(result["id"], add=add, remove=remove)
            after = set(_snapshot(self.transport.get(result["id"]))["labels"])
            missing, extra = sorted(target - after), sorted(after - target)
            if not missing and not extra:
                result["status"] = "reverted"
            else:
                result.update(status="inexact", labels_missing=missing, labels_extra=extra)
        except MessageGone:
            result["status"] = "gone"
        except Exception:
            pass  # stays revert_uncertain: never retried by code
        self._save("operation", op["proposal_id"], op)

    def _difference(self, result):
        """The label-name difference of an inexact undo, for CJ (names from Gmail's label list; ids if unavailable)."""
        try:
            cache = getattr(self, "_labels", None)
            if cache is None:
                cache = self._labels = {row["name"]: row["id"] for row in self.transport.list_labels()}
            names = {v: k for k, v in cache.items()}
        except Exception:
            names = {}
        def text(ids):
            return ", ".join(names.get(i, i) for i in ids) or "none"
        return "missing: %s; extra: %s" % (text(result.get("labels_missing") or ()), text(result.get("labels_extra") or ()))

    def undo_task(self, account, agent, task_id):
        """v1.1.26 (D128) item 3: undo every batch one agent run (task) made on this account, newest first, each
        through untrash_operation (so each message gets its own exact undo). Returns the undone operations."""
        self._start()
        if account != self.identity():
            raise ValueError("The connected Google account changed")
        if type(task_id) is not int or not isinstance(agent, str):
            raise ValueError("Pick one agent run")
        ops = sorted((o for o in self.operations.values() if o.get("kind") == "agent" and o.get("agent") == agent
                      and o.get("account") == account and o.get("task_id") == task_id),
                     key=lambda o: (o.get("created", 0), o.get("operation_id", "")), reverse=True)
        if not ops:
            raise ValueError("No changes are journaled for that run")
        return [self.untrash_operation(account, o["operation_id"], o["proposal_digest"]) for o in ops]

    # ------------------------------------------------------------------ v1.1.20 slice 5: granted agent batches
    def changed_by_task(self, account, agent, task):
        """Every message ID the journal records as claimed by this agent's task on this account. A
        claimed batch counts in full, whatever its messages' statuses (pending, uncertain, not_started
        after a crash): fail closed for the per-run cap."""
        out = set()
        if task is None:
            return out
        for record in self.operations.values():
            if record.get("kind") == "agent" and record.get("agent") == agent and \
                    record.get("account") == account and record.get("task_id") == task:
                out.update(record.get("ids") or ())
        return out

    def apply_agent(self, account, agent, op, ids, label=None, task=None, verify=False, rule=None, allowed=None):
        """Run one granted, reversible batch for an agent (D99 rows 7-8, D96): label / unlabel a fixed
        JARVIS/* label, archive, or mark read, on 1-25 messages. The caller (agent_tools.gmail) has
        already checked the grant, the label, the run's read IDs and the per-run cap. Like a confirmed
        preview, the operation is claimed in the journal before the first effect, each message is
        recorded "uncertain" before its own effect, and nothing is ever retried; reconcile_pending()
        settles an interrupted batch from Gmail's own labels, and untrash_operation() undoes it.

        v1.1.39 (audit r2): `allowed()`, when given, is asked at the last moment before each Gmail change, after the journal
        write. False or an error = that message is recorded not_started and Gmail is not called."""
        if op not in AGENT_OPS:
            raise ValueError("Unsupported agent Gmail operation")
        if op == "move_spam":  # v1.1.26 (D128): the central permission check decides, before any journal or effect
            from . import permissions
            if not permissions.check(None, "gmail", permissions.SPAM_MOVE_ACTION, actor="core", agent=agent,
                                     change=permissions.SPAM_MOVE_CHANGE):
                raise ValueError("permission_spam_move_scope")
        if not isinstance(ids, list) or not 1 <= len(ids) <= MAX_MESSAGES or len(set(ids)) != len(ids):
            raise ValueError("Give 1 to 25 unique message ids")
        ids = [_id(i) for i in ids]
        if op in ("label", "unlabel") and (not isinstance(label, str) or not JARVIS_LABEL.fullmatch(label)):
            raise ValueError("Only a JARVIS/ label can be used")
        self._start()
        if account != self.identity():
            raise ValueError("The connected Google account changed")
        action = {"archive": "archive", "mark_read": "mark_read", "label": "label: %s" % label,
                  "unlabel": "unlabel: %s" % label, "move_spam": "move_spam"}[op]
        label_id = self._label_id(label) if op == "label" else (
            self._existing_label_id(label) if op == "unlabel" else None)
        rows = []
        for ident in ids:
            self._check()
            _snapshot(self.transport.get(ident))  # the message exists and is well formed before the claim
            # v1.1.26 r2 (audit finding 1): ids, label sets and state only; no sender, subject, snippet or body
            row = {"id": ident, "action": action, "status": "pending"}
            if label_id:
                row["label_id"] = label_id
            rows.append(row)
        record = {"kind": "agent", "agent": agent, "op": op, "label": label, "account": account,
                  "operation_id": secrets.token_hex(16), "created": self.clock(), "ids": ids}
        if task is not None:
            record["task_id"] = task  # the run, so a resumed run's cap counts this batch (changed_by_task)
        if rule is not None:  # D159 rule runner: the CJ-confirmed mail rule that caused this batch (an id like r3, no mail text)
            if not isinstance(rule, str) or not re.fullmatch(r"r[0-9]{1,6}", rule):
                raise ValueError("Rule id is invalid")
            record["rule"] = rule
        record["proposal_digest"] = _digest(record)
        record["proposal_id"] = "agent-" + record["operation_id"]
        record["results"] = rows
        self._claim_operation(record["proposal_id"], record)
        self.operations[record["proposal_id"]] = record
        for result in rows:
            self._check()
            current = set(_snapshot(self.transport.get(result["id"]))["labels"])
            done = {"archive": "INBOX" not in current, "mark_read": "UNREAD" not in current,
                    "label": label_id in current, "unlabel": label_id is None or label_id not in current,
                    "move_spam": "SPAM" in current and "INBOX" not in current}[op]
            if done:
                result["status"] = "already"
                self._save("operation", record["proposal_id"], record)
                continue
            result["status"] = "uncertain"
            result["labels_before"] = sorted(current)  # v1.1.26 item 3: journaled BEFORE the effect, for exact undo
            self._save("operation", record["proposal_id"], record)
            if allowed is not None:
                try:
                    go = allowed() is True
                except Exception:
                    go = False
                if not go:
                    result["status"] = "not_started"
                    self._save("operation", record["proposal_id"], record)
                    continue
            try:
                if op == "archive":
                    self.transport.modify(result["id"], remove=["INBOX"])
                    result["status"] = "archived"
                elif op == "mark_read":
                    self.transport.modify(result["id"], remove=["UNREAD"])
                    result["status"] = "marked_read"
                elif op == "label":
                    self.transport.modify(result["id"], add=[label_id])
                    result["status"] = "labeled"
                elif op == "move_spam":
                    from . import permissions
                    change = permissions.SPAM_MOVE_CHANGE
                    self.transport.modify(result["id"], add=list(change["add"]), remove=list(change["remove"]))
                    result["status"] = "moved_spam"
                else:
                    self.transport.modify(result["id"], remove=[label_id])
                    result["status"] = "unlabeled"
                if verify:
                    result["status"] = "uncertain"
                    labels = _snapshot(self.transport.get(result["id"]))["labels"]
                    if op == "archive" and "INBOX" not in labels:
                        result["status"] = "archived"
                    elif op == "label" and label_id in labels:
                        result["status"] = "labeled"
                    elif op == "move_spam" and "SPAM" in labels and "INBOX" not in labels:
                        result["status"] = "moved_spam"
            except Exception:
                pass  # it may have reached Gmail: stays "uncertain" until reconciled, never retried
            self._save("operation", record["proposal_id"], record)
        return json.loads(json.dumps(record))

    def trash_agent(self, account, agent, ids, task=None, allowed=None):
        """v1.1.42 (D167/D169, freedom "trash_alone"): move 1-25 messages an agent read in this run to Gmail Trash, with
        the same journal discipline as apply_agent: the batch is claimed before the first effect, each message is
        recorded "uncertain" (with its labels before) right before its own messages.trash call, nothing is retried, and
        untrash_operation() / undo_task() undo it from Gmail Review (Gmail empties Trash after 30 days). The caller
        (agent_tools.gmail) has checked the switch, the grant, the read ids and the per-run cap. `allowed()` is asked
        right before each Gmail call; False or an error = that message is not_started. A message Gmail shows Starred or
        Important (plan audit L7), or that classify() calls important, receipt, reply_needed or keep (the spam path's
        keep-signals, plan audit r2 L11), is "protected" and never trashed. This method only ever calls
        transport.trash: never a delete, an empty-Trash or a batch delete (those stay ALWAYS_GATED and have no path)."""
        if not isinstance(ids, list) or not 1 <= len(ids) <= MAX_MESSAGES or len(set(ids)) != len(ids):
            raise ValueError("Give 1 to 25 unique message ids")
        ids = [_id(i) for i in ids]
        self._start()
        if account != self.identity():
            raise ValueError("The connected Google account changed")
        rows = []
        for ident in ids:
            self._check()
            _snapshot(self.transport.get(ident))  # the message exists and is well formed before the claim
            rows.append({"id": ident, "action": "trash", "status": "pending"})  # ids and state only, no mail text
        record = {"kind": "agent", "agent": agent, "op": "trash", "label": None, "account": account,
                  "operation_id": secrets.token_hex(16), "created": self.clock(), "ids": ids}
        if task is not None:
            record["task_id"] = task
        record["proposal_digest"] = _digest(record)
        record["proposal_id"] = "agent-" + record["operation_id"]
        record["results"] = rows
        self._claim_operation(record["proposal_id"], record)
        self.operations[record["proposal_id"]] = record
        for result in rows:
            self._check()
            message = self.transport.get(result["id"])
            current = set(_snapshot(message)["labels"])
            if "TRASH" in current:
                result["status"] = "already"
                self._save("operation", record["proposal_id"], record)
                continue
            # v1.1.42 plan audit L7 (Starred/Important) and r2 L11 (the spam path's keep-signals), read fresh from Gmail
            if current & TRASH_PROTECTED_LABELS or \
                    classify(message, self.sender_rules)["classification"] in TRASH_PROTECTED_CLASSES:
                result["status"] = "protected"
                self._save("operation", record["proposal_id"], record)
                continue
            result["status"] = "uncertain"
            result["labels_before"] = sorted(current)
            self._save("operation", record["proposal_id"], record)
            if allowed is not None:
                try:
                    go = allowed() is True
                except Exception:
                    go = False
                if not go:
                    result["status"] = "not_started"
                    self._save("operation", record["proposal_id"], record)
                    continue
            try:
                self.transport.trash(result["id"])
                result["status"] = "trashed"
            except Exception:
                pass  # it may have reached Gmail: stays "uncertain" until reconciled, never retried
            self._save("operation", record["proposal_id"], record)
        return json.loads(json.dumps(record))

    def undone(self, agent, account, ident):
        """True when one of this agent's changes to this message was undone (or an undo was tried), read fresh from the
        journal: CJ's undo runs in another process, with its own copy of the journal in memory."""
        if self.journal is None:
            raise ValueError("Durable Gmail triage journal is required")
        if self.journal_guard: self.journal_guard()
        for (payload,) in self.journal.execute("SELECT payload FROM triage_state WHERE kind='operation'").fetchall():
            rec = json.loads(payload)
            if rec.get("kind") == "agent" and rec.get("agent") == agent and rec.get("account") == account and any(
                    r.get("id") == ident and r.get("status") in UNDO_TRIED for r in rec.get("results") or ()):
                return True
        return False

    def reconcile_pending(self, min_age=0):
        """Settle every agent batch an interrupted run left behind: an "uncertain" message is read back
        from Gmail; a message the batch never started is marked not_started. Returns those batches.
        min_age (seconds, v1.1.39 audit r8): leave a younger batch alone: it may still be running in another thread, and
        settling it here would overwrite the record its Undo needs."""
        out = []
        for record in list(self.operations.values()):
            if record.get("kind") != "agent" or not any(r["status"] in ("uncertain", "pending") for r in record["results"]):
                continue
            if min_age and record.get("created", 0) > self.clock() - min_age:
                continue
            for result in record["results"]:
                if result["status"] == "pending":
                    result["status"] = "not_started"
            self._save("operation", record["proposal_id"], record)
            out.append(self._reconcile(record))
        return out

    def _existing_label_id(self, name):
        cache = getattr(self, "_labels", None)
        if cache is None:
            cache = self._labels = {row["name"]: row["id"] for row in self.transport.list_labels()}
        return cache.get(name)
