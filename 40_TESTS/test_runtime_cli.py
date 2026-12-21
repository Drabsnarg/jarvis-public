"""Step 3 component 11: the CLI (STEP3_DESIGN section 9), on temp data roots with fake volume
answers. `core` runs briefly in a thread with a fixture registry and is stopped."""
import io
import os
import re
import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import AITOOLS_VOL, FakeVolumes, temp_home  # noqa: E402
from runtime_support import FixtureCode, only_launcher_spawns, wait_dead, wait_for  # noqa: E402
from alert_support import FakeSecretBackend  # noqa: E402
from jarvis_engine import actionlog, cli, db, keystore  # noqa: E402


class Cli(unittest.TestCase):
    def setUp(self):
        self.fx = FixtureCode()
        self._home = temp_home()
        self.base, self.home, self.vols = self._home.__enter__()
        self.reg = self.fx.load({"svc": self.fx.service("sleeper")}, jobs={"check": {
            "function": "selfcheck", "every_s": 300, "parent": "jarvis", "runs_while_paused": True, "effects": "none"}},
            job_functions=("selfcheck",))

    def tearDown(self):
        self._home.__exit__(None, None, None)
        self.fx.__exit__()

    def run_cli(self, *argv, environ=None, resolver=None, stop=None, secrets=None, task="not installed"):
        out = io.StringIO()
        code = cli.main(list(argv), environ={"JARVIS_HOME": self.home} if environ is None else environ,
                        allowed_base=self.base, resolver=resolver or self.vols, reg=self.reg, out=out, stop=stop,
                        require_release=False, secrets=secrets or keystore.AlertSecrets(FakeSecretBackend()),
                        task_query=lambda: task)
        return code, out.getvalue()

    def rows(self):
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            return [(r["kind"], r["node"], r["actor"], r["code"]) for r in actionlog.rows(conn, limit=1000)]

    def test_pause_resume_status_and_the_log(self):
        code, text = self.run_cli("status")
        self.assertEqual(code, 0)
        self.assertIn("Jarvis: running. Core: not running.", text)
        self.assertRegex(text, r"svc\s+service\s+not running")
        self.assertEqual(self.run_cli("pause")[0], 0)
        self.assertIn("Jarvis: paused.", self.run_cli("status")[1])
        code, text = self.run_cli("resume", "--service", "svc")
        self.assertEqual(code, 2)
        self.assertIn("its parent (or all of Jarvis) is still paused", text)
        self.assertEqual(self.run_cli("resume")[0], 0)
        self.assertEqual(self.run_cli("pause", "--service", "svc")[0], 0)
        self.assertIn("[paused]", self.run_cli("status")[1])
        self.assertEqual(self.run_cli("resume", "--service", "svc")[0], 0)
        code, text = self.run_cli("pause", "--service", "nope")
        self.assertEqual((code, "there is no service or job by that name" in text), (2, True))
        self.assertEqual(self.rows(), [("pause", "jarvis", "cj_cli", "requested"),
                                       ("policy_denial", "svc", "cj_cli", "parent_paused"),
                                       ("resume", "jarvis", "cj_cli", "requested"), ("pause", "svc", "cj_cli", "requested"),
                                       ("resume", "svc", "cj_cli", "requested")])

    def test_ack_from_the_cli(self):
        self.run_cli("status")  # creates the database
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            i = actionlog.ActionLog(conn, ["svc"]).raise_alert("svc", "max_restarts", "critical")
        code, text = self.run_cli("ack", "--id", str(i))
        self.assertEqual((code, text.strip()), (0, "Acknowledged alert %d. Jarvis stops repeating it." % i))
        self.assertEqual(self.run_cli("ack", "--id", str(i))[1].strip(), "Not acknowledged: it is already acked.")
        self.assertEqual(self.run_cli("ack", "--id", "999")[0], 2)
        self.assertIn(("ack", "svc", "cj_cli", "acked"), self.rows())

    def test_core_refuses_the_development_folder(self):
        """CJ's answer: the dev tree is never the runtime; only a verified release folder runs."""
        out = io.StringIO()
        code = cli.main(["core"], environ={"JARVIS_HOME": self.home}, allowed_base=self.base, resolver=self.vols,
                        reg=self.reg, out=out)
        self.assertEqual(code, 2)
        self.assertIn("Refused: Jarvis runs only from a deployed release folder", out.getvalue())
        self.assertIn("the development folder is never the runtime", out.getvalue())
        self.assertNotIn("jarvis_engine." + "production", sys.modules)

    def test_refused_data_roots(self):
        for environ, resolver in (({}, None), ({"JARVIS_HOME": "T:\\010_AITOOLS\\x"}, None),
                                  ({"JARVIS_HOME": self.home}, FakeVolumes(volume_fn=lambda p: AITOOLS_VOL))):
            with self.subTest(environ=environ):
                code, text = self.run_cli("status", environ=environ, resolver=resolver)
                self.assertEqual(code, 2)
                self.assertTrue(text.startswith("Refused: the data folder is not allowed"), text)
        self.assertFalse(os.path.exists(self.home))  # nothing was created

    def test_doctor(self):
        code, text = self.run_cli("doctor")
        self.assertEqual(code, 0, text)
        self.assertIn("[ok] svc: its code matches the committed registry", text)
        self.assertIn("[info] logon task JarvisEngine: not installed", text)
        self.assertIn("[info] this code runs from the development folder", text)
        self.assertIn("[ok] alert secret ntfy_topic is stored", text)
        self.assertIn("watchdog heartbeat now: none", text)
        code, text = self.run_cli("doctor", secrets=keystore.AlertSecrets(FakeSecretBackend({})), task="Ready")
        self.assertEqual(code, 1)
        self.assertEqual(text.count("[PROBLEM] alert secret"), 4)
        self.assertIn("[info] logon task JarvisEngine: Ready", text)
        Path(self.fx.root, "fx_services", "sleeper.py").write_text("changed = True\n")
        code, text = self.run_cli("doctor")
        self.assertEqual(code, 1)
        self.assertIn("[PROBLEM] svc: its code matches the committed registry", text)

    def test_the_task_query_is_read_only(self):
        import inspect
        src = inspect.getsource(cli.query_task)
        self.assertIn('"/Query"', src)
        for word in ("/Create", "/Delete", "/Change", "/Run", "/End", "shell=True"):
            self.assertNotIn(word, src)

    def test_core_runs_and_stops_everything(self):
        stop = threading.Event()
        result = {}
        with only_launcher_spawns():
            def core_thread():
                try:
                    result.update(code=self.run_cli("core", "--tick", "0.2", stop=stop))
                except BaseException as ex:  # noqa: BLE001 - shown in the failure, not lost with the thread
                    result.update(error="%s: %s" % (type(ex).__name__, ex))
            t = threading.Thread(target=core_thread)
            t.start()
            try:
                self.assertTrue(wait_for(lambda: "Core: running" in self.run_cli("status")[1] or "error" in result, 30)
                                and "error" not in result, "the core did not come up: %s" % result)
                status = self.run_cli("status")[1]
                self.assertRegex(status, r"svc\s+service\s+running")
                with db.Store(self.home, self.base, self.vols).connect() as conn:
                    pid = conn.execute("SELECT pid FROM runtime_status WHERE node = 'svc'").fetchone()[0]
                self.run_cli("pause")
                self.assertTrue(wait_for(lambda: re.search(r"svc\s+service\s+paused", self.run_cli("status")[1]), 30))
                self.assertTrue(wait_dead(pid))
            finally:
                stop.set()
                t.join(30)
        self.assertEqual(result["code"][0], 0)
        self.assertIn("Core: not running", self.run_cli("status")[1])
        kinds = [r[0] for r in self.rows()]
        self.assertEqual((kinds[0], kinds[-1]), ("core_start", "core_stop"))
        self.assertIn("health", kinds)


if __name__ == "__main__":
    unittest.main()
