"""Audit S3-1 (HIGH): a service may run only the code its committed entry approved.

Each test started as the audit's probe (70_LOGS/audit_step3_shipped_pin.py, audit_step3_probes.py)
and failed against b755584 before the fix. Real fixture processes from a jx-* temp code root; every
"unapproved code ran" check is a marker file the planted module would write if it were executed."""
import os
import signal
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import config_dict, temp_home  # noqa: E402
from runtime_support import FakeClock, FixtureCode, only_launcher_spawns, wait_dead, wait_for  # noqa: E402
from jarvis_engine import actionlog, approvals, config, core, registry, supervisor  # noqa: E402

MARK = 'open(%r, "w").write("unapproved code ran")\n'


class Recorder:
    def __init__(self):
        self.rows = []

    def __call__(self, kind, node, actor, **f):
        self.rows.append(dict(f, kind=kind, node=node, actor=actor))


class Base(unittest.TestCase):
    def setUp(self):
        self.fx = FixtureCode()
        self.clock = FakeClock()
        self.ev = Recorder()
        self.held = []
        self.pids = set()
        self.marker = os.path.join(self.fx.out, "unapproved.txt")
        self._iso = only_launcher_spawns()
        self._iso.__enter__()

    def tearDown(self):
        try:
            if getattr(self, "sup", None):
                self.sup.stop_all("supervisor", "teardown")
            for pid in self.pids:
                self.assertTrue(wait_dead(pid), "fixture process %d still running" % pid)
        finally:
            self._iso.__exit__(None, None, None)
            self.fx.__exit__()

    def make(self, services):
        reg = self.fx.load(services)
        self.sup = supervisor.Supervisor(reg, "C:\\unused-home", "C:\\unused-base", events=self.ev, clock=self.clock,
                                         grace_s=2.0, hold=lambda *a: self.held.append(a))
        return self.sup

    def pid(self, name):
        p = self.sup.status()[name]["pid"]
        if p:
            self.pids.add(p)
        return p

    def plant(self, rel, text):
        path = Path(self.fx.root, *rel.split("/"))
        path.write_text(text, encoding="utf-8")
        return path

    def prepend(self, module, text):
        path = Path(self.fx.root, "fx_services", module + ".py")
        path.write_text(text + path.read_text(encoding="utf-8"), encoding="utf-8")


class ShadowedStdlib(Base):
    def test_a_planted_datetime_module_is_refused_and_never_runs(self):
        """The audit's shipped-pin probe: datetime.py next to the approved packages."""
        self.prepend("sleeper", "import datetime\n")
        sup = self.make({"svc": self.fx.service("sleeper")})
        self.plant("datetime.py", MARK % self.marker + "raise SystemExit(0)\n")
        self.assertFalse(sup.start("svc"))
        self.assertEqual(sup.status()["svc"]["state"], "held")
        self.assertEqual(self.ev.rows[-1]["code"], "shadowed")
        self.assertEqual([h[:3] for h in self.held], [("svc", "launch", "shadowed")])
        self.assertFalse(wait_for(lambda: os.path.exists(self.marker), 2))
        self.assertEqual(sup.pids(), [])

    def test_a_shadowing_package_folder_is_refused_too(self):
        sup = self.make({"svc": self.fx.service("sleeper")})
        Path(self.fx.root, "json").mkdir()
        self.plant("json/__init__.py", MARK % self.marker)
        self.assertFalse(sup.start("svc"))
        self.assertEqual(self.ev.rows[-1]["code"], "shadowed")

    def test_an_approved_package_may_not_be_named_like_the_standard_library(self):
        Path(self.fx.root, "logging").mkdir()
        self.plant("logging/__init__.py", "")
        self.plant("logging/svc.py", "")
        with self.assertRaises(registry.RegistryError):
            self.fx.load({"svc": dict(self.fx.service("sleeper"), module="fx_services.sleeper",
                                      packages=["fx_services", "logging"])})


class UnapprovedImports(Base):
    def test_an_optional_import_outside_the_approved_packages_is_not_loadable(self):
        """The audit's optional-import probe: the module is added next to the packages afterwards."""
        self.prepend("sleeper", "try:\n    import audit_optional\nexcept ImportError:\n    pass\n")
        sup = self.make({"svc": self.fx.service("sleeper")})
        self.plant("audit_optional.py", MARK % self.marker)
        self.assertTrue(sup.start("svc"))  # its code is unchanged, so it runs ...
        self.pid("svc")
        self.fx.pid_file("sleeper.%d.pid" % self.pid("svc"))
        self.assertFalse(os.path.exists(self.marker))  # ... but the unapproved module was never loaded

    def test_a_new_module_inside_an_approved_package_is_refused(self):
        self.prepend("sleeper", "try:\n    from fx_services import audit_optional\nexcept ImportError:\n    pass\n")
        sup = self.make({"svc": self.fx.service("sleeper")})
        self.plant("fx_services/audit_optional.py", MARK % self.marker)
        self.assertFalse(sup.start("svc"))
        self.assertEqual((self.ev.rows[-1]["code"], sup.status()["svc"]["state"]), ("changed", "held"))
        self.assertFalse(wait_for(lambda: os.path.exists(self.marker), 2))

    def test_compiled_files_are_never_loaded(self):
        """A planted .pyc beside an approved package's source is ignored: only .py source is read."""
        import py_compile
        self.prepend("sleeper", "try:\n    from fx_services import compiled_only\nexcept ImportError:\n    pass\n")
        src = self.plant("compiled_only.py", MARK % self.marker)
        py_compile.compile(str(src), cfile=os.path.join(self.fx.root, "fx_services", "compiled_only.pyc"))
        os.remove(src)
        sup = self.make({"svc": self.fx.service("sleeper")})
        self.assertTrue(sup.start("svc"))
        self.fx.pid_file("sleeper.%d.pid" % self.pid("svc"))
        self.assertFalse(os.path.exists(self.marker))


