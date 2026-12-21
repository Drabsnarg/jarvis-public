"""The browser harness's failure report (audit v1.1.8 M1): no Edge needed, fixed made-up runs."""
import ast
import collections
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import browser_support  # noqa: E402

DOM = ('<html><body><div id="kept"></div><script src="/ui.js"></script><script src="/app.js"></script>'
       '<script type="module" src="/sphere.js"></script></body></html>')
ERR = ('[1:2:INFO:CONSOLE(0)] "Failed to load resource: net::ERR_CONNECTION_RESET", source: x\n'
       'unrelated chatter\n')


def run(requests=None):
    return browser_support.EdgeRun("case", ["edge", "url"], 7, DOM, ERR, 1.25, requests)


def stall(timed_out=True, requests=None):
    """A made-up M1 run: Edge timed out, or left with scripts the server never answered."""
    return browser_support.EdgeRun("case", ["edge", "url"], 1 if timed_out else 0, "" if timed_out else DOM, "", 1.0,
                                   requests, timed_out=timed_out)


ALL_SCRIPTS = [("/ui.js", "200"), ("/app.js", "200"), ("/sphere.js", "200")]


class M1Retry(unittest.TestCase):
    """D90: a bounded retry for M1 only. Each case is a stand-in test body; `found` is its marker."""

    def setUp(self):
        self.calls = 0
        self.err = io.StringIO()
        patch = contextlib.redirect_stderr(self.err)
        patch.__enter__()
        self.addCleanup(patch.__exit__, None, None, None)

    def body(self, *steps):
        """A stand-in test: each attempt takes its next (run, found, assertion passes) step."""
        case = self

        class Case(unittest.TestCase):
            @browser_support.m1_retry
            def test_it(self):
                edge, found, passes = steps[case.calls]
                case.calls += 1
                self.assertTrue(found, browser_support.settle(edge, found, "m"))
                self.assertTrue(passes, "a functional assertion on a page that loaded")
        return Case("test_it").test_it

    def test_a_timed_out_stall_is_retried_and_the_later_attempt_decides(self):
        self.body((stall(), False, True), (run(), True, True))()
        self.assertEqual(self.calls, 2)

    def test_scripts_the_server_never_answered_are_retried(self):
        self.body((stall(False, [("/ui.js", "200")]), False, True), (run(), True, True))()
        self.assertEqual(self.calls, 2)

    def test_every_retry_is_logged_with_its_diagnostics(self):
        self.body((stall(), False, True), (stall(False, [("/ui.js", "200")]), False, True), (run(), True, True))()
        log = self.err.getvalue()
        self.assertIn("M1 RETRY: attempt 1 of 3 stalled", log)
        self.assertIn("M1 RETRY: attempt 2 of 3 stalled", log)
        self.assertIn("M1 RETRY: attempt 3 of 3 passed", log)
        self.assertIn("edge timed out: True", log, "attempt 1's report")
        self.assertIn('never answered: ["/app.js", "/sphere.js"]', log, "attempt 2's report")
        self.assertNotRegex(log, r"(?m)^(OK|Ran \d+ tests?)", "deploy's D4 reads those lines")

    def test_a_clean_first_attempt_logs_nothing(self):
        self.body((run(), True, True))()
        self.assertEqual((self.calls, self.err.getvalue()), (1, ""))

    def test_a_failed_assertion_on_a_loaded_page_is_not_retried(self):
        with self.assertRaisesRegex(AssertionError, "a functional assertion"):
            self.body((run(), True, False), (run(), True, True))()
        self.assertEqual(self.calls, 1)

    def test_a_missing_marker_with_every_script_answered_is_not_retried(self):
        with self.assertRaisesRegex(AssertionError, "MARKER MISSING"):
            self.body((stall(False, ALL_SCRIPTS), False, True), (run(), True, True))()
        self.assertEqual(self.calls, 1)

    def test_a_missing_marker_with_no_request_record_is_not_retried(self):
        with self.assertRaisesRegex(AssertionError, "MARKER MISSING"):
            self.body((stall(False), False, True), (run(), True, True))()
        self.assertEqual(self.calls, 1)

    def test_a_failed_assertion_after_a_stall_is_not_retried_again(self):
        with self.assertRaisesRegex(AssertionError, "a functional assertion"):
            self.body((stall(), False, True), (run(), True, False), (run(), True, True))()
        self.assertEqual(self.calls, 2)

    def test_three_stalls_fail_with_the_report_and_there_is_no_fourth(self):
        with self.assertRaisesRegex(AssertionError, "MARKER MISSING"):
            self.body(*[(stall(), False, True)] * 4)()
        self.assertEqual(self.calls, 3)
        self.assertIn("M1 RETRY: attempt 3 of 3 stalled, no attempts left", self.err.getvalue())

    def test_a_timeout_that_still_found_its_marker_is_not_a_stall(self):
        self.body((stall(), True, True))()
        self.assertEqual((self.calls, self.err.getvalue()), (1, ""))

    def test_outside_the_named_tests_a_stall_just_fails(self):
        self.assertIn("MARKER MISSING", browser_support.settle(stall(), False, "m"))
        self.assertEqual(self.err.getvalue(), "")

    def test_each_attempt_keeps_its_own_report_and_name(self):
        folder = tempfile.mkdtemp(prefix="jx-browser-diag-")
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        names = []
        real = browser_support.settle

        def named(*args):
            names.append(browser_support.attempt_name("profile"))
            return real(*args)
        with mock.patch.dict(os.environ, {browser_support.DIAG_ENV: folder}), mock.patch.object(browser_support, "settle", named):
            self.body((stall(), False, True), (stall(), False, True), (run(), True, True))()
        self.assertEqual(names, ["profile", "profile-try2", "profile-try3"])
        self.assertEqual(browser_support.attempt_name("profile"), "profile", "nothing is left set afterwards")
        self.assertEqual(len([n for n in os.listdir(folder) if n.endswith(".txt")]), 2, os.listdir(folder))

    def test_only_the_tests_m1_has_hit_are_marked(self):
        marked = set()
        for path in Path(__file__).parent.glob("test_*.py"):
            if path.name == Path(__file__).name:
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.FunctionDef):
                    if any(isinstance(d, ast.Attribute) and d.attr == "m1_retry" for d in node.decorator_list):
                        marked.add("%s.%s" % (path.stem, node.name))
        self.assertEqual(marked, browser_support.M1_TESTS)
        self.assertEqual(len(marked), 6)
        self.assertEqual(browser_support.M1_ATTEMPTS, 3)


