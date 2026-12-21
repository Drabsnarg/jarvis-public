"""Alerts (D13, D21 grant b; STEP4_DESIGN section 2): the model, the templates and the router.

- Levels: INFO goes only to the next digest; WARN goes by email; CRITICAL goes by push AND email
  and is pushed again until CJ acknowledges it (escalation). No SMS or voice: Twilio is off and
  no adapter for it exists.
- Template-first: render() fills a fixed template per alert code with what broke, when, what
  Jarvis already tried, CJ's one action and a log link. Nothing here calls a model, so alerts go
  out with every provider down.
- Only CJ's own channels: the router never names a recipient; the channels send to the configured
  address and topic only and refuse anything else (channels.py).
- Every delivery attempt is one alert_delivery row and one action-log row (kind "deliver").
- Policy (component 2): dedupe by node:code (an open alert, or one raised within dedupe_min, only
  counts up); at most max_email_per_hour / max_push_per_hour sends per rolling hour; quiet hours
  hold WARN email, live-production mode holds every non-critical alert; CRITICAL overrides both.
  A hold is recorded once when it starts, and the alert goes out when it ends.
- Escalation and acknowledgement (component 3): a CRITICAL alert that is still open is pushed
  again every escalate_min, at most max_repeats times. Audit S4-04: every channel keeps its own
  schedule. A channel not yet delivered is tried, and after a failure tried again every retry_min,
  on its own; the push repeats on ITS schedule whether or not the email has gone (a working phone
  keeps ringing while email is down). Rate limits are per channel too. CJ acknowledges from the GUI (token-protected
  route), the CLI, or the phone: each push carries an ntfy button that posts "ack <id> <token>" to
  the "<topic>-ack" topic, which the dispatcher polls (outbound only; the PC is never exposed). Each
  push gets a new random token; only SHA-256 hashes are stored; a wrong token is refused and logged.
Storage: the alert table (migration 5 adds the delivery state), times in UTC ISO 8601.
"""
import datetime as dt
import hashlib
import re
import secrets
import time
from dataclasses import dataclass

from .db import DELIVERY_OUTCOMES
from . import availability

LEVELS = ("info", "warn", "critical")
ROUTES = {"info": (), "warn": ("email",), "critical": ("push", "email")}


def routes(alert):
    """Explicit, non-escalating CJ routes; all delivery policy still applies."""
    if alert["code"] == "test_alert":
        return ("email", "push")
    if alert["code"] == "trusted_held":  # v1.1.42 (D169, plan audit r4 L2): a phone push only, fixed text, no address
        return ("push",)
    if alert["code"] == "agent_notice":
        m = re.fullmatch(r"card=[0-9]+,channels=(email|push|email,push)", alert["tried"] or "")
        return tuple(m[1].split(",")) if m else ()  # legacy/unscoped notices fail closed
    return ROUTES[alert["level"]]

_LABEL = re.compile(r"^[A-Za-z0-9_.:,=-]{0,80}$")
ALERT_KEYS = ("id", "ts", "node", "code", "level", "delivered", "key", "state", "count", "last_ts", "tried", "ack_hash",
              "acked_ts", "acked_by", "email_ts", "push_ts", "escalations", "attempts", "held")


def utc_now(wall=None):
    t = time.time() if wall is None else wall()
    return dt.datetime.fromtimestamp(t, dt.timezone.utc)


def iso(d):
    return d.isoformat(timespec="seconds")


def parse(ts):
    return dt.datetime.fromisoformat(ts) if ts else None


def _label(v):
    return v if isinstance(v, str) and _LABEL.match(v) else "invalid"


# ---------------------------------------------------------------- the command CJ runs (audit S4-08)
RUNTIME_BASE = "C:\\Jarvis"


def cli_command(cmd, base=RUNTIME_BASE):
    """A Jarvis command exactly as CJ can type it from any folder: the deployed entry point puts its
    own release's code on the path ("python -m jarvis_engine" would work only inside 20_SRC)."""
    return "python -B %s\\current\\20_SRC\\jarvis_engine\\run_jarvis.py --home %s\\home %s" % (base, base, cmd)


