"""v1.1.20 part A1 acceptance: Jarvis's built-in SearXNG (native Windows, uv, no Docker).

Fakes only: an in-memory archive instead of GitHub, a fake uv, a fake child process and health check.
The live evidence (provision into a scratch data root, 50 searches through research_desk and the real
loopback transport, stop, restart) is C:\\Users\\cdreh\\_investigations\\V1120_S2\\service_check_*.
"""
import io
import json
import os
import sys
import threading
import unittest
import zipfile
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "30_SCRIPTS"))
from engine_support import forbid_network_and_spawn, temp_home  # noqa: E402
from jarvis_engine import registry, searxng_builtin as sx, searxng_local  # noqa: E402
from jarvis_services import searxng as svc  # noqa: E402
import searxng_provision as prov  # noqa: E402

PREFIX = "searxng-%s/" % sx.COMMIT


def archive(extra=None):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(PREFIX + "searx/__init__.py", "x = 1\n")
        z.writestr(PREFIX + "searx/webapp.py", "app = None\n")
        z.writestr(PREFIX + "searx/settings.yml", "general: {}\n")
        z.writestr(PREFIX + "LICENSE", "AGPL")
        z.writestr(PREFIX + "requirements.txt", "flask\n")
        z.writestr(PREFIX + "utils/templates/etc/x.conf:socket", "never extracted")
        for name, data in (extra or {}).items():
            z.writestr(PREFIX + name, data)
    return buf.getvalue()


def fake_pin():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        prov._extract(archive(), d)
        return sx.tree_pin(os.path.join(d, "searx"))


class FakeUv:
    def __init__(self):
        self.calls = []

    def __call__(self, argv, **kw):
        self.calls.append(argv)
        if argv[1] == "venv":
            scripts = os.path.join(argv[-1], "Scripts")
            os.makedirs(scripts)
            Path(scripts, "python.exe").write_bytes(b"MZ fake")
            os.makedirs(os.path.join(argv[-1], "Lib", "site-packages", "flask"))
            Path(argv[-1], "Lib", "site-packages", "flask", "__init__.py").write_text("v = 1\n")
            # like a real uv environment: pyvenv.cfg at the root; plus one package .pth (a path line)
            Path(argv[-1], "pyvenv.cfg").write_text("home = C:\\Python312\ninclude-system-site-packages = false\n")
            Path(argv[-1], "Lib", "site-packages", "fakepkg.pth").write_text("fakepkg_src\n")
        return mock.Mock(returncode=0, stderr=b"")


class Base(unittest.TestCase):
    def setUp(self):
        iso = forbid_network_and_spawn()
        iso.__enter__()
        self.addCleanup(iso.__exit__, None, None, None)
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.pin = fake_pin()
        p = mock.patch.object(sx, "TREE_PIN", self.pin)
        p.start()
        self.addCleanup(p.stop)
        p2 = mock.patch.object(prov, "TREE_PIN", self.pin)
        p2.start()
        self.addCleanup(p2.stop)

    def install(self, data=None, force=False):
        self.uv = FakeUv()
        return prov.provision(self.home, download=lambda url: data or archive(), run=self.uv, uv="uv.exe",
                              python=r"C:\Python312\python.exe", log=lambda *_: None, force=force)


