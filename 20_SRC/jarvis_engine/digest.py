"""The daily digest and the node summaries (JUA Phase 3 gate, D19/D25 #11; STEP4_DESIGN section 5).

Template-first, no AI. Everything comes from Jarvis's own records on C:: the watcher's summary
(<data root>\\watcher\\latest.json, read only), the action log, the alert, task and held-approval
tables. The text leads with the outcome, says what happened and what it means, and avoids the
jargon words (a test checks it against the GUI's list).

- facts(conn, home, ...) gathers what the digest and the summaries need.
- build(facts) -> (subject, body) for the morning email.
- node_summary(name, facts) -> one sentence per network-view node ("clicking a node gives an
  accurate summary without reading raw logs", D24 Step 4 item 5).
- digest_job(core): the registry job "digest" (daily 07:00, effects alerts): sends to CJ's own
  address only, held while live-production mode is on, and closes the INFO alerts it reported.
  Audit S4-06: the day's digest is PENDING from its slot until sent (engine_state, so it survives
  a restart). Held: tried again every HELD_RETRY_S. A failed send: again after 5, 10, 20 minutes,
  then given up for the day (MAX_TRIES sends). Never sent twice in a day. Still unsent at local
  midnight: expired (the next morning's digest covers that day too). All logged as "digest" rows.
  Audit S4B-03: the send runs on the core's digest worker (its own DB connection), never on the
  tick, with a hard deadline on the transport. The earliest time of the next try after a failure
  is part of the saved state, so the backoff holds even when the pass finishes after the tick's
  short wait (the tick then asks again in RUNNING_RETRY_S).
  Audit S4BR-01 (D31): with every outbound worker place taken the email answers "busy": nothing was
  sent, so it is NOT a failed try; the digest stays pending and is tried again in BUSY_RETRY_S. A
  timeout is logged as "dns_timeout" or "send_timeout".
"""
import datetime as dt
import json
import os

from . import alerts, approvals, control, dataroot, heartbeat, worker

MAX_PROJECT_LINES = 20
MAX_TRIES = 4          # sends per day before the digest is given up (S4-06)
RETRY_BASE_S = 300     # after a failed send: 5, 10, 20 minutes
HELD_RETRY_S = 60      # while held by live-production mode
RUNNING_RETRY_S = 60   # the pass is still running on its worker: look again in a minute
BUSY_RETRY_S = 120     # D31: no outbound worker place was free; not a failed try
_STATE_KEY = "digest:state"  # engine_state: "<local day>|<pending|held|sent|gave_up>|<failures>[|<not before>]"


def _local(ts):
    d = alerts.parse(ts) if isinstance(ts, str) else None
    if d is None:
        return "an unknown time"
    if d.tzinfo is None:
        d = d.astimezone()
    return d.astimezone().strftime("%H:%M on %a %d %b")


def read_watcher(home, allowed_base=dataroot.ALLOWED_BASE, resolver=None):
    """The watcher's latest summary, or None. Read only, through the data-root guard."""
    try:
        folder = os.path.join(dataroot.check(home, allowed_base, resolver), "watcher")
        if not os.path.isdir(folder):
            return None
        dataroot.check_entries(folder, ["latest.json"], allowed_base, resolver)
        with open(os.path.join(folder, "latest.json"), "rb") as f:
            doc = json.loads(f.read(2 * 1024 * 1024).decode("utf-8"))
        return doc if isinstance(doc, dict) else None
    except (OSError, ValueError, dataroot.DataRootRefused):
        return None


def facts(conn, reg, tree, watcher=None, now=None):
    ov = control.overview(conn, reg, tree)
    health = conn.execute("SELECT code, detail, ts FROM action_log WHERE kind = 'health' ORDER BY id DESC LIMIT 1").fetchone()
    hb_code, hb_ts = heartbeat.last(conn)
    tasks = [dict(zip(("id", "ts", "node", "title"), r)) for r in
             conn.execute("SELECT id, ts, node, title FROM task WHERE state = 'open' ORDER BY id")]
    open_alerts = alerts.listing(conn, ("open",), limit=200, oldest_first=True)
    held = approvals.held_items(conn)
    return {"overview": ov, "health": health, "heartbeat": (hb_code, hb_ts), "tasks": tasks, "held": held,
            "alerts": open_alerts, "watcher": watcher, "now": now or dt.datetime.now().astimezone()}


def _plural(n, one, many=None):
    return "%d %s" % (n, one if n == 1 else (many or one + "s"))


def _health_sentence(f):
    h = f["health"]
    if h is None:
        return "Jarvis has not checked its own health yet."
    if h[0] == "ok":
        return "Jarvis is healthy (last checked at %s)." % _local(h[2])
    return "Jarvis's last health check found a problem at %s; run the doctor to see what." % _local(h[2])