# ---------------------------------------------------------------- templates (plain English, no AI)
# what: what broke. tried: what Jarvis already did. action: CJ's one action.
TEMPLATES = {
    "max_restarts": {
        "title": "{name} stopped and Jarvis gave up restarting it",
        "what": "{name} kept stopping, so Jarvis stopped restarting it to avoid a loop. It is down now.",
        "tried": "{restarts_text}",
        "action": "Read the suggested fix in the Needs-you inbox, fix the cause, then resume it: {cmd_resume}"},
    "service_restarted": {
        "title": "{name} stopped unexpectedly and was restarted",
        "what": "{name} stopped without being asked to.",
        "tried": "Jarvis restarted it automatically after a short wait.",
        "action": "Nothing, unless this keeps happening; if it does, look at its Stats tab in the dashboard."},
    "health_degraded": {
        "title": "Jarvis's own health check failed",
        "what": "Jarvis's five-minute health check found a problem ({detail}).",
        "tried": "Jarvis stopped telling the outside watchdog that it is healthy, so the watchdog will warn you too "
                 "if this lasts.",
        "action": "Run: {cmd_doctor}"},
    "backup_failed": {
        "title": "Jarvis's backup did not fully work",
        "what": "Jarvis's encrypted backup copy ran into a problem ({detail}). If the detail ends in kept=<date-time>, "
                "that copy itself was finished and kept; otherwise no new copy was made.",
        "tried": "Nothing else; it tries again at the next nightly run. Earlier copies are untouched.",
        "action": "Run {cmd_backup_now} and read what it says; {cmd_doctor} shows the last good backup."},
    "test_critical": {
        "title": "TEST: urgent alert test",
        "what": "This is a TEST of an urgent alert that you asked for (test-critical). Nothing is broken.",
        "tried": "Nothing needed. It is pushed again every few minutes until you acknowledge it, like a real one.",
        "action": "Press Acknowledge on your phone, then check that {cmd_status} lists it as acknowledged."},
    "brain_forced_failed": {  # D38: a forced AI brain choice (Local / Free cloud / Claude only) did not answer
        "title": "The AI brain you chose could not answer",
        "what": "The AI brain is set to one kind only, and that kind could not answer ({detail}).",
        "tried": "Nothing else: as you chose, Jarvis did not switch to another AI.",
        "action": "Open the dashboard's Settings, AI brain: fix what it says there, or pick Auto."},
    "network_stuck": {  # D31: raised by the core while every outbound worker place stays taken
        "title": "Jarvis can't send anything right now",
        "what": "Jarvis's connections out to the internet have been stuck for {stuck_text}, so its emails, phone "
                "alerts and watchdog check-ins can't go out. {waiting_text}",
        "tried": "Jarvis keeps every waiting message and sends them in order once the connection works again. It "
                 "starts no new tries while the old ones are stuck.",
        "action": "Check that this PC is online. Nothing is lost; if it is online and this lasts, run: {cmd_doctor}"},
    "team_work_failed": {  # Step 5: a prospecting worker's job failed after every try
        "title": "{name} keeps failing its work",
        "what": "{name} could not finish its job after several tries ({detail}).",
        "tried": "Jarvis tried it again a few times, then set it aside and wrote a suggested fix. Nothing was sent "
                 "to anyone.",
        "action": "Read the suggested fix in the Needs-you inbox."},
    "agent_notice": {  # D49: an agent with the notify_cj grant asked for CJ's attention (its text stays in Jarvis)
        "title": "One of your agents left you a note",
        "what": "An agent you allowed to notify you asked you to look at something.",
        "tried": "Nothing else; its note waits for you in Jarvis.",
        "action": "Open Jarvis's Notifications to read it."},
    "trusted_held": {  # v1.1.42 (D169, plan audit r4 L2): an email to CJ's trusted list is held; never the address
        "title": "Jarvis is holding an email for 2 minutes; open Jarvis to Undo",
        "what": "Jarvis wrote an email to someone on your trusted list. It waits 2 minutes before it goes.",
        "tried": "Nothing yet: it is held, not sent.",
        "action": "To stop it, open Jarvis, Settings, Control Center, New freedoms, and press Undo."},
    "test_alert": {
        "title": "Test alert from Jarvis",
        "what": "This is a test you asked for. Nothing is broken.",
        "tried": "Nothing needed.",
        "action": "Check that this arrived, then acknowledge it."},
}
GENERIC = {
    "title": "{name}: {code}",
    "what": "{name} reported a problem ({code}).",
    "tried": "{tried_label}",
    "action": "Open the dashboard and look at {node}, or run: {cmd_status}"}


