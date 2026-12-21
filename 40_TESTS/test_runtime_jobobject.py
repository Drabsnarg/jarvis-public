"""Step 3 component 3: Job Object process-tree control (STEP3_DESIGN section 4).

Fixture services start a grandchild (a sleeping python) in their jx-* temp folder. Whatever way
the service ends - a forced stop, a graceful stop that leaves the grandchild, its own exit, or
the core dropping the job handle - nothing of its tree may keep running."""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from runtime_support import FixtureCode, alive, only_launcher_spawns, wait_dead  # noqa: E402
from test_runtime_supervisor import Base  # noqa: E402
from jarvis_engine import jobobject, launcher, registry  # noqa: E402


class Tree(Base):
    def grandchild(self):
        pid = self.fx.pid_file("grandchild.pid")
        self.seen_pids.add(pid)
        self.assertTrue(alive(pid))
        return pid

    def test_forced_stop_ends_the_whole_tree(self):
        sup = self.make({"svc": self.fx.service("spawner")}, grace_s=1.0)
        sup.start("svc")
        svc = self.pid("svc")
        gc = self.grandchild()
        job_pids = sup.nodes["svc"].run.job.pids()
        self.assertIn(svc, job_pids)
        self.assertIn(gc, job_pids)  # the grandchild is inside the service's job
        sup.stop("svc", "test", "stop")
        self.assertEqual(self.ev.last("stop")["detail"], "forced")
        self.assertTrue(wait_dead(svc) and wait_dead(gc))

    def test_graceful_exit_that_leaves_a_child_is_finished_by_force(self):
        sup = self.make({"svc": self.fx.service("orphaner")}, grace_s=3.0)
        sup.start("svc")
        self.pid("svc")
        gc = self.grandchild()
        sup.stop("svc", "test", "stop")
        self.assertEqual(self.ev.last("stop")["detail"], "forced")  # the service left, its child did not
        self.assertTrue(wait_dead(gc))

    def test_a_service_that_exits_by_itself_takes_its_tree_with_it(self):
        sup = self.make({"svc": self.fx.service("orphaner", args=["--exit-after", "0.5"], restart="never")})
        sup.start("svc")
        self.pid("svc")
        gc = self.grandchild()
        self.wait_state("svc", "stopped")
        self.assertTrue(wait_dead(gc), "the grandchild outlived its service")

    def test_closing_the_job_handle_ends_the_tree(self):
        """What happens if the core itself dies: Windows closes its handles, so the job ends."""
        with FixtureCode() as fx, only_launcher_spawns():
            reg = fx.load({"svc": fx.service("spawner")})
            e = reg.entries["svc"]
            run = launcher.launch(reg, e, "C:\\h", "C:\\b", registry.fingerprint(e))
            gc = fx.pid_file("grandchild.pid")
            self.assertTrue(alive(run.pid) and alive(gc))
            run.job.close()
            self.assertTrue(wait_dead(run.pid) and wait_dead(gc))
            run.proc.wait(10)

    def test_job_basics(self):
        job = jobobject.JobObject()
        try:
            self.assertEqual(job.active(), 0)
            job.terminate()  # an empty job terminates cleanly
        finally:
            job.close()
        self.assertEqual(job.active(), 0)
        with self.assertRaises(jobobject.JobError):
            jobobject.resume_process(os.getpid() + 1000003)  # no such process


if __name__ == "__main__":
    unittest.main()