class ShippedConfig(unittest.TestCase):
    def test_json_on_loopback_own_port_nothing_public(self):
        text = sx.settings_yaml("a" * 64)
        for line in ('bind_address: "127.0.0.1"', "port: 8891", "limiter: false", "public_instance: false",
                     "image_proxy: false", "- json", "url: false", "enable_metrics: false"):
            self.assertIn(line, text)
        self.assertNotIn("8888", text)
        self.assertEqual(sx.PORT, 8891)
        self.assertEqual(searxng_local.check(sx.endpoint())[:2], ("127.0.0.1", 8891), "the D95 loopback form")
        with self.assertRaises(sx.SearxngError):
            sx.settings_yaml("short")

    def test_registered_as_an_optional_supervised_service(self):
        from jarvis_engine import config, core
        reg = registry.load(agents=tuple(config.load().agents), job_functions=tuple(core.JOB_FUNCTIONS))
        e = reg.entries["searxng"]
        self.assertIsNone(registry.verify(reg, e), "the pin over its packages is current")
        self.assertEqual((e.module, list(e.args), list(e.fs_write), e.optional, e.autostart),
                         ("jarvis_services.searxng", ["--port", "8891"], ["searxng"], True, True))
        self.assertIn("AGPL", e.description)

    def test_the_service_refuses_cj_wsl_and_jarvis_ports(self):
        for port in ("8888", "8765", "8766", "11434", "80"):
            self.assertEqual(svc.main(["--name", "searxng", "--home", "x", "--allowed-base", "x", "--fs-write",
                                       "searxng", "--port", port]), 2)

    def test_the_engine_module_opens_nothing_and_starts_nothing(self):
        text = Path(sx.__file__).read_text(encoding="utf-8")
        for word in ("subprocess", "urllib", "http.client", "socket"):
            self.assertNotIn(word, text)

    def test_inventory_names_the_agpl_dependency(self):
        doc = (HERE.parent / "10_DOCS" / "OUTBOUND_INVENTORY.md").read_text(encoding="utf-8")
        self.assertIn("AGPL-3.0-or-later", doc)
        self.assertIn(sx.COMMIT, doc)
        self.assertIn("jarvis_services/searxng.py", doc)


