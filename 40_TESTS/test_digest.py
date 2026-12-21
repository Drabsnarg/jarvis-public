"""Step 4 component 7: the digest, node summaries and the watcher's mount check
(STEP4_DESIGN section 5; D24 Step 4 items 1 and 5). Temp data roots, fake channels, fake clocks."""
import datetime as dt
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import fake_channels  # noqa: E402
from engine_support import AITOOLS_VOL  # noqa: E402
from runtime_support import FakeClock  # noqa: E402
from test_heartbeat import job_dict  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from jarvis_engine import alerts, control, core, digest  # noqa: E402
from jarvis_gui import plain  # noqa: E402
from jarvis_services import aitools_watcher  # noqa: E402

WATCHER = {"format": 2, "generated_at": "2026-10-19T06:50:00-04:00", "mount": {"state": "mounted", "detail": "T"},
           "projects": [{"id": "ALPHA", "summary": "Shipped the new page.", "needs": ["Pick a name.", "Read the plan."],
                         "needs_total": 3},
                        {"id": "BETA", "summary": "Nothing new.", "needs": [], "needs_total": 0}]}


def jargon(text):
    return [w for w, rx in plain._BANNED_RX if rx.search(text)]


class Digest(CoreCase):
    def services_dict(self):
        return {"svc": self.fx.service("sleeper"), "crash": self.fx.service("crasher", args=["--after", "0.05"],
                                                                          max_restarts=0, autostart=False)}

    def setUp(self):
        super().setUp()
        self.reg = self.fx.load(self.services_dict(), jobs={n: job_dict(n) for n in ("self-check", "digest")},
                                job_functions=tuple(core.JOB_FUNCTIONS))
        self.wall = FakeClock(dt.datetime(2026, 10, 19, 5, 29).timestamp())
        self.ch = fake_channels()

    def write_watcher(self, doc=WATCHER):
        os.makedirs(os.path.join(self.home, "watcher"), exist_ok=True)
        Path(self.home, "watcher", "latest.json").write_text(json.dumps(doc), encoding="utf-8")

    def test_the_morning_email(self):
        c = self.new_core(wall=self.wall, channels=self.ch)
        self.running(c)
        self.write_watcher()
        c.tick()  # 06:59: the self-check runs; the digest is not due yet
        self.assertEqual(self.ch.email.sent, [])
        info = c.alog.raise_alert("svc", "test_alert", "info")
        self.wall.advance(60)
        self.clock.advance(1)
        c.tick()  # 07:00
        self.assertEqual(len(self.ch.email.sent), 1)
        m = self.ch.email.sent[0]
        self.assertIsNone(m["to"])  # CJ's own address only: the channel fills it in
        body = m["body"]
        self.assertTrue(body.startswith("1 project needs you, and Jarvis is running normally."), body)
        for part in ("- ALPHA: Pick a name.", "- ALPHA: and 1 more item on its page.", "- ALPHA: Shipped the new page.",
                     "Jarvis looked at 2 projects", "Jarvis is healthy", "Smaller notes", "http://127.0.0.1:8765/"):
            self.assertIn(part, body)
        self.assertEqual(jargon(m["subject"] + body), [])
        self.assertEqual(alerts.get(c.conn, info)["state"], "closed")  # reported once
        self.assertIn(("digest", "sent"), [(r["kind"], r["code"]) for r in c.recorded if r["kind"] == "digest"])

    def test_live_production_holds_it_and_paused_skips_it(self):
        c = self.new_core(wall=self.wall, channels=self.ch)
        c.tick()  # 06:59: the digest is scheduled for 07:00
        alerts.set_setting(c.conn, c.alog, "live_production", True, "cj_gui")
        self.wall.advance(60)
        c.tick()
        self.assertEqual(self.ch.email.sent, [])
        self.assertIn(("digest", "held_live"), [(r["kind"], r["code"]) for r in c.recorded])
        alerts.set_setting(c.conn, c.alog, "live_production", False, "cj_gui")
        with self.cj() as conn:
            control.pause(conn, "all", "cj_cli", c.names)
        self.wall.advance(86400)
        c.tick()
        self.assertEqual(self.ch.email.sent, [])  # grant (b) stops while paused
        self.assertIn(("job_skip", "paused"), [(r["kind"], r["code"]) for r in c.recorded if r["node"] == "digest"])

    def test_bad_news_comes_first(self):
        c = self.new_core(wall=self.wall, channels=self.ch)
        self.write_watcher(dict(WATCHER, mount={"state": "not_mounted_here", "detail": ""}, projects=[]))
        with self.cj() as conn:
            control.set_failed(conn, "crash")
        f = digest.facts(c.conn, c.reg, c.tree, digest.read_watcher(self.home, self.base, self.vols))
        subject, body = digest.build(f)
        self.assertTrue(body.startswith("No project needs you, and 1 helper stopped."), body)
        self.assertIn("was not plugged in here", body)
        self.assertIn('The helper "crash" stopped after too many restarts', body)
        self.assertEqual(jargon(subject + body), [])