@dataclass(frozen=True)
class Message:
    subject: str
    body: str
    push_title: str
    push_body: str
    priority: int
    tags: str


def node_name(node):
    if node == "jarvis":
        return "Jarvis"
    return "The helper \"%s\"" % node


def local_text(ts):
    d = parse(ts)
    if d is None:
        return "an unknown time"
    return d.astimezone().strftime("%a %d %b %Y, %H:%M")


def _restarts_text(tried):
    """The supervisor's record stored on a max_restarts alert ("restarts=N,window_s=W"), in words.
    Without that record no number is made up (audit S4-10)."""
    facts = dict(p.split("=", 1) for p in (tried or "").split(",") if "=" in p)
    try:
        n, w = int(facts["restarts"]), int(facts["window_s"])
    except (KeyError, ValueError):
        return "Jarvis restarted it several times, waiting longer each time, then stopped trying."
    span = "%d minutes" % (w // 60) if w >= 120 else "%d seconds" % w
    return "Jarvis restarted it %d %s in the last %s, waiting longer each time, then stopped trying." % (
        n, "time" if n == 1 else "times", span)


def _stuck_text(tried):
    """(how long, how many wait) from a network_stuck alert's record ("waiting=N,stuck_s=S")."""
    facts = dict(p.split("=", 1) for p in (tried or "").split(",") if "=" in p)
    try:
        n, s = int(facts["waiting"]), int(facts["stuck_s"])
    except (KeyError, ValueError):
        return "several minutes", "Messages are waiting."
    return ("%d minutes" % max(1, s // 60),
            "%d %s waiting." % (n, "message is" if n == 1 else "messages are") if n else "No message is waiting yet.")


def render(alert, gui_url="http://127.0.0.1:8765/", detail=""):
    """The fixed-template message for one alert row (a dict with ALERT_KEYS). How many times the
    same alert was raised (its dedupe count) is said separately, never as restarts."""
    t = TEMPLATES.get(alert["code"], GENERIC)
    tries = max(1, int(alert.get("count") or 1))
    stuck_text, waiting_text = _stuck_text(alert.get("tried"))
    fields = {"name": node_name(alert["node"]), "node": alert["node"], "code": alert["code"], "tries": tries,
              "detail": detail or alert.get("tried") or "see the doctor", "tried_label": alert.get("tried") or
              "Nothing automatic for this kind of problem.", "cmd_status": cli_command("status"),
              "cmd_doctor": cli_command("doctor"), "cmd_backup_now": cli_command("backup-now"), "restarts_text": _restarts_text(alert.get("tried")), "cmd_resume": cli_command("resume --service %s" % alert["node"]),
              "stuck_text": stuck_text, "waiting_text": waiting_text}
    title = t["title"].format(**fields)
    what, tried, action = (t[k].format(**fields) for k in ("what", "tried", "action"))
    when = local_text(alert["ts"])
    if tries > 1:
        when += " (this alert was raised %d times, last at %s)" % (tries, local_text(alert.get("last_ts") or alert["ts"]))
    link = "%s (Network, then %s), or run: %s" % (gui_url, alert["node"], cli_command("status"))
    lines = ["What broke: " + what, "When: " + when, "What Jarvis tried: " + tried, "Your one action: " + action,
             "Log: " + link, "",
             "Alert %d. Acknowledge it in the dashboard's Alerts panel%s." % (
                 alert["id"], " or with the button on your phone" if alert["level"] == "critical" else "")]
    level = alert["level"].upper()
    return Message(subject="[Jarvis %s] %s" % (level, title), body="\n".join(lines) + "\n",
                   push_title="Jarvis %s: %s" % (level, title), push_body="%s %s %s" % (what, when + ".", action),
                   priority=5 if alert["level"] == "critical" else 4, tags="rotating_light" if level == "CRITICAL" else "warning")


# ---------------------------------------------------------------- storage
def get(conn, alert_id):
    r = conn.execute("SELECT %s FROM alert WHERE id = ?" % ", ".join(ALERT_KEYS), (int(alert_id),)).fetchone()
    return dict(zip(ALERT_KEYS, r)) if r else None


def listing(conn, states=("open", "acked", "closed"), limit=100, oldest_first=False):
    q = "SELECT %s FROM alert WHERE state IN (%s) ORDER BY id %s LIMIT ?" % (
        ", ".join(ALERT_KEYS), ", ".join("?" * len(states)), "ASC" if oldest_first else "DESC")
    return [dict(zip(ALERT_KEYS, r)) for r in conn.execute(q, tuple(states) + (max(1, min(int(limit), 1000)),))]


def raise_alert(conn, log, node, code, level, tried="", wall=None, dedupe_min=15):
    """Record an alert for delivery (never sends). Returns its id. `log` is the ActionLog. The same
    node:code while an alert for it is open, or within dedupe_min of the last one, only counts up."""
    if level not in LEVELS:
        raise ValueError("unknown alert level")
    node_l, code_l = log.node(node), _label(code)
    now_d = utc_now(wall)
    now = iso(now_d)
    cutoff = iso(now_d - dt.timedelta(minutes=dedupe_min))
    same = conn.execute("SELECT id, level FROM alert WHERE key = ? AND (state = 'open' OR last_ts >= ?) "
                        "ORDER BY id DESC LIMIT 1", ("%s:%s" % (node_l, code_l), cutoff)).fetchone()
    # CJ's one-off tests and scoped notices must not merge their routes/card identities.
    if code_l in ("agent_notice", "test_alert") and dedupe_min == 0:
        same = None
    if code_l == "trusted_held":  # v1.1.42 (D169): one push per held email, never merged into an earlier one
        same = None
    if same is not None and LEVELS.index(same[1]) >= LEVELS.index(level):
        conn.execute("UPDATE alert SET count = count + 1, last_ts = ? WHERE id = ?", (now, same[0]))
        log.write("alert", node, "core", code="dedupe", detail=code_l, count=same[0])
        return same[0]
    cur = conn.execute("INSERT INTO alert (ts, node, code, level, key, state, last_ts, tried) VALUES (?, ?, ?, ?, ?, 'open', ?, ?)",
                       (now, node_l, code_l, level, "%s:%s" % (node_l, code_l), now, _label(tried) if tried else ""))
    log.write("alert", node, "core", code=code_l, detail=level, count=cur.lastrowid)
    return cur.lastrowid


def _set(conn, alert_id, **cols):
    keys = sorted(cols)
    conn.execute("UPDATE alert SET %s WHERE id = ?" % ", ".join("%s = ?" % k for k in keys),
                 tuple(cols[k] for k in keys) + (alert_id,))


def close(conn, alert_id):
    """An INFO alert reported by a digest, or a WARN alert that was sent."""
    _set(conn, alert_id, state="closed")


def record(conn, log, alert, channel, outcome, wall=None, actor="alerts"):
    """One delivery attempt: an alert_delivery row and an action-log row. A timeout's cause
    (outcome.why: "dns_timeout" or "send_timeout", S4BR-01) is the delivery row's detail and the
    action-log row's code."""
    why = getattr(outcome, "why", "")
    conn.execute("INSERT INTO alert_delivery (ts, alert_id, channel, outcome, detail) VALUES (?, ?, ?, ?, ?)",
                 (iso(utc_now(wall)), alert["id"], channel, str(outcome), why))
    log.write("deliver", alert["node"], actor, code=why or outcome, detail="%s:alert=%d" % (channel, alert["id"]))


# ---------------------------------------------------------------- a stuck network (D31)
BUSY = "busy"  # a channel's answer with every outbound worker place taken (channels.BUSY): nothing was sent
STUCK_KEY = "outbound:stuck"  # engine_state while the core reports the network stuck: "<waiting>|<since>"


def waiting(conn, cfg, wall=None):
    """How many sends are queued now: each open alert's channels not yet delivered, plus a repeat
    push of an urgent one that is due."""
    d = Dispatcher(conn, None, None, cfg, wall=wall or time.time)
    n = 0
    for a in listing(conn, ("open",), limit=1000):
        n += sum(1 for c in ROUTES[a["level"]] if not a[c + "_ts"])
        n += 1 if a["push_ts"] and d.escalate_due(a) else 0
    return n


def set_network_stuck(conn, waiting_n, since):
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE SET "
                 "value = excluded.value, ts = excluded.ts", (STUCK_KEY, "%d|%s" % (int(waiting_n), since), since))


def clear_network_stuck(conn):
    conn.execute("DELETE FROM engine_state WHERE key = ?", (STUCK_KEY,))


def network_stuck(conn):
    """{"waiting": n, "since": iso time} while the core reports the network stuck, else None."""
    row = conn.execute("SELECT value FROM engine_state WHERE key = ?", (STUCK_KEY,)).fetchone()
    try:
        n, since = row[0].split("|", 1)
        return {"waiting": int(n), "since": since}
    except (TypeError, ValueError, AttributeError):
        return None


# ---------------------------------------------------------------- settings (CJ only)
SETTINGS = {"quiet_hours": "on", "live_production": "off"}  # name -> default
CJ_ACTORS = ("cj_cli", "cj_gui")


def setting(conn, name):
    row = conn.execute("SELECT value FROM engine_state WHERE key = ?", ("alerts:" + name,)).fetchone()
    return (row[0] if row and row[0] in ("on", "off") else SETTINGS[name]) == "on"


def set_setting(conn, log, name, on, actor):
    """CJ turns quiet hours or live-production mode on or off; logged as a "setting" row."""
    if actor not in CJ_ACTORS:
        raise PermissionError("not_cj")
    if name not in SETTINGS or not isinstance(on, bool):
        raise ValueError("unknown setting")
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE SET "
                 "value = excluded.value, ts = excluded.ts", ("alerts:" + name, "on" if on else "off", iso(utc_now())))
    log.write("setting", "jarvis", actor, code=name, detail="on" if on else "off")


