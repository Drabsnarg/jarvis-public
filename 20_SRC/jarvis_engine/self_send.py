"""v1.1.36 (D153) auto-send step 1: Jarvis may email CJ's OWN address without a click, and nobody else.

"Own address" = the signed-in Gmail account's address, read from the Gmail profile AT SEND TIME. It is not a
setting: no agent, plan, prompt or mail can name or change it. Order of checks in send(), each a refusal
(Refused.code) before the send call:
1. CJ's "Auto-send to me" switch (CJ-only; default ON)            -> auto_send_off
2. the arguments (validate): only subject, body and an optional `to` that must be one plain address; any
   cc / bcc / reply_to / from / headers key, a list of two, a display name, a separator, CR / LF  ->
   recipient_not_allowed / recipient_extra / recipient_not_own / bad_subject / bad_body / bad_args
3. the per-run sanity limit (default 5 per run, CJ-changeable; NO daily cap)               -> per_run_limit
4. the connected account's stored address must be known (no Gmail call needed)            -> account_unknown
   and a `to` that is not that address is refused (no Gmail call needed)                 -> recipient_not_own
5. the profile read: it must equal the connected account's address                       -> account_changed
   and a `to` must equal it EXACTLY (no case, dot or plus variant)                         -> recipient_not_own
6. the message is built with To = the profile address only, parsed back, and the central permission layer
   decides (permissions.check("gmail", "self_send", recipients=<parsed>, own_address=<profile>))
7. the attempt is journaled (table auto_send: time, agent, task, kind, subject, size; never the body), then
   GmailWorkflows.send_to_self re-reads the profile, re-parses the message and sends. An exception after the
   journal row is "uncertain": reported, never retried, and it counts toward the limit.
Callers: the agent gmail op send_to_me (agent_tools; a grant CJ gives; refused in child / delegated runs and
after mail or web text, D105a) and inbox-watcher's important-mail notice (notice_email, the code-written
mail-notice path). Every other send still needs CJ's click (permissions.ALWAYS_GATED "send" is unchanged).
"""
import datetime as dt
import json
import re

from . import control, permissions

DEFAULTS = {"enabled": True, "per_run": 5}
PER_RUN_MAX = 50
MAX_SUBJECT = 200
MAX_BODY = 20000
ALLOWED_ARGS = frozenset({"subject", "body", "to"})
RECIPIENT_KEYS = frozenset({"cc", "bcc", "reply_to", "replyto", "from", "sender", "headers", "recipients", "resent_to",
                            "resent_cc", "resent_bcc", "envelope_to", "delivered_to"})
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
KINDS = ("agent", "mail_notice")