class Report(unittest.TestCase):
    def test_a_missing_marker_reports_code_time_dom_requests_and_console(self):
        text = browser_support.report(run([("/ui.js", "200"), ("/app.js", "503")]), "the-marker")
        self.assertIn("MARKER MISSING: the-marker", text)
        self.assertIn("edge return code: 7", text)
        self.assertIn("edge ran for: 1.250 s", text)
        self.assertIn('never answered: ["/sphere.js"]', text)
        self.assertIn('[["/app.js", "503"]]', text)
        self.assertIn("ERR_CONNECTION_RESET", text.split("---- full DOM ----")[0])
        self.assertNotIn("unrelated chatter", text.split("---- full DOM ----")[0])
        self.assertIn(DOM, text, "the whole DOM, not its tail")

    def test_a_run_with_no_request_record_says_so(self):
        self.assertIn("requests: not recorded", browser_support.report(run(), "m"))

    def test_scripts_are_read_from_the_dom_in_order(self):
        self.assertEqual(browser_support.scripts_in_dom(DOM), ["/ui.js", "/app.js", "/sphere.js"])


class Settle(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="jx-browser-diag-")
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)

    def test_found_returns_nothing_and_writes_nothing_without_the_setting(self):
        with mock.patch.dict(os.environ):
            os.environ.pop(browser_support.DIAG_ENV, None)
            self.assertIsNone(browser_support.settle(run(), True, "m"))
            self.assertIn("MARKER MISSING", browser_support.settle(run(), False, "m"))
        self.assertEqual(os.listdir(self.folder), [])

    def test_a_failure_keeps_its_report_and_a_pass_deletes_its_network_log(self):
        with mock.patch.dict(os.environ, {browser_support.DIAG_ENV: self.folder}):
            failed = browser_support.settle(run(), False, "m")
            netlog = os.path.join(self.folder, "pass.netlog.json")
            Path(netlog).write_text("{}")
            passed = run()
            passed.netlog = netlog
            self.assertIsNone(browser_support.settle(passed, True, "m"))
        kept = os.listdir(self.folder)
        self.assertEqual(len(kept), 1)
        self.assertTrue(kept[0].startswith("case-") and kept[0].endswith(".txt"), kept)
        body = Path(self.folder, kept[0]).read_text(encoding="utf-8")
        self.assertIn(failed, body)
        self.assertIn("unrelated chatter", body, "the kept file has the whole stderr")


