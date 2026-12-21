"""v1.1.19 (Session B): the dashboard server must not drop connections under a burst.

GuiServer (ThreadingHTTPServer) kept the default listen backlog of 5 while the private-access proxy
in front of it accepts 64 (private_access.py). A burst of parallel requests then got connection
resets/refusals from the backend (reproduced: 64 parallel GETs failed in 8 of 9 bursts at backlog 5,
0 of 2520 requests failed at a larger backlog). The backend's backlog now matches the proxy's.
No retries, sleeps or longer timeouts.
"""
import http.client
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import temp_home  # noqa: E402
from jarvis_gui import private_access, runtime, server  # noqa: E402

BURST = 64


class Backlog(unittest.TestCase):
    def test_backend_backlog_is_at_least_the_proxys(self):
        proxy = [v for v in vars(private_access).values()
                 if isinstance(v, type) and "request_queue_size" in vars(v)]
        self.assertTrue(proxy, "the private-access proxy sets its backlog")
        self.assertGreaterEqual(server.GuiServer.request_queue_size, max(c.request_queue_size for c in proxy))

    def test_a_burst_of_parallel_requests_is_all_answered(self):
        with temp_home() as (base, home, vols):
            folder = tempfile.mkdtemp(prefix="jx-backlog-")
            view = runtime.RuntimeView(home, allowed_base=base, resolver=vols)
            srv = server.GuiServer(0, folder, label_reader=lambda p: "AITOOLS", runtime_view=view,
                                   key_present=lambda p: False)
            threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
            try:
                for path in ("/", "/api/chat"):
                    outcomes = []
                    gate = threading.Barrier(BURST)

                    def one():
                        try:
                            gate.wait(10)
                            c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=30)
                            c.request("GET", path, headers={"Host": "127.0.0.1:%d" % srv.server_port,
                                                            "X-Jarvis-Token": srv.token})
                            r = c.getresponse()
                            r.read()
                            c.close()
                            outcomes.append(r.status)
                        except Exception as ex:
                            outcomes.append(type(ex).__name__)
                    threads = [threading.Thread(target=one) for _ in range(BURST)]
                    for t in threads:
                        t.start()
                    for t in threads:
                        t.join(60)
                    self.assertEqual(outcomes, [200] * BURST, path)
            finally:
                srv.shutdown()
                srv.server_close()
                view.close()


if __name__ == "__main__":
    unittest.main()
