"""The pause / kill switch, engine side (D15, D21): it persists in the DB, so it survives a restart,
and while it is on every model call is refused before anything else happens.

States: "running", "paused", "killed". Both "paused" and "killed" block calls. If the state cannot
be read, the engine counts as paused (fail closed). The GUI control for it is Step 3; who may resume
is still open (D21 "still open").

Admission (audit S2-2): the wrapper checks the switch when a call starts, and caps.reserve reads the
stored state again inside the same transaction that reserves each attempt, every fallback attempt
included. A pause persisted at any moment before an attempt's reservation blocks that attempt and
every later one. An attempt already reserved and sent is NOT cancelled: it runs to its end (one
attempt, no retry), and nothing after it starts.
"""
import datetime as dt

STATES = ("running", "paused", "killed")
KEY = "pause"


def stored_state(conn):
    """The state stored in the DB behind `conn`; "paused" if it is not a known state. Read errors
    propagate, so callers fail closed."""
    row = conn.execute("SELECT value FROM engine_state WHERE key = ?", (KEY,)).fetchone()
    if row is None:
        return "running"
    return row[0] if row[0] in STATES else "paused"


class PauseSwitch:
    def __init__(self, store):
        self.store = store

    def _write(self, state):
        if state not in STATES:
            raise ValueError("unknown pause state")
        with self.store.connect() as c:
            c.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, ?) "
                      "ON CONFLICT(key) DO UPDATE SET value = excluded.value, ts = excluded.ts",
                      (KEY, state, dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")))

    def state(self):
        """The stored state; "paused" if it cannot be read or is not a known state."""
        try:
            with self.store.connect() as c:
                return stored_state(c)
        except Exception:
            return "paused"

    def paused(self):
        return self.state() != "running"

    def pause(self):
        self._write("paused")

    def kill(self):
        self._write("killed")

    def resume(self):
        self._write("running")