class Refused(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


# ---------------------------------------------------------------- CJ's settings
def settings(conn):
    """{"enabled": bool, "per_run": int}. A damaged value reads as OFF with the default limit (fail closed)."""
    row = conn.execute("SELECT value FROM engine_state WHERE key=?", (permissions.SELF_SEND_SETTINGS_KEY,)).fetchone()
    if row is None:
        return dict(DEFAULTS)
    try:
        value = json.loads(row[0])
    except (TypeError, ValueError):
        value = None
    if not isinstance(value, dict):
        return {"enabled": False, "per_run": DEFAULTS["per_run"]}
    per_run = value.get("per_run")
    if type(per_run) is not int or not 1 <= per_run <= PER_RUN_MAX:
        per_run = DEFAULTS["per_run"]
    return {"enabled": value.get("enabled") is True, "per_run": per_run}


def save_settings(conn, log, values, actor):
    """CJ only (dashboard / CLI). values = exactly {"enabled": bool, "per_run": 1..50}."""
    if actor not in control.CJ_ACTORS:
        raise PermissionError("not_cj")
    if not isinstance(values, dict) or set(values) != {"enabled", "per_run"}:
        raise ValueError("Auto-send settings are exactly enabled and per_run")
    enabled, per_run = values["enabled"], values["per_run"]
    if not isinstance(enabled, bool) or type(per_run) is not int or not 1 <= per_run <= PER_RUN_MAX:
        raise ValueError("enabled is on or off; per_run is 1 to %d" % PER_RUN_MAX)
    value = {"enabled": enabled, "per_run": per_run}
    conn.execute("INSERT INTO engine_state(key,value,ts) VALUES (?,?,datetime('now')) ON CONFLICT(key) DO UPDATE SET "
                 "value=excluded.value, ts=excluded.ts", (permissions.SELF_SEND_SETTINGS_KEY, json.dumps(value)))
    log.write("setting", "jarvis", actor, code="auto_send", detail="on=%d,per_run=%d" % (int(enabled), per_run))
    return dict(value)


# ---------------------------------------------------------------- argument rules (no Gmail call)
def _plain(value):
    return permissions.plain_address(value) is not None


def validate(args):
    """(subject, body, to or None) or Refused. Decided from the arguments alone."""
    if not isinstance(args, dict):
        raise Refused("bad_args")
    keys = {k.lower() if isinstance(k, str) else k for k in args}
    if keys & RECIPIENT_KEYS:
        raise Refused("recipient_not_allowed")
    if set(args) - ALLOWED_ARGS:
        raise Refused("bad_args")
    to = args.get("to")
    if isinstance(to, list):
        if len(to) > 1:
            raise Refused("recipient_extra")
        to = to[0] if to else ""
    if "to" in args and not _plain(to):
        raise Refused("recipient_not_own")
    subject = args.get("subject")
    if not isinstance(subject, str) or _CONTROL.search(subject) or not subject.strip() or len(subject) > MAX_SUBJECT:
        raise Refused("bad_subject")
    body = args.get("body")
    if not isinstance(body, str) or not body.strip() or len(body) > MAX_BODY:
        raise Refused("bad_body")
    return subject.strip(), body, (to if "to" in args else None)


# ---------------------------------------------------------------- the journal
def _now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def journal(conn, limit=30):
    """The newest auto-sends first: time, agent, task, kind, subject, size, status and Gmail's ids. No body."""
    keys = ("id", "ts", "agent", "task_id", "kind", "subject", "size", "status", "gmail_id", "message_id_header")
    return [dict(zip(keys, r)) for r in conn.execute(
        "SELECT %s FROM auto_send ORDER BY id DESC LIMIT ?" % ", ".join(keys), (max(1, min(int(limit), 200)),))]


def is_own_auto_send(conn, gmail_id):
    """True when Gmail message `gmail_id` is one Jarvis itself auto-sent (it must never be notified again)."""
    return isinstance(gmail_id, str) and bool(gmail_id) and conn.execute(
        "SELECT 1 FROM auto_send WHERE gmail_id=?", (gmail_id,)).fetchone() is not None


def _sent_in_run(conn, task_id):
    if task_id is None:
        return 0
    return conn.execute("SELECT COUNT(*) FROM auto_send WHERE task_id=?", (task_id,)).fetchone()[0]


def _refuse(log, code, agent):
    try:
        log.write("run", "jarvis", "core", code="auto_send_refused", detail="why=%s,agent=%s" % (code, agent))
    except Exception:
        pass
    return Refused(code)


# ---------------------------------------------------------------- the send
def send(conn, log, access, *, agent, task_id, kind, subject, body, to=None, account_id=None, run_sent=0):
    """Send ONE email to CJ's own Gmail address. Returns {"status": "sent" | "uncertain", "to", "gmail_id",
    "message_id_header", "id"} or raises Refused (nothing sent). See the module docstring for the order."""
    from .gmail_workflows import GmailUnavailable
    if kind not in KINDS:
        raise _refuse(log, "bad_args", agent)
    if not permissions.self_send_enabled(conn):
        raise _refuse(log, "auto_send_off", agent)
    try:
        subject, body, to = validate({"subject": subject, "body": body, **({} if to is None else {"to": to})})
    except Refused as ex:
        raise _refuse(log, ex.code, agent) from None
    limit = settings(conn)["per_run"]
    if max(_sent_in_run(conn, task_id), run_sent if type(run_sent) is int else limit) >= limit:
        raise _refuse(log, "per_run_limit", agent)
    try:
        cached = (access.connected_account(conn, account_id).get("email") or "").lower()
    except GmailUnavailable:
        raise _refuse(log, "gmail_unavailable", agent) from None
    if not cached:
        # the connected account's address is unknown (cleared by a reconnect until Settings > Gmail > Test Connection
        # stores it again): fail closed, before any Gmail call
        raise _refuse(log, "account_unknown", agent)
    if to is not None and to != cached:
        raise _refuse(log, "recipient_not_own", agent)
    try:
        svc = access.service(account_id)
    except GmailUnavailable:
        raise _refuse(log, "gmail_unavailable", agent) from None
    try:
        try:
            own = svc.identity()  # D153: the profile, read at send time
        except Exception:
            raise _refuse(log, "gmail_unavailable", agent) from None
        if own != cached:
            raise _refuse(log, "account_changed", agent)
        if to is not None and to != own:
            raise _refuse(log, "recipient_not_own", agent)
        try:
            raw, recipients = svc.self_message(subject, body, own)
        except Exception:  # review LOW 7: any build / parse-back error is a refusal code, never a raw exception
            raise _refuse(log, "message_build_failed", agent) from None
        decision = permissions.check(conn, "gmail", permissions.SELF_SEND_ACTION, actor="core", log=log,
                                     recipients=recipients, own_address=own)
        if not decision:
            raise _refuse(log, "auto_send_off" if decision.why == "permission_self_send_off" else
                          "permission_self_send_scope", agent)
        size = len(raw)
        cur = conn.execute("INSERT INTO auto_send (ts, agent, task_id, kind, subject, size, status) "
                           "VALUES (?,?,?,?,?,?, 'sending')", (_now(), agent, task_id, kind, subject, size))
        row_id = cur.lastrowid
        try:
            out = svc.send_to_self(raw, own)
            status = "sent"
        except Exception:
            out, status = {"gmail_id": "", "message_id_header": ""}, "uncertain"  # never retried
        conn.execute("UPDATE auto_send SET status=?, gmail_id=?, message_id_header=? WHERE id=?",
                     (status, out["gmail_id"], out["message_id_header"], row_id))
        log.write("run", "jarvis", "core", code="auto_sent" if status == "sent" else "auto_send_uncertain",
                  detail="agent=%s,kind=%s" % (agent, kind))
        return {"id": row_id, "status": status, "to": own, "gmail_id": out["gmail_id"],
                "message_id_header": out["message_id_header"]}
    finally:
        svc.close()


# ---------------------------------------------------------------- inbox-watcher's important-mail email
def _line(text, limit):
    return re.sub(r"\s+", " ", _CONTROL.sub(" ", str(text or ""))).strip()[:limit]


def notice_email(ctx, agent, notice, label, outcome):
    """inbox-watcher (D153 item 4): after a NEW notice (outcome "notified"), also email CJ's own address, behind
    the same switch and per-run limit. Code-written from what Gmail returned (sender, subject) and CJ's rule
    label; it takes no recipient. Returns "sent" | "uncertain" | "off" | "none" | "refused:<code>" | "failed";
    never raises, so the tray / dashboard notice is never lost."""
    if outcome != "notified" or ctx.gmail is None:
        return "none"
    if ctx.parent_ctx is not None or ctx.delegation_task is not None:
        return "refused:child_cannot_send"  # review LOW 2 (D153): a sub-agent or delegated run never emails
    if not permissions.self_send_enabled(ctx.conn):
        return "off"
    try:
        cached = (ctx.gmail.connected_account(ctx.conn).get("email") or "").lower()
    except Exception:
        return "failed"
    if not cached:
        return "refused:account_unknown"  # review LOW 1: reported, never a silent skip
    import email.utils
    real = (email.utils.parseaddr(str(notice.get("sender") or ""))[1] or "").lower()  # the address, never a display name
    if real == cached:
        return "none"  # CJ's own note to himself is not emailed back to him
    sender, subject = _line(notice.get("sender"), 300) or "(unknown sender)", _line(notice.get("subject"), 300) or "(no subject)"
    # review LOW 3: the subject of a message that arrives "from CJ" is fixed text; mail text is only quoted in the body
    title = _line("Jarvis: important mail (%s)" % label, MAX_SUBJECT)
    body = ("Jarvis noticed a message that matched your rule \"%s\".\n\nFrom: %s\nSubject: %s\n\n"
            "Open Gmail to read it. Jarvis sent this note to your own address on its own; you can turn it off in "
            "Settings, Gmail, \"Auto-send to me\".\n" % (label, sender, subject))
    try:
        out = send(ctx.conn, ctx.log, ctx.gmail, agent=agent, task_id=ctx.task_id, kind="mail_notice", subject=title,
                   body=body, run_sent=len(ctx.auto_sends))
    except Refused as ex:
        return "refused:" + ex.code
    except Exception:
        return "failed"
    ctx.auto_sends.append(out["id"])
    return out["status"]
