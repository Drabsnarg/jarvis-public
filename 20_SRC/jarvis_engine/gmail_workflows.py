"""Trusted Gmail workflow boundary for chat and authorized agents.

The model proposes structured operations; this module validates every account, message, preview
and confirmation identity before anything reaches the provider. Reads are bounded; drafting keeps
local state in the per-account journal; a send happens only through an exact, expiring preview
whose digest CJ's confirmation must carry. Model-generated text is never a confirmation.

The transport is INJECTED (audit S2-5): tests pass a fake; the real GmailRestTransport is composed
only by GmailAccess, which production and the dashboard wire with the Credential Manager vault.
Nothing here deletes messages permanently or empties Trash; there is no code path for either.
"""
import datetime as dt
import email.message
import hashlib
import json
import re
import secrets
import sqlite3
import time

from .gmail_triage import MAX_MESSAGES, Triage, _clean, _id, classify

SEND_TTL = 600
MAX_BODY = 20000
MAX_SUBJECT = 200
MAX_RECIPIENTS = 20
_ADDRESS = re.compile(r"^[A-Za-z0-9._%+'-]{1,64}@[A-Za-z0-9.-]{1,120}\.[A-Za-z]{2,24}$")
_DATE = re.compile(r"^\d{4}[-/]\d{2}[-/]\d{2}$")
_LABEL = re.compile(r"^[A-Za-z0-9 _/.-]{1,100}$")
_FOLDERS = ("inbox", "anywhere", "sent", "starred", "important")

ROUTE = "Open Settings, Accounts & Connectors."
REASONS = {
    "no_account": "No Google account is set up yet. " + ROUTE + " Add your Google Desktop client, then press Connect Gmail.",
    "client_missing": "The Google Desktop client ID or secret is missing. " + ROUTE + " Enter both, then press Connect Gmail.",
    "consent_required": "Gmail is set up but not authorized yet. " + ROUTE + " Press Connect Gmail and finish Google's browser consent.",
    "token_missing": "The saved Gmail authorization was not found in Windows Credential Manager. " + ROUTE + " Press Connect Gmail to reconnect.",
    "vault_unavailable": "Windows Credential Manager could not be read, so the saved Gmail authorization is unavailable. Sign in to Windows normally, then reconnect in Settings, Accounts & Connectors if it persists.",
    "connected": "Gmail is connected.",
    # v1.1.25 item 1: Google refused the saved authorization (the token Google refused is still the saved one)
    "auth_failed": "Google refused Jarvis's saved Gmail authorization (it expired or was revoked). Reconnect Gmail in "
                   "Settings: " + ROUTE + " Gmail, Reconnect.",
}


class GmailUnavailable(ValueError):
    """Why Gmail cannot be used right now: a state code and one plain, actionable sentence."""

    def __init__(self, state, reason=None):
        super().__init__(reason or REASONS.get(state, REASONS["no_account"]))
        self.state = state
        self.reason = reason or REASONS.get(state, REASONS["no_account"])


def _address(value):
    value = (value or "").strip()
    if not _ADDRESS.fullmatch(value):
        raise ValueError("Email address %r is not valid" % _clean(value, 60))
    return value.lower()


def _address_of(header_value):
    """The bare address inside 'Name <a@b>' or 'a@b'; '' when none is found."""
    match = re.search(r"[A-Za-z0-9._%+'-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", header_value or "")
    return match.group(0).lower() if match else ""


def _addresses_of(header_value, limit=MAX_RECIPIENTS):
    out = []
    for part in (header_value or "").split(","):
        found = _address_of(part)
        if found and found not in out:
            out.append(found)
        if len(out) >= limit:
            break
    return out


