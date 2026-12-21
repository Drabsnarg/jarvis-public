"""Profiles (D12; D33 part 2; 10_DOCS/FULLRUN_DESIGN.md part 2): home, 24-7 and offline-only.

A profile is fixed in code and chosen in the guarded DB (engine_state "profile"; absent or unknown
= "24-7"). It sets which services may start by themselves (only narrowing the committed registry's
autostart), the quiet-hours default, and whether anything may leave the PC. As shipped every profile
lets the registry's own autostart services start (today: the AITOOLS watcher); a profile may list a
narrower set (which services each one starts is CJ's to decide).
- home: quiet hours on.
- 24-7: availability around the clock, ordinary quiet hours and no overnight wake by default.
- offline-only: quiet hours on; nothing but loopback goes out (outbound.bounded refuses,
  every channel keeps its send queued; the wrapper refuses every non-local provider).
No profile turns on the prospecting team, a provider or the local lane. use() is CJ's only
(cj_cli or cj_gui), logged; the running core applies it at its next tick (apply()).
"""
from . import alerts, control

KEY = "profile"
REGISTRY = "registry"  # every service the committed registry marks autostart (as shipped, all three profiles)
DEFAULT = "24-7"
PROFILES = {
    "home": {"autostart": REGISTRY, "quiet_hours": True, "offline": False,
             "text": "Normal use at home: quiet hours at night, alerts and the watchdog as set up."},
    "24-7": {"autostart": REGISTRY, "quiet_hours": True, "offline": False,
             "text": "Available 24/7. Ordinary work pauses during home quiet hours; monitoring continues. Nothing wakes you overnight unless you enable a per-item critical exception."},
    "offline-only": {"autostart": REGISTRY, "quiet_hours": True, "offline": True,
                     "text": "Nothing leaves this PC: alerts, phone pushes, watchdog pings and the morning email "
                             "wait until you switch back, and only local AI may run. The outside watchdog will "
                             "report Jarvis down meanwhile."},
}


class ProfileRefused(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def current(conn):
    try:
        row = conn.execute("SELECT value FROM engine_state WHERE key = ?", (KEY,)).fetchone()
    except Exception:
        return DEFAULT
    return row[0] if row and row[0] in PROFILES else DEFAULT


def offline(conn):
    return PROFILES[current(conn)]["offline"]


def autostart_allowed(conn, name):
    """May this registry-autostart service start by itself under the active profile?"""
    allowed = PROFILES[current(conn)]["autostart"]
    return allowed == REGISTRY or name in allowed


def use(conn, log, name, actor):
    """CJ switches the profile. Returns the new name. Sets quiet hours to the profile's default."""
    if actor not in control.CJ_ACTORS:
        raise ProfileRefused("not_cj")
    if name not in PROFILES:
        raise ProfileRefused("unknown_profile")
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) ON CONFLICT(key) DO UPDATE "
                 "SET value = excluded.value, ts = excluded.ts", (KEY, name))
    log.write("setting", "jarvis", actor, code="profile", detail="name=" + name)
    alerts.set_setting(conn, log, "quiet_hours", PROFILES[name]["quiet_hours"], actor)
    return name


def listing(conn):
    cur = current(conn)
    return [{"name": n, "active": n == cur, "text": p["text"], "quiet_hours": p["quiet_hours"],
             "offline": p["offline"], "autostart": p["autostart"] if p["autostart"] == REGISTRY else list(p["autostart"])}
            for n, p in PROFILES.items()]


def apply(core):
    """At each tick: the outbound switch for the active profile, and, when the profile changed,
    its services: an autostart service it no longer lists is stopped, one it lists is started
    (refused while paused, failed or held; a team service never, team.may_start)."""
    from . import outbound, team
    name = current(core.conn)
    outbound.set_offline(PROFILES[name]["offline"])
    if name == core.profile_on:
        return
    first = core.profile_on is None
    core.profile_on = name
    if first:
        return  # core.start already started what this profile allows
    for n, node in core.sup.nodes.items():
        if not node.entry.autostart or not team.may_start(core, n):
            continue
        allowed = PROFILES[name]["autostart"] == REGISTRY or n in PROFILES[name]["autostart"]
        if allowed and node.state == "stopped":
            core.sup.start(n, "core", "profile")
        elif not allowed and node.state in ("running", "backoff"):
            core.sup.stop(n, "core", "profile", then="stopped")
