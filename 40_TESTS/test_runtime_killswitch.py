"""Step 3 component 4: the durable kill switch (STEP3_DESIGN section 4; D15, D21 case 3).

A real core on a temp data root (temp_home, fake volume answers) runs real fixture services from
a jx-* code root. Pause and resume are written from a second connection, as the CLI or the GUI
would. Asserts: the whole tree stops, nothing restarts, the pause survives a core restart, and
only CJ's actors may resume."""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import temp_home  # noqa: E402
from runtime_support import FakeClock, FixtureCode, alive, only_launcher_spawns, wait_dead, wait_for  # noqa: E402
from jarvis_engine import control, core, db  # noqa: E402


class CoreCase(unittest.TestCase):
    services = None

    def setUp(self):
        self.fx = FixtureCode()
        self.addCleanup(self.fx.__exit__)  # registered at once, so a failing subclass setUp leaks nothing
        self._home = temp_home()
        self.base, self.home, self.vols = self._home.__enter__()
        self.addCleanup(self._home.__exit__, None, None, None)
        self.clock = FakeClock()
        self.pids = set()
        self.cores = []
        self._iso = only_launcher_spawns()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        self.addCleanup(self._stop_cores)
        self.reg = self.fx.load(self.services_dict())

    def services_dict(self):
        return {"tree": self.fx.service("spawner"), "plain": self.fx.service("sleeper")}

    def _stop_cores(self):
        for c in self.cores:
            c.shutdown()
        for pid in self.pids:
            self.assertTrue(wait_dead(pid), "process %d still running" % pid)

    def new_core(self, **kw):
        kw.setdefault("grace_s", 1.0)
        c = core.Core(self.home, self.reg, allowed_base=self.base, resolver=self.vols, clock=self.clock, **kw)
        self.cores.append(c)
        return c.start()

    def cj(self):
        """A second connection, as the CLI or the GUI opens one."""
        return db.Store(self.home, self.base, self.vols).connect()

    def running(self, c):
        st = c.sup.status()
        for v in st.values():
            if v["pid"]:
                self.pids.add(v["pid"])
        return {n for n, v in st.items() if v["state"] == "running"}

    def kinds(self, c, node=None):
        return [(r["kind"], r.get("code")) for r in c.recorded if node is None or r["node"] == node]


class KillSwitch(CoreCase):
    def test_pause_stops_the_whole_tree_and_blocks_restarts(self):
        c = self.new_core()
        self.assertEqual(self.running(c), {"tree", "plain"})
        gc = self.fx.pid_file("grandchild.pid")
        self.pids.add(gc)
        with self.cj() as conn:
            self.assertEqual(control.pause(conn, "all", "cj_cli", c.names)["state"], "paused")
        c.tick()
        self.assertEqual(self.running(c), set())
        self.assertTrue(wait_dead(gc), "the grandchild survived the pause")
        stops = {r["node"]: r for r in c.recorded if r["kind"] == "stop"}
        self.assertEqual((stops["tree"]["code"], stops["tree"]["detail"]), ("paused", "forced"))
        self.assertEqual(stops["plain"]["code"], "paused")
        for _ in range(5):
            self.clock.advance(3600)
            c.tick()
        self.assertEqual(self.running(c), set())
        self.assertEqual({v["state"] for v in c.sup.status().values()}, {"paused"})
        self.assertNotIn("restart", [k for k, _ in self.kinds(c)])
        self.assertEqual(sum(1 for k, _ in self.kinds(c) if k == "start"), 2)  # only the first starts

    def test_pause_survives_a_core_restart_and_only_cj_resumes(self):
        c = self.new_core()
        with self.cj() as conn:
            control.pause(conn, "all", "cj_gui", c.names)
        c.tick()
        c.shutdown()
        c2 = self.new_core()  # a new core on the same data root: still paused, nothing starts
        self.assertEqual(self.running(c2), set())
        self.assertEqual(self.kinds(c2, "tree"), [("refuse", "paused")])
        for actor in ("supervisor", "core", "scheduler", "aitools-watcher", "", None):
            with self.subTest(actor=actor), self.cj() as conn:
                with self.assertRaises(control.ControlRefused) as cm:
                    control.resume(conn, "all", actor, c2.names)
                self.assertEqual(cm.exception.code, "not_cj")
        c2.tick()
        self.assertEqual(self.running(c2), set())
        with self.cj() as conn:
            self.assertEqual(control.resume(conn, "all", "cj_cli", c2.names)["state"], "running")
        c2.tick()
        self.assertEqual(self.running(c2), {"tree", "plain"})
        self.assertIn(("start", "after_resume"), self.kinds(c2, "plain"))

    def test_pause_and_resume_one_service(self):
        c = self.new_core()
        with self.cj() as conn:
            control.pause(conn, "plain", "cj_cli", c.names)
        c.tick()
        self.assertEqual(self.running(c), {"tree"})
        with self.cj() as conn:
            with self.assertRaises(control.ControlRefused):
                control.pause(conn, "nope", "cj_cli", c.names)  # only known nodes
            control.resume(conn, "plain", "cj_cli", c.names)
        c.tick()
        self.assertEqual(self.running(c), {"tree", "plain"})

    def test_a_node_cannot_be_resumed_while_the_engine_is_paused(self):
        c = self.new_core()
        with self.cj() as conn:
            control.pause(conn, "all", "cj_cli", c.names)
            with self.assertRaises(control.ControlRefused) as cm:
                control.resume(conn, "plain", "cj_cli", c.names)
            self.assertEqual(cm.exception.code, "parent_paused")
        c.tick()
        self.assertEqual(self.running(c), set())

    def test_unreadable_state_counts_as_paused(self):
        c = self.new_core()
        with self.cj() as conn:
            conn.execute("UPDATE engine_state SET value = 'garbage' WHERE key = 'pause'")
            conn.execute("INSERT OR REPLACE INTO engine_state VALUES ('pause', 'garbage', 't')")
        c.tick()
        self.assertEqual(self.running(c), set())


class FailedIsDurable(CoreCase):
    def services_dict(self):
        return {"crash": self.fx.service("crasher", args=["--after", "0.05"], max_restarts=0)}

    def test_failed_stays_down_across_restarts_until_cj_resumes_it(self):
        c = self.new_core()
        self.running(c)
        self.assertTrue(wait_for(lambda: (c.tick(), c.sup.status()["crash"]["state"] == "failed")[1]))
        c.shutdown()
        c2 = self.new_core()
        self.assertEqual(c2.sup.status()["crash"]["state"], "failed")
        self.assertEqual(self.kinds(c2, "crash"), [("refuse", "failed")])
        with self.cj() as conn:
            control.resume(conn, "crash", "cj_cli", c2.names)
        c2.tick()
        self.running(c2)
        self.assertIn(("start", "after_resume"), self.kinds(c2, "crash"))


if __name__ == "__main__":
    unittest.main()