class Recording(unittest.TestCase):
    def test_every_answer_is_recorded_and_the_parent_still_logs(self):
        logged = []

        class Parent:
            path = "/x.js"

            def log_request(self, code="-", size="-"):
                logged.append(code)

        seen = browser_support.Requests()
        browser_support.recording(Parent, seen)().log_request(200)
        self.assertEqual(seen.all(), [("/x.js", "200")])
        self.assertEqual(logged, [200])
        seen.clear()
        self.assertEqual(seen.paths(), [])


DUMP = "<html><body><pre id='m'>1</pre></body></html>"
LINGER = """import subprocess, sys
child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'], stdout=sys.stdout, stderr=sys.stderr)
print('CHILD=%%d' %% child.pid)
print(%r, flush=True)
""" % DUMP
STAYS = """import time
print(%r, flush=True)
time.sleep(60)
""" % DUMP
SILENT = """import time
time.sleep(60)
"""


def alive(pid):
    out = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/NH"], capture_output=True, text=True).stdout
    return str(pid) in out


@unittest.skipUnless(os.name == "nt", "Windows job objects")
class BoundedWait(unittest.TestCase):
    """M1: Edge's crashpad handler can outlive Edge holding its output open. Seen under load: the
    test blocked with Edge already gone, and ended the moment the handler was stopped."""

    # v1.1.24 (D124): the fake "Edge" is Python, so no renderer flag may go into its command line
    NO_FLAGS = browser_support.Renderer("fake", [], "fake program", False, "BoundedWait fake program")

    def setUp(self):
        patcher = mock.patch.object(browser_support, "_renderer", self.NO_FLAGS)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_code(self, code, timeout=20):
        started = time.monotonic()
        with mock.patch.object(browser_support, "EXIT_GRACE_S", 1, create=True):
            run = browser_support.run_edge("fake", [sys.executable, "-I", "-c", code, "http://fixture.invalid/"], timeout=timeout)
        return run, time.monotonic() - started

    def test_a_child_left_holding_the_output_never_stalls_the_run(self):
        run, took = self.run_code(LINGER)
        self.assertLess(took, 10, "not the child's 30 s")
        self.assertEqual(run.returncode, 0)
        self.assertIn(DUMP, run.stdout)
        self.assertFalse(run.timed_out)
        pid = int(re.search(r"CHILD=(\d+)", run.stdout).group(1))
        self.assertFalse(alive(pid), "the leftover child is ended too")

    def test_a_finished_dump_ends_the_wait_even_if_the_program_stays(self):
        run, took = self.run_code(STAYS)
        self.assertLess(took, 10)
        self.assertIn(DUMP, run.stdout)
        self.assertFalse(run.timed_out)

    def test_a_process_slow_to_leave_is_recorded_not_raised(self):
        """Seen under load: Edge finished, then took over 20 s to exit even after the job ended it."""
        started = time.monotonic()
        with mock.patch.object(browser_support, "EXIT_GRACE_S", 1), mock.patch.object(browser_support, "EXIT_WAIT_S", 1, create=True), \
                mock.patch.object(browser_support.jobobject.JobObject, "terminate", lambda self, code=1: None):
            run = browser_support.run_edge("fake", [sys.executable, "-I", "-c", STAYS, "http://fixture.invalid/"], timeout=20)
        self.assertLess(time.monotonic() - started, 9)
        self.assertIn(DUMP, run.stdout, "the finished page is kept")
        self.assertIsNone(run.returncode, "no exit code is made up")
        self.assertFalse(run.timed_out)
        self.assertIn("edge return code: None", browser_support.report(run, "m"))

    def test_no_dump_by_the_deadline_is_reported_not_raised(self):
        run, took = self.run_code(SILENT, timeout=2)
        self.assertLess(took, 10)
        self.assertTrue(run.timed_out)
        self.assertEqual(run.stdout, "")
        self.assertIn("edge timed out: True", browser_support.report(run, "m"))


