"""v1.1.42 (D167/D169) part A: Jarvis may email ONE address on CJ's trusted list, HELD with Undo, then sent by the core.

A narrow action like D153's self_send (self_send.py), NOT a hole in permissions.ALWAYS_GATED "send". The trusted list
and its switch are freedoms.py (CJ-only, OFF and empty by default). Life of one email (table trusted_hold, migration 53):

  hold()        an agent op asks (agent_tools send_to_trusted). Refused (Refused.code), nothing stored:
                  trusted_send_off       CJ's "trusted_send" switch is off
                  secret                 the subject or body carries a secret (secretscan, as notify_cj and cards)
                  account_unknown        no plain address for the sending account
                  bad_args / recipient_not_allowed / recipient_extra / recipient_not_trusted / bad_subject / bad_body
                                         the arguments (exactly to, subject, body; To only; one plain address that is
                                         on the list; no cc / bcc / reply_to / from / headers; size limits; no CR/LF)
                  area_off               the Control Center's Agents, Mail or Sending area is not On (plan audit r6 M1)
                  paused                 Jarvis is paused
                  stopping               Jarvis was asked to stop (D176)
                  per_run_limit          PER_RUN (3) emails already held in this run
                  memory_run_no_auto_send (and the other memory_facts.outbound_refusal codes) the run holds memory facts
                  permission_trusted_send_scope  the central permission layer refused
                Otherwise one row `held`, release_at = now + freedoms.UNDO_SECONDS.
  undo()        CJ (PC, or the phone with no password: undo only takes away): held -> undone.
  recover()     at core start: every `sending` row (the process died between its commit and Gmail's answer) becomes
                `uncertain` (why "restart"), never resent.
  release_due() the core job, every tick, one pass at a time (a process lock; the core runs it on one worker). Each due
                `held` row is RE-CHECKED (a secret in the subject or body: why "secret"; the stored row's address, account
                and subject: why "bad_row"; the run's task_record taint shows mail or web text: why "tainted"; plan audit
                r3 M1, again inside transaction 1: the agent's live gmail grant still includes send_to_trusted
                ("grant_revoked"), the agent is not stopped, killed, paused or archived ("agent_stopped"), the task is not
                cancelled ("task_cancelled")): switch, list membership, Sending area, pause, a row more than
                LATE_SECONDS (1 hour) past due (Jarvis was down: why "late"), Gmail wired, the account stored at hold time
                == the connected account == the Gmail profile read now (plan audit r1 M3), the built message's only
                recipient parsed back, the permission layer (which reads the list again). A refusal -> `refused`
                with its why; nothing sent. Else transaction 1 (plan audit r2 M1): the local re-checks again and
                `UPDATE ... SET state='sending' WHERE id=? AND state='held' AND release_at<=now`, rowcount 1, COMMIT
                (an Undo or another releaser that came first wins); then the Gmail call; then transaction 2: `sent`
                with Gmail's id in the same UPDATE, or `uncertain` on any exception, never retried.
Once a row is final (undone, sent, uncertain, refused) its body is blanked (plan audit r1 L2; migration 53 allows only that).
The action log never holds the address or the body (privacy); the dashboard shows a held row with a short preview.
"""
import functools
import json
import re
import threading
import time

from . import control, freedoms, permissions, secretscan

PER_RUN = 3
MAX_SUBJECT = 200
MAX_BODY = 20000
PREVIEW_CHARS = 80
LATE_SECONDS = 60 * 60  # plan audit r1 L4: a held email found this long past due (Jarvis was down) is refused, never sent late
ALLOWED_ARGS = frozenset({"to", "subject", "body"})
RECIPIENT_KEYS = frozenset({"cc", "bcc", "reply_to", "replyto", "from", "sender", "headers", "recipients", "resent_to",
                            "resent_cc", "resent_bcc", "envelope_to", "delivered_to"})
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
UNDO_ACTORS = tuple(control.CJ_ACTORS) + (freedoms.PHONE,)


