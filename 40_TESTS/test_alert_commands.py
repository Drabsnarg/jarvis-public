"""Audit S4-08: every command an alert or a suggested fix tells CJ to run must work as written.

They are rendered as
    python -B C:\\Jarvis\\current\\20_SRC\\jarvis_engine\\run_jarvis.py --home C:\\Jarvis\\home <command>
(the deployed entry point, which puts its own release's code on the path), never as
"python -m jarvis_engine", which only works from inside 20_SRC. The test renders the same command
against a temporary release layout (a copy of this checkout's 20_SRC under <tmp>\\current) and runs
it from an ordinary temp folder on C:, with PYTHONPATH removed."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import remove_fixture  # noqa: E402
from jarvis_engine import alerts, tasks  # noqa: E402

SRC = Path(__file__).resolve().parents[1] / "20_SRC"
ROW = {"id": 7, "ts": "2026-10-20T12:00:00+00:00", "node": "svc", "code": "max_restarts", "level": "critical",
       "count": 1, "last_ts": None, "tried": ""}


class Commands(unittest.TestCase):
    def test_every_rendered_command_uses_the_deployed_entry_point(self):
        expected = r"python -B C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py --home C:\Jarvis\home "
        texts = []
        for code in list(alerts.TEMPLATES) + ["something_new"]:
            m = alerts.render(dict(ROW, code=code))
            texts += [m.body, m.push_body]
        for t in texts:
            self.assertNotIn("-m jarvis_engine", t)
            for cmd in re.findall(r"python -B \S+", t):
                self.assertTrue(t[t.index(cmd):].startswith(expected), t)
        self.assertEqual(alerts.cli_command("status"), expected + "status")
        self.assertIn(alerts.cli_command("resume --service svc"), alerts.render(ROW).body)
        self.assertIn(alerts.cli_command("doctor"), alerts.render(dict(ROW, code="health_degraded")).body)

    def test_the_suggested_fix_task_uses_it_too(self):
        src = Path(tasks.__file__).read_text(encoding="utf-8")
        self.assertNotIn("-m jarvis_engine", src)
        self.assertIn("alerts.cli_command(", src)

    def test_the_rendered_command_runs_from_a_plain_folder_without_pythonpath(self):
        base = tempfile.mkdtemp(prefix="jx-cmd-")
        self.addCleanup(remove_fixture, base)
        shutil.copytree(SRC, os.path.join(base, "current", "20_SRC"), ignore=shutil.ignore_patterns("__pycache__"))
        work = os.path.join(base, "elsewhere")
        os.mkdir(work)
        env = {k: v for k, v in os.environ.items() if k.upper() not in ("PYTHONPATH", "JARVIS_HOME", "PYTHONHOME")}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        for cmd in ("status", "doctor", "resume --service svc", "--help"):
            line = alerts.cli_command(cmd, base=base)
            argv = line.split(" ")
            self.assertEqual(argv[0], "python")
            argv[0] = sys.executable
            with self.subTest(cmd=cmd):
                cp = subprocess.run(argv, cwd=work, env=env, capture_output=True, text=True, timeout=60)
                out = cp.stdout + cp.stderr
                self.assertNotIn("No module named", out)
                self.assertNotIn("Traceback", out)
                if cmd == "--help":
                    self.assertEqual(cp.returncode, 0, out)
                    self.assertIn("Jarvis engine control", out)
                else:  # it ran Jarvis's own command line, which refuses a home outside C:\Jarvis
                    self.assertEqual(cp.returncode, 2, out)
                    self.assertIn("Refused: the data folder is not allowed", out)


if __name__ == "__main__":
    unittest.main()
