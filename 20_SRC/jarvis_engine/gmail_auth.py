"""v1.1.25 item 1 (D126): Gmail authorization status and the failure alert.

When Google refuses Jarvis's saved Gmail authorization (gmail_oauth.OAuthAuthFailed: the refresh token expired or
was revoked), CJ is told ONCE per failure streak, through the existing channels that do not need Gmail: one
high-priority dashboard notification and one tray toast (the queue inbox-watcher's notices use). Both name the fix,
"Reconnect Gmail in Settings". The next Gmail call that works clears the alert and posts one "works again" notice.
No email is sent and nothing retries: the refused token's fingerprint is kept, and the transport does not send that
token to Google again (a reconnect saves a new token, which is tried normally).

State per account in engine_state "gmail_auth:<account id>" = {"state": "failed"|"ok", "since", "last", "failures",
"fp", "why"}: a 16-hex fingerprint and a category only, never a token, a message or an address. It is shared by
every process (core agents, dashboard, chat) through the guarded database.
"""
import datetime as dt
import json

from . import availability, notifications

SOURCE = "gmail_auth"
SOURCE_OK = "gmail_auth_ok"
STATE_PREFIX = "gmail_auth:"
FIX = "Reconnect Gmail in Settings"
TITLE = "Gmail needs reconnecting"
EXPLANATION = ("Google refused Jarvis's saved Gmail authorization (it expired or was revoked), so Gmail agents "
               "(spam-filter, inbox-watcher) cannot read or label mail. " + FIX +
               ": Settings -> Accounts & Connectors -> Gmail -> Reconnect. Jarvis does not retry until then.")
OK_TITLE = "Gmail works again"
OK_EXPLANATION = "Jarvis's Gmail authorization works again; the Gmail agents run as scheduled."


def _now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _key(account_id):
    return STATE_PREFIX + account_id


def _source_key(account_id):
    import hashlib
    return hashlib.sha256(account_id.encode("ascii", "replace")).hexdigest()[:24]


def _read(conn, account_id):
    try:
        value = json.loads(availability._get(conn, _key(account_id)) or "null")
    except (ValueError, TypeError):
        value = None
    return value if isinstance(value, dict) else None


def _write(conn, account_id, value):
    availability._put(conn, _key(account_id), json.dumps(value, sort_keys=True))


def _toast(conn, heading, title):
    from . import mail_watch
    mail_watch._toast(conn, heading, title)


def record_failure(conn, account_id, fp, why, now=None):
    """One refused Gmail call. A new streak posts the notice + toast; a repeat only counts."""
    now = now or _now()
    st = _read(conn, account_id) or {}
    new_streak = st.get("state") != "failed"
    st = {"state": "failed", "since": now if new_streak else st.get("since", now), "last": now,
          "failures": 1 if new_streak else int(st.get("failures") or 0) + 1,
          "fp": fp if isinstance(fp, str) and len(fp) == 16 else (st.get("fp") or ""), "why": str(why)[:40],
          "pause": True}  # v1.1.26 item 1: scheduled Gmail attempts wait for an auth check (scheduled_paused)
    _write(conn, account_id, st)
    if new_streak:
        notifications.emit(conn, priority="high", category="connector", source=SOURCE,
                           source_key=_source_key(account_id), title=TITLE, explanation=EXPLANATION, state="current",
                           rate_limit=False)
        _toast(conn, TITLE, FIX)
    return new_streak


def record_success(conn, account_id, now=None):
    """A Gmail call worked. After a failure streak: the alert is resolved and one 'works again' notice posted."""
    now = now or _now()
    st = _read(conn, account_id)
    was_failed = bool(st and st.get("state") == "failed")
    if st and not was_failed:
        return False  # already known good: nothing to write
    _write(conn, account_id, {"state": "ok", "since": now, "last": now, "failures": 0, "fp": "", "why": ""})
    if was_failed:
        notifications.resolve_source(conn, SOURCE, _source_key(account_id))
        notifications.emit(conn, priority="normal", category="connector", source=SOURCE_OK,
                           source_key="%s:%s" % (_source_key(account_id), (st.get("since") or now)[:19]),
                           title=OK_TITLE, explanation=OK_EXPLANATION, state="current", rate_limit=False)
    return was_failed


def reconnected(conn, account_id, now=None):
    """v1.1.26 item 1: CJ saved a new Gmail token (accounts.finish). Scheduled Gmail attempts may try it; the alert
    stays until a call works (record_success posts "works again"). False when nothing was failed."""
    st = _read(conn, account_id)
    if not (st and st.get("state") == "failed"):
        return False
    _write(conn, account_id, dict(st, pause=False, fp="", last=now or _now()))
    return True


def scheduled_paused(conn, account_id):
    """v1.1.26 item 1 (v1.1.25 audit LOW): True while a Gmail authorization failure (token refusal or API 401) waits
    for an auth check: Settings -> Gmail -> Test (or any CJ Gmail call) that works, or a reconnect."""
    st = _read(conn, account_id)
    return bool(st and st.get("state") == "failed" and st.get("pause", True))


def agent_paused(conn, agent):
    """True when `agent` holds a live Gmail grant and its account (the grant's, or any recorded one) is paused. The
    scheduler and the event loop skip such a run: no task, no Google call."""
    from . import grants
    rows = grants.live(conn, agent, "gmail")
    if not rows:
        return False
    account = (rows[0]["scope"] or {}).get("account")
    if account:
        return scheduled_paused(conn, account)
    return any(scheduled_paused(conn, a) for a in status(conn))


def blocked(conn, account_id, fp):
    st = _read(conn, account_id)
    return bool(st and st.get("state") == "failed" and fp and st.get("fp") == fp)


def status(conn):
    """{account id: {"state", "since", "last", "failures", "why"}} for every account with a recorded Gmail call."""
    out = {}
    for key, value in conn.execute("SELECT key, value FROM engine_state WHERE key LIKE ?", (STATE_PREFIX + "%",)):
        try:
            v = json.loads(value)
        except (ValueError, TypeError):
            continue
        if isinstance(v, dict):
            row = {k: v.get(k) for k in ("state", "since", "last", "failures", "why")}
            row["paused"] = bool(v.get("state") == "failed" and v.get("pause", True))
            out[key[len(STATE_PREFIX):]] = row
    return out


def failed(conn, account_id):
    st = _read(conn, account_id)
    return bool(st and st.get("state") == "failed")


class Watch:
    """The transport's observer (GmailRestTransport.auth_watch) for one account; `connect` opens the guarded DB."""

    def __init__(self, connect, account_id):
        self.connect, self.account_id = connect, account_id

    def blocked(self, fp):
        with self.connect() as conn:
            return blocked(conn, self.account_id, fp)

    def failed(self, fp, why):
        with self.connect() as conn:
            return record_failure(conn, self.account_id, fp, why)

    def worked(self):
        with self.connect() as conn:
            return record_success(conn, self.account_id)


def attach(transport, connect, account_id):
    """Give a production transport its observer (a test transport without the attribute is left alone)."""
    if hasattr(transport, "auth_watch"):
        transport.auth_watch = Watch(connect, account_id)
    return transport