class BetweenStarts(Base):
    def test_a_file_appearing_between_starts_refuses_the_restart(self):
        sup = self.make({"svc": self.fx.service("sleeper")})
        self.assertTrue(sup.start("svc"))
        first = self.pid("svc")
        self.plant("fx_services/late.py", "x = 1\n")  # new, never imported: the approved tree changed
        os.kill(first, signal.SIGTERM)
        self.assertTrue(wait_for(lambda: sup.poll() or sup.status()["svc"]["state"] == "backoff"))
        self.clock.advance(60)
        sup.poll()
        self.assertEqual(sup.status()["svc"]["state"], "held")
        self.assertEqual([r["kind"] for r in self.ev.rows], ["start", "exit", "refuse"])
        self.assertEqual(self.ev.rows[-1]["code"], "changed")
        self.assertEqual([h[:3] for h in self.held], [("svc", "launch", "changed")])
        self.assertEqual(sup.pids(), [])

    def test_a_removed_file_refuses_the_restart(self):
        self.plant("fx_services/extra.py", "x = 1\n")
        sup = self.make({"svc": self.fx.service("sleeper")})
        self.assertTrue(sup.start("svc"))
        os.remove(os.path.join(self.fx.root, "fx_services", "extra.py"))
        os.kill(self.pid("svc"), signal.SIGTERM)
        self.assertTrue(wait_for(lambda: sup.poll() or sup.status()["svc"]["state"] == "backoff"))
        self.clock.advance(60)
        sup.poll()
        self.assertEqual(sup.status()["svc"]["state"], "held")


class AtLoad(unittest.TestCase):
    def test_a_changed_tree_at_load_is_held_and_logged_by_the_core(self):
        with FixtureCode() as fx, temp_home() as (base, home, vols), only_launcher_spawns():
            services = {"svc": fx.service("sleeper")}
            Path(fx.root, "fx_services", "late.py").write_text("x = 1\n")  # after the pin was taken
            reg = fx.load(services)
            self.assertEqual(reg.load_problems, {"svc": "changed"})
            c = core.Core(home, reg, allowed_base=base, resolver=vols, cfg=config.load(config_dict()))
            try:
                c.start()
                self.assertEqual(c.sup.status()["svc"]["state"], "held")
                rows = [(r["kind"], r["node"], r["code"], r["detail"]) for r in actionlog.rows(c.conn)]
                self.assertIn(("refuse", "svc", "changed", "at=load"), rows)
                self.assertEqual([(h["node"], h["reason"]) for h in approvals.held_items(c.conn)], [("svc", "changed")])
                self.assertEqual(c.sup.pids(), [])
            finally:
                c.shutdown()


class Interpreter(unittest.TestCase):
    def test_services_run_isolated_with_only_the_standard_library_on_the_path(self):
        with FixtureCode() as fx, only_launcher_spawns():
            reg = fx.load({"svc": fx.service("argecho")})
            from jarvis_engine import launcher
            argv = launcher.build_argv(reg.entries["svc"], "C:\\h", "C:\\b", (), code_root=reg.code_root,
                                       names=reg.entries["svc"].packages)
            self.assertEqual(argv[1:3], ["-I", "-B"])
            got = launcher.launch(reg, reg.entries["svc"], "C:\\h", "C:\\b", "fp")
            try:
                import json
                self.assertTrue(wait_for(lambda: os.path.exists(os.path.join(fx.out, "argv.json"))))
                seen = json.loads(Path(fx.out, "argv.json").read_text())
                self.assertEqual(seen["flags"], {"isolated": 1, "dont_write_bytecode": 1, "no_user_site": 1,
                                                 "ignore_environment": 1})
                base = os.path.normcase(sys.base_prefix)
                for p in seen["path"]:
                    n = os.path.normcase(p)
                    self.assertTrue(n.startswith(base + os.sep) and "site-packages" not in n, p)
                self.assertNotIn(os.path.normcase(fx.root), [os.path.normcase(p) for p in seen["path"]])
            finally:
                got.proc.stdin.close()
                got.proc.wait(15)
                got.job.close()
            self.assertTrue(wait_dead(got.pid))


if __name__ == "__main__":
    unittest.main()
