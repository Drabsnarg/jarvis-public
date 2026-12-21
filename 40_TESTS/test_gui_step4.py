"""Step 4 component 13: the GUI's alerts panel, acknowledge, the quiet-hours / live-production
toggles, the health tile, suggested fixes in the inbox, node summaries and the network motion
rules (STEP4_DESIGN section 10; D24 Step 4 items 3 and 5; JUA Phase 5 "each control is logged and
works from the GUI").

A real GuiServer on 127.0.0.1 and a real core on a temp data root (fixture services), as in
test_gui_runtime. The POSTs go through the same token / Host / Origin / JSON guards."""
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from runtime_support import wait_for  # noqa: E402
from test_gui_runtime import PAYLOAD, STATIC, Api  # noqa: E402
from jarvis_engine import actionlog, alerts, control, db  # noqa: E402


class Step4Api(Api):
    def rows(self, kind):
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            return [(r["kind"], r["node"], r["actor"], r["code"], r["detail"]) for r in actionlog.rows(conn, limit=2000)
                    if r["kind"] == kind]

    def raise_(self, node, code, level):
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            return actionlog.ActionLog(conn, list(self.reg.entries)).raise_alert(node, code, level)

    def test_alerts_health_and_settings_in_the_runtime_data(self):
        self.serve()
        self.start_core()
        i = self.raise_("worker", "max_restarts", "critical")
        g = self.get_json("/api/runtime")
        a = [x for x in g["alerts"] if x["id"] == i][0]
        self.assertEqual((a["level"], a["state"], a["node"]), ("critical", "open", "worker"))
        self.assertIn("What broke:", a["body"])
        self.assertEqual(a["title"], 'The helper "worker" stopped and Jarvis gave up restarting it')
        self.assertEqual(g["settings"], {"quiet_hours": True, "live_production": False, "quiet_from": "23:00",
                                         "quiet_to": "05:30",'availability':{'home_timezone':'America/New_York','quiet_from':'23:00','quiet_to':'05:30','mute':None,'critical_wake':[]}})
        self.assertIn(g["health"]["text"], ("Jarvis is healthy.", "Jarvis's last health check found a problem."))
        self.assertTrue(g["health"]["core_running"])
        self.assertEqual(g["health"]["heartbeat_text"], "No watchdog heartbeat yet.")

    def test_acknowledge_from_the_gui_is_guarded_logged_and_works(self):
        self.serve()
        i = self.raise_("worker", "max_restarts", "critical")
        self.assertEqual(self.post("/api/alerts/ack", {"id": i}, token=False)[0], 403)
        self.assertEqual(self.post("/api/alerts/ack", {"id": i}, headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.post("/api/alerts/ack", b"id=1", headers={"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.request("GET", "/api/alerts/ack")[0], 405)
        self.assertEqual(self.rows("ack"), [])  # nothing happened yet
        status, j = self.post("/api/alerts/ack", {"id": i})
        self.assertEqual((status, j["message"]), (200, "Acknowledged alert %d. Jarvis stops repeating it." % i))
        self.assertEqual(self.rows("ack"), [("ack", "worker", "cj_gui", "acked", "level=critical")])
        self.assertEqual(self.post("/api/alerts/ack", {"id": i}), (409, {"error": "That alert was already acknowledged."}))
        self.assertEqual(self.post("/api/alerts/ack", {"id": 999})[0], 404)
        for bad in ({"id": "1"}, {"id": True}, {"id": -1}, {}, []):
            with self.subTest(bad=bad):
                self.assertEqual(self.post("/api/alerts/ack", bad)[0], 400)
        g = self.get_json("/api/runtime")
        self.assertEqual([(x["id"], x["state"], x["acked_by"]) for x in g["alerts"]], [(i, "acked", "cj_gui")])

    def test_toggles_are_guarded_logged_and_work(self):
        self.serve()
        self.assertEqual(self.post("/api/alerts/settings", {"name": "live_production", "on": True}, token=False)[0], 403)
        status, j = self.post("/api/alerts/settings", {"name": "live_production", "on": True})
        self.assertEqual((status, j["message"]), (200, "Live-production mode is now on."))
        status, j = self.post("/api/alerts/settings", {"name": "quiet_hours", "on": False})
        self.assertEqual(j["message"], "Quiet hours is now off.")
        for bad in ({"name": "twilio_enabled", "on": True}, {"name": "quiet_hours", "on": "yes"}, {"name": "quiet_hours"}):
            with self.subTest(bad=bad):
                self.assertEqual(self.post("/api/alerts/settings", bad)[0], 400)
        self.assertEqual(self.rows("setting"), [("setting", "jarvis", "cj_gui", "live_production", "on"),
                                                ("setting", "jarvis", "cj_gui", "quiet_hours", "off")])
        s = self.get_json("/api/runtime")["settings"]
        self.assertEqual((s["quiet_hours"], s["live_production"]), (False, True))
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            self.assertTrue(alerts.setting(conn, "live_production"))  # the engine reads the same setting

    def test_not_connected_refuses_the_new_controls(self):
        self.serve(connected=False)
        self.assertEqual(self.post("/api/alerts/ack", {"id": 1})[0], 409)
        self.assertEqual(self.post("/api/alerts/settings", {"name": "quiet_hours", "on": False})[0], 409)
        g = self.get_json("/api/runtime")
        self.assertEqual((g["alerts"], g["tasks"], g["health"]), ([], [], None))

    def test_suggested_fixes_and_node_summaries(self):
        self.serve()
        self.start_core()
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            log = actionlog.ActionLog(conn, list(self.reg.entries))
            from jarvis_engine import tasks
            tid = tasks.propose_fix(conn, log, "worker", None)
            control.set_failed(conn, "worker")
        g = self.get_json("/api/runtime")
        self.assertEqual([(t["id"], t["node"]) for t in g["tasks"]], [(tid, "worker")])
        self.assertIn("Obvious next step:", g["tasks"][0]["body"])
        n = self.nodes(g)
        self.assertTrue(n["worker"]["tabs"]["use"]["summary"].startswith("Stopped after too many restarts"))
        self.assertEqual(n["self-check"]["tabs"]["use"]["summary"][:7], "Last ra")
        self.assertTrue(n["aitools-watcher"]["tabs"]["use"]["summary"].startswith("Running"))
        self.assertNotIn(PAYLOAD, json.dumps(g["tasks"]))


class Page(unittest.TestCase):
    def setUp(self):
        self.js = (STATIC / "alerts.js").read_text(encoding="utf-8")
        self.html = (STATIC / "index.html").read_text(encoding="utf-8")

    def test_the_alerts_script_uses_text_only_and_its_own_routes(self):
        self.assertNotIn("innerHTML", self.js)
        self.assertNotIn("insertAdjacentHTML", self.js)
        self.assertEqual(sorted(set(re.findall(r'"(/api/[a-z/-]+)"', self.js))),
                         ["/api/alerts/ack", "/api/alerts/settings", "/api/runtime"])
        self.assertIn('"X-Jarvis-Token": TOKEN', self.js)
        self.assertIn('<script src="/alerts.js"></script>', self.html)
        self.assertIn('id="jarvis-box"', self.html)

    def test_the_inbox_hook(self):
        app = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertIn("if (window.JarvisInboxExtra) window.JarvisInboxExtra(det);", app)
        self.assertIn("window.JarvisInboxExtra = function (details)", self.js)


if __name__ == "__main__":
    unittest.main()
