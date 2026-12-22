"""Step 3 component 10: the self-check job and the heartbeat payload (D14, D21 cases 3 and 4;
STEP3_DESIGN section 7). A real core on a temp data root, the shipped self-check job definition,
fake monotonic and wall clocks."""
import datetime as dt
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import home_epoch  # noqa: E402
from runtime_support import FakeClock  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from jarvis_engine import actionlog, config, control, core, registry, selfcheck  # noqa: E402

SHIPPED = registry.load(agents=tuple(config.load().agents), job_functions=tuple(core.JOB_FUNCTIONS))


class SelfCheck(CoreCase):
    def services_dict(self):
        return {}

    def setUp(self):
        super().setUp()
        job = SHIPPED.entries["self-check"]
        self.reg = self.fx.load(jobs={"self-check": {"function": job.function, "every_s": job.every_s, "parent": job.parent,
                                                     "runs_while_paused": job.runs_while_paused, "effects": job.effects}},
                                job_functions=tuple(core.JOB_FUNCTIONS))
        self.wall = FakeClock(home_epoch(2026, 10, 19, 12, 0))

    def health(self, c):
        return [(r["code"], r["detail"]) for r in c.recorded if r["kind"] == "health"]

    def payload(self):
        with self.cj() as conn:
            return selfcheck.heartbeat_payload(conn)

    def test_the_shipped_job(self):
        job = SHIPPED.entries["self-check"]
        self.assertEqual((job.kind, job.function, job.every_s, job.runs_while_paused, job.effects),
                         ("job", "selfcheck", 300, True, "none"))

    def test_alert_path_not_built_means_no_heartbeat(self):
        c = self.new_core(wall=self.wall)
        c.tick()
        self.assertEqual(self.health(c), [("degraded", "core=ok,db=ok,alert=not_built,state=RUNNING")])
        self.assertIsNone(self.payload())  # today: Step 4's alert path does not exist, so nothing is sent

    def test_healthy_running_then_paused_and_after_a_restart(self):
        c = self.new_core(wall=self.wall, alert_path_ready=lambda: True)
        c.tick()
        self.assertEqual(self.payload(), {"status": "OK"})
        with self.cj() as conn:
            control.pause(conn, "all", "cj_cli", c.names)
        self.wall.advance(300)
        self.clock.advance(1)
        c.tick()  # it runs while paused (read-only) and says so
        self.assertEqual(self.health(c)[-1], ("ok", "core=ok,db=ok,alert=ok,state=PAUSED"))
        self.assertEqual(self.payload(), {"status": "PAUSED"})
        c.shutdown()
        c2 = self.new_core(wall=self.wall, alert_path_ready=lambda: True)
        self.wall.advance(300)
        c2.tick()
        self.assertEqual(self.payload(), {"status": "PAUSED"})  # D21 case 3: still paused after a restart

    def test_any_failing_check_stops_the_heartbeat(self):
        for what in ("db", "alert", "stalled"):
            with self.subTest(what=what):
                ready = (lambda: False) if what == "alert" else (lambda: True)
                c = self.new_core(wall=self.wall, alert_path_ready=ready)
                c.tick()
                self.wall.advance(300)
                if what == "stalled":
                    self.clock.advance(60)  # 60 s since the previous tick of a 1 s loop
                with mock.patch.object(selfcheck, "db_ok", lambda conn: what != "db"):
                    c.tick()
                self.assertEqual(self.health(c)[-1][0], "degraded")
                self.assertIsNone(self.payload())  # D21 case 4: no heartbeat, so the watchdog alerts CJ
                c.shutdown()
                self.wall.advance(300)

    def test_healthy_then_an_exception_in_a_check_stops_the_heartbeat(self):
        """Audit S3-4 (70_LOGS/audit_step3_health_probe.py): an exception is a failure, never a pass."""
        for part in ("alert", "db", "state"):
            with self.subTest(part=part):
                ok = [True]

                def ready():
                    if not ok[0] and part == "alert":
                        raise OSError("alert readiness unavailable")
                    return True
                c = self.new_core(wall=self.wall, alert_path_ready=ready)
                c.tick()
                self.assertEqual(self.payload(), {"status": "OK"})
                ok[0] = False
                self.wall.advance(300)

                def boom(*a):
                    raise RuntimeError("boom")
                patches = {"db": mock.patch.object(selfcheck, "db_ok", boom),
                           "state": mock.patch.object(selfcheck, "_state", boom)}
                with patches.get(part, mock.patch.object(selfcheck, "STALL_FACTOR", selfcheck.STALL_FACTOR)):
                    c.tick()
                code, detail = self.health(c)[-1]
                self.assertEqual(code, "degraded")
                self.assertIn("error", detail)
                self.assertIsNone(self.payload())  # the newest health row wins
                c.shutdown()
                self.wall.advance(300)

    def test_a_scheduler_level_error_writes_degraded_health(self):
        c = self.new_core(wall=self.wall, alert_path_ready=lambda: True)
        c.tick()
        self.assertEqual(self.payload(), {"status": "OK"})
        self.wall.advance(300)

        def broken(core_):
            raise MemoryError("the job itself blew up")
        c.sched.functions["selfcheck"] = broken
        c.tick()
        self.assertEqual(self.health(c)[-1], ("degraded", "error=MemoryError"))
        self.assertIsNone(self.payload())

    def test_an_old_health_row_is_not_a_heartbeat(self):
        c = self.new_core(wall=self.wall, alert_path_ready=lambda: True)
        c.tick()
        with self.cj() as conn:
            late = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=1)
            self.assertIsNone(selfcheck.heartbeat_payload(conn, now=late))
            self.assertEqual([r["kind"] for r in actionlog.rows(conn) if r["node"] == "self-check"], ["health", "job_run"])


if __name__ == "__main__":
    unittest.main()
