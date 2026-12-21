"""Step 3 component 1: the service registry and the one fixed launcher (STEP3_DESIGN section 2).

Fixture code roots are disposable jx-* temp folders; the fixture service only records its own
argv/env/cwd into its temp folder and exits on stdin EOF."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from runtime_support import FixtureCode, only_launcher_spawns, wait_dead, wait_for  # noqa: E402
from jarvis_engine import launcher, registry  # noqa: E402
from jarvis_engine.registry import RegistryError  # noqa: E402


class Load(unittest.TestCase):
    def setUp(self):
        self.fx = FixtureCode()

    def tearDown(self):
        self.fx.__exit__()

    def test_shipped_registry_loads(self):
        from jarvis_engine import config
        from jarvis_engine import core
        reg = registry.load(agents=tuple(config.load().agents), job_functions=tuple(core.JOB_FUNCTIONS))
        self.assertEqual(sorted(e.name for e in reg.jobs()), ["alert-dispatch", "backup", "digest", "heartbeat", "self-check"])
        self.assertEqual(reg.code_root, registry.CODE_ROOT)
        # + S4B-05: the approved acceptance fixture (autostart false; test_acceptance.py)
        # + Step 5: the prospecting team, all three autostart false (test_team_runtime.py Shipped)
        # + v1.1.20 A1: searxng, Jarvis's built-in search (autostart, optional: a failure is only a warning)
        self.assertEqual(sorted(e.name for e in reg.services()), ["acceptance-fixture", "aitools-watcher",
                                                                  "dashboard", "prospecting-manager", "research-agent", "sample-maker",
                                                                  "searxng", "site-finder"])  # + D33 part 9: research-agent
        self.assertEqual([e.name for e in reg.services() if e.autostart], ["aitools-watcher", "dashboard", "searxng"])  # D37
        self.assertEqual([e.name for e in reg.services() if e.optional], ["dashboard", "searxng"])
        for e in reg.services():
            with self.subTest(service=e.name):
                self.assertTrue(e.module.startswith("jarvis_services."))
                # the approved trees hold every in-repo file the service runs (S3-1: and every other .py in them)
                self.assertLessEqual(set(registry.closure(registry.CODE_ROOT, e.module)),
                                     set(registry.manifest(registry.CODE_ROOT, e.packages, e.extra_files)))
                self.assertTrue(registry.program_ok(reg, e), "the committed pin does not match the code: now %s"
                                % registry.tree_pin(registry.CODE_ROOT, e.packages, e.extra_files))
        self.assertEqual(reg.load_problems, {})

    def test_closure_follows_relative_and_absolute_imports(self):
        files = registry.closure(registry.CODE_ROOT, "jarvis_services.aitools_watcher")
        for f in ("jarvis_services/__init__.py", "jarvis_services/base.py", "jarvis_gui/collect.py", "jarvis_gui/guard.py",
                  "jarvis_engine/dataroot.py", "jarvis_engine/pause.py"):
            self.assertIn(f, files)
        # The read-only watcher must not acquire AI/remote-source composition through its
        # shared service base. Keep this architectural boundary, including lazy imports.
        for forbidden in ('wrapper','production','pilot','public_fetch','providers'):
            self.assertNotIn('jarvis_engine/'+forbidden+'.py', files)
        finder = registry.closure(registry.CODE_ROOT, 'jarvis_services.site_finder')
        self.assertIn('jarvis_engine/pilot.py', finder)
        self.assertNotIn('jarvis_engine/wrapper.py', finder)
        self.assertNotIn('jarvis_engine/production.py', finder)

    def test_a_valid_fixture_registry(self):
        reg = self.fx.load({"svc": self.fx.service("sleeper")})
        e = reg.entries["svc"]
        self.assertEqual((e.kind, e.parent, e.module, e.restart), ("service", "jarvis", "fx_services.sleeper", "always"))
        self.assertTrue(registry.program_ok(reg, e))

    def test_refusals_refuse_the_whole_registry(self):
        good = self.fx.service("sleeper")
        bad = {
            "unknown key": dict(good, shell="cmd /c"),
            "module outside the prefix": dict(good, module="os"),
            "module outside its packages": dict(good, packages=["other"]),
            "missing module file": dict(good, module="fx_services.nope"),
            "missing package": dict(good, packages=["fx_services", "nope"]),
            "dotdot package": dict(good, packages=["fx_services", ".."]),
            "nested package path": dict(good, packages=["fx_services/sub"]),
            "old single-file list": dict(good, files=["fx_services/__init__.py", "fx_services/sleeper.py"]),
            "extra file in a folder": dict(good, extra_files=["fx_services/x.py"]),
            "stdlib-named package": dict(good, packages=["fx_services", "json"]),
            "bad sha": dict(good, sha256="00"),
            "shell text in args": dict(good, args=["a b"]),
            "metachar in args": dict(good, args=["x&calc"]),
            "launcher-owned arg": dict(good, args=["--home", "C:\\x"]),
            "launcher-owned name": dict(good, args=["--name", "other"]),
            "bad restart": dict(good, restart="sometimes"),
            "unknown parent": dict(good, parent="nobody"),
            "bad class": dict(good, data_class="secret"),
            "bad fs name": dict(good, fs_write=["..\\x"]),
            "negative cap": dict(good, cap_per_day=-1),
        }
        for what, entry in bad.items():
            with self.subTest(what=what), self.assertRaises(RegistryError):
                self.fx.load({"ok": good, "svc": entry})

    def test_parents_loops_and_names(self):
        a = self.fx.service("sleeper", parent="b")
        b = self.fx.service("sleeper", parent="a")
        with self.assertRaisesRegex(RegistryError, "loop"):
            self.fx.load({"a": a, "b": b})
        with self.assertRaises(RegistryError):
            self.fx.load({"jarvis": self.fx.service("sleeper")})  # clashes with the root agent
        with self.assertRaises(RegistryError):
            self.fx.load({"Bad Name": self.fx.service("sleeper")})
        child = self.fx.service("sleeper", parent="mgr")
        reg = self.fx.load({"mgr": self.fx.service("sleeper"), "child": child})
        self.assertEqual(reg.entries["child"].parent, "mgr")

    def test_jobs(self):
        job = {"function": "selfcheck", "every_s": 300, "parent": "jarvis", "runs_while_paused": True, "effects": "none"}
        reg = self.fx.load(jobs={"self-check": job}, job_functions=("selfcheck",))
        self.assertEqual(reg.jobs()[0].every_s, 300)
        for what, d in {"unknown function": dict(job, function="os_system"),
                        "both schedules": dict(job, daily="06:00"),
                        "bad daily": {"function": "selfcheck", "daily": "25:00", "parent": "jarvis"},
                        "effects while paused": dict(job, effects="local")}.items():
            with self.subTest(what=what), self.assertRaises(RegistryError):
                self.fx.load(jobs={"j": d}, job_functions=("selfcheck",))

    def test_a_linked_or_oversized_registry_is_refused(self):
        path = self.fx.write_registry({})
        Path(path).write_bytes(b" " * (registry.MAX_REGISTRY_BYTES + 1))
        with self.assertRaises(RegistryError):
            registry.load(path, code_root=self.fx.root, module_prefix="fx_services.")
        os.remove(path)
        real = Path(self.fx.root, "real")
        real.mkdir()
        Path(real, "x.py").write_text("x = 1\n")  # a real file: only the link is wrong
        link = Path(self.fx.root, "linked")
        cp = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(real)], capture_output=True)
        if cp.returncode:
            self.skipTest("could not create a junction")
        try:
            with self.assertRaises(RegistryError):  # a pinned file reached through a junction
                self.fx.load({"svc": dict(self.fx.service("sleeper"), packages=["fx_services", "linked"])})
            Path(real, "__init__.py").write_text("")
            inner = Path(self.fx.root, "fx_services", "inner")
            cp = subprocess.run(["cmd", "/c", "mklink", "/J", str(inner), str(real)], capture_output=True)
            self.assertEqual(cp.returncode, 0)
            try:
                with self.assertRaises(RegistryError):  # a junction inside an approved tree
                    self.fx.load({"svc": self.fx.service("sleeper")})
            finally:
                os.rmdir(inner)
        finally:
            os.rmdir(link)


class Pin(unittest.TestCase):
    def test_pin_changes_with_the_code_and_ignores_line_endings(self):
        with FixtureCode() as fx:
            files = ["fx_services/__init__.py", "fx_services/sleeper.py"]
            path = Path(fx.root, "fx_services", "sleeper.py")
            text = path.read_bytes().replace(b"\r\n", b"\n")
            path.write_bytes(text)
            p1 = registry.pin(fx.root, files)
            path.write_bytes(text.replace(b"\n", b"\r\n"))
            self.assertEqual(registry.pin(fx.root, files), p1)  # CRLF checkout pins the same
            path.write_bytes(text + b"\n# changed\n")
            self.assertNotEqual(registry.pin(fx.root, files), p1)

    def test_tool_pin_ignores_powershell_checkout_line_endings(self):
        with FixtureCode() as fx:
            path = Path(fx.root, "fx_services", "backup-crypto.ps1")
            lf = b"param([string]$Mode)\nWrite-Output $Mode\n"
            path.write_bytes(lf)
            pinned = registry.pin(fx.root, ["fx_services/backup-crypto.ps1"])
            path.write_bytes(lf.replace(b"\n", b"\r\n"))
            self.assertEqual(registry.pin(fx.root, ["fx_services/backup-crypto.ps1"]), pinned)

    def test_program_ok_and_fingerprint(self):
        with FixtureCode() as fx:
            reg = fx.load({"svc": fx.service("sleeper")})
            e = reg.entries["svc"]
            self.assertTrue(registry.program_ok(reg, e))
            fp = registry.fingerprint(e)
            self.assertEqual(fp, registry.fingerprint(e))
            Path(fx.root, "fx_services", "sleeper.py").write_text("print('changed')\n")
            self.assertFalse(registry.program_ok(reg, e))
            os.remove(os.path.join(fx.root, "fx_services", "sleeper.py"))
            self.assertFalse(registry.program_ok(reg, e))  # unreadable counts as changed


class Launcher(unittest.TestCase):
    def test_argv_shape_env_and_cwd(self):
        with FixtureCode() as fx:
            reg = fx.load({"svc": fx.service("argecho", args=["--interval", "5"])})
            e = reg.entries["svc"]
            argv = launcher.build_argv(e, "C:\\Jarvis\\h", "C:\\Jarvis", ("watcher",), code_root=reg.code_root,
                                       names=registry.importable(e))
            self.assertEqual(argv[:8], [sys.executable, "-I", "-B", "-c", launcher.BOOT, reg.code_root, "fx_services",
                                        "fx_services.argecho"])
            self.assertEqual(argv[-8:], ["--name", "svc", "--home", "C:\\Jarvis\\h", "--allowed-base", "C:\\Jarvis",
                                         "--fs-write", "watcher"])
            environ = dict(os.environ, GROQ_API_KEY="sk-marker", PYTHONPATH="C:\\evil", JARVIS_SECRET="x")
            with only_launcher_spawns():
                got = launcher.launch(reg, e, "C:\\Jarvis\\h", "C:\\Jarvis", "fp", fs_write=("watcher",), environ=environ)
            try:
                seen = json.loads(Path(fx.out, "argv.json").read_text()) if wait_for(
                    lambda: os.path.exists(os.path.join(fx.out, "argv.json"))) else None
                self.assertIsNotNone(seen)
                self.assertEqual(seen["argv"], argv[8:])
                self.assertEqual(os.path.normcase(seen["cwd"]), os.path.normcase(reg.code_root))
                for k in ("GROQ_API_KEY", "PYTHONPATH", "JARVIS_SECRET"):
                    self.assertNotIn(k, seen["env"])
                self.assertLessEqual(set(seen["env"]), set(launcher.ENV_KEEP))
            finally:
                got.proc.stdin.close()
                got.proc.wait(15)
                got.job.close()
            self.assertTrue(wait_dead(got.pid))

    def test_never_a_shell_and_only_services(self):
        calls = []

        def popen(argv, **kw):
            calls.append((argv, kw))
            raise OSError("not really")

        with FixtureCode() as fx:
            reg = fx.load({"svc": fx.service("sleeper")}, jobs={"j": {"function": "f", "every_s": 5, "parent": "jarvis"}},
                          job_functions=("f",))
            with self.assertRaises(launcher.LaunchError) as cm:
                launcher.launch(reg, reg.entries["svc"], "C:\\h", "C:\\b", "fp", popen=popen)
            self.assertEqual(cm.exception.reason, "spawn_failed")
            argv, kw = calls[0]
            self.assertIsInstance(argv, list)
            self.assertFalse(kw["shell"])
            self.assertEqual(kw["stdin"], subprocess.PIPE)
            with self.assertRaises(launcher.LaunchError):
                launcher.launch(reg, reg.entries["j"], "C:\\h", "C:\\b", "fp", popen=popen)  # a job is not launched

    def test_the_spawn_guard_refuses_anything_else(self):
        with self.assertRaises(AssertionError):
            with only_launcher_spawns():
                with self.assertRaises(PermissionError):
                    subprocess.Popen(["cmd", "/c", "echo"])


if __name__ == "__main__":
    unittest.main()