class AlertWording(unittest.TestCase):
    def test_every_alert_template_avoids_jargon(self):
        for code in list(alerts.TEMPLATES) + ["some_new_code"]:
            for level in alerts.LEVELS:
                a = {"id": 3, "ts": "2026-10-19T12:00:00+00:00", "node": "aitools-watcher", "code": code, "level": level,
                     "count": 2, "last_ts": "2026-10-19T12:05:00+00:00", "tried": ""}
                m = alerts.render(a)
                with self.subTest(code=code, level=level):
                    self.assertEqual(jargon(m.subject + m.body + m.push_title + m.push_body), [])


class NodeSummaries(CoreCase):
    """D24 Step 4 item 5: each node's summary matches its real state."""

    def services_dict(self):
        return {"svc": self.fx.service("sleeper"), "aitools-watcher": self.fx.service("sleeper")}

    def setUp(self):
        super().setUp()
        self.reg = self.fx.load(self.services_dict(), jobs={"self-check": job_dict("self-check")},
                                job_functions=tuple(core.JOB_FUNCTIONS))

    def summaries(self, c, watcher=None):
        with self.cj() as conn:
            f = digest.facts(conn, c.reg, c.tree, watcher)
            return {n: digest.node_summary(n, f) for n in c.reg.entries}

    def test_running_paused_failed_and_jobs(self):
        c = self.new_core()
        self.running(c)
        c.tick()
        s = self.summaries(c, WATCHER)
        self.assertEqual(s["svc"], "Running.")
        self.assertTrue(s["aitools-watcher"].startswith("Running; it last looked at 2 projects at "))
        self.assertTrue(s["self-check"].startswith("Last ran at "))
        self.assertIn("1 run so far", s["self-check"])
        with self.cj() as conn:
            control.pause(conn, "svc", "cj_cli", c.names)
        c.tick()
        self.assertEqual(self.summaries(c)["svc"], "Paused by you; it stays off until you resume it.")
        with self.cj() as conn:
            control.set_failed(conn, "aitools-watcher")
        self.assertTrue(self.summaries(c)["aitools-watcher"].startswith("Stopped after too many restarts"))
        with self.cj() as conn:
            control.pause(conn, "all", "cj_cli", c.names)
        self.assertTrue(all(v.startswith("Paused with the rest of Jarvis") for v in self.summaries(c).values()))


class MountTiming(unittest.TestCase):
    """D24 Step 4 item 1 with injected volumes: unplugged for 30 minutes gives exactly one
    not_mounted_here and no alert; plugging in and unplugging are each seen within one 30 s check."""

    def test_unplugged_plug_unplug(self):
        clock = FakeClock(0.0)
        plugged = {"at": 1800.0, "until": 2400.0}

        class Vols:
            def aitools_volumes(self):
                return [AITOOLS_VOL] if plugged["at"] <= clock.t < plugged["until"] else []

        class Ctx:
            def __init__(self):
                self.rows = []

                class Stop:
                    def is_set(s):
                        return clock.t >= 3000

                    def wait(s, sec):
                        clock.advance(max(sec, 0.001))
                self.stop = Stop()

            def log(self, kind, **f):
                self.rows.append(dict(f, kind=kind, t=clock.t))

        ctx = Ctx()

        def run(ctx_, root, last, n, volumes=None, letters=None):
            st = aitools_watcher.poll_mount(ctx_, last, volumes, letters)
            ctx_.log("run", code="ok")
            return st
        aitools_watcher.watch_loop(ctx, "T:\\010_AITOOLS", 300, 30, volumes=Vols(), letters=lambda g: (["T"], 1),
                                   clock=clock, run=run)
        watch = [(r["code"], r["t"]) for r in ctx.rows if r["kind"] == "watch"]
        self.assertEqual([w[0] for w in watch], ["not_mounted_here", "mounted", "not_mounted_here"])
        self.assertEqual(watch[0][1], 0.0)
        self.assertLessEqual(watch[1][1] - plugged["at"], 60)
        self.assertLessEqual(watch[2][1] - plugged["until"], 60)
        self.assertNotIn("alert", [r["kind"] for r in ctx.rows])
        runs_after_plug = [r["t"] for r in ctx.rows if r["kind"] == "run" and r["t"] >= watch[1][1]]
        self.assertEqual(runs_after_plug[0], watch[1][1])  # a newly mounted drive gets a full run at once

    def test_the_shipped_registry_polls_every_30_seconds(self):
        from jarvis_engine import registry
        e = registry.load(job_functions=tuple(core.JOB_FUNCTIONS)).entries["aitools-watcher"]
        self.assertEqual(list(e.args), ["--root", "T:\\010_AITOOLS", "--interval", "300", "--mount-poll", "30"])


if __name__ == "__main__":
    unittest.main()