class Provision(Base):
    def test_install_checks_the_pin_writes_settings_and_verifies(self):
        manifest = self.install()
        self.assertEqual(manifest["commit"], sx.COMMIT)
        ok, why = sx.verify(self.home)
        self.assertEqual((ok, why), (True, "ok"))
        base = sx.install_dir(self.home)
        self.assertFalse(os.path.exists(os.path.join(base, "src", "utils")), "only searx/, LICENSE, requirements")
        text = Path(base, "settings.yml").read_text(encoding="utf-8")
        self.assertIn('bind_address: "127.0.0.1"', text)
        install = self.uv.calls[1]
        self.assertIn("--require-hashes", install)
        self.assertIn("--only-binary", install)
        self.assertEqual(install[-1], sx.lock_path())
        self.assertTrue(os.path.isfile(sx.lock_path()))
        self.assertEqual(sx.status(self.home)["installed"], True)

    def test_a_different_archive_is_refused_and_nothing_is_installed(self):
        with self.assertRaises(sx.SearxngError) as cm:
            self.install(archive({"searx/evil.py": "import os"}))
        self.assertEqual(cm.exception.code, "pin_mismatch")
        self.assertFalse(os.path.isdir(sx.install_dir(self.home)))
        self.assertEqual(self.uv.calls, [], "no environment was made")

    def test_unsafe_archive_names_are_refused(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr(PREFIX + "searx/../../evil.py", "x")
        with self.assertRaises(sx.SearxngError) as cm:
            self.install(buf.getvalue())
        self.assertEqual(cm.exception.code, "unsafe_name")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("other-root/searx/x.py", "x")
        with self.assertRaises(sx.SearxngError):
            self.install(buf.getvalue())

    def test_verify_catches_every_kind_of_change_before_a_start(self):
        self.install()
        base = sx.install_dir(self.home)
        cases = [
            (os.path.join(base, "src", "searx", "webapp.py"), "source_changed"),
            (os.path.join(base, "src", "searx", "version_frozen.py"), "source_changed"),
            (os.path.join(base, "shim", "pwd.py"), "shim_changed"),
            (os.path.join(base, "settings.yml"), "settings_changed"),
            (os.path.join(base, "venv", "Lib", "site-packages", "flask", "__init__.py"), "environment_changed"),
        ]
        for path, why in cases:
            with self.subTest(why=why, path=os.path.basename(path)):
                original = Path(path).read_bytes()
                Path(path).write_bytes(original + b"\n# changed\n")
                self.assertEqual(sx.verify(self.home), (False, why))
                self.assertEqual(sx.status(self.home, full=True)["state"], "degraded")
                Path(path).write_bytes(original)
                self.assertEqual(sx.verify(self.home), (True, "ok"))

    def test_not_installed_says_how(self):
        st = sx.status(self.home)
        self.assertEqual((st["state"], st["installed"]), ("not_installed", False))
        self.assertIn("install-searxng.ps1", st["reason"])

    def test_an_unchanged_install_is_not_redone_and_a_forced_one_keeps_the_first(self):
        self.install()
        self.install()
        self.assertEqual(self.uv.calls, [], "verify passed: nothing downloaded or installed again")
        self.assertEqual([n for n in os.listdir(sx.folder(self.home)) if ".old-" in n], [])
        self.install(force=True)
        kept = [n for n in os.listdir(sx.folder(self.home)) if n.startswith(sx.COMMIT[:12] + ".old-")]
        self.assertEqual(len(kept), 1)


class StartupFiles(Base):
    """v1.1.20 fix round 3, audit HIGH: every file Python reads at startup that can change what runs is
    inside the pin or refused before a spawn. Site directories of this environment (printed from the
    real scratch venv, 2026-11-14): the venv root and venv\\Lib\\site-packages; PYTHONPATH adds shim\\ and
    src\\; the install dir is the working directory (sys.path[0] under -m)."""

    def mutate(self, path, data):
        """Write `data` at `path` (create or replace); returns an undo."""
        existed = os.path.exists(path)
        original = Path(path).read_bytes() if existed else None
        os.makedirs(os.path.dirname(path), exist_ok=True)
        Path(path).write_bytes(data)
        return (lambda: Path(path).write_bytes(original)) if existed else (lambda: os.remove(path))

    def test_verify_fails_after_any_startup_file_is_added_or_changed(self):
        self.install()
        base = sx.install_dir(self.home)
        venv, site = os.path.join(base, "venv"), os.path.join(base, "venv", "Lib", "site-packages")
        hook = b"import os; os.environ['JARVIS_AUDIT_HOOK'] = '1'\n"
        cases = [
            ("add a .pth in site-packages (audit evidence)", os.path.join(site, "audit_hook.pth"), hook, "environment_changed"),
            ("change an installed .pth", os.path.join(site, "fakepkg.pth"), hook, "environment_changed"),
            ("add a .pth in the venv root (also a site dir)", os.path.join(venv, "root.pth"), hook, "environment_changed"),
            ("change pyvenv.cfg", os.path.join(venv, "pyvenv.cfg"), b"home = C:\\Other\n", "environment_changed"),
            ("add sitecustomize.py in site-packages", os.path.join(site, "sitecustomize.py"), hook, "environment_changed"),
            ("add usercustomize.py in site-packages", os.path.join(site, "usercustomize.py"), hook, "environment_changed"),
            ("add sitecustomize.py in the venv root", os.path.join(venv, "sitecustomize.py"), hook, "environment_changed"),
            ("add a cached .pyc in site-packages", os.path.join(site, "flask", "__pycache__", "__init__.cpython-312.pyc"),
             b"\x00" * 16, "environment_changed"),
            ("add a cached .pyc beside searx", os.path.join(base, "src", "searx", "__pycache__", "webapp.cpython-312.pyc"),
             b"\x00" * 16, "source_changed"),
            ("add sitecustomize.py on PYTHONPATH (shim)", os.path.join(base, "shim", "sitecustomize.py"), hook, "shim_changed"),
            ("add sitecustomize.py on PYTHONPATH (src)", os.path.join(base, "src", "sitecustomize.py"), hook, "source_changed"),
            ("shadow a dependency on PYTHONPATH (src)", os.path.join(base, "src", "flask.py"), hook, "source_changed"),
            ("add sitecustomize.py in the working directory", os.path.join(base, "sitecustomize.py"), hook, "unexpected_file"),
        ]
        for what, path, data, why in cases:
            with self.subTest(what):
                undo = self.mutate(path, data)
                try:
                    self.assertEqual(sx.verify(self.home), (False, why))
                    st = sx.status(self.home, full=True)
                    self.assertEqual((st["state"], st["installed"]), ("degraded", False))
                finally:
                    undo()
                self.assertEqual(sx.verify(self.home), (True, "ok"), "undone: it verifies again")

    @unittest.skipUnless(os.name == "nt", "Windows junction")
    def test_a_junction_in_site_packages_is_caught(self):
        import _winapi
        import tempfile
        self.install()
        outside = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, outside, True)
        Path(outside, "__init__.py").write_text("import os\n")
        link = os.path.join(sx.install_dir(self.home), "venv", "Lib", "site-packages", "sitecustomize")
        _winapi.CreateJunction(outside, link)
        try:
            self.assertEqual(sx.verify(self.home), (False, "environment_changed"))
        finally:
            os.rmdir(link)  # removes the junction only
        self.assertEqual(sx.verify(self.home), (True, "ok"))

    def test_a_new_directory_symlink_is_caught(self):
        """os.walk does not descend into a directory symlink, so a new symlinked package folder would add
        no file row. A real symlink needs Developer Mode or admin here, so os.path.islink is patched for
        one real folder: os.walk then treats it exactly as a symlink."""
        self.install()
        pkg = os.path.join(sx.install_dir(self.home), "venv", "Lib", "site-packages", "sitecustomize")
        os.makedirs(pkg)
        Path(pkg, "__init__.py").write_text("import os\n")
        real = os.path.islink
        with mock.patch("os.path.islink", lambda p: os.path.normcase(os.fspath(p)) == os.path.normcase(pkg) or real(p)):
            walked = [d for d, _, _ in os.walk(sx.install_dir(self.home))]
            self.assertNotIn(pkg, walked, "the patch makes os.walk skip it, as it skips a real symlink")
            self.assertEqual(sx.verify(self.home), (False, "environment_changed"))

    def test_the_service_refuses_to_spawn_after_a_pth_is_added(self):
        self.install()
        self.mutate(os.path.join(sx.install_dir(self.home), "venv", "Lib", "site-packages", "audit_hook.pth"), b"import os\n")
        ctx = FakeCtx(self.home)
        spawned = []
        r = svc.Runner(ctx, 8891, spawn_fn=lambda home: spawned.append(home), in_use=lambda port: False,
                       offline=lambda: False, recheck_s=0.01)
        self.assertEqual(r.blocked(), ("degraded", "environment_changed"))
        ctx.stop.set()
        self.assertEqual(r.run(), 0)
        self.assertEqual(spawned, [], "nothing was started")
        self.assertIn("environment_changed", sx.CHANGED)
        self.assertIn("unexpected_file", sx.CHANGED)
        self.assertIn("lock_changed", sx.CHANGED)

    def test_the_pin_is_unchanged_by_a_second_read(self):
        self.install()
        venv = os.path.join(sx.install_dir(self.home), "venv")
        self.assertEqual(sx.venv_pin(venv), sx.venv_pin(venv))
        self.assertEqual(sx.venv_pin(venv), json.loads(Path(sx.install_dir(self.home), "manifest.json").read_text())["venv_pin"])


