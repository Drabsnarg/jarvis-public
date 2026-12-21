"""The heartbeat job (D14, D21 grant a and case 4; STEP4_DESIGN section 4).

Registry job "heartbeat", every 300 s, also while paused. It asks selfcheck.heartbeat_payload(),
which reads only the NEWEST health row: "OK" -> ping the watchdog with body OK; "PAUSED" -> the
same URL with body PAUSED (paused on purpose, not mistaken for healthy-running); nothing ->
no ping at all ("withheld"), so the outside service alerts CJ when its grace period ends.
Each run writes one action-log row (kind "heartbeat").

Audit S4B-03: the ping runs on the core's heartbeat worker (its own DB connection), never on the
tick, and the transport's whole request has a hard deadline (channels.SEND_TIMEOUT_S): a slow or
trickling watchdog is cut off and recorded as "timeout", and the tick meanwhile applies any pause.
Audit S4BR-01 (D31): a timeout is logged as "dns_timeout" or "send_timeout"; with every outbound
worker place taken the ping is not tried and the row says "busy". A ping is not queued: the next
scheduled one is the retry, and a long silence is what the outside watchdog is there to report.
"""
from . import selfcheck, worker


def heartbeat_pass(core, conn, log):
    """One heartbeat on `conn`, its row written with `log(kind, node, actor, **fields)`."""
    payload = selfcheck.heartbeat_payload(conn)
    if payload is None:
        log("heartbeat", "jarvis", "alerts", code="withheld")
        return {"code": "ok", "detail": "withheld"}
    ch = getattr(core.channels, "heartbeat", None) if getattr(core, "channels", None) is not None else None
    if ch is None:
        log("heartbeat", "jarvis", "alerts", code="no_channel")
        return {"code": "no_channel", "detail": ""}
    outcome = ch.ping(payload["status"])
    code = ("sent_" + payload["status"].lower()) if outcome == "sent" else (getattr(outcome, "why", "") or outcome)
    log("heartbeat", "jarvis", "alerts", code=code)
    return {"code": "ok" if outcome == "sent" else "failed", "detail": code}


def heartbeat_job(core):
    from .channels import SEND_TIMEOUT_S
    return worker.offload(core, getattr(core, "heartbeat_worker", None),
                          lambda conn: heartbeat_pass(core, conn, core.logger_for(conn)),
                          lambda: heartbeat_pass(core, core.conn, core.log), overrun_s=2 * SEND_TIMEOUT_S)


def last(conn):
    """(code, ts) of the newest heartbeat row, or (None, None)."""
    row = conn.execute("SELECT code, ts FROM action_log WHERE kind = 'heartbeat' ORDER BY id DESC LIMIT 1").fetchone()
    return (row[0], row[1]) if row else (None, None)
