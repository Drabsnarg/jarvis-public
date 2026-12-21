"""v1.1.32 (D146) speed: heavy dashboard reads are served from a cache that refreshes in the background.

Measured (70_LOGS/v1132_speed_cause.md): GET /api/workspaces ran git across every AITOOLS project on each call
(3.7-4.0 s on the repo code even after the store fix; 2.5-11.6 s live), fired by every page load and every 30 s;
the Situation view fetched the Gmail brief live on every open (2.3-4.3 s).
After v1.1.32:
  - /api/workspaces: the newest snapshot is answered at once; an older one than WORKSPACES_FRESH_S is still answered
    at once and ONE background rebuild starts; the first call (no snapshot yet) builds once for every concurrent
    caller; `?fresh=1` (the Board's Refresh button) builds now. The snapshot says when it was made (generated_at).
  - Situation's Gmail brief: reused for BRIEF_FRESH_S, then answered stale while one background refresh runs.
"""
import json
import sys
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from engine_support import temp_home  # noqa: E402
from jarvis_gui import runtime, server  # noqa: E402


class SlowSnapshot:
    def __init__(self, delay=0.6):
        self.delay, self.calls, self.lock = delay, 0, threading.Lock()

    def __call__(self, root, started_at, label_reader=None, **kw):
        with self.lock:
            self.calls += 1
            n = self.calls
        time.sleep(self.delay)
        return {"generated_at": "build-%d" % n, "projects": [], "error": None, "overall": "green", "label": {"ok": True},
                "host": {}, "empty_states": {}, "about_note": "", "root": str(root), "generated_epoch": time.time()}


class Workspaces(unittest.TestCase):
    def setUp(self):
        self.temp = temp_home()
        self.base, home, vols = self.temp.__enter__()
        self.view = runtime.RuntimeView(home, self.base, vols)
        self.slow = SlowSnapshot()
        self.patch = mock.patch.object(server.collect, "build_snapshot", self.slow)
        self.patch.start()
        self.srv = server.GuiServer(0, self.base, label_reader=lambda p: "AITOOLS", runtime_view=self.view)
        self.thread = threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.thread.join(2)
        self.patch.stop()
        self.view.close()
        self.temp.__exit__(None, None, None)

    def get(self, path="/api/workspaces"):
        t = time.perf_counter()
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.srv.server_port, path),
                                     headers={"Host": "127.0.0.1:%d" % self.srv.server_port})
        body = json.loads(urllib.request.urlopen(req, timeout=30).read())
        return body, time.perf_counter() - t

    def test_a_second_read_is_answered_from_the_snapshot(self):
        first, _ = self.get()
        second, s = self.get()
        self.assertEqual(self.slow.calls, 1, "git ran again for a fresh snapshot")
        self.assertEqual(second["generated_at"], first["generated_at"])
        self.assertLess(s, 0.3)

    def test_concurrent_first_reads_build_once(self):
        out = []
        ths = [threading.Thread(target=lambda: out.append(self.get()[0]["generated_at"])) for _ in range(6)]
        for th in ths:
            th.start()
        for th in ths:
            th.join(30)
        self.assertEqual(len(out), 6)
        self.assertEqual(self.slow.calls, 1)

    def test_an_old_snapshot_is_answered_at_once_and_rebuilt_in_the_background(self):
        self.get()
        with mock.patch.object(server, "WORKSPACES_FRESH_S", 0.0, create=True):
            body, s = self.get()
            self.assertLess(s, 0.3, "an old snapshot must not wait for git")
            self.assertEqual(body["generated_at"], "build-1")
            for _ in range(100):
                if self.slow.calls >= 2:
                    break
                time.sleep(0.05)
        self.assertEqual(self.slow.calls, 2, "one background rebuild")
        time.sleep(self.slow.delay + 0.3)
        body, _ = self.get()
        self.assertEqual(body["generated_at"], "build-2")

    def test_refresh_button_builds_now(self):
        self.get()
        body, s = self.get("/api/workspaces?fresh=1")
        self.assertEqual(self.slow.calls, 2)
        self.assertEqual(body["generated_at"], "build-2")


class FakeService:
    def __init__(self, delay):
        self.delay = delay

    def important_unread(self, limit=5):
        time.sleep(self.delay)
        return {"messages": []}

    def needs_reply(self, limit=5):
        return {"messages": []}

    def close(self):
        pass


class FakeAccess:
    def __init__(self, delay=0.5):
        self.delay, self.services = delay, 0

    def overview(self, conn):
        return {"state": "connected", "accounts": [{"id": "acct-1", "state": "connected"}]}

    def service(self, ident, read_only=True):
        self.services += 1
        return FakeService(self.delay)


class SituationBrief(unittest.TestCase):
    def test_the_gmail_brief_is_reused_then_refreshed_in_the_background(self):
        with temp_home() as (base, home, vols):
            view = runtime.RuntimeView(home, base, vols)
            try:
                view._brief_gmail_access = FakeAccess()
                t = time.perf_counter()
                view.situation()
                first = time.perf_counter() - t
                t = time.perf_counter()
                view.situation()
                second = time.perf_counter() - t
                self.assertEqual(view._brief_gmail_access.services, 1, "Gmail was read again on the next open")
                self.assertLess(second, first)
                with mock.patch.object(runtime, "BRIEF_FRESH_S", 0.0, create=True):
                    t = time.perf_counter()
                    view.situation()
                    self.assertLess(time.perf_counter() - t, 0.45, "an old brief must not wait for Gmail")
                    for _ in range(100):
                        if view._brief_gmail_access.services >= 2:
                            break
                        time.sleep(0.05)
                self.assertEqual(view._brief_gmail_access.services, 2, "one background refresh")
            finally:
                view.close()


if __name__ == "__main__":
    unittest.main()