def _is_support_call(node, name):
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == name
            and isinstance(node.func.value, ast.Name) and node.func.value.id == "browser_support")


def _called_name(call):
    func = call.func
    return func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)


def unsettled_launches(source):
    """(function, variable) for each Edge launch with no settle() of that variable in the same function.

    A wrapper is a function that returns run_edge(...), such as a test class's edge(). Calling one is a
    launch, so a launch through a wrapper counts the same as a direct one (audit C2, third consumer)."""
    functions = [n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.FunctionDef)]
    wrappers = {fn.name for fn in functions for n in ast.walk(fn)
                if isinstance(n, ast.Return) and _is_support_call(n.value, "run_edge")}

    def launch(node):
        return _is_support_call(node, "run_edge") or (isinstance(node, ast.Call) and _called_name(node) in wrappers)

    missing = []
    for fn in functions:
        if fn.name in wrappers:
            continue
        kept = collections.Counter()
        calls = [n for n in ast.walk(fn) if launch(n)]
        for node in ast.walk(fn):
            if isinstance(node, ast.Assign) and launch(node.value):
                calls.remove(node.value)
                kept.update(t.id for t in node.targets if isinstance(t, ast.Name))
        settled = collections.Counter(n.args[0].id for n in ast.walk(fn) if _is_support_call(n, "settle")
                                      and n.args and isinstance(n.args[0], ast.Name))
        missing += [(fn.name, "<result not kept>") for _ in calls]
        missing += [(fn.name, name) for name, count in kept.items() if settled[name] < count]
    return missing


class EveryConsumerSettles(unittest.TestCase):
    """Audit C2 of 2026-11-06: a launch whose result never reaches settle() loses its diagnostics."""

    def test_each_edge_launch_in_the_tests_is_settled(self):
        tests = Path(__file__).resolve().parent
        launching = 0
        found = {}
        for path in sorted(tests.glob("test_*.py")):
            if path.name == Path(__file__).name:
                continue
            text = path.read_text(encoding="utf-8")
            if "browser_support.run_edge(" not in text:
                continue
            launching += 1
            missing = unsettled_launches(text)
            if missing:
                found[path.name] = missing
        self.assertGreaterEqual(launching, 7)
        self.assertEqual(found, {})

    def test_the_guard_sees_each_way_of_missing_a_settle(self):
        direct = ("def t(self):\n    cp = browser_support.run_edge('a', [])\n    return cp\n")
        wrapped = ("class C:\n    def edge(self):\n        return browser_support.run_edge('a', [])\n"
                   "    def t(self):\n        cp = self.edge()\n        return cp\n")
        twice = ("def t(self):\n    cp = browser_support.run_edge('a', [])\n    browser_support.settle(cp, True, 'm')\n"
                 "    cp = browser_support.run_edge('b', [])\n")
        dropped = "def t(self):\n    browser_support.run_edge('a', [])\n"
        for name, sample in (("direct", direct), ("wrapped", wrapped), ("twice", twice), ("dropped", dropped)):
            with self.subTest(name):
                self.assertEqual(len(unsettled_launches(sample)), 1, unsettled_launches(sample))

    def test_the_guard_accepts_a_settled_launch_and_a_wrapper(self):
        good = ("class C:\n    def edge(self):\n        return browser_support.run_edge('a', [])\n"
                "    def t(self):\n        cp = self.edge()\n        why = browser_support.settle(cp, True, 'm')\n")
        self.assertEqual(unsettled_launches(good), [])