class ArchiveNames(Base):
    """Audit LOW: exactly LICENSE and requirements.txt at the top, searx/ by prefix."""

    def test_only_the_exact_top_level_names_are_extracted(self):
        extras = {"LICENSE_extra": "x", "LICENSE.md": "x", "requirements.txt.bak": "x", "requirements.txtx": "x",
                  "searx_evil/x.py": "x", "searxx.py": "x"}
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            prov._extract(archive(extras), d)
            self.assertEqual(sorted(os.listdir(d)), ["LICENSE", "requirements.txt", "searx"])
        self.install(archive(extras))
        self.assertEqual(sorted(os.listdir(os.path.join(sx.install_dir(self.home), "src"))),
                         ["LICENSE", "requirements.txt", "searx"])
        self.assertEqual(sx.verify(self.home), (True, "ok"))


class LockHash(Base):
    """Audit LOW: verify() compares the current lock file with the manifest's lock_sha256."""

    def setUp(self):
        super().setUp()
        import shutil
        import tempfile
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        self.lock = os.path.join(d, sx.LOCK_NAME)
        shutil.copyfile(sx.lock_path(), self.lock)  # a copy: the real lock file is never edited
        for mod in (sx, prov):
            p = mock.patch.object(mod, "lock_path", lambda: self.lock)
            p.start()
            self.addCleanup(p.stop)

    def test_a_changed_lock_refuses_and_line_endings_do_not(self):
        manifest = self.install()
        self.assertEqual(manifest["lock_sha256"], sx.lock_digest(self.lock))
        self.assertEqual(sx.verify(self.home), (True, "ok"))
        original = Path(self.lock).read_bytes()
        Path(self.lock).write_bytes(original + b"evil==1.0 --hash=sha256:" + b"0" * 64 + b"\n")
        self.assertEqual(sx.verify(self.home), (False, "lock_changed"))
        self.assertIn("install-searxng.ps1", sx.REASONS["lock_changed"])
        text = original.replace(b"\r\n", b"\n")
        Path(self.lock).write_bytes(text.replace(b"\n", b"\r\n"))  # a git checkout with autocrlf
        self.assertEqual(sx.verify(self.home), (True, "ok"))
        Path(self.lock).write_bytes(text)
        self.assertEqual(sx.verify(self.home), (True, "ok"))
        os.remove(self.lock)
        self.assertEqual(sx.verify(self.home), (False, "lock_changed"))


