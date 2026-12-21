"""GUI alpha: Open in terminal. Every fixture is created here, in a temp dir; Popen is a fake,
so no real terminal is ever opened by these tests."""
import http.client
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_gui import server, terminal  # noqa: E402

WT = r"C:\Fake\WindowsApps\wt.exe"


class FakePopen:
    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail

    def __call__(self, args, **kwargs):
        if self.fail:
            raise OSError(2, "The system cannot find the file specified")
        self.calls.append((args, kwargs))
        return object()


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class Env:
    """Mutable fixture state shared by the server, the launcher and the tests."""

    def __init__(self):
        self.label = "AITOOLS"
        self.wt = WT

    def label_reader(self, root):
        return self.label

    def which(self, name):
        return self.wt if name == "wt.exe" else None


class TerminalEndpoint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        for name in ("proj", "other", "spaced name"):
            (cls.root / name / ".git").mkdir(parents=True)
        (cls.root / "nogit").mkdir()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.env = Env()
        self.popen = FakePopen()
        self.clock = Clock()
        self.logs = []
        launcher = terminal.Launcher(label_reader=self.env.label_reader, popen=self.popen, which=self.env.which,
                                     clock=self.clock, log=lambda *a, **k: self.logs.append(a[0]))
        self.srv = server.GuiServer(0, self.root, label_reader=self.env.label_reader, launcher=launcher)
        self.port = self.srv.server_port
        self.thread = threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.thread.join(5)

    def post(self, body=None, token="good", host=None, origin=None, ctype="application/json", raw=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        headers = {}
        if ctype:
            headers["Content-Type"] = ctype
        if token == "good":
            headers[server.TOKEN_HEADER] = self.srv.token
        elif token is not None:
            headers[server.TOKEN_HEADER] = token
        if host:
            headers["Host"] = host
        if origin is not None:
            headers["Origin"] = origin
        data = raw if raw is not None else json.dumps(body if body is not None else {"project_id": "proj"})
        c.request("POST", "/api/open-terminal", body=data, headers=headers)
        r = c.getresponse()
        out = r.read()
        c.close()
        return r.status, json.loads(out) if out else None

    def get(self, path, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        c.request("GET", path, headers={"Host": host} if host else {})
        r = c.getresponse()
        body = r.read()
        c.close()
        return r.status, body

    # ---- success and the command line
    def test_success_uses_explicit_powershell_with_validated_cwd(self):
        status, body = self.post()
        self.assertEqual(status, 200)
        self.assertEqual(body["message"], "PowerShell opened for proj")
        self.assertEqual(body["launcher"], "powershell.exe")
        self.assertEqual(len(self.popen.calls), 1)
        args, kwargs = self.popen.calls[0]
        self.assertIsInstance(args, list)
        self.assertTrue(args[0].lower().endswith("powershell.exe"))
        self.assertEqual(args[1:], ["-NoExit", "-NoLogo"])
        self.assertEqual(kwargs["cwd"], os.path.realpath(self.root / "proj"))
        self.assertNotIn("shell", kwargs)
        self.assertEqual(len(self.logs), 1)
        self.assertIn("proj via powershell.exe", self.logs[0])

    def test_powershell_ignores_windows_terminal_availability(self):
        self.env.wt = None
        status, body = self.post({"project_id": "spaced name"})
        self.assertEqual(status, 200)
        self.assertEqual(body["launcher"], "powershell.exe")
        args, kwargs = self.popen.calls[0]
        self.assertIsInstance(args, list)
        self.assertTrue(args[0].lower().endswith("powershell.exe"))
        self.assertEqual(args[1:], ["-NoExit", "-NoLogo"])
        self.assertEqual(kwargs["cwd"], os.path.realpath(self.root / "spaced name"))
        self.assertTrue(kwargs["creationflags"] & getattr(subprocess, "CREATE_NEW_CONSOLE", 0x10))
        self.assertNotIn("shell", kwargs)

    # ---- guards
    def test_missing_or_wrong_token_403(self):
        for tok in (None, "", "wrong", self.srv.token + "x", self.srv.token[:-1]):
            with self.subTest(token=tok):
                self.assertEqual(self.post(token=tok)[0], 403)
        self.assertEqual(self.popen.calls, [])

    def test_bad_host_403(self):
        for host in ("evil.example:%d" % self.port, "127.0.0.1", "127.0.0.1:1", "localhost.evil:%d" % self.port):
            with self.subTest(host=host):
                self.assertEqual(self.post(host=host)[0], 403)
        self.assertEqual(self.popen.calls, [])

    def test_bad_origin_403(self):
        for origin in ("http://evil.example", "null", "https://127.0.0.1:%d" % self.port,
                       "http://127.0.0.1:%d.evil" % self.port, "http://127.0.0.1:1"):
            with self.subTest(origin=origin):
                self.assertEqual(self.post(origin=origin)[0], 403)
        self.assertEqual(self.popen.calls, [])

    def test_good_origin_and_localhost_host_allowed(self):
        status, _ = self.post(host="localhost:%d" % self.port, origin="http://localhost:%d" % self.port)
        self.assertEqual(status, 200)

    def test_get_405(self):
        self.assertEqual(self.get("/api/open-terminal")[0], 405)
        self.assertEqual(self.popen.calls, [])

    def test_unknown_project_404(self):
        for pid in ("nope", "nogit", "..", "proj/..", "proj\\..\\other", "", "C:\\", 5, None):
            with self.subTest(pid=pid):
                self.assertEqual(self.post({"project_id": pid})[0], 404)
        self.assertEqual(self.post({"other": "proj"})[0], 404)
        self.assertEqual(self.popen.calls, [])

    def test_bad_body_and_content_type(self):
        self.assertEqual(self.post(ctype="text/plain")[0], 415)
        self.assertEqual(self.post(ctype=None)[0], 415)
        self.assertEqual(self.post(raw="{not json")[0], 400)
        self.assertEqual(self.post(raw=json.dumps({"project_id": "proj", "pad": "x" * 2000}))[0], 400)
        self.assertEqual(self.popen.calls, [])

    def test_rate_limit_429(self):
        self.assertEqual(self.post()[0], 200)
        self.clock.t += 1.9
        self.assertEqual(self.post()[0], 429)
        self.assertEqual(self.post({"project_id": "other"})[0], 200)  # per project
        self.clock.t += 0.2
        self.assertEqual(self.post()[0], 200)
        self.assertEqual(len(self.popen.calls), 3)

    def test_label_mismatch_no_launch(self):
        for label in ("OTHER", None, "aitools"):
            with self.subTest(label=label):
                self.env.label = label
                status, body = self.post()
                self.assertEqual(status, 409)
                self.assertIn("isn't the AITOOLS drive", body["error"])
        self.assertEqual(self.popen.calls, [])

    def test_popen_failure_is_reported(self):
        self.srv.launcher.popen = FakePopen(fail=True)
        status, body = self.post()
        self.assertEqual(status, 500)
        self.assertIn("couldn't start", body["error"])

    def test_token_is_in_page_and_new_per_start(self):
        status, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn(self.srv.token.encode("ascii"), body)
        self.assertNotIn(server.TOKEN_PLACEHOLDER, body)
        self.assertGreaterEqual(len(self.srv.token), 40)
        other = server.GuiServer(0, self.root, label_reader=self.env.label_reader)
        try:
            self.assertNotEqual(other.token, self.srv.token)
        finally:
            other.server_close()


class LauncherChecks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "proj" / ".git").mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def test_label_rechecked_inside_launcher(self):
        popen = FakePopen()
        labels = iter(["OTHER"])
        launcher = terminal.Launcher(label_reader=lambda r: next(labels), popen=popen, which=lambda n: WT,
                                     log=lambda *a, **k: None)
        with self.assertRaises(terminal.LaunchRefused) as cm:
            launcher.open(self.root, "proj")
        self.assertEqual(cm.exception.code, 409)
        self.assertEqual(popen.calls, [])

    def test_junction_project_refused(self):
        outside = Path(self.tmp.name + "_outside")
        (outside / ".git").mkdir(parents=True)
        try:
            cp = subprocess.run(["cmd", "/c", "mklink", "/J", str(self.root / "linked"), str(outside)],
                                capture_output=True)
            if cp.returncode != 0:
                self.skipTest("could not create a junction: %r" % cp.stderr)
            popen = FakePopen()
            launcher = terminal.Launcher(label_reader=lambda r: "AITOOLS", popen=popen, which=lambda n: WT,
                                         log=lambda *a, **k: None)
            try:
                launcher.open(self.root, "linked")
                self.fail("a junction must not be launched")
            except terminal.LaunchRefused as ex:
                self.assertIn(ex.code, (404, 409))
            self.assertEqual(popen.calls, [])
        finally:
            if (self.root / "linked").exists():
                os.rmdir(self.root / "linked")  # removes the junction only, not its target
            (outside / ".git").rmdir()
            outside.rmdir()

    def test_semicolon_in_path_is_only_passed_as_working_directory(self):
        name, args, kwargs = terminal.build_command(r"T:\010_AITOOLS\a;b", which=lambda n: WT)
        self.assertEqual(name, "powershell.exe")
        self.assertEqual(kwargs["cwd"], r"T:\010_AITOOLS\a;b")
        self.assertNotIn(r"T:\010_AITOOLS\a;b", args)

    def test_terminal_env_drops_gui_only_variables(self):
        old = {k: os.environ.get(k) for k in terminal._ENV_DROP}
        try:
            for k in terminal._ENV_DROP:
                os.environ[k] = "x"
            env = terminal.terminal_env()
            for k in terminal._ENV_DROP:
                self.assertNotIn(k, env)
            self.assertIn("PATH", {k.upper() for k in env})
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


if __name__ == "__main__":
    unittest.main()