def in_quiet_hours(cfg, when_local):
    hm = when_local.strftime("%H:%M")
    start, end = cfg.quiet_start, cfg.quiet_end
    if start == end:
        return False
    return start <= hm < end if start < end else (hm >= start or hm < end)


# ---------------------------------------------------------------- acknowledgement
ACK_ACTORS = ("cj_cli", "cj_gui", "cj_phone")
_ACK_TEXT = re.compile(r"^ack (\d{1,12}) ([A-Za-z0-9_-]{16,64})$")


def _hash(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def ack(conn, log, alert_id, actor, token=None, wall=None):
    """CJ acknowledges an alert: it stops escalating and closes. The phone must present a token
    issued with one of that alert's pushes. Returns True if acknowledged now."""
    if actor not in ACK_ACTORS:
        raise PermissionError("not_cj")
    try:
        a = get(conn, alert_id)
    except (TypeError, ValueError):
        a = None
    if a is None:
        log.write("ack", "jarvis", actor, code="refused_unknown")
        return False
    if actor == "cj_phone":
        hashes = [h for h in a["ack_hash"].split(",") if h]
        if not (isinstance(token, str) and hashes and _hash(token) in hashes):
            log.write("ack", a["node"], actor, code="refused_token", count=a["id"])
            return False
    if a["state"] != "open":
        log.write("ack", a["node"], actor, code="already_" + a["state"], count=a["id"])
        return False
    _set(conn, a["id"], state="acked", acked_ts=iso(utc_now(wall)), acked_by=actor)
    log.write("ack", a["node"], actor, code="acked", detail="level=" + a["level"], count=a["id"])
    return True


def apply_phone_acks(conn, log, push, wall=None):
    """Read new messages on the ack topic (push.poll_acks) and acknowledge what they name."""
    poll = getattr(push, "poll_acks", None)
    if poll is None:
        return 0
    row = conn.execute("SELECT value FROM engine_state WHERE key = 'alerts:ack_since'").fetchone()
    try:
        msgs, since = poll(row[0] if row else None)
    except Exception:  # an unreachable ntfy server: try again next pass
        return 0
    n = 0
    for m in msgs:
        hit = _ACK_TEXT.match(str(m.get("message", "")).strip())
        if hit is None:
            log.write("ack", "jarvis", "cj_phone", code="refused_format")
            continue
        n += ack(conn, log, int(hit.group(1)), "cj_phone", hit.group(2), wall)
    if since and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", str(since)):
        conn.execute("INSERT INTO engine_state (key, value, ts) VALUES ('alerts:ack_since', ?, ?) ON CONFLICT(key) "
                     "DO UPDATE SET value = excluded.value, ts = excluded.ts", (str(since), iso(utc_now(wall))))
    return n


# ---------------------------------------------------------------- the router
class Dispatcher:
    """One dispatch pass over open alerts: each due channel of each alert's level is sent once.
    `channels` has .email and .push (channels.py objects, fakes in tests) or None for either.

    Audit S4-02: `is_paused()` (the durable effective pause, read from the DB) is asked again right
    before EVERY outbound call: the phone-acknowledgement poll and each email and push. Once it
    says paused, the rest of the pass is not sent and one "deliver stopped_paused" row is logged.
    A pass also stops after cfg.max_sends_per_pass sends or cfg.dispatch_budget_s seconds
    ("stopped_batch" / "stopped_time"); what is left goes in the next pass.

    D31: a channel that answers "busy" (every outbound worker place taken) sent nothing, so its
    alert stays exactly as it was (no delivery row, no attempt, its due and repeat schedule and its
    phone tokens unchanged) and the pass stops ("stopped_busy", logged once while it lasts). The
    open alerts are the queue: the next passes send them, oldest first."""

    def __init__(self, conn, log, channels, cfg, wall=time.time, is_paused=None, clock=time.monotonic):
        self.conn, self.log, self.channels, self.cfg, self.wall = conn, log, channels, cfg, wall
        self.is_paused, self.clock = is_paused, clock
        self.started, self.sends, self.stopped = clock(), 0, ""

    def may_send(self):
        """True if the next outbound call may start now; else records why the pass stops."""
        if self.stopped:
            return False
        why = ""
        if self.is_paused is not None and self.is_paused():
            why = "paused"
        elif self.sends >= self.cfg.max_sends_per_pass:
            why = "batch"
        elif self.clock() - self.started >= self.cfg.dispatch_budget_s:
            why = "time"
        if why:
            self.stop(why)
            return False
        return True

    def stop(self, why):
        self.stopped = why
        if why == BUSY:  # D31: once while it lasts, not at every pass
            last = self.conn.execute("SELECT code FROM action_log WHERE kind = 'deliver' ORDER BY id DESC LIMIT 1").fetchone()
            if last and last[0] == "stopped_busy":
                return
        self.log.write("deliver", "jarvis", "alerts", code="stopped_" + why, count=self.sends)

    def channel(self, name):
        return getattr(self.channels, name, None) if self.channels is not None else None

    def due(self, alert):
        """The channels this alert still needs now: its level's route minus what was already sent,
        and minus a channel whose last failure is younger than retry_min (S4-04)."""
        sent = {"email": alert["email_ts"], "push": alert["push_ts"]}
        return [c for c in routes(alert) if not sent[c] and self.retry_due(alert, c)]

    def retry_due(self, alert, channel):
        """True unless this channel's last attempt for this alert failed less than retry_min ago."""
        row = self.conn.execute("SELECT ts, outcome FROM alert_delivery WHERE alert_id = ? AND channel = ? AND outcome "
                                "NOT LIKE 'held_%' ORDER BY id DESC LIMIT 1", (alert["id"], channel)).fetchone()
        if row is None or row[1] == "sent":
            return True
        last = parse(row[0])
        return last is None or utc_now(self.wall) - last >= dt.timedelta(minutes=self.cfg.retry_min)

    def hold_reason(self, alert, channel):
        """Why this send must wait now, or "" (component 2's policy)."""
        if availability.muted(self.conn,alert['level'],self.wall()):
            return 'held_muted'
        if alert["level"] != "critical":
            if setting(self.conn, "live_production"):
                return "held_live"
        local = availability.local(self.conn,self.wall())
        quiet = availability.quiet(self.conn,self.wall()) if availability._get(self.conn,'availability') else in_quiet_hours(self.cfg,local)
        if setting(self.conn,'quiet_hours') and quiet and not (alert['level']=='critical' and availability.critical_wake(self.conn,alert['node'])):
            return 'held_quiet'
        # Per-pass/time bounds and duplicate suppression retain pending state. An old hourly
        # quota must never hide a changed or important event for the rest of the hour.
        return ''

    def send(self, alert, channel):
        held = self.hold_reason(alert, channel)
        if held:
            if alert["held"] != held + ":" + channel:  # recorded once when the hold starts
                record(self.conn, self.log, alert, channel, held, self.wall)
                _set(self.conn, alert["id"], held=held + ":" + channel)
                alert["held"] = held + ":" + channel
            return held
        ch = self.channel(channel)
        if ch is None:
            outcome = "no_channel"
        elif not self.may_send():
            return "stopped"
        else:
            self.sends += 1
            msg = render(alert, self.cfg.gui_url)
            tokens = alert["ack_hash"]
            if channel == "email":
                outcome = ch.send(msg.subject, msg.body)
            else:
                outcome = ch.send(msg.push_title, msg.push_body, msg.priority, msg.tags,
                                  ack=self.ack_action(alert))
            if outcome == BUSY:  # D31: nothing was sent; the alert stays exactly as it was, queued
                if alert["ack_hash"] != tokens:
                    _set(self.conn, alert["id"], ack_hash=tokens)
                    alert["ack_hash"] = tokens
                self.sends -= 1
                self.stop(BUSY)
                return "stopped"
        if outcome not in DELIVERY_OUTCOMES:
            outcome = "failed"  # a channel answer outside the fixed list is never stored as such
        record(self.conn, self.log, alert, channel, outcome, self.wall)
        now = iso(utc_now(self.wall))
        cols = {"attempts": alert["attempts"] + 1, "held": ""}
        if outcome == "sent":
            cols.update({channel + "_ts": now, "delivered": 1})
        _set(self.conn, alert["id"], **cols)
        alert.update(cols)
        return outcome

    def ack_action(self, alert):
        """A fresh token for this push's phone button; its hash is added to the alert."""
        if alert["level"] != "critical":
            return None
        token = secrets.token_urlsafe(24)
        hashes = [h for h in (alert["ack_hash"] or "").split(",") if h] + [_hash(token)]
        _set(self.conn, alert["id"], ack_hash=",".join(hashes[-(self.cfg.max_repeats + 2):]))
        alert["ack_hash"] = ",".join(hashes)
        return {"id": alert["id"], "token": token}

    def aggregate_warnings(self,rows):
        """One bounded email represents at most twenty pending ordinary events; each keeps its log."""
        pending=[a for a in rows if a['level']=='warn' and 'email' in self.due(a) and not self.hold_reason(a,'email')][:20]
        if len(pending)<4 or self.channel('email') is None or not self.may_send():return set(),''
        titles=[render(a,self.cfg.gui_url).subject for a in pending]
        self.sends+=1
        outcome=self.channel('email').send('[Jarvis] %d warnings need attention'%len(pending),
            '\n'.join(titles)+'\nOpen Jarvis Notifications for explanations, history and actions.\n'+self.cfg.gui_url)
        if outcome==BUSY:
            self.sends-=1;self.stop(BUSY);return set(),'stopped'
        if outcome not in DELIVERY_OUTCOMES:outcome='failed'
        now=iso(utc_now(self.wall))
        for a in pending:
            record(self.conn,self.log,a,'email',outcome,self.wall)
            cols=dict(attempts=a['attempts']+1,held='')
            if outcome=='sent':cols.update(email_ts=now,delivered=1)
            _set(self.conn,a['id'],**cols);a.update(cols)
        return {a['id'] for a in pending},outcome

    def escalate_due(self, alert):
        """The push's own repeat schedule: escalate_min after its last successful push, and after a
        failed repeat, again retry_min later (never waiting on the email channel)."""
        if alert["level"] != "critical" or not alert["push_ts"] or alert["escalations"] >= self.cfg.max_repeats:
            return False
        if utc_now(self.wall) - parse(alert["push_ts"]) < dt.timedelta(minutes=self.cfg.escalate_min):
            return False
        return self.retry_due(alert, "push")

    def escalate(self, alert):
        outcome = self.send(alert, "push")
        if outcome == "sent":
            n = alert["escalations"] + 1
            _set(self.conn, alert["id"], escalations=n)
            alert["escalations"] = n
            self.log.write("escalate", alert["node"], "alerts", code="push_again", detail="repeat=%d" % n,
                           count=alert["id"])
        return outcome

    def run(self):
        """Returns {"sent": n, "failed": n, "held": n, "stopped": "" | "paused" | "batch" | "time"}."""
        out = {"sent": 0, "failed": 0, "held": 0, "stopped": ""}
        self.started, self.sends, self.stopped = self.clock(), 0, ""  # each pass has its own bounds
        if self.channel("push") is not None and self.may_send():
            apply_phone_acks(self.conn, self.log, self.channel("push"), self.wall)
        rows=listing(self.conn, ("open",), limit=1000, oldest_first=True)
        grouped,outcome=self.aggregate_warnings(rows)
        if grouped:out['sent' if outcome=='sent' else 'failed']+=len(grouped)
        for alert in rows:
            if self.stopped:
                break
            todo = [(c, self.send) for c in self.due(alert) if not (alert['id'] in grouped and c=='email')]
            if alert["push_ts"] and self.escalate_due(alert):  # independent of the email (S4-04)
                todo.append(("push", lambda a, c: self.escalate(a)))
            for channel, fn in todo:
                outcome = fn(alert, channel)
                if outcome == "stopped":
                    break
                out["sent" if outcome == "sent" else "held" if outcome.startswith("held_") else "failed"] += 1
            if alert["level"] != "critical" and routes(alert) and all(alert[c + "_ts"] for c in routes(alert)):
                _set(self.conn, alert["id"], state="closed")
        out["stopped"] = self.stopped
        return out


def path_ready(channels, conn):
    """The self-check's alert-path part (STEP4_DESIGN section 4): email, push and heartbeat wired,
    their secrets present, and the last three email attempts not all failed."""
    if channels is None:
        return False
    for name in ("email", "push", "heartbeat"):
        ch = getattr(channels, name, None)
        if ch is None or not ch.ready():
            return False
    last = [r[0] for r in conn.execute("SELECT outcome FROM alert_delivery WHERE channel = 'email' AND outcome NOT LIKE "
                                       "'held_%' ORDER BY id DESC LIMIT 3")]
    return not (len(last) == 3 and all(o != "sent" for o in last))


def dispatch_pass(core, conn):
    """One Dispatcher pass on `conn` (the worker's own connection), with the durable effective
    pause of the dispatch job re-read before every outbound call (S4-02)."""
    from . import actionlog, control
    names = [e.name for e in core.reg.jobs() if e.function == "alert_dispatch"] or ["alert-dispatch"]
    ancestors = core.ancestors(names[0]) if names[0] in core.reg.entries else []
    return Dispatcher(conn, actionlog.ActionLog(conn, core.tree.nodes()), core.channels, core.cfg.alerts,
                      wall=core.wall, is_paused=lambda: getattr(getattr(core,'dispatch_worker',None),'stopping',lambda:False)() or control.paused(conn, names[0], ancestors)).run()


def _summary(res, note=""):
    detail = "sent=%(sent)d,failed=%(failed)d,held=%(held)d" % res + (",stopped=" + res["stopped"] if res["stopped"] else "")
    return {"code": "ok" if not res["failed"] and not note else "partial", "detail": detail + note}


def dispatch_job(core):
    """The registry job "alert-dispatch" (effects "alerts"; never runs while paused). The pass runs
    on the core's dispatch worker (S4-02): the tick waits for it at most core.dispatch_wait_s; a
    pass still running at the next slot is reported "busy" (or "overrun" when it has run longer
    than the budget plus two send timeouts) and no second pass starts."""
    if getattr(core, "channels", None) is None:
        return {"code": "no_channels", "detail": "alert_path_not_wired"}
    w = getattr(core, "dispatch_worker", None)
    if w is None:  # no worker (a context built by hand): one pass on this thread
        return _summary(dispatch_pass(core, core.conn))
    if w.busy() and not w.wait(core.dispatch_wait_s):
        from .channels import SEND_TIMEOUT_S
        s = w.running_for()
        if s > core.cfg.alerts.dispatch_budget_s + 2 * SEND_TIMEOUT_S:
            return {"code": "overrun", "detail": "running_s=%d" % s}
        return {"code": "ok", "detail": "busy"}
    note = ",previous_error=" + w.error if (core.dispatch_unreported and w.error) else ""
    core.dispatch_unreported = False
    if not w.submit(lambda conn: dispatch_pass(core, conn)):  # SP-02-R1: nothing runs, so nothing is "running"
        return {"code": "error", "detail": "submit_" + (w.refused or "refused") + note}
    if not w.wait(core.dispatch_wait_s):
        core.dispatch_unreported = True
        return {"code": "ok" if not note else "partial", "detail": "running" + note}
    if w.error:
        return {"code": "error", "detail": w.error}
    return _summary(w.result, note)