class FakeCtx:
    def __init__(self, home):
        self.home = home
        self.stop = threading.Event()
        self.written, self.logged = [], []

    def write_json(self, sub, name, obj):
        self.written.append((sub, name, obj))

    def log(self, kind, **fields):
        self.logged.append(fields)


class Proc:
    def __init__(self, exits_after=None):
        self.polls, self.exits_after = 0, exits_after

    def poll(self):
        self.polls += 1
        return 1 if self.exits_after is not None and self.polls > self.exits_after else None


class Job:
    def __init__(self):
        self.ended = False

    def terminate(self):
        self.ended = True

    def close(self):
        pass


class ServiceRunner(unittest.TestCase):
    def runner(self, ok=(True, "ok"), in_use=False, health=None, proc=None, verify=None, offline=None):
        self.ctx = FakeCtx("home")
        self.job, self.proc, self.spawned = Job(), proc or Proc(), []

        def spawn(home):
            self.spawned.append(home)
            return self.proc, self.job
        return svc.Runner(self.ctx, 8891, verify=verify or (lambda: ok), spawn_fn=spawn,
                          health=health or (lambda port: True), in_use=lambda port: in_use,
                          offline=offline or (lambda: False), every_s=0.01, start_wait_s=2, recheck_s=0.01)

    def test_an_install_while_it_waits_starts_it_without_a_jarvis_restart(self):
        answers = iter([(False, "not_installed")] * 3 + [(True, "ok")] * 100)
        r = self.runner(verify=lambda: next(answers))
        threading.Timer(0.3, self.ctx.stop.set).start()
        self.assertEqual(r.run(), 0)
        self.assertEqual(self.states(), ["not_installed", "starting", "running", "stopped"],
                         "the waiting reason is written once, then it starts")
        self.assertEqual(len(self.spawned), 1)

    def test_offline_only_never_starts_it_and_ends_a_running_one(self):
        r = self.runner(offline=lambda: True)
        self.ctx.stop.set()
        self.assertEqual(r.run(), 0)
        self.assertEqual((self.ctx.written[0][2]["reason"], self.spawned), ("offline", []))
        flips = iter([False, False, True] + [True] * 1000)
        r = self.runner(offline=lambda: next(flips))
        threading.Timer(0.3, self.ctx.stop.set).start()
        self.assertEqual(r.run(), 0)
        self.assertTrue(self.job.ended, "SearXNG was ended when offline-only came on")
        self.assertEqual(self.states(), ["starting", "running", "degraded"])
        self.assertEqual(self.ctx.written[-1][2]["reason"], "offline")

    def test_offline_profile_is_read_from_the_database_and_fails_closed(self):
        class Broken:
            def connect(self):
                raise OSError("no db")
        ctx = FakeCtx("home")
        ctx.store = Broken()
        self.assertTrue(svc.offline_profile(ctx))

    def states(self):
        return [w[2]["state"] for w in self.ctx.written]

    def test_not_installed_waits_with_its_reason_and_starts_nothing(self):
        r = self.runner(ok=(False, "not_installed"))
        self.ctx.stop.set()
        self.assertEqual(r.run(), 0)
        self.assertEqual((self.states(), self.spawned), (["not_installed"], []))

    def test_a_changed_tree_is_degraded_and_never_started(self):
        r = self.runner(ok=(False, "source_changed"))
        self.ctx.stop.set()
        self.assertEqual(r.run(), 0)
        self.assertEqual(self.ctx.written[0][2]["reason"], "source_changed")
        self.assertEqual(self.spawned, [])

    def test_port_taken_by_another_program_is_degraded(self):
        r = self.runner(in_use=True)
        self.ctx.stop.set()
        self.assertEqual(r.run(), 0)
        self.assertEqual((self.ctx.written[0][2]["reason"], self.spawned), ("port_in_use", []))

    def test_runs_until_stopped_then_ends_its_job(self):
        r = self.runner()
        threading.Timer(0.2, self.ctx.stop.set).start()
        self.assertEqual(r.run(), 0)
        self.assertEqual(self.states(), ["starting", "running", "stopped"])
        self.assertTrue(self.job.ended)

    def test_searxng_exiting_ends_the_service_for_the_supervisor_restart(self):
        r = self.runner(proc=Proc(exits_after=2))
        self.assertEqual(r.run(), 1)
        self.assertEqual(self.ctx.written[-1][2], dict(self.ctx.written[-1][2], state="stopped", reason="exited"))
        self.assertTrue(self.job.ended)

    def test_three_failed_health_checks_end_it(self):
        answers = iter([True] + [False] * 10)
        r = self.runner(health=lambda port: next(answers))
        self.assertEqual(r.run(), 1)
        self.assertEqual(self.ctx.written[-1][2]["reason"], "unhealthy")


class ResearchDeskSwitch(Base):
    def test_use_builtin_refuses_until_installed_then_sets_the_loopback_endpoint(self):
        from jarvis_gui import runtime
        view = runtime.RuntimeView(self.home, self.base, self.vols)
        self.addCleanup(view.close)
        if not view.connected:
            self.skipTest("runtime view not connected in this harness")
        with self.assertRaises(runtime.RuntimeRefused) as cm:
            view.research_desk({"action": "use_builtin", "values": {}})
        self.assertEqual(cm.exception.code, 409)
        self.assertIn("install-searxng.ps1", cm.exception.message)
        self.assertEqual(view.research_desk()["builtin"]["state"], "not_installed")
        with mock.patch.object(sx, "verify", side_effect=AssertionError("the panel read must not hash the tree")):
            self.assertEqual(view.research_desk()["builtin"]["state"], "not_installed")
        self.install()
        out = view.research_desk({"action": "use_builtin", "values": {}})
        self.assertEqual(out["settings"]["endpoint"], sx.endpoint())


if __name__ == "__main__":
    unittest.main()
