"""D24 Step 3 item 7 (D23 self-repair limits): Jarvis writes nothing under its own code or config.

- A busy core run on a temp data root (fixture services crashing and restarting, a forced stop,
  pause and resume, a scheduled self-check, a held launch) leaves every file under 20_SRC
  (code, registry.json, default_config.json) exactly as it was: same names, sizes and times.
- Read as text: the runtime modules open files only for reading and never create, move or delete
  a file themselves; their only writes go through the guarded DB and the services' guarded writer.
- What the supervisor may do by itself is start, stop and restart; nothing in the runtime edits
  code or config, and a node that keeps failing only raises an alert record ("rollback to the last
  qualified release" is Step 4 and is not built)."""
import ast
import os
import signal
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from runtime_support import wait_for  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from jarvis_engine import actionlog, control  # noqa: E402

SRC = Path(__file__).resolve().parents[1] / "20_SRC"
RUNTIME = ["registry.py", "launcher.py", "jobobject.py", "supervisor.py", "core.py", "control.py", "scheduler.py",
           "tree.py", "approvals.py", "actionlog.py", "selfcheck.py", "cli.py", "stopping.py"]
WRITE_CALLS = {"remove", "unlink", "rename", "replace", "mkdir", "makedirs", "rmdir", "rmtree", "copyfile", "copy",
               "copy2", "move", "truncate", "chmod", "symlink", "link", "system", "startfile"}
PATH_WRITES = {"write_text", "write_bytes", "touch", "symlink_to", "hardlink_to", "unlink", "rmdir", "mkdir"}


def code_tree():
    out = {}
    for p in SRC.rglob("*"):
        if p.is_file():
            st = p.stat()
            out[p.relative_to(SRC).as_posix()] = (st.st_size, st.st_mtime_ns)
    return out


class NoWritesToCode(CoreCase):
    def services_dict(self):
        return {"crash": self.fx.service("crasher", args=["--after", "0.1"], max_restarts=2),
                "tree": self.fx.service("spawner")}

    def test_a_busy_core_run_leaves_the_code_and_config_untouched(self):
        before = code_tree()
        self.assertIn("jarvis_engine/registry.json", before)
        self.assertIn("jarvis_engine/default_config.json", before)
        c = self.new_core()
        self.running(c)
        self.assertTrue(wait_for(lambda: (c.tick(), self.clock.advance(5), c.sup.status()["crash"]["state"] == "failed")[2],
                                 30))
        self.running(c)
        os.kill(c.sup.status()["tree"]["pid"], signal.SIGTERM)
        self.assertTrue(wait_for(lambda: (c.tick(), c.sup.status()["tree"]["state"] == "backoff")[1]))
        self.clock.advance(5)
        c.tick()
        self.running(c)
        c.sup.start("not-registered", "core", "requested")
        with self.cj() as conn:
            control.pause(conn, "all", "cj_cli", c.names)
        c.tick()
        with self.cj() as conn:
            control.resume(conn, "all", "cj_cli", c.names)
        c.tick()
        self.running(c)
        c.shutdown()
        self.assertEqual(code_tree(), before)
        with self.cj() as conn:
            kinds = {r["kind"] for r in actionlog.rows(conn, limit=5000)}
            alerts = conn.execute("SELECT node, code FROM alert").fetchall()
        # what it did by itself: start, stop, restart, refuse/hold, an alert and a written suggestion
        # (a task row, D23) for the failing node; nothing else
        self.assertLessEqual(kinds, {"core_start", "core_stop", "start", "stop", "exit", "restart", "refuse", "failed",
                                     "alert", "held", "pause", "resume", "job_run", "health", "task"})
        self.assertEqual(sorted(alerts), [("crash", "max_restarts"), ("crash", "service_restarted"),
                                          ("tree", "service_restarted")])  # restarts warn once (deduped)


class ReadOnlyTowardCode(unittest.TestCase):
    def test_runtime_modules_open_files_only_for_reading(self):
        for name in RUNTIME + ["../jarvis_gui/runtime.py"]:
            path = SRC / "jarvis_engine" / name
            tree = ast.parse(path.read_text(encoding="utf-8"))
            with self.subTest(module=name):
                for n in ast.walk(tree):
                    if not isinstance(n, ast.Call):
                        continue
                    fn = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
                    owner = getattr(getattr(n.func, "value", None), "id", "")
                    if owner in ("os", "shutil"):  # os.replace, shutil.rmtree, ... (str.replace is not a write)
                        self.assertNotIn(fn, WRITE_CALLS, "%s calls %s.%s (line %d)" % (name, owner, fn, n.lineno))
                    self.assertNotIn(fn, PATH_WRITES, "%s calls .%s (line %d)" % (name, fn, n.lineno))
                    if isinstance(n.func, ast.Name) and fn == "open":  # the builtin (store.open() is the guarded DB)
                        modes = [a.value for a in n.args[1:2] if isinstance(a, ast.Constant)]
                        modes += [k.value.value for k in n.keywords if k.arg == "mode" and isinstance(k.value, ast.Constant)]
                        self.assertTrue(modes and all(m in ("r", "rb") for m in modes),
                                        "%s line %d opens a file for writing" % (name, n.lineno))

    def test_no_rollback_or_self_update_exists(self):
        text = "".join((SRC / "jarvis_engine" / n).read_text(encoding="utf-8") for n in RUNTIME)
        for word in ("git pull", "git checkout", "pip install", "rollback(", "self_update", "urlopen"):
            self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