def build(f):
    """(subject, body) of the morning digest."""
    w = f["watcher"] or {}
    projects = w.get("projects") or []
    needing = [p for p in projects if p.get("needs")]
    failed = sorted(n for n, v in f["overview"]["nodes"].items() if v["failed"])
    critical = [a for a in f["alerts"] if a["level"] == "critical"]
    info = [a for a in f["alerts"] if a["level"] == "info"]
    bits = []
    bits.append(_plural(len(needing), "project needs", "projects need") + " you" if needing else "no project needs you")
    if failed or critical:
        bits.append("%s stopped" % _plural(len(failed), "helper") if failed else
                    _plural(len(critical), "urgent alert") + " is still open")
    else:
        bits.append("Jarvis is running normally" if f["health"] and f["health"][0] == "ok" else "Jarvis needs a look")
    headline = (bits[0][0].upper() + bits[0][1:]) + ", and " + bits[1] + "."
    lines = [headline, "", "Today"]  # D33 part 8: the read-only connectors, "not connected" as shipped
    lines += ["- " + x for x in (f.get("today") or ["Calendar/Email: not connected."])]
    lines += ["", "Your projects"]
    mount = (w.get("mount") or {}).get("state")
    if not w:
        lines.append("- Jarvis has no summary of your projects yet.")
    elif mount != "mounted":
        lines.append("- The AITOOLS drive was not plugged in here at the last look (%s), so nothing was read."
                     % _local(w.get("generated_at")))
    else:
        lines.append("- Jarvis looked at %s at %s without changing anything." % (_plural(len(projects), "project"),
                                                                                 _local(w.get("generated_at"))))
        for p in projects[:MAX_PROJECT_LINES]:
            if p.get("summary"):
                lines.append("- %s: %s" % (p.get("id"), p["summary"]))
    lines += ["", "What needs you"]
    if not needing and not f["tasks"] and not f["held"]:
        lines.append("- Nothing right now.")
    for p in needing:
        for item in p["needs"]:
            lines.append("- %s: %s" % (p.get("id"), item))
        extra = int(p.get("needs_total") or 0) - len(p["needs"])
        if extra > 0:
            lines.append("- %s: and %d more %s on its page." % (p.get("id"), extra, "item" if extra == 1 else "items"))
    for t in f["tasks"]:
        lines.append("- Jarvis: %s (a suggested fix is in the dashboard inbox)." % t["title"])
    if f["held"]:
        lines.append("- Jarvis: %s waiting for your OK before anything is run." % _plural(len(f["held"]), "request"))
    lines += ["", "Jarvis itself", "- " + _health_sentence(f)]
    hb_code, hb_ts = f["heartbeat"]
    if hb_code:
        lines.append("- The outside watchdog was %s at %s." % (
            "told all is well" if hb_code == "sent_ok" else "told Jarvis is paused" if hb_code == "sent_paused"
            else "not told anything, so it will warn you if this lasts" if hb_code == "withheld"
            else "not reachable", _local(hb_ts)))
    if f["overview"]["engine"] != "running":
        lines.append("- Jarvis is paused by you; nothing runs or restarts until you resume it.")
    for name in failed:
        lines.append("- %s stopped after too many restarts and stays off until you resume it." % alerts.node_name(name))
    for a in critical:
        lines.append("- Urgent alert %d is still open: %s." % (a["id"], alerts.render(a).push_title.split(": ", 1)[-1]))
    if info:
        lines += ["", "Smaller notes"]
        for a in info:
            lines.append("- %s" % alerts.render(a).push_title.split(": ", 1)[-1])
    lines += ["", "Open the dashboard for details: http://127.0.0.1:8765/"]
    subject = "[Jarvis] Morning summary: " + headline.rstrip(".")
    return subject, "\n".join(lines) + "\n"


def node_summary(name, f):
    """One plain sentence about a network-view node, from real state only."""
    n = f["overview"]["nodes"].get(name)
    if n is None:
        return ""
    if f["overview"]["engine"] != "running":
        return "Paused with the rest of Jarvis; it stays off until you resume Jarvis."
    if n["failed"]:
        return "Stopped after too many restarts; a suggested fix is in your inbox, and it stays off until you resume it."
    if n["paused"]:
        return "Paused by you; it stays off until you resume it."
    if n["held"]:
        return "Waiting for your OK: its program changed, so Jarvis will not start it."
    if n["kind"] == "job":
        s = n.get("schedule") or {}
        if not s.get("last_run"):
            return "Scheduled; it has not run yet."
        when = dt.datetime.fromtimestamp(s["last_run"]).astimezone().strftime("%H:%M on %a %d %b")
        ok = s.get("last_outcome") in ("ok", "withheld")
        return "Last ran at %s and %s (%s so far)." % (when, "it went fine" if ok else "it reported a problem",
                                                        _plural(int(s.get("runs") or 0), "run"))
    if n["state"] == "running":
        w = f.get("watcher") if name == "aitools-watcher" else None
        if w and (w.get("mount") or {}).get("state") == "mounted":
            return "Running; it last looked at %s at %s without changing anything." % (
                _plural(len(w.get("projects") or []), "project"), _local(w.get("generated_at")))
        if w:
            return "Running; the AITOOLS drive was not plugged in here at its last look."
        return "Running%s." % ("" if not n["restarts"] else " (restarted %s)" % _plural(n["restarts"], "time"))
    if n["state"] == "backoff":
        return "Stopped unexpectedly; Jarvis is about to restart it."
    return "Not running right now."


