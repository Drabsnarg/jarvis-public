"""Step 3 component 2: the supervisor (STEP3_DESIGN section 3; D24 Step 3 item 1).

Real fixture processes from a jx-* temp code root, killed from outside with os.kill (on Windows
that is TerminateProcess, what `taskkill /F` does). Backoff runs on a fake clock, so the test
shows the restart waits for it. Every fixture process is checked dead at the end."""
import os
import signal
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from runtime_support import FakeClock, FixtureCode, only_launcher_spawns, wait_dead, wait_for  # noqa: E402
from jarvis_engine import supervisor  # noqa: E402


class Recorder:
    def __init__(self):
        self.rows = []

    def __call__(self, kind, node, actor, **f):
        self.rows.append(dict(f, kind=kind, node=node, actor=actor))

    def kinds(self, node=None):
        return [r["kind"] for r in self.rows if node is None or r["node"] == node]

    def last(self, kind):
        return [r for r in self.rows if r["kind"] == kind][-1]


class Base(unittest.TestCase):
    def setUp(self):
        self.fx = FixtureCode()
        self.clock = FakeClock()
        self.ev = Recorder()
        self.failed, self.held = [], []
        self.seen_pids = set()
        self._iso = only_launcher_spawns()
        self._iso.__enter__()

    def tearDown(self):
        try:
            if getattr(self, "sup", None):
                self.sup.stop_all("test", "teardown")
            for pid in self.seen_pids:
                self.assertTrue(wait_dead(pid), "fixture process %d still running" % pid)
        finally:
            self._iso.__exit__(None, None, None)
            self.fx.__exit__()

    def make(self, services, **kw):
        reg = self.fx.load(services)
        kw.setdefault("grace_s", 3.0)
        self.sup = supervisor.Supervisor(reg, "C:\\unused-home", "C:\\unused-base", events=self.ev, clock=self.clock,
                                         on_failed=lambda n, c: self.failed.append((n, c)),
                                         hold=lambda *a: self.held.append(a), **kw)
        return self.sup

    def pid(self, name):
        p = self.sup.status()[name]["pid"]
        if p:
            self.seen_pids.add(p)
        return p

    def wait_state(self, name, state, timeout=15):
        def done():
            self.sup.poll()
            return self.sup.status()[name]["state"] == state
        self.assertTrue(wait_for(done, timeout), "%s never reached %s: %s" % (name, state, self.sup.status()[name]))


class KilledProcess(Base):
    def test_kill_is_detected_restarted_with_backoff_then_failed(self):
        sup = self.make({"svc": self.fx.service("sleeper", max_restarts=2)})
        self.assertTrue(sup.start("svc"))
        first = self.pid("svc")
        delays = []
        for round_no in (1, 2):
            os.kill(self.pid("svc"), signal.SIGTERM)  # an outside kill, like taskkill /F
            self.wait_state("svc", "backoff")
            ex = self.ev.last("exit")
            self.assertEqual((ex["node"], ex["code"], ex["exit_code"]), ("svc", "exited", signal.SIGTERM))
            delay = sup.nodes["svc"].delay
            delays.append(delay)
            self.clock.advance(delay - 0.01)
            sup.poll()
            self.assertEqual(sup.status()["svc"]["state"], "backoff", "restarted before the backoff ran out")
            self.clock.advance(0.02)
            sup.poll()
            self.assertEqual(sup.status()["svc"]["state"], "running")
            r = self.ev.last("restart")
            self.assertEqual((r["node"], r["code"], r["duration_ms"], r["count"]), ("svc", "after_exit", int(delay * 1000), round_no))
            self.assertNotEqual(self.pid("svc"), first)
        self.assertEqual(delays, [1.0, 2.0])  # doubling backoff
        os.kill(self.pid("svc"), signal.SIGTERM)  # third exit inside the window: more than max_restarts=2
        self.wait_state("svc", "failed")
        f = self.ev.last("failed")
        self.assertEqual((f["code"], f["count"]), ("max_restarts", 3))
        self.assertEqual(self.failed, [("svc", "max_restarts")])
        self.clock.advance(3600)
        sup.poll()
        self.assertEqual(sup.status()["svc"]["state"], "failed")  # never restarted again by itself
        self.assertFalse(sup.start("svc"))
        self.assertEqual(self.ev.last("refuse")["code"], "failed")
        self.assertEqual(self.ev.kinds("svc"), ["start", "exit", "restart", "exit", "restart", "exit", "failed", "refuse"])

    def test_backoff_is_capped(self):
        sup = self.make({"svc": self.fx.service("crasher", args=["--after", "0.05"], max_restarts=50)},
                        backoff_max_s=4.0)
        sup.start("svc")
        seen = []
        for _ in range(5):
            self.pid("svc")
            self.wait_state("svc", "backoff")
            seen.append(sup.nodes["svc"].delay)
            self.clock.advance(sup.nodes["svc"].delay)
            sup.poll()
        self.assertEqual(seen, [1.0, 2.0, 4.0, 4.0, 4.0])
        self.assertEqual(self.ev.last("exit")["exit_code"], 3)

    def test_exits_outside_the_window_do_not_add_up(self):
        sup = self.make({"svc": self.fx.service("crasher", args=["--after", "0.05"], max_restarts=1, window_s=60)})
        sup.start("svc")
        for _ in range(3):
            self.pid("svc")
            self.wait_state("svc", "backoff")
            self.clock.advance(120)  # the earlier exit has left the window
            sup.poll()
        self.assertNotIn("failed", self.ev.kinds())