class ServerSideView(unittest.TestCase):
    """The report says whether a missing script never reached the server or was read and left unanswered."""

    def test_a_request_read_but_not_answered_is_told_apart_from_one_never_read(self):
        seen = browser_support.Requests()
        for _ in range(3):
            seen.connected()
        for path in ("/ui.js", "/app.js", "/sphere-core.js"):
            seen.received(path)
        seen.add("/ui.js", 200)
        seen.add("/app.js", 200)
        self.assertEqual(seen.unanswered(), ["/sphere-core.js"])
        self.assertEqual(seen.connections(), (3, 3))
        edge = run(seen.all())
        edge.unanswered, edge.connections = seen.unanswered(), seen.connections()
        text = browser_support.report(edge, "m")
        self.assertIn("server side: 3 connections accepted, 3 request lines read; read but not answered when Edge left: "
                      '["/sphere-core.js"]', text)
        seen.clear()
        self.assertEqual((seen.unanswered(), seen.connections()), ([], (0, 0)))

    def test_the_recording_handler_counts_connections_and_request_lines(self):
        import http.client
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer

        class Plain(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *a):
                pass

        seen = browser_support.Requests()
        srv = HTTPServer(("127.0.0.1", 0), browser_support.recording(Plain, seen))
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
        try:
            for path in ("/a.js", "/b.js"):
                conn = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=5)
                conn.request("GET", path)
                conn.getresponse().read()
                conn.close()
        finally:
            srv.shutdown()
            srv.server_close()
        self.assertEqual(seen.connections(), (2, 2))
        self.assertEqual(seen.unanswered(), [])
        self.assertEqual(seen.paths(), ["/a.js", "/b.js"])


class EdgeEnvironment(unittest.TestCase):
    def test_the_appcompat_shim_variable_is_not_passed_to_edge(self):
        env = browser_support.edge_env({"PATH": "x", "__COMPAT_LAYER": "DetectorsAppHealth", "__compat_layer": "y", "TEMP": "t"})
        self.assertEqual(env, {"PATH": "x", "TEMP": "t"})

    @unittest.skipUnless(browser_support.edge_path() and os.name == "nt", "Edge is not installed here")
    def test_edge_still_renders_when_the_parent_carries_the_shim_variable(self):
        with mock.patch.dict(os.environ, {"__COMPAT_LAYER": "DetectorsAppHealth"}):
            edge = browser_support.edge_path()
            profile = tempfile.mkdtemp(prefix="jx-env-")
            self.addCleanup(shutil.rmtree, profile, True)
            got = browser_support.run_edge("env-shim", [edge, "--headless=new", "--user-data-dir=" + profile, "--no-first-run",
                                                        "--virtual-time-budget=1000", "--dump-dom",
                                                        "data:text/html,<p id=shim-ok>ok</p>"])
        self.assertIn("shim-ok", got.stdout, "edge ran %.2f s, code %s, %d bytes of DOM" % (got.seconds, got.returncode, len(got.stdout)))


if __name__ == "__main__":
    unittest.main()