def _read_state(conn):
    """(day, state, failures, not_before): not_before is the Unix time before which no new send is
    tried (0 = none); a state saved before S4B-03 has no such field."""
    row = conn.execute("SELECT value FROM engine_state WHERE key = ?", (_STATE_KEY,)).fetchone()
    try:
        parts = row[0].split("|")
        day, state, fails = parts[:3]
        not_before = float(parts[3]) if len(parts) > 3 else 0.0
        if len(parts) > 4:
            raise ValueError
        return day, state, int(fails), not_before
    except (TypeError, ValueError, AttributeError):
        return "", "", 0, 0.0


def _write_state(conn, day, state, fails, not_before=0.0):
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE SET "
                 "value = excluded.value, ts = excluded.ts",
                 (_STATE_KEY, "%s|%s|%d|%d" % (day, state, fails, int(not_before)),
                  dt.datetime.now(dt.timezone.utc).isoformat()))


def _slot(core):
    for e in core.reg.jobs():
        if e.function == "digest" and e.daily:
            return e.daily
    return "05:30"


def digest_pass(core, conn, log):
    """One look at the day's digest on `conn` (send it if it is due), rows written with `log`."""
    wall = core.wall()
    from . import availability
    now = availability.local(conn,wall)
    today = now.date().isoformat()
    day, state, fails, not_before = _read_state(conn)
    if day != today:
        if day and state in ("pending", "held"):
            log("digest", "jarvis", "alerts", code="expired", detail="day=" + day)
            _write_state(conn, day, "expired", fails)
        if now.strftime("%H:%M") < _slot(core):
            return {"code": "ok", "detail": "not_due"}  # a retry that ran past midnight: wait for the slot
        day, state, fails, not_before = today, "pending", 0, 0.0
        _write_state(conn, day, state, fails)
    if state in ("sent", "gave_up", "expired"):
        return {"code": "ok", "detail": "already_" + state}
    if wall < not_before:  # the backoff after a failed send still runs
        return {"code": "ok", "detail": "waiting", "retry_s": max(30, min(3600, int(not_before - wall) + 1))}
    if alerts.setting(conn, "live_production"):
        if state != "held":
            log("digest", "jarvis", "alerts", code="held_live")
            _write_state(conn, day, "held", fails)
        return {"code": "ok", "detail": "held_live", "retry_s": HELD_RETRY_S}
    email = getattr(core.channels, "email", None) if getattr(core, "channels", None) is not None else None
    if email is None:
        log("digest", "jarvis", "alerts", code="no_channel")
        return {"code": "no_channel", "detail": ""}
    f = facts(conn, core.reg, core.tree, read_watcher(core.home, core.allowed_base, core.resolver))
    from . import connectors
    f["today"] = connectors.gather(conn, getattr(core, "connectors", None), f["now"].date())
    subject, body = build(f)
    outcome = email.send(subject, body)
    if outcome == alerts.BUSY:  # D31: nothing was sent; still pending, the failures unchanged
        log("digest", "jarvis", "alerts", code=alerts.BUSY)
        return {"code": "ok", "detail": "outbound_busy", "retry_s": BUSY_RETRY_S}
    outcome = outcome if outcome in alerts.DELIVERY_OUTCOMES else "failed"
    log("digest", "jarvis", "alerts", code=getattr(outcome, "why", "") or outcome)
    if outcome == "sent":
        _write_state(conn, day, "sent", fails)
        for a in f["alerts"]:
            if a["level"] == "info":
                alerts.close(conn, a["id"])
        return {"code": "ok", "detail": outcome}
    fails += 1
    if fails >= MAX_TRIES:
        _write_state(conn, day, "gave_up", fails)
        log("digest", "jarvis", "alerts", code="gave_up", count=fails)
        return {"code": "failed", "detail": outcome}
    retry = RETRY_BASE_S * 2 ** (fails - 1)
    _write_state(conn, day, "pending", fails, core.wall() + retry)
    return {"code": "failed", "detail": outcome, "retry_s": retry}


def digest_job(core):
    """The registry job "digest". S4B-03: the pass runs on the core's digest worker; a pass still
    running when the tick stops waiting is looked at again in RUNNING_RETRY_S."""
    from .channels import SEND_TIMEOUT_S
    out = worker.offload(core, getattr(core, "digest_worker", None),
                         lambda conn: digest_pass(core, conn, core.logger_for(conn)),
                         lambda: digest_pass(core, core.conn, core.log), overrun_s=2 * SEND_TIMEOUT_S)
    if out.get("detail") in ("running", "busy") or out.get("code") in ("overrun", "error"):
        out = dict(out, retry_s=RUNNING_RETRY_S)
    return out