class Refused(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def validate(args):
    """(to, subject, body) or Refused. From the arguments alone (list membership is checked by hold)."""
    if not isinstance(args, dict):
        raise Refused("bad_args")
    keys = {k.lower() if isinstance(k, str) else k for k in args}
    if keys & RECIPIENT_KEYS:
        raise Refused("recipient_not_allowed")
    if set(args) != ALLOWED_ARGS:
        raise Refused("bad_args")
    to = args["to"]
    if isinstance(to, list):
        if len(to) > 1:
            raise Refused("recipient_extra")
        to = to[0] if to else ""
    if permissions.plain_address(to) is None:
        raise Refused("recipient_not_trusted")
    subject = args["subject"]
    if not isinstance(subject, str) or _CONTROL.search(subject) or not subject.strip() or len(subject) > MAX_SUBJECT:
        raise Refused("bad_subject")
    body = args["body"]
    if not isinstance(body, str) or not body.strip() or len(body) > MAX_BODY:
        raise Refused("bad_body")
    return to, subject.strip(), body


def _note(log, code, detail):
    if log is None:
        return
    try:
        log.write("run", "jarvis", "core", code=code, detail=detail[:200])
    except Exception:
        pass


def _refuse(log, code, agent):
    _note(log, "trusted_send_refused", "why=%s,agent=%s" % (code, agent))
    return Refused(code)


def _iso(t):
    import datetime as dt
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat(timespec="seconds")


def _secret(subject, body):
    """True when the subject or body carries a secret (the same check notify_cj and cards use)."""
    return bool(secretscan.find(subject) or secretscan.find(body))


NOTICE_SOURCE = "trusted_send"


def _notice(conn, ident, to, subject, now):
    """A Jarvis notice that an email is waiting (plan audit r2 L): never raises; a refused notice never blocks the hold.
    The notification centre (dashboard) holds the address; no event rule or channel reads this source. The phone gets
    the separate fixed-text push of _push (plan audit r4 L2), which never carries the address."""
    try:
        from . import notifications
        notifications.emit(conn, priority="high", category="send", source=NOTICE_SOURCE, source_key="hold:%d" % ident,
                           title=("Held for 2 minutes: email to %s" % to)[:240],
                           explanation=("Subject: %s. To stop it, press Undo in Settings, Control Center, New freedoms."
                                        % secretscan.redact(subject))[:1000], now=now, rate_limit=False)
    except Exception:
        pass


PUSH_CODE = "trusted_held"


def _push(conn, log, ctx, ident):
    """Plan audit r4 L2 (supersedes r3 L5's dashboard-only): the hold also goes out as an ntfy push, with the fixed
    text of alerts.TEMPLATES["trusted_held"] ("Jarvis is holding an email for 2 minutes; open Jarvis to Undo") and
    WITHOUT the address, subject or body: the alert row carries only its code and "hold=<row id>". Never raises; a
    failed push never blocks the hold. Closed with the dashboard notice when the row ends (_resolve_notice), so a push
    held back (quiet hours, live-production mode) never goes out after the email was sent or stopped. Returns the
    alert id or None."""
    try:
        raise_alert = getattr(ctx, "raise_alert", None)
        if raise_alert is not None:
            return raise_alert("jarvis", PUSH_CODE, "warn", "hold=%d" % ident)
        from . import alerts
        return alerts.raise_alert(conn, log, "jarvis", PUSH_CODE, "warn", "hold=%d" % ident, dedupe_min=0)
    except Exception:
        return None


def _resolve_notice(conn, ident):
    try:
        from . import notifications
        notifications.resolve_source(conn, NOTICE_SOURCE, "hold:%d" % ident)
    except Exception:
        pass
    try:  # the phone push too, if it has not gone yet (plan audit r4 L2)
        conn.execute("UPDATE alert SET state='closed' WHERE code=? AND tried=? AND state='open'", (PUSH_CODE, "hold=%d" % ident))
    except Exception:
        pass


AREAS_NEEDED = ("agents", "mail", "sending")  # plan audit r6 M1: hold AND release need all three On


def _area_off(conn):
    from . import autonomy
    try:
        lv = autonomy.levels(conn)
        if any(lv.get(a) != "on" for a in AREAS_NEEDED):
            return True
    except Exception:
        return True  # unreadable = off (fail closed)
    return autonomy.refuses(conn, "gmail", permissions.TRUSTED_SEND_ACTION, "core") is not None


def hold(conn, log, *, agent, task_id, account, to, subject, body, run_sent=0, ctx=None, clock=time.time):
    """Hold ONE email for CJ's Undo window, from the connected account whose address is `account` (stored, fixed;
    release requires stored == connected == the Gmail profile). A Jarvis notice says it is waiting.
    Returns {"status": "held", "id", "to", "release_at"} or raises Refused."""
    nested = conn.in_transaction
    conn.execute("SAVEPOINT trusted_hold" if nested else "BEGIN IMMEDIATE")
    try:
        ident, to, subject, release_at, now = _hold_locked(conn, log, agent=agent, task_id=task_id, account=account, to=to,
                                                           subject=subject, body=body, run_sent=run_sent, ctx=ctx,
                                                           clock=clock)
        conn.execute("RELEASE trusted_hold" if nested else "COMMIT")
    except BaseException as ex:
        conn.execute("ROLLBACK TO trusted_hold" if nested else "ROLLBACK")
        if nested:
            conn.execute("RELEASE trusted_hold")
        if isinstance(ex, Refused):
            raise _refuse(log, ex.code, agent) from None  # logged after the rollback, so the refusal is kept
        raise
    _note(log, "trusted_held", "agent=%s,id=%d" % (agent, ident))
    _notice(conn, ident, to, subject, now)
    _push(conn, log, ctx, ident)
    return {"status": "held", "id": ident, "to": to, "release_at": release_at}


def _stopping(conn):
    """D176: the recorded run was asked to stop (stopping.py's two keys; plain SQL, because that module's psutil must
    stay out of the read-only services). An unreadable record counts as not stopping: nothing can have asked it."""
    keys = dict(conn.execute("SELECT key, value FROM engine_state WHERE key IN ('core_run', 'stop_request')"))
    try:
        return "stop_request" in keys and json.loads(keys["core_run"])["run"] == keys["stop_request"]
    except (KeyError, TypeError, ValueError):
        return False


def _hold_locked(conn, log, *, agent, task_id, account, to, subject, body, run_sent, ctx, clock):
    """Every hold check and the INSERT, inside hold()'s one transaction (BEGIN IMMEDIATE): a withdrawal (control.withdraws)
    is serialized either wholly before (the checks see it) or wholly after (it refuses the new row)."""
    if not freedoms.enabled(conn, "trusted_send"):
        raise _refuse(None, "trusted_send_off", agent)
    try:
        to, subject, body = validate({"to": to, "subject": subject, "body": body})
    except Refused as ex:
        raise _refuse(None, ex.code, agent) from None
    if to not in freedoms.trusted(conn):
        raise _refuse(None, "recipient_not_trusted", agent)
    if permissions.plain_address(account) is None:
        raise _refuse(None, "account_unknown", agent)
    if _secret(subject, body):
        raise _refuse(None, "secret", agent)
    if _area_off(conn):
        raise _refuse(None, "area_off", agent)  # plan audit r6 M1: Agents, Mail and Sending must all be On
    if control.paused(conn, "jarvis"):
        raise _refuse(None, "paused", agent)
    if _stopping(conn):
        raise _refuse(None, "stopping", agent)  # D176: Jarvis was asked to stop; CJ could not press Undo in time
    held = conn.execute("SELECT COUNT(*) FROM trusted_hold WHERE task_id=?", (task_id,)).fetchone()[0] \
        if task_id is not None else 0
    if max(held, run_sent if type(run_sent) is int else PER_RUN) >= PER_RUN:
        raise _refuse(None, "per_run_limit", agent)
    if ctx is not None:
        from . import memory_facts
        why = memory_facts.outbound_refusal(ctx, "gmail", {"op": "send_to_trusted", "to": to, "subject": subject,
                                                           "body": body})
        if why:
            raise _refuse(None, why, agent)
    if not permissions.check(conn, "gmail", permissions.TRUSTED_SEND_ACTION, actor="core", log=log, recipients=[to]):
        raise _refuse(None, "permission_trusted_send_scope", agent)
    now = clock()
    release_at = now + freedoms.UNDO_SECONDS
    cur = conn.execute("INSERT INTO trusted_hold (created, release_at, agent, task_id, account, to_addr, subject, body, "
                       "state, state_ts) VALUES (?,?,?,?,?,?,?,?, 'held', ?)",
                       (_iso(now), release_at, agent, task_id, account, to, subject, body, _iso(now)))
    return cur.lastrowid, to, subject, release_at, now


def undo(conn, log, ident, actor):
    """CJ stops one held email (held -> undone). Undo only takes away, so the phone needs no password."""
    if actor not in UNDO_ACTORS:
        raise PermissionError("Only CJ can undo a held email.")
    if type(ident) is not int:
        raise ValueError("Say which held email.")
    cur = conn.execute("UPDATE trusted_hold SET state='undone', state_ts=?, why='undo' WHERE id=? AND state='held'",
                       (_iso(time.time()), ident))
    if cur.rowcount != 1:
        raise ValueError("That email is no longer waiting: it was already sent, stopped or never held.")
    _blank(conn, ident)
    _resolve_notice(conn, ident)
    if log is not None:
        log.write("setting", "jarvis", actor, code="trusted_undo", detail="id=%d" % ident)
    return ident


FINAL = ("undone", "sent", "uncertain", "refused")


def _blank(conn, ident):
    """A final row keeps no body (plan audit r1 L2)."""
    conn.execute("UPDATE trusted_hold SET body='' WHERE id=? AND body<>'' AND state IN ('undone','sent','uncertain','refused')",
                 (ident,))


def _set(conn, ident, frm, to, why="", gmail_id=None):
    done = conn.execute("UPDATE trusted_hold SET state=?, why=?, state_ts=?, gmail_id=COALESCE(?, gmail_id) "
                        "WHERE id=? AND state=?", (to, why, _iso(time.time()), gmail_id, ident, frm)).rowcount == 1
    if done and to in FINAL:
        _blank(conn, ident)
    return done


def _local_why(conn, to):
    """Why a held row may not be sent now, from the DB alone (None = it may)."""
    if not freedoms.enabled(conn, "trusted_send"):
        return "switch_off"
    if to not in freedoms.trusted(conn):
        return "not_on_list"
    if _area_off(conn):
        return "area_off"
    if control.paused(conn, "jarvis"):
        return "paused"
    return None


def _authority_why(conn, agent, task_id):
    """Plan audit r3 M1: the authority behind a held email must still stand at release. None, or the why."""
    from . import agents, grants
    try:
        live = grants.live(conn, agent, "gmail")
        ops = (live[0].get("scope") or {}).get("ops") or [] if live else []
        if "send_to_trusted" not in ops:
            return "grant_revoked"
        if agents.stopped(conn, agent):
            return "agent_stopped"  # stopped, killed, paused or archived (lifecycle not active)
        if task_id is not None and agents.task_cancelled(conn, task_id):
            return "task_cancelled"
    except Exception:
        return "grant_revoked"  # unreadable = withdrawn (fail closed)
    return None


def _row_why(conn, agent, task_id, account, to, subject, body):
    """Every DB-only re-check of one stored row (plan audit r3 M1 and L1), or None: the switch, the list, the area,
    pause, the stored row itself (a plain address, a plain account address, a subject without CR/LF, no secret) and
    the authority (live grant with send_to_trusted, agent not stopped, task not cancelled)."""
    why = _local_why(conn, to)
    if why:
        return why
    if permissions.plain_address(to) is None or permissions.plain_address(account) is None:
        return "bad_row"
    if not isinstance(subject, str) or _CONTROL.search(subject) or not isinstance(body, str):
        return "bad_row"
    if _secret(subject, body):
        return "secret"
    if _tainted(conn, task_id):
        return "tainted"  # the run read mail or web text after (or around) the hold
    return _authority_why(conn, agent, task_id)


def _mark_sending(conn, ident, now):
    """Transaction 1 (plan audit r2 M1): the local re-checks, then `UPDATE ... SET state='sending' WHERE id=? AND
    state='held' AND release_at<=now`; rowcount must be 1. COMMITTED before the caller makes the Gmail call. A re-check
    that fails refuses the row in the same transaction. True = this caller, and nobody else, now owns the send."""
    nested = conn.in_transaction
    conn.execute("SAVEPOINT trusted_mark" if nested else "BEGIN IMMEDIATE")
    try:
        row = conn.execute("SELECT state, agent, task_id, account, to_addr, subject, body FROM trusted_hold WHERE id=?",
                           (ident,)).fetchone()
        ok = False
        if row is not None and row[0] == "held":
            why = _row_why(conn, *row[1:])
            if why is None:
                ok = conn.execute("UPDATE trusted_hold SET state='sending', state_ts=? WHERE id=? AND state='held' AND "
                                  "release_at<=?", (_iso(time.time()), ident, now)).rowcount == 1
            else:
                _set(conn, ident, "held", "refused", why)
        conn.execute("RELEASE trusted_mark" if nested else "COMMIT")
        return ok
    except BaseException:
        conn.execute("ROLLBACK TO trusted_mark" if nested else "ROLLBACK")
        if nested:
            conn.execute("RELEASE trusted_mark")
        raise


def _finish(conn, ident, gmail_id):
    """Transaction 2: sending -> sent WITH Gmail's id in the same UPDATE (gmail_id None or empty -> uncertain)."""
    if gmail_id:
        done = conn.execute("UPDATE trusted_hold SET state='sent', why='', state_ts=?, gmail_id=? WHERE id=? AND "
                            "state='sending'", (_iso(time.time()), gmail_id, ident)).rowcount == 1
        if done:
            _blank(conn, ident)
        return "sent" if done else "uncertain"
    _set(conn, ident, "sending", "uncertain", "send_failed")
    return "uncertain"


def _refuse_row(conn, log, ident, agent, why):
    if _set(conn, ident, "held", "refused", why):
        _note(log, "trusted_send_refused", "why=%s,agent=%s,id=%d" % (why, agent, ident))
    _resolve_notice(conn, ident)
    return "refused"


def _tainted(conn, task_id):
    """True when the run's persisted task record (task_record.taint, written by the planner as the run goes) shows mail
    or web text. Unreadable = tainted (fail closed); no record (a run without one) = judged at hold time only."""
    if task_id is None:
        return False
    try:
        import json
        from .job_checkpoint import MAIL_MARKER, WEB_MARKER
        row = conn.execute("SELECT taint FROM task_record WHERE task_id=?", (task_id,)).fetchone()
        if row is None:
            return False
        marks = json.loads(row[0] or "[]")
        return any(m in marks for m in (MAIL_MARKER, WEB_MARKER, "public"))
    except Exception:
        return True


def _account_id(access, conn, address):
    """The id of the connected account whose stored address is `address`, or None (local state only, never raises)."""
    try:
        accounts = access.overview(conn).get("accounts") or []
    except Exception:
        return None
    for a in accounts:
        if a.get("state") == "connected" and (a.get("email") or "").lower() == address:
            return a.get("id")
    return None


def _send_one(conn, log, access, row, now):
    """One due held row: refused, or sending -> sent / uncertain."""
    from .gmail_workflows import GmailUnavailable
    ident, release_at, agent, task_id, account, to, subject, body = row
    refuse = functools.partial(_refuse_row, conn, log, ident, agent)
    why = _row_why(conn, agent, task_id, account, to, subject, body)
    if why:
        return refuse(why)
    if now - release_at > LATE_SECONDS:
        return refuse("late")
    if access is None:
        return refuse("gmail_unavailable")
    account_id = _account_id(access, conn, account)
    if account_id is None:
        return refuse("account_changed")  # the address the email was held from is no longer a connected account
    try:
        svc = access.service(account_id)
    except GmailUnavailable:
        return refuse("gmail_unavailable")
    try:
        try:
            own = svc.identity()  # the Gmail profile, read now, BEFORE transaction 1 (plan audit r3 L3)
        except Exception:
            return refuse("gmail_unavailable")
        if own != account:
            return refuse("account_changed")
        try:
            raw, recipients = svc.trusted_message(subject, body, to)
        except Exception:
            return refuse("message_build_failed")
        if recipients != [to] or not permissions.check(conn, "gmail", permissions.TRUSTED_SEND_ACTION, actor="core",
                                                       log=log, recipients=recipients):
            return refuse("permission_trusted_send_scope")
        if not _mark_sending(conn, ident, now):
            _resolve_notice(conn, ident)
            return "skipped"  # undone, taken by another releaser, or refused by the re-check inside the transaction
        try:
            gmail_id = svc.send_to_trusted(raw, to, own)["gmail_id"]
        except Exception:
            gmail_id = None
        status = _finish(conn, ident, gmail_id)  # never retried
        _note(log, "trusted_sent" if status == "sent" else "trusted_send_uncertain", "agent=%s,id=%d" % (agent, ident))
        _resolve_notice(conn, ident)
        return status
    finally:
        svc.close()


_PASS = threading.Lock()  # one release job at a time in this process (the core also runs it on one worker)


def release_due(conn, log, access, clock=time.time, cancelled=None):
    """The core job: settle every due held row. Returns {"sent", "refused", "uncertain", "skipped", "busy"} counts.
    A `sending` row is never touched here (another releaser may own it); recover() handles them at core start."""
    counts = {"sent": 0, "refused": 0, "uncertain": 0, "skipped": 0, "busy": 0}
    if not _PASS.acquire(blocking=False):
        counts["busy"] = 1
        return counts
    try:
        now = clock()
        counts["refused"] += sweep(conn, log)  # plan audit r4 M1: a failed re-check is final, due or not
        rows = conn.execute("SELECT id, release_at, agent, task_id, account, to_addr, subject, body FROM trusted_hold WHERE "
                            "state='held' AND release_at<=? ORDER BY release_at, id", (now,)).fetchall()
        for row in rows:
            if cancelled is not None and cancelled():
                break
            counts[_send_one(conn, log, access, row, now)] += 1
        return counts
    finally:
        _PASS.release()


def sweep(conn, log=None):
    """The refusal-only pass (plan audit r4 M1), run first by every release_due: EVERY held row, due or not, whose
    DB-only re-check fails (paused, area_off, switch_off, not_on_list, secret, tainted, grant_revoked, agent_stopped,
    task_cancelled, bad_row) becomes final `refused` with that why at once, so a pause, a switch or list change or a
    revoked grant is never undone by turning it back before the row is due. No Gmail call. Returns how many."""
    n = 0
    rows = conn.execute("SELECT id, agent, task_id, account, to_addr, subject, body FROM trusted_hold WHERE state='held' "
                        "ORDER BY id").fetchall()
    for ident, agent, task_id, account, to, subject, body in rows:
        why = _row_why(conn, agent, task_id, account, to, subject, body)
        if why and _refuse_row(conn, log, ident, agent, why) == "refused":
            n += 1
    return n


def withdraw(conn, why, log=None):
    """Every `held` row -> final `refused` with `why`, in the caller's transaction (control.resume calls it inside the
    transaction that sets the engine running, plan audit r4 M1: Start again refuses held rows before any release).
    No Gmail call. Returns how many."""
    n = control._withdraw_held(conn, why)  # the one implementation (plain SQL, so control imports nothing heavy)
    if n:
        _note(log, "trusted_send_refused", "why=%s,count=%d" % (why, n))
    return n


def pending(conn):
    """True when any row is still `held` (due or not): the core then runs release_due, whose sweep refuses a held row
    the moment a re-check fails (plan audit r4 M1). Local read only."""
    return conn.execute("SELECT 1 FROM trusted_hold WHERE state='held' LIMIT 1").fetchone() is not None


def recover(conn, log=None):
    """At core start: every `sending` row was left by a process that died between its commit and Gmail's answer. Its
    outcome is unknown: `uncertain` (why "restart"), never resent. Returns how many."""
    n = 0
    for (ident,) in conn.execute("SELECT id FROM trusted_hold WHERE state='sending'").fetchall():
        if _set(conn, ident, "sending", "uncertain", "restart"):
            _resolve_notice(conn, ident)
            n += 1
    if n:
        _note(log, "trusted_send_uncertain", "restart=%d" % n)
    return n


def due(conn, now):
    """True when release_due has work (a due held row). Local read only."""
    return conn.execute("SELECT 1 FROM trusted_hold WHERE state='held' AND release_at<=? LIMIT 1", (now,)).fetchone() is not None


def recent(conn, limit=30):
    """Held rows first, then the newest others: no body beyond a short preview."""
    keys = ("id", "created", "release_at", "agent", "task_id", "account", "to_addr", "subject", "state", "why", "state_ts")
    out = []
    for r in conn.execute("SELECT %s, substr(body, 1, ?), length(body) FROM trusted_hold ORDER BY state='held' DESC, id DESC "
                          "LIMIT ?" % ", ".join(keys), (PREVIEW_CHARS, max(1, min(int(limit), 200)))):
        item = dict(zip(keys, r[:len(keys)]))
        item["preview"] = re.sub(r"\s+", " ", r[len(keys)] or "") + ("…" if (r[len(keys) + 1] or 0) > PREVIEW_CHARS else "")
        out.append(item)
    return out
