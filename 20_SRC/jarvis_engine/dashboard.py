"""The dashboard's health beat and the core's watch over it (D37; 10_DOCS/INSTALLER_DESIGN.md section 2).

The dashboard service (jarvis_services/dashboard.py) checks itself every BEAT_EVERY_S with one
loopback request to its own /healthz and, only when that answers, writes engine_state BEAT_KEY
(the time). The supervisor already restarts a dashboard that EXITS; apply() covers one that hangs:
called by the core each tick, it ends a dashboard that has been running for more than STALE_S with
no beat for more than STALE_S. The supervisor then sees the exit and restarts it with backoff, a
WARN, and the restart limit, exactly as after a crash. Nothing else here starts or stops anything.
"""
import datetime as dt

NODE = "dashboard"
BEAT_KEY = "dashboard:beat"
BEAT_EVERY_S = 15
STALE_S = 90


def _now(wall=None):
    return dt.datetime.fromtimestamp(wall, dt.timezone.utc) if wall is not None else dt.datetime.now(dt.timezone.utc)


def beat(conn, wall=None):
    """The service's beat, written after a successful self-check."""
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE SET "
                 "value = excluded.value, ts = excluded.ts", (BEAT_KEY, _now(wall).isoformat(), _now(wall).isoformat()))


def beat_age_s(conn, wall=None):
    """Seconds since the last beat, or None if there is none (or it cannot be read)."""
    row = conn.execute("SELECT value FROM engine_state WHERE key = ?", (BEAT_KEY,)).fetchone()
    try:
        return (_now(wall) - dt.datetime.fromisoformat(row[0])).total_seconds() if row else None
    except (TypeError, ValueError):
        return None


def apply(core):
    """End a running dashboard whose beat stopped (it is restarted by the supervisor)."""
    node = core.sup.nodes.get(NODE) if getattr(core, "sup", None) is not None else None
    if node is None or node.state != "running" or node.run is None:
        return None
    up_s = core.clock() - node.since  # since: when the supervisor last set it running (its own clock)
    if up_s <= STALE_S:
        return None
    age = beat_age_s(core.conn, core.wall())
    # a beat from before this start (an earlier run's) counts as none
    if age is not None and age <= STALE_S and age <= up_s:
        return None
    core.log("stop", NODE, "core", code="dashboard_hung",
             detail="beat_age_s=%s,pid=%d" % ("none" if age is None else int(age), node.run.pid))
    if node.run.job is not None:
        node.run.job.terminate()
    else:
        node.run.proc.kill()
    return "ended"
