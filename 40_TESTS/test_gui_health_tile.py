"""Audit S4-09: the dashboard's health tile is green ONLY when Jarvis's core is running now AND the
newest health check is fresh (at most 15 minutes old, not in the future) AND it passed. Otherwise
it is amber or red with a plain sentence ("Jarvis isn't running.", "Last check 2 hours ago.").
The last successful check is kept as a separate, historical fact. Data from a real guarded DB."""
import datetime as dt
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import config_dict, temp_home  # noqa: E402
from runtime_support import FixtureCode  # noqa: E402
from jarvis_engine import config, control, db  # noqa: E402
from jarvis_gui.runtime import RuntimeView  # noqa: E402

JS = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_gui" / "static" / "alerts.js"


def ago(**kw):
    return (dt.datetime.now(dt.timezone.utc) - dt.timedelta(**kw)).isoformat(timespec="seconds")


class Tile(unittest.TestCase):
    def setUp(self):
        self.fx = FixtureCode()
        self.addCleanup(self.fx.__exit__)
        self._h = temp_home()
        self.base, self.home, self.vols = self._h.__enter__()
        self.addCleanup(self._h.__exit__, None, None, None)
        self.conn = db.Store(self.home, self.base, self.vols).open()
        self.addCleanup(self.conn.close)
        self.view = RuntimeView(self.home, self.base, self.vols, self.fx.load(), config.load(config_dict()))

    def row(self, kind, code, ts, node="self-check"):
        self.conn.execute("INSERT INTO action_log (ts, kind, node, actor, code) VALUES (?, ?, ?, 'scheduler', ?)",
                          (ts, kind, node, code))

    def tile(self):
        return self.view.graph()["health"]

    def test_the_audit_case_a_stopped_core_is_not_green(self):
        """codex_s4_ui_probe.py: OK row and sent_ok heartbeat, but no core."""
        self.row("health", "ok", ago(minutes=1))
        self.row("heartbeat", "sent_ok", ago(minutes=1), node="jarvis")
        h = self.tile()
        self.assertNotEqual(h["status"], "green")
        self.assertEqual(h["status"], "red")
        self.assertFalse(h["ok"])
        self.assertTrue(h["text"].startswith("Jarvis isn't running."), h["text"])
        self.assertTrue(h["last_ok_at"], "the last good check is kept separately")

    def test_a_stale_row_with_a_running_core_is_amber(self):
        control.write_core_tick(self.conn)
        self.row("health", "ok", ago(hours=2))
        h = self.tile()
        self.assertEqual(h["status"], "amber")
        self.assertIn("Last check 2 hours ago.", h["text"])

    def test_a_future_or_bad_row_is_amber(self):
        control.write_core_tick(self.conn)
        self.row("health", "ok", (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=1)).isoformat())
        self.assertEqual(self.tile()["status"], "amber")
        self.row("health", "ok", "not-a-time")
        self.assertEqual(self.tile()["status"], "amber")

    def test_a_failed_check_is_red_and_a_fresh_ok_with_a_live_core_is_green(self):
        control.write_core_tick(self.conn)
        self.row("health", "degraded", ago(minutes=1))
        self.assertEqual(self.tile()["status"], "red")
        self.row("health", "ok", ago(minutes=1))
        h = self.tile()
        self.assertEqual((h["status"], h["ok"]), ("green", True))
        self.assertEqual(h["text"], "Jarvis is healthy.")

    def test_no_check_yet(self):
        control.write_core_tick(self.conn)
        h = self.tile()
        self.assertEqual(h["status"], "amber")
        self.assertIn("No health check yet", h["text"])

    def test_the_page_colours_the_tile_from_the_status_only(self):
        js = JS.read_text(encoding="utf-8")
        body = js[js.index("function healthTile"):js.index("function settingsRow")]
        self.assertIn('h.status === "green"', body)
        self.assertNotRegex(body, re.compile(r"h\.ok\s*&&"))


if __name__ == "__main__":
    unittest.main()