def build_query(filters):
    """A Gmail search string from checked structured filters. Unknown keys are refused so a model
    cannot smuggle raw operators; every value is cleaned and quoted."""
    if not isinstance(filters, dict):
        raise ValueError("Search filters must be an object")
    allowed = {"sender", "to", "subject", "text", "label", "after", "before", "unread",
               "has_attachment", "in_folder"}
    unknown = set(filters) - allowed
    if unknown:
        raise ValueError("Unknown search filters: %s" % ", ".join(sorted(str(x)[:30] for x in unknown)))
    parts = []

    def quoted(key, value, limit):
        value = _clean(value, limit).replace('"', "")
        if not value:
            raise ValueError("Search filter %s is empty" % key)
        return '%s:"%s"' % (key, value)

    if filters.get("sender"):
        parts.append(quoted("from", filters["sender"], 128))
    if filters.get("to"):
        parts.append(quoted("to", filters["to"], 128))
    if filters.get("subject"):
        parts.append(quoted("subject", filters["subject"], 200))
    if filters.get("label"):
        label = _clean(filters["label"], 100)
        if not _LABEL.fullmatch(label):
            raise ValueError("Label filter is not a plain label name")
        parts.append('label:"%s"' % label)
    for key, op in (("after", "after"), ("before", "before")):
        if filters.get(key):
            value = _clean(filters[key], 10)
            if not _DATE.fullmatch(value):
                raise ValueError("%s must be a YYYY-MM-DD date" % key)
            parts.append("%s:%s" % (op, value.replace("-", "/")))
    if "unread" in filters:
        if not isinstance(filters["unread"], bool):
            raise ValueError("unread must be true or false")
        parts.append("is:unread" if filters["unread"] else "is:read")
    if "has_attachment" in filters:
        if not isinstance(filters["has_attachment"], bool):
            raise ValueError("has_attachment must be true or false")
        if filters["has_attachment"]:
            parts.append("has:attachment")
        else:
            parts.append("-has:attachment")
    folder = filters.get("in_folder", "anywhere")
    if folder not in _FOLDERS:
        raise ValueError("in_folder must be one of: %s" % ", ".join(_FOLDERS))
    if folder == "inbox":
        parts.append("in:inbox")
    elif folder in ("sent", "starred", "important"):
        parts.append("is:" + folder if folder in ("starred", "important") else "in:sent")
    if filters.get("text"):
        parts.append('"%s"' % _clean(filters["text"], 200).replace('"', ""))
    if not parts:
        raise ValueError("Give at least one search filter")
    parts.append("-in:trash")
    return " ".join(parts)


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _clean_row(row):
    """A transport detail row, cleaned for display and the model."""
    return {"id": row["id"], "thread_id": row.get("thread_id", row["id"]),
            "sender": _clean(row.get("sender"), 160), "to": _clean(row.get("to"), 300),
            "cc": _clean(row.get("cc"), 300), "subject": _clean(row.get("subject"), 200),
            "received": _clean(row.get("received"), 64), "labels": sorted(row.get("labels") or [])[:40],
            "snippet": _clean(row.get("snippet"), 300), "unread": bool(row.get("unread"))}