class Policies(Base):
    def test_restart_never_and_on_failure(self):
        sup = self.make({"never": self.fx.service("crasher", args=["--after", "0.05"], restart="never"),
                         "clean": self.fx.service("crasher", args=["--after", "0.05", "--code", "0"], restart="on-failure"),
                         "dirty": self.fx.service("crasher", args=["--after", "0.05"], restart="on-failure")})
        sup.start_autostart()
        for n in ("never", "clean", "dirty"):
            self.pid(n)
        self.wait_state("never", "stopped")
        self.wait_state("clean", "stopped")
        self.wait_state("dirty", "backoff")

    def test_graceful_then_forced_stop(self):
        sup = self.make({"nice": self.fx.service("sleeper"), "mean": self.fx.service("stubborn")}, grace_s=1.0)
        sup.start_autostart()
        nice, mean = self.pid("nice"), self.pid("mean")
        self.fx.pid_file("stubborn.pid")
        sup.stop_all("test", "stop")
        stops = {r["node"]: r for r in self.ev.rows if r["kind"] == "stop"}
        self.assertEqual(stops["nice"]["detail"], "graceful")
        self.assertEqual(stops["mean"]["detail"], "forced")
        self.assertTrue(wait_dead(nice) and wait_dead(mean))
        self.assertEqual({s["state"] for s in sup.status().values()}, {"stopped"})


class Refusals(Base):
    def test_unregistered_is_refused_and_held(self):
        sup = self.make({"svc": self.fx.service("sleeper")})
        self.assertFalse(sup.start("not-in-registry"))
        self.assertEqual(self.ev.last("refuse")["code"], "unregistered")
        self.assertEqual(self.held, [("not-in-registry", "launch", "unregistered", "")])
        self.assertEqual(sup.pids(), [])

    def test_changed_program_is_refused_and_held_at_start_and_at_restart(self):
        sup = self.make({"a": self.fx.service("sleeper"), "b": self.fx.service("crasher", args=["--after", "0.05"])})
        self.assertTrue(sup.start("b"))
        self.pid("b")
        Path(self.fx.root, "fx_services", "sleeper.py").write_text("import time; time.sleep(600)\n")
        self.assertFalse(sup.start("a"))
        self.assertEqual((self.ev.last("refuse")["code"], sup.status()["a"]["state"]), ("changed", "held"))
        Path(self.fx.root, "fx_services", "crasher.py").write_text("raise SystemExit(9)\n")  # changed under a running service
        self.wait_state("b", "backoff")
        self.clock.advance(1)
        sup.poll()
        self.assertEqual(sup.status()["b"]["state"], "held")
        self.assertEqual([h[0] for h in self.held], ["a", "b"])
        self.clock.advance(3600)
        sup.poll()
        self.assertEqual([h[0] for h in self.held], ["a", "b"])  # not retried
        self.assertEqual(sup.pids(), [])

    def test_paused_blocks_start_and_restart(self):
        paused = set()
        sup = self.make({"svc": self.fx.service("crasher", args=["--after", "0.05"])}, is_paused=lambda n: n in paused)
        sup.start("svc")
        self.pid("svc")
        paused.add("svc")
        self.wait_state("svc", "paused")  # it exited while paused: no restart is scheduled
        self.clock.advance(3600)
        sup.poll()
        self.assertEqual(sup.status()["svc"]["state"], "paused")
        self.assertFalse(sup.start("svc"))
        self.assertEqual(self.ev.last("refuse")["code"], "paused")
        self.assertNotIn("restart", self.ev.kinds())


if __name__ == "__main__":
    unittest.main()
