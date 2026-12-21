"""The doctor report (D12; D33 part 2): one plain-English page about Jarvis, for `jarvis doctor
--report` and the dashboard's Doctor tile. Read-only: labels and numbers from the guarded DB, the
registry and the config; no secret is read (presence flags only, and only when the caller passes
them). Every line says what is so and what it means, outcome first (D25 #11).
"""
import datetime as dt

from . import alerts, approval_queue, backup, control, heartbeat, local, profiles, tasks, team

SECTIONS = ("Version", "AITOOLS drive", "Services", "Health", "Watchdog", "Backup", "Approvals", "Memory and skills",
            "Profile", "AI services", "Needs you")


def _ago(ts, now=None):
    try:
        d = dt.datetime.fromisoformat(ts)
    except (TypeError, ValueError):
        return "at an unknown time"
    d = d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
    s = int(((now or dt.datetime.now(dt.timezone.utc)) - d).total_seconds())
    if s < 0:
        return "with a time in the future (the clock may have moved)"
    for unit, size in (("day", 86400), ("hour", 3600), ("minute", 60)):
        if s >= size:
            n = s // size
            return "%d %s%s ago" % (n, unit, "" if n == 1 else "s")
    return "less than a minute ago"


def _table(conn, name):
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)).fetchone() is not None


def build(conn, reg, tree, cfg, where=None, now=None, extra=None):
    """[(section, sentence)] in SECTIONS order. `where`: where the code runs (a release tag or the
    development folder); `extra`: more (section, sentence) pairs from the caller (for example the
    logon task's state, which only the CLI reads)."""
    out = []

    def say(section, text):
        out.append((section, text))

    say("Version", "Jarvis runs from %s." % (where or "the development folder (not a deployed release)"))
    watch = conn.execute("SELECT code, detail, ts FROM action_log WHERE kind = 'watch' ORDER BY id DESC LIMIT 1").fetchone()
    if watch is None:
        say("AITOOLS drive", "Jarvis has not looked for the AITOOLS drive yet.")
    elif watch[0] == "mounted":
        say("AITOOLS drive", "The AITOOLS drive was found as %s: (seen %s)." % (watch[1].replace("letter=", ""),
                                                                              _ago(watch[2], now)))
    else:
        say("AITOOLS drive", "The AITOOLS drive was not found here (seen %s)." % _ago(watch[2], now))
    ov = control.overview(conn, reg, tree)
    alive = ov["core"]["alive"]
    running = sorted(n for n, x in ov["nodes"].items() if x["kind"] == "service" and x["state"] == "running")
    stopped = sorted(n for n, x in ov["nodes"].items() if x["kind"] == "service" and x["state"] != "running")
    say("Services", ("Jarvis is %s. Running: %s. Not running: %s." % (
        "paused" if ov["engine"] != "running" else "on", ", ".join(running) or "none", ", ".join(stopped) or "none"))
        if alive else "Jarvis's main loop is not running, so no helper is running.")
    h = conn.execute("SELECT code, ts FROM action_log WHERE kind = 'health' ORDER BY id DESC LIMIT 1").fetchone()
    say("Health", "No health check has run yet." if h is None else (
        "The last health check passed (%s)." % _ago(h[1], now) if h[0] == "ok"
        else "The last health check found a problem (%s)." % _ago(h[1], now)))
    hb, hb_ts = heartbeat.last(conn)
    say("Watchdog", "No watchdog check-in yet." if hb is None else {
        "sent_ok": "The outside watchdog was last told all is well (%s).",
        "sent_paused": "The outside watchdog was last told Jarvis is paused (%s).",
        "withheld": "The outside watchdog was last told nothing because a health check failed (%s)."}.get(
        hb, "The last watchdog check-in did not go out (%s).") % _ago(hb_ts, now))
    good, attempt = backup.last(conn)
    say("Backup", ("The last good encrypted backup was made %s." % _ago(good[0], now)) if good
        else "No encrypted backup has been made yet.")
    if attempt is not None and attempt[1] in ("failed", "partial"):
        say("Backup", "The last backup attempt did not fully work (%s)." % _ago(attempt[0], now))
    q = approval_queue.counts(conn, "outreach_draft")
    ideas = approval_queue.counts(conn, "research_idea")
    say("Approvals", "%d website sample%s waiting for your review; %d approved, %d rejected, %d set aside; %d waiting "
        "for an AI service. The website team is switched %s. Nothing is ever sent to anyone." % (
            q["ready_for_review"], " is" if q["ready_for_review"] == 1 else "s are", q["approved"], q["rejected"],
            q["held"], q["waiting_for_ai"], "on" if team.enabled(conn) else "off"))
    mem = conn.execute("SELECT COUNT(*) FROM memory_staging WHERE state = 'staged'").fetchone()[0] \
        if _table(conn, "memory_staging") else None
    sk = conn.execute("SELECT COUNT(*) FROM skill WHERE state = 'quarantined'").fetchone()[0] \
        if _table(conn, "skill") else None
    say("Memory and skills", "%s; %s." % (
        "memory: not set up yet" if mem is None else "%d imported memory item(s) wait for your OK" % mem,
        "skills: not set up yet" if sk is None else "%d imported skill(s) wait in quarantine for your review" % sk))
    p = profiles.current(conn)
    say("Profile", "Profile \"%s\": %s" % (p, profiles.PROFILES[p]["text"]))
    cloud = [pid for pid, pc in cfg.providers.items() if pc.kind in ("free_cloud", "claude", "codex")]
    from . import subscription_lanes  # v1.1.23 (D121): a subscription lane is on only while CJ's cap is above 0
    on = [pid for pid in cloud if cfg.providers[pid].enabled and
          (cfg.providers[pid].kind == "free_cloud" or subscription_lanes.cap(conn, pid) > 0)]
    loc = [pid for pid, pc in cfg.providers.items() if pc.kind == "local" and pc.enabled]
    say("AI services", "Online AI services: %s. Local AI: %s." % (
        ("on: " + ", ".join(on)) if on else "all switched off",
        "not set up" if not loc else ("switched on (%s, on this PC only)" % ", ".join(loc) if local.on(conn)
                                      else "switched off (jarvis local on turns it on)")))
    crit = [a for a in alerts.listing(conn, ("open",), limit=500) if a["level"] == "critical"]
    fixes = tasks.open_tasks(conn)
    failed = sorted(n for n, x in ov["nodes"].items() if x["failed"])
    needs = []
    if crit:
        needs.append("%d urgent alert(s) to acknowledge" % len(crit))
    if failed:
        needs.append("%s stopped after too many restarts" % ", ".join(failed))
    if fixes:
        needs.append("%d suggested fix(es) to read" % len(fixes))
    if ov["held_total"]:
        needs.append("%d start(s) held for your OK" % ov["held_total"])
    if q["ready_for_review"]:
        needs.append("%d website sample(s) to review" % q["ready_for_review"])
    if ideas["ready_for_review"]:
        needs.append("%d research idea(s) to review" % ideas["ready_for_review"])
    if mem:
        needs.append("%d memory item(s) to review" % mem)
    if sk:
        needs.append("%d skill(s) to review" % sk)
    say("Needs you", ("Waiting on you: " + "; ".join(needs) + ".") if needs else "Nothing is waiting on you.")
    for section, text in extra or ():
        say(section, text)
    order = {s: i for i, s in enumerate(SECTIONS)}
    return sorted(out, key=lambda x: order.get(x[0], len(SECTIONS)))


def text(lines):
    return "\n".join("%s: %s" % (s, t) for s, t in lines)
