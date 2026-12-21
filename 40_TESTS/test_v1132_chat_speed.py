"""v1.1.32 (D146): the chat shows its "working on it" state at once.

The page (chat.js submit) sends the question (POST /api/chat action send) and polls once (GET /api/chat); the poll's
`waiting` count makes it show "Jarvis is working on it..." with Cancel. Measured live on v1.1.31
(70_LOGS/v1132_speed_before.md): POST 1.37-1.51 s, the state first seen 2.81-2.97 s after sending (each request paid
the store's per-open integrity check). On a store the size of CJ's (v1132_seed), both requests together must take at
most WAITING_SHOWN_S; the answer itself is the model's (not part of this test: no core runs here, nothing answers).
"""
import http.client
import json
import re
import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
import v1132_seed  # noqa: E402
from engine_support import temp_home  # noqa: E402
from jarvis_engine import db  # noqa: E402
from jarvis_gui import runtime, server  # noqa: E402

WAITING_SHOWN_S = 0.5


class ChatWaitingAtOnce(unittest.TestCase):
    def setUp(self):
        self.temp = temp_home()
        self.base, home, vols = self.temp.__enter__()
        v1132_seed.seed(home, self.base, vols)
        getattr(db, "forget_verified", lambda: None)()
        self.view = runtime.RuntimeView(home, self.base, vols)
        self.srv = server.GuiServer(0, self.base, label_reader=lambda p: "AITOOLS", runtime_view=self.view)
        self.thread = threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        self.thread.start()
        self.host = "127.0.0.1:%d" % self.srv.server_port

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.thread.join(2)
        self.view.close()
        self.temp.__exit__(None, None, None)

    def req(self, method, path, body=None, token=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_port, timeout=30)
        headers = {"Host": self.host}
        raw = None
        if body is not None:
            raw = json.dumps(body).encode()
            headers.update({"Content-Type": "application/json", "Content-Length": str(len(raw)), "X-Jarvis-Token": token,
                            "Origin": "http://" + self.host})
        c.request(method, path, body=raw, headers=headers)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, data

    def test_send_then_first_poll_shows_waiting_within_half_a_second(self):
        st, page = self.req("GET", "/")
        token = re.search(rb'name="jarvis-token" content="([^"]+)"', page).group(1).decode()
        self.req("GET", "/api/chat?after=0")  # the drawer was open already (its first read)
        t = time.perf_counter()
        st, sent = self.req("POST", "/api/chat", {"action": "send", "text": "In one sentence, what is a prime number?"}, token)
        st2, got = self.req("GET", "/api/chat?after=0")
        took = time.perf_counter() - t
        print("V1132 CHAT send+poll %.0f ms" % (took * 1000))
        self.assertEqual(st, 200, sent[:200])
        self.assertEqual(st2, 200)
        self.assertGreaterEqual(json.loads(got).get("waiting"), 1, "the question is waiting for its answer")
        self.assertLessEqual(took, WAITING_SHOWN_S)


if __name__ == "__main__":
    unittest.main()
