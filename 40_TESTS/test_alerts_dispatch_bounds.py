"""Audit S4-02: a pause that lands while alerts are being sent stops the rest of the batch, and
sending never holds up the core's tick.

- The durable effective pause is read again right before EVERY outbound call (each email, each
  push, the phone-acknowledgement poll); once paused the batch stops and that is logged.
- Dispatch is bounded: at most max_sends_per_pass sends per pass and a time budget per pass; the
  pass runs on the core's dispatch worker (its own DB connection), and the tick waits for it only
  briefly, so a slow transport cannot keep the core from applying a pause at its next tick.
All channels are fakes; the pause is CJ's real durable write through a second guarded connection."""
import datetime as dt
import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import fake_channels  # noqa: E402
from engine_support import config_dict  # noqa: E402
from runtime_support import FakeClock, wait_for  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from jarvis_engine import actionlog, alerts, config, control, core  # noqa: E402

DISPATCH = {"function": "alert_dispatch", "every_s": 30, "parent": "jarvis", "effects": "alerts"}


class Bounds(CoreCase):
    def services_dict(self):
        return {"svc": self.fx.service("sleeper")}

    def setUp(self):
        super().setUp()
        self.reg = self.fx.load(self.services_dict(), jobs={"dispatch": DISPATCH}, job_functions=tuple(core.JOB_FUNCTIONS))
        self.wall = FakeClock(dt.datetime(2026, 10, 20, 12, 0).timestamp())
        self.ch = fake_channels()

    def pause_from_cj(self):
        with self.cj() as conn:
            control.pause(conn, "all", "cj_cli", list(self.reg.entries), log=actionlog.ActionLog(conn, ["jarvis", "svc",
                                                                                                          "dispatch"]))

    def test_a_pause_during_the_batch_stops_every_later_send(self):
        """codex_s4_policy_probes.py: three CRITICAL alerts; CJ pauses right after the first push."""
        c = self.new_core(wall=self.wall, channels=self.ch, cfg=config.load(config_dict()))
        for i in range(3):
            alerts.raise_alert(c.conn, c.alog, "jarvis", "case%d" % i, "critical")
        send = self.ch.push.send

        def pausing(*a, **kw):
            out = send(*a, **kw)
            if len(self.ch.push.sent) == 1:
                self.pause_from_cj()
            return out
        self.ch.push.send = pausing
        c.tick()
        self.assertTrue(c.settle(10))
        self.assertEqual(control.engine_state(c.conn), "paused")
        self.assertEqual((len(self.ch.push.sent), len(self.ch.email.sent)), (1, 0))
        rows = [(r["kind"], r["code"]) for r in actionlog.rows(c.conn, limit=500)]
        self.assertIn(("deliver", "stopped_paused"), rows)

    def test_a_slow_send_does_not_hold_up_the_tick_or_the_pause(self):
        c = self.new_core(wall=self.wall, channels=self.ch, cfg=config.load(config_dict()))
        self.running(c)
        for i in range(3):
            alerts.raise_alert(c.conn, c.alog, "jarvis", "slow%d" % i, "critical")
        gate, entered = threading.Event(), threading.Event()
        send = self.ch.push.send

        def slow(*a, **kw):
            entered.set()
            gate.wait(30)
            return send(*a, **kw)
        self.ch.push.send = slow
        try:
            t0 = time.monotonic()
            c.tick()  # the pass starts; the first push hangs
            self.assertTrue(entered.wait(10))
            self.assertLess(time.monotonic() - t0, 5.0, "the tick waited for the slow send")
            self.pause_from_cj()
            t1 = time.monotonic()
            self.clock.advance(1)
            c.tick()  # the very next tick applies the pause while the send still hangs
            self.assertLess(time.monotonic() - t1, 5.0)
            self.assertEqual(c.sup.status()["svc"]["state"], "paused")
            self.assertTrue(c.dispatch_worker.busy(), "the send is still in flight")
        finally:
            gate.set()
        self.assertTrue(c.settle(10))
        self.assertEqual((len(self.ch.push.sent), len(self.ch.email.sent)), (1, 0), "nothing after the pause")

    def test_one_pass_sends_at_most_max_sends_per_pass(self):
        d = config_dict()
        d["alerts"] = {"max_email_per_hour": 100}  # so the hourly limit is not what stops it
        c = self.new_core(wall=self.wall, channels=self.ch, cfg=config.load(d))
        for i in range(15):
            alerts.raise_alert(c.conn, c.alog, "jarvis", "many%d" % i, "critical")
        c.tick()
        self.assertTrue(c.settle(10))
        self.assertEqual(len(self.ch.email.sent)+len(self.ch.push.sent), c.cfg.alerts.max_sends_per_pass)
        self.assertEqual(c.cfg.alerts.max_sends_per_pass, 10)
        self.wall.advance(30)
        self.clock.advance(1)
        c.tick()
        self.assertTrue(c.settle(10))
        self.assertEqual(len(self.ch.email.sent)+len(self.ch.push.sent),20)
        self.wall.advance(30);self.clock.advance(1);c.tick();self.assertTrue(c.settle(10))
        self.assertEqual((len(self.ch.email.sent),len(self.ch.push.sent)),(15,15))

    def test_the_dispatcher_rechecks_pause_before_the_phone_poll_too(self):
        c = self.new_core(wall=self.wall, channels=self.ch, cfg=config.load(config_dict()))
        d = alerts.Dispatcher(c.conn, c.alog, self.ch, c.cfg.alerts, wall=self.wall, is_paused=lambda: True)
        alerts.raise_alert(c.conn, c.alog, "jarvis", "x", "critical")
        out = d.run()
        self.assertEqual((self.ch.push.polled, len(self.ch.push.sent), out["stopped"]), (0, 0, "paused"))

    def test_shutdown_ends_the_worker_and_its_connection(self):
        c = self.new_core(wall=self.wall, channels=self.ch, cfg=config.load(config_dict()))
        alerts.raise_alert(c.conn, c.alog, "jarvis", "y", "warn")
        c.tick()
        self.assertTrue(c.settle(10))
        w = c.dispatch_worker
        c.shutdown()
        self.assertTrue(wait_for(lambda: not w.alive(), 10))


if __name__ == "__main__":
    unittest.main()