class GmailWorkflows:
    """Read, draft and send workflows over one injected transport and one durable journal."""

    def __init__(self, transport, journal_path=None, clock=time.time, sender_rules=None,
                 journal_pin=None, journal_guard=None, cancel=None, triage=None, max_read_seconds=None):
        self.transport = transport
        self.clock = clock
        self.sender_rules = sender_rules if isinstance(sender_rules, dict) else {}
        self.journal_pin = journal_pin
        self.journal_guard = journal_guard
        self.cancel = cancel
        self.max_read_seconds = max_read_seconds
        self.read_deadline = None
        self.triage = triage
        self.journal = None
        self.drafts = {}
        self.previews = {}
        self.operations = {}
        if journal_path is not None:
            try:
                if self.journal_guard:
                    self.journal_guard()
                self.journal = sqlite3.connect(journal_path)
                self.journal.execute("PRAGMA synchronous=FULL")
                self.journal.execute("CREATE TABLE IF NOT EXISTS workflow_state (kind TEXT NOT NULL, key TEXT NOT NULL, "
                                     "payload TEXT NOT NULL, PRIMARY KEY(kind,key))")
                self.journal.commit()
                for kind, key, payload in self.journal.execute("SELECT kind,key,payload FROM workflow_state"):
                    target = {"draft": self.drafts, "preview": self.previews, "operation": self.operations}.get(kind)
                    if target is not None:
                        target[key] = json.loads(payload)
            except BaseException:
                self.close()
                raise

    def close(self):
        try:
            if self.triage is not None:
                self.triage.close()
                self.triage = None
        finally:
            try:
                if self.journal is not None:
                    self.journal.close()
                    self.journal = None
            finally:
                if self.journal_pin is not None:
                    self.journal_pin.close()
                    self.journal_pin = None

    def _check(self):
        if self.read_deadline is not None and time.monotonic() >= self.read_deadline:
            raise GmailUnavailable("provider_unavailable", "The bounded Gmail brief read timed out.")
        if self.cancel is not None and self.cancel.is_set():
            raise ValueError("Gmail operation cancelled")
        if hasattr(self.transport, "check_timeout"):
            self.transport.check_timeout()

    def _start(self):
        if self.max_read_seconds is not None and self.read_deadline is None:
            self.read_deadline = time.monotonic() + self.max_read_seconds
        if hasattr(self.transport, "begin_operation"):
            self.transport.begin_operation()
            if self.read_deadline is not None and hasattr(self.transport, "deadline"):
                self.transport.deadline = min(self.transport.deadline, self.read_deadline)

    def _save(self, kind, key, payload):
        if self.journal is None:
            raise ValueError("Durable Gmail journal is required")
        if self.journal_guard:
            self.journal_guard()
        with self.journal:
            self.journal.execute("INSERT OR REPLACE INTO workflow_state(kind,key,payload) VALUES (?,?,?)",
                                 (kind, key, json.dumps(payload, sort_keys=True)))

    def _claim(self, key, payload):
        if self.journal is None:
            raise ValueError("Durable Gmail journal is required")
        if self.journal_guard:
            self.journal_guard()
        try:
            with self.journal:
                self.journal.execute("INSERT INTO workflow_state(kind,key,payload) VALUES ('operation',?,?)",
                                     (key, json.dumps(payload, sort_keys=True)))
        except sqlite3.IntegrityError:
            raise ValueError("This preview was already confirmed once; it cannot run again") from None

    # ------------------------------------------------------------------ reads
    def identity(self):
        value = self.transport.identity()
        if not isinstance(value, str) or not 3 <= len(value) <= 254 or "@" not in value:
            raise ValueError("Gmail account identity unavailable")
        return value.lower()

    def search(self, filters, limit=10):
        if type(limit) is not int or not 1 <= limit <= MAX_MESSAGES:
            raise ValueError("Search limit must be 1 to 25")
        self._start()
        q = build_query(filters)
        found = self.transport.search_ids(q, limit)
        rows = []
        for ident in found["ids"]:
            self._check()
            rows.append(_clean_row(self.transport.get_detail(ident)))
        return {"query": q, "estimate": found["estimate"], "messages": rows}

    def read_message(self, ident):
        self._start()
        row = _clean_row(self.transport.get_detail(_id(ident)))
        try:
            body = self.transport.get_body_text(ident)
        except Exception:
            body = ""  # oversized or unreadable: the snippet still identifies the message
        row["body"] = _clean(body, 8000) if body else ""
        row["body_note"] = "" if body else "The full text could not be read; the snippet above is what Gmail returned."
        return row

    def thread(self, thread_id):
        self._start()
        rows = [_clean_row(r) for r in self.transport.get_thread(_id(thread_id))]
        return {"thread_id": thread_id, "count": len(rows), "messages": rows}

    def important_unread(self, limit=10):
        if type(limit) is not int or not 1 <= limit <= MAX_MESSAGES:
            raise ValueError("Limit must be 1 to 25")
        self._start()
        found = self.transport.search_ids("is:unread (is:important OR is:starred) -in:trash", limit)
        rows = [_clean_row(self.transport.get_detail(i)) for i in found["ids"]]
        return {"estimate": found["estimate"], "messages": rows}

    def inbox_summary(self, limit=MAX_MESSAGES):
        self._start()
        found = self.transport.search_ids("is:unread in:inbox", limit)
        rows = [self.transport.get_detail(i) for i in found["ids"]]
        by_category, senders = {}, {}
        for row in rows:
            self._check()
            labels = set(row.get("labels") or [])
            bucket = next((name for key, name in (("CATEGORY_PERSONAL", "personal"), ("CATEGORY_UPDATES", "updates"),
                                                  ("CATEGORY_PROMOTIONS", "promotions"), ("CATEGORY_SOCIAL", "social"),
                                                  ("CATEGORY_FORUMS", "forums")) if key in labels), "other")
            by_category[bucket] = by_category.get(bucket, 0) + 1
            address = _address_of(row.get("sender"))
            if address:
                senders[address] = senders.get(address, 0) + 1
        top = sorted(senders.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
        return {"unread_sampled": len(rows), "unread_estimate": found["estimate"], "by_category": by_category,
                "top_senders": [{"address": a, "count": n} for a, n in top]}

    def needs_reply(self, limit=15):
        if type(limit) is not int or not 1 <= limit <= MAX_MESSAGES:
            raise ValueError("Limit must be 1 to 25")
        self._start()
        found = self.transport.search_ids("is:unread in:inbox -category:promotions -category:social", limit)
        out = []
        for ident in found["ids"]:
            self._check()
            row = self.transport.get_detail(ident)
            judged = classify(row, self.sender_rules)
            direct = "?" in (row.get("subject") or "") and "no-reply" not in (row.get("sender") or "").lower()
            bulk = judged["classification"] in ("spam_candidate", "blocked_sender", "newsletter", "notification")
            if judged["classification"] == "reply_needed" or (direct and not bulk):
                item = _clean_row(row)
                item["reason"] = judged["reason"] if judged["classification"] == "reply_needed" else \
                    "Unread, addressed to you, and the subject asks a question"
                out.append(item)
        return {"messages": out, "scanned": len(found["ids"])}

    def classify_messages(self, ids):
        if not isinstance(ids, list) or not 1 <= len(ids) <= MAX_MESSAGES or len(set(ids)) != len(ids):
            raise ValueError("Give 1 to 25 unique message ids")
        self._start()
        out = []
        for ident in ids:
            self._check()
            message = self.transport.get_detail(_id(ident))
            row = classify(message, self.sender_rules)
            row["snippet"] = str(message.get("snippet") or "")[:200]
            row.pop("unsubscribe", None)
            out.append(row)
        return out

    def suggest_sender_rules(self, limit=MAX_MESSAGES):
        """Local rule suggestions from a bounded recent scan; nothing is saved here."""
        self._start()
        found = self.transport.search_ids("in:inbox", limit)
        counts = {}
        for ident in found["ids"]:
            self._check()
            judged = classify(self.transport.get_detail(ident), self.sender_rules)
            address = _address_of(judged.get("sender"))
            if not address:
                continue
            bucket = counts.setdefault(address, {"address": address, "spamlike": 0, "important": 0, "total": 0})
            bucket["total"] += 1
            if judged["classification"] in ("spam_candidate", "newsletter"):
                bucket["spamlike"] += 1
            if judged["classification"] == "important":
                bucket["important"] += 1
        suggestions = []
        for row in counts.values():
            if row["spamlike"] >= 2 and not row["important"]:
                suggestions.append({"address": row["address"], "suggestion": "blocklist",
                                    "reason": "%d of %d recent messages look like bulk mail" % (row["spamlike"], row["total"])})
            elif row["important"] >= 2 and not row["spamlike"]:
                suggestions.append({"address": row["address"], "suggestion": "never_spam",
                                    "reason": "%d of %d recent messages are marked important" % (row["important"], row["total"])})
        return {"scanned": len(found["ids"]), "suggestions": sorted(suggestions, key=lambda s: s["address"])[:10]}

    # ------------------------------------------------------------------ drafts
    def _draft_row(self, draft_id):
        row = self.drafts.get(draft_id)
        if not row or row.get("state") != "open":
            raise ValueError("That draft was not found or is no longer open")
        return row

    def _recipients(self, values, what, required=False):
        values = values if isinstance(values, list) else ([values] if values else [])
        out = []
        for v in values[:MAX_RECIPIENTS + 1]:
            out.append(_address(v))
        if len(out) > MAX_RECIPIENTS:
            raise ValueError("At most %d %s recipients" % (MAX_RECIPIENTS, what))
        if required and not out:
            raise ValueError("Give at least one %s recipient" % what)
        return sorted(set(out))

    def compose(self, mode, to=None, cc=None, bcc=None, subject=None, body=None, source_message=None, owner=None,
                mail_tainted=False):
        if mode not in ("new", "reply", "reply_all"):
            raise ValueError("Draft mode must be new, reply or reply_all")
        self._start()
        account = self.identity()
        source = None
        thread_id = None
        if mode == "new":
            to = self._recipients(to, "To", required=True)
            cc, bcc = self._recipients(cc, "Cc"), self._recipients(bcc, "Bcc")
            subject = _clean(subject, MAX_SUBJECT)
            if not subject:
                raise ValueError("Give the new message a subject")
        else:
            if not source_message:
                raise ValueError("A reply needs the message id it replies to")
            detail = self.transport.get_detail(_id(source_message))
            source = {"id": detail["id"], "sender": _clean(detail["sender"], 160),
                      "subject": _clean(detail["subject"], 200),
                      "message_id_header": _clean(detail.get("message_id_header"), 300),
                      "references": _clean(detail.get("references"), 1500)}
            thread_id = detail["thread_id"]
            sender_address = _address_of(detail["sender"])
            if not sender_address:
                raise ValueError("The original sender's address could not be read")
            if mode == "reply":
                to = [sender_address]
            else:
                everyone = [sender_address] + _addresses_of(detail.get("to")) + _addresses_of(detail.get("cc"))
                to = sorted({a for a in everyone if a and a != account})
                if not to:
                    to = [sender_address]
            cc, bcc = self._recipients(cc, "Cc"), self._recipients(bcc, "Bcc")
            base = _clean(detail["subject"], MAX_SUBJECT - 4)
            subject = base if base.lower().startswith("re:") else ("Re: " + base)
        body = body if isinstance(body, str) else ""
        if not body.strip() or len(body) > MAX_BODY:
            raise ValueError("Draft text must be 1 to %d characters" % MAX_BODY)
        now = self.clock()
        draft = {"draft_id": secrets.token_hex(12), "account": account, "mode": mode, "thread_id": thread_id,
                 "source": source, "to": to, "cc": cc, "bcc": bcc, "subject": subject, "body": body,
                 "attachments": [], "revision": 1, "state": "open", "created": now, "updated": now}
        if owner:  # v1.1.20 s3 item 5: an agent's draft records its owner; agents touch only their own drafts
            draft["owner"] = owner
        if mail_tainted:  # made by a run holding mail text: a send proposal keeps to the thread's people
            draft["mail_tainted"] = True
        self._save("draft", draft["draft_id"], draft)
        self.drafts[draft["draft_id"]] = draft
        return json.loads(json.dumps(draft))

    def _owned(self, draft_id, owner):
        draft = self._draft_row(draft_id)
        if owner is not None and draft.get("owner") != owner:
            raise ValueError("That draft belongs to someone else")
        return draft

    def edit_draft(self, draft_id, changes, owner=None, mail_tainted=False):
        if not isinstance(changes, dict) or not changes or set(changes) - {"to", "cc", "bcc", "subject", "body"}:
            raise ValueError("A draft edit changes to, cc, bcc, subject or body")
        draft = self._owned(draft_id, owner)
        updated = dict(draft)
        for key in ("to", "cc", "bcc"):
            if key in changes:
                updated[key] = self._recipients(changes[key], key.capitalize(), required=(key == "to"))
        if "subject" in changes:
            subject = _clean(changes["subject"], MAX_SUBJECT)
            if not subject:
                raise ValueError("The subject cannot be empty")
            updated["subject"] = subject
        if "body" in changes:
            body = changes["body"] if isinstance(changes["body"], str) else ""
            if not body.strip() or len(body) > MAX_BODY:
                raise ValueError("Draft text must be 1 to %d characters" % MAX_BODY)
            updated["body"] = body
        updated["revision"] = draft["revision"] + 1
        if mail_tainted:
            updated["mail_tainted"] = True  # once tainted, always tainted
        updated["updated"] = self.clock()
        self._save("draft", draft_id, updated)
        self.drafts[draft_id] = updated
        return json.loads(json.dumps(updated))

    def discard_draft(self, draft_id, owner=None):
        draft = self._owned(draft_id, owner)
        draft = dict(draft, state="discarded", updated=self.clock())
        self._save("draft", draft_id, draft)
        self.drafts[draft_id] = draft
        return {"draft_id": draft_id, "state": "discarded"}

    def list_drafts(self):
        rows = [d for d in self.drafts.values() if d.get("state") == "open"]
        return json.loads(json.dumps(sorted(rows, key=lambda d: d["updated"], reverse=True)[:20]))

    # ------------------------------------------------------------------ send: preview then confirm
    def send_preview(self, draft_id):
        """The exact, expiring preview a send confirmation must match. Shows everything that will
        happen: account, every recipient, subject, the complete body, attachments (none can be
        added in this round), the source thread and the reply mode."""
        draft = self._draft_row(draft_id)
        self._start()
        account = self.identity()
        if account != draft["account"]:
            raise ValueError("The connected Google account changed; recreate the draft")
        created = self.clock()
        preview = {"kind": "gmail_send", "preview_id": secrets.token_hex(16), "account": account,
                   "draft_id": draft_id, "draft_revision": draft["revision"], "mode": draft["mode"],
                   "to": draft["to"], "cc": draft["cc"], "bcc": draft["bcc"], "subject": draft["subject"],
                   "body": draft["body"], "attachments": draft["attachments"], "thread_id": draft["thread_id"],
                   "source": draft["source"], "created": created, "expires": created + SEND_TTL}
        preview["digest"] = _digest(preview)
        self._save("preview", preview["preview_id"], preview)
        self.previews[preview["preview_id"]] = preview
        return json.loads(json.dumps(preview))

    def _raw_message(self, draft):
        message = email.message.EmailMessage()
        message["To"] = ", ".join(draft["to"])
        if draft["cc"]:
            message["Cc"] = ", ".join(draft["cc"])
        if draft["bcc"]:
            message["Bcc"] = ", ".join(draft["bcc"])
        message["Subject"] = draft["subject"]
        source = draft.get("source") or {}
        if source.get("message_id_header"):
            message["In-Reply-To"] = source["message_id_header"]
            refs = (source.get("references", "") + " " + source["message_id_header"]).strip()
            message["References"] = refs[:1800]
        message.set_content(draft["body"])
        import base64
        return base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")

    def confirm_send(self, account, preview_id, digest, approval=None):
        """Execute one previewed send after CJ's fresh confirmation. The confirmation carries the
        account, the preview identity and its digest; any mismatch, expiry, draft change or
        account change refuses before any provider effect. Confirmed once only."""
        self._start()
        preview = self.previews.get(preview_id)
        if not preview:
            raise ValueError("That send preview was not found; review the draft again")
        if self.clock() >= preview["expires"]:
            raise ValueError("The send preview expired; review the draft again")
        if digest != preview["digest"] or _digest({k: v for k, v in preview.items() if k != "digest"}) != digest:
            raise ValueError("The send confirmation does not match the exact preview")
        live = self.identity()
        if account != preview["account"] or live != preview["account"]:
            raise ValueError("The connected Google account changed; review the draft again")
        if preview_id in self.operations:  # confirmed once already: report the record, change nothing
            return json.loads(json.dumps(self.operations[preview_id]))
        draft = self.drafts.get(preview["draft_id"])
        if not draft or draft.get("state") != "open" or draft["revision"] != preview["draft_revision"]:
            raise ValueError("The draft changed after this preview; review it again")
        from . import permissions  # F0 (D107): send is ALWAYS gated, in every profile, by CJ's verified approval
        # The Approval is made only by CJ's click handler (chat.confirm); it must name this exact preview.
        if not isinstance(approval, permissions.Approval) or approval.ref != preview_id or approval.digest != digest or                 not permissions.check(None, "gmail", "send", actor=approval.actor, approval=approval):
            raise ValueError("Sending needs CJ's own confirmation of this exact preview")
        operation = {"kind": "send", "account": account, "preview_id": preview_id, "preview_digest": digest,
                     "operation_id": secrets.token_hex(16), "created": self.clock(), "status": "uncertain",
                     "gmail_draft_id": "", "sent_message_id": "", "thread_id": preview["thread_id"] or ""}
        # Consume before the first external effect; an uncertain outcome is never replayed.
        self._claim(preview_id, operation)
        self.operations[preview_id] = operation
        try:
            raw = self._raw_message(draft)
            made = self.transport.create_draft(raw, draft["thread_id"])
            operation["gmail_draft_id"] = made["draft_id"]
            operation["status"] = "draft_created"
            self._save("operation", preview_id, operation)
            sent = self.transport.send_draft(made["draft_id"])
            operation["sent_message_id"] = sent["message_id"]
            operation["thread_id"] = sent.get("thread_id") or operation["thread_id"]
            operation["status"] = "sent"
        except Exception:
            # The request may or may not have reached Gmail. Report honestly; never auto-retry.
            operation["status"] = "uncertain" if not operation["gmail_draft_id"] else "send_uncertain"
            operation["note"] = ("The send outcome is uncertain. Check Gmail's Sent and Drafts folders "
                                 "before trying again.")
        self._save("operation", preview_id, operation)
        if operation["status"] == "sent":
            done = dict(draft, state="sent", updated=self.clock())
            self._save("draft", draft["draft_id"], done)
            self.drafts[draft["draft_id"]] = done
        return json.loads(json.dumps(operation))

    # ------------------------------------------------------------------ v1.1.36 (D153): email to CJ's OWN address
    SELF_FORBIDDEN_HEADERS = ("Cc", "Bcc", "Reply-To", "Resent-To", "Resent-Cc", "Resent-Bcc", "Resent-From",
                              "Resent-Sender", "Delivered-To", "Apparently-To", "Envelope-To", "X-Original-To")

    def self_message(self, subject, body, own):
        """The exact message for an own-address send: To is `own` and nothing else (no Cc, Bcc, Reply-To, no
        thread). Returns (raw base64url, the recipients parsed back from the built bytes)."""
        import base64
        import email.utils
        message = email.message.EmailMessage()
        message["To"] = own
        message["Subject"] = subject
        message["Message-ID"] = email.utils.make_msgid(domain="jarvis.local")
        message["X-Jarvis-Auto-Send"] = "1"
        message.set_content(body)
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
        return raw, self._self_recipients(raw, own)

    def _self_recipients(self, raw, own):
        """The message's recipients, parsed from the bytes Gmail will get. Refuses (ValueError) anything but a
        single To header that is exactly `own`, or any other recipient-like header."""
        import base64
        import email.policy
        try:
            parsed = email.message_from_bytes(base64.urlsafe_b64decode(raw.encode("ascii")), policy=email.policy.default)
        except Exception:
            raise ValueError("The own-address message could not be read back") from None
        to = parsed.get_all("To") or []
        if len(to) != 1 or str(to[0]) != own:
            raise ValueError("An own-address message has exactly one To: the account's own address")
        for header in self.SELF_FORBIDDEN_HEADERS:
            if parsed.get_all(header):
                raise ValueError("An own-address message has no %s header" % header)
        return [str(to[0])]

    def send_to_self(self, raw, own):
        """Send one message built by self_message, to the connected account's own address, without a click.
        The profile is read again here, at send time: it must still be `own`, and the built message's only
        recipient must be exactly `own`. The caller (self_send.send) has already passed permissions.check
        ("gmail", "self_send") and journaled the attempt. Returns the ids Gmail confirmed."""
        self._start()
        live = self.identity()
        if live != own:
            raise ValueError("The connected Google account changed; nothing was sent")
        if self._self_recipients(raw, own) != [own]:
            raise ValueError("An own-address message has exactly one recipient")
        import base64
        import email.policy
        parsed = email.message_from_bytes(base64.urlsafe_b64decode(raw.encode("ascii")), policy=email.policy.default)
        made = self.transport.create_draft(raw, None)
        sent = self.transport.send_draft(made["draft_id"])
        return {"gmail_id": sent["message_id"], "thread_id": sent.get("thread_id") or "",
                "message_id_header": str(parsed.get("Message-ID") or "")}

    # ------------------------------------------------------------------ v1.1.42 (D169): email to ONE trusted-list address
    def trusted_message(self, subject, body, to):
        """The exact message for a trusted-list send: To is `to` and nothing else (no Cc, Bcc, Reply-To, no thread).
        Returns (raw base64url, the recipients parsed back from the built bytes)."""
        import base64
        import email.utils
        message = email.message.EmailMessage()
        message["To"] = to
        message["Subject"] = subject
        message["Message-ID"] = email.utils.make_msgid(domain="jarvis.local")
        message["X-Jarvis-Trusted-Send"] = "1"
        message.set_content(body)
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
        return raw, self._trusted_recipients(raw, to)

    def _trusted_recipients(self, raw, to):
        """The message's recipients, parsed from the bytes Gmail will get. Refuses (ValueError) anything but a single
        To header that is exactly `to`, or any other recipient-like header."""
        import base64
        import email.policy
        try:
            parsed = email.message_from_bytes(base64.urlsafe_b64decode(raw.encode("ascii")), policy=email.policy.default)
        except Exception:
            raise ValueError("The trusted-list message could not be read back") from None
        found = parsed.get_all("To") or []
        if len(found) != 1 or str(found[0]) != to:
            raise ValueError("A trusted-list message has exactly one To: the held address")
        for header in self.SELF_FORBIDDEN_HEADERS + ("Reply-To",):
            if parsed.get_all(header):
                raise ValueError("A trusted-list message has no %s header" % header)
        return [str(found[0])]

    def send_to_trusted(self, raw, to, own):
        """Send one message built by trusted_message to `to`, without a click. The caller (trusted_send) has re-checked
        the list, switch, area and pause, passed permissions.check("gmail", "trusted_send") and marked the row
        `sending`. Here, at send time: the profile must still be `own` (the account the release checked) and the built
        message's only recipient must be exactly `to`. Returns the ids Gmail confirmed."""
        self._start()
        if self.identity() != own:
            raise ValueError("The connected Google account changed; nothing was sent")
        if self._trusted_recipients(raw, to) != [to]:
            raise ValueError("A trusted-list message has exactly one recipient")
        import base64
        import email.policy
        parsed = email.message_from_bytes(base64.urlsafe_b64decode(raw.encode("ascii")), policy=email.policy.default)
        made = self.transport.create_draft(raw, None)
        sent = self.transport.send_draft(made["draft_id"])
        return {"gmail_id": sent["message_id"], "thread_id": sent.get("thread_id") or "",
                "message_id_header": str(parsed.get("Message-ID") or "")}

    # ------------------------------------------------------------------ actions ride on the triage journal
    def action_preview(self, entries):
        """An exact preview for archive / label / read-state / Trash changes, through the existing
        triage proposal machinery (digest, expiry, re-read before effects, journal, undo)."""
        if self.triage is None:
            raise ValueError("Gmail actions are not available on this connection")
        if not isinstance(entries, list) or not 1 <= len(entries) <= MAX_MESSAGES:
            raise ValueError("Give 1 to 25 messages, each with its action")
        ids, actions = [], {}
        for item in entries:
            if not isinstance(item, dict) or set(item) != {"id", "action"}:
                raise ValueError("Each entry is {id, action}")
            ident = _id(item["id"])
            ids.append(ident)
            actions[ident] = item["action"]
        return self.triage.get_preview(ids, actions)

    def confirm_actions(self, account, proposal_id, digest, ordered_ids):
        if self.triage is None:
            raise ValueError("Gmail actions are not available on this connection")
        return self.triage.trash_confirmed(account, proposal_id, digest, ordered_ids)

    def undo_actions(self, account, operation_id, proposal_digest):
        if self.triage is None:
            raise ValueError("Gmail actions are not available on this connection")
        return self.triage.untrash_operation(account, operation_id, proposal_digest)


class GmailAccess:
    """Account state and per-account workflow composition for the core, the dashboard and agents.

    Reads the connected-account rows and the Credential Manager vault to say exactly why Gmail is
    or is not usable, and composes GmailWorkflows (with its Triage) over the production REST
    transport. Tests inject a fake vault/transport factory; building this calls nothing."""

    def __init__(self, home, allowed_base=None, resolver=None, vault=None, opener=None,
                 transport_factory=None, clock=time.time):
        from . import dataroot
        self.home = home
        self.allowed_base = allowed_base if allowed_base is not None else dataroot.ALLOWED_BASE
        self.resolver = resolver
        self._vault = vault
        self._opener = opener
        self._transport_factory = transport_factory
        self.clock = clock

    def vault(self):
        if self._vault is None:
            from . import keystore
            from .gmail_oauth import GmailVault
            self._vault = GmailVault(keystore.WinCredBackend())
        return self._vault

    def _store(self):
        from . import db
        return db.Store(self.home, self.allowed_base, self.resolver)

    def _account_states(self, conn):
        rows = conn.execute("SELECT id, label, client_id, status, revision FROM connected_account ORDER BY rowid").fetchall()
        out = []
        vault = self.vault()
        from . import availability
        try:
            email_map = json.loads(availability._get(conn, "gmail_account_emails") or "{}")
        except ValueError:
            email_map = {}
        for ident, label, client_id, status, revision in rows:
            state = "connected"
            try:
                client = bool(client_id and vault.read(ident, "client"))
                tokens = vault.read(ident, "tokens") if client else None
            except Exception as ex:
                from .keystore import KeyStoreUnavailable
                if isinstance(ex, KeyStoreUnavailable):
                    out.append({"id": ident, "label": label, "state": "vault_unavailable",
                                "reason": REASONS["vault_unavailable"], "email": "", "revision": revision})
                    continue
                client, tokens = False, None
            if not client:
                state = "client_missing"
            elif status != "connected":
                state = "consent_required"
            elif not (isinstance(tokens, dict) and tokens.get("refresh_token")):
                state = "token_missing"
            else:
                from . import gmail_auth
                from .gmail_oauth import token_fingerprint
                if gmail_auth.blocked(conn, ident, token_fingerprint(tokens.get("refresh_token"))):
                    state = "auth_failed"  # a reconnect saves a new token, so this clears by itself
            email_value = email_map.get(ident, "") if state == "connected" else ""
            reason = ("Gmail is connected as %s." % email_value) if state == "connected" and email_value else REASONS[state]
            out.append({"id": ident, "label": label, "state": state, "reason": reason,
                        "email": email_value, "revision": revision})
        return out

    def overview(self, conn):
        """{"state", "reason", "accounts"}: the one summary chat, agents and the brief show.
        Never raises; an unreadable store reports itself plainly."""
        try:
            accounts = self._account_states(conn)
        except Exception:
            return {"state": "vault_unavailable", "reason": "Saved Gmail connection state could not be read. " + ROUTE,
                    "accounts": []}
        if not accounts:
            return {"state": "no_account", "reason": REASONS["no_account"], "accounts": []}
        connected = [a for a in accounts if a["state"] == "connected"]
        if connected:
            return {"state": "connected", "reason": connected[0]["reason"], "accounts": accounts}
        first = accounts[0]
        return {"state": first["state"], "reason": first["reason"], "accounts": accounts}

    def connected_account(self, conn, account_id=None):
        accounts = self._account_states(conn)
        if account_id is not None:
            match = [a for a in accounts if a["id"] == account_id]
            if not match:
                raise GmailUnavailable("no_account", "That Gmail account was not found. " + ROUTE)
            if match[0]["state"] != "connected":
                raise GmailUnavailable(match[0]["state"], match[0]["reason"])
            return match[0]
        connected = [a for a in accounts if a["state"] == "connected"]
        if connected:
            return connected[0]
        if not accounts:
            raise GmailUnavailable("no_account")
        raise GmailUnavailable(accounts[0]["state"], accounts[0]["reason"])

    def service(self, account_id=None, cancel=None, read_only=False):
        """A ready GmailWorkflows for one connected account, or GmailUnavailable with the exact
        reason. The caller must close() it."""
        from . import availability
        from .dataroot import SQLITE_SIDECARS, check, check_entries, ensure_dir, pin_file
        with self._store().connect() as conn:
            account = self.connected_account(conn, account_id)
            row = conn.execute("SELECT client_id, revision, status FROM connected_account WHERE id=?",
                               (account["id"],)).fetchone()
            raw = availability._get(conn, "gmail_preferences")
            rules_raw = availability._get(conn, "gmail_sender_rules:" + account["id"])
        prefs = json.loads(raw) if raw else {"confidence_threshold": 0.9}
        sender_rules = json.loads(rules_raw) if rules_raw else {"allowlist": [], "blocklist": [], "never_spam": []}
        if read_only:
            # Brief reads do not create or update the durable triage/workflow journals.
            if self._transport_factory is not None:
                transport = self._transport_factory(account["id"], row[0])
            else:
                from .gmail_oauth import GmailRestTransport, google_urlopen
                transport = GmailRestTransport(account["id"], row[0], self.vault(),
                                               self._opener or google_urlopen)
            def current_generation():
                with self._store().connect() as check_conn:
                    current = check_conn.execute("SELECT revision, status FROM connected_account WHERE id=?",
                                                 (account["id"],)).fetchone()
                return bool(current) and current[0] == row[1] and current[1] == "connected"
            if hasattr(transport, "generation_check"):
                transport.generation_check = current_generation
            from . import gmail_auth
            gmail_auth.attach(transport, self._store().connect, account["id"])  # v1.1.25 item 1
            return GmailWorkflows(transport, clock=self.clock, sender_rules=sender_rules, cancel=cancel,
                                  max_read_seconds=12)
        root = check(self.home, self.allowed_base, self.resolver)
        data = ensure_dir(root, "data", self.allowed_base, self.resolver)
        folder = ensure_dir(data, "gmail", self.allowed_base, self.resolver)
        journal_name = account["id"] + ".sqlite"
        pin = pin_file(folder, journal_name, self.allowed_base, self.resolver, sidecars=SQLITE_SIDECARS)

        def journal_guard():
            pin.verify()
            check_entries(folder, [journal_name + suffix for suffix in SQLITE_SIDECARS],
                          self.allowed_base, self.resolver)

        try:
            journal_guard()
            if self._transport_factory is not None:
                transport = self._transport_factory(account["id"], row[0])
            else:
                from .gmail_oauth import GmailRestTransport, google_urlopen
                transport = GmailRestTransport(account["id"], row[0], self.vault(),
                                               self._opener or google_urlopen)

            def current_generation():
                with self._store().connect() as check_conn:
                    current = check_conn.execute("SELECT revision, status FROM connected_account WHERE id=?",
                                                 (account["id"],)).fetchone()
                return bool(current) and current[0] == row[1] and current[1] == "connected"

            if hasattr(transport, "generation_check"):
                transport.generation_check = current_generation
            from . import gmail_auth
            gmail_auth.attach(transport, self._store().connect, account["id"])  # v1.1.25 item 1
            triage = Triage(transport, clock=self.clock, journal_path=pin.path,
                            confidence_threshold=prefs.get("confidence_threshold", 0.9),
                            journal_guard=journal_guard, sender_rules=sender_rules, cancel=cancel)
            return GmailWorkflows(transport, journal_path=pin.path, clock=self.clock, sender_rules=sender_rules,
                                  journal_pin=pin, journal_guard=journal_guard, cancel=cancel, triage=triage)
        except BaseException:
            pin.close()
            raise
