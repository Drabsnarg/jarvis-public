"""The local model lane's on/off switch (D34; D33 part 3B). The only control on local models, by
CJ's choice: no cap, no cool-down, no concurrency limit. Stored in the guarded DB (engine_state
"local:switch", absent = off; Jarvis never edits its config, D23). Only CJ flips it (cj_cli or
cj_gui), logged as a "setting local" row. The global pause still blocks local calls (wrapper).
"""
from . import control

KEY = "local:switch"


def on(conn):
    """Is the local lane switched on? Unreadable counts as off (fail closed)."""
    try:
        row = conn.execute("SELECT value FROM engine_state WHERE key = ?", (KEY,)).fetchone()
    except Exception:
        return False
    return bool(row) and row[0] == "on"


def switch(conn, log, want_on, actor):
    if actor not in control.CJ_ACTORS:
        raise control.ControlRefused("not_cj")
    if not isinstance(want_on, bool):
        raise ValueError("on must be true or false")
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) ON CONFLICT(key) DO UPDATE "
                 "SET value = excluded.value, ts = excluded.ts", (KEY, "on" if want_on else "off"))
    log.write("setting", "jarvis", actor, code="local", detail="on" if want_on else "off")
    return want_on
