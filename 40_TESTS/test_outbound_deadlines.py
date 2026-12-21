"""Audit S4B-03: every outbound operation has a real wall-clock deadline, and slow outbound work
never holds up the core's pause.

- The real HTTP and SMTP transports run in a bounded worker: past the overall deadline the attempt
  is abandoned, its socket is shut down, and it raises channels.OperationTimeout (recorded as
  "timeout"), however steadily the other side keeps trickling bytes. A socket inactivity timeout
  alone never ends such a connection (the audit's codex_s4fix_timeout.py case).
- The heartbeat and the digest run on supervised workers like dispatch: the tick waits for them only
  briefly, and a pause CJ records while one is in flight is applied by that same tick.

Only 127.0.0.1 fixtures: the HTTP transport's opener (channels._open) is redirected from a fixture
https URL to a loopback plain-HTTP server, and SMTP talks plain text to a loopback fake (the TLS
layer is not exercised here). No secret, provider or real address is used. Audit S4BR-01 (D31):
the cap on outbound workers is tested in test_outbound_cap.py."""
import datetime as dt
import http.server
import smtplib
import socket
import socketserver
import sys
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import FakeSecretBackend, fake_channels  # noqa: E402
from engine_support import config_dict  # noqa: E402
from runtime_support import FakeClock  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from jarvis_engine import actionlog, channels, config, control, core, keystore  # noqa: E402

FIXTURE_URL = "https://fixture.invalid/only"
GAP_S = 0.05      # one byte every 50 ms: never idle long enough for any socket timeout
BYTES = 40        # 2 s in total, far past the deadlines used here
DEADLINE_S = 0.4


class Trickle:
    """A loopback server that answers one byte at a time and notes when the client hangs up.
    `nbytes` sets how long the reply (HTTP) or the greeting line (SMTP) trickles."""

    def __init__(self, kind, nbytes=BYTES):
        self.closed = threading.Event()
        self.nbytes = nbytes
        self.connected = threading.Event()
        outer = self
        if kind == "http":
            class H(http.server.BaseHTTPRequestHandler):
                def _slow(self):
                    outer.connected.set()
                    self.send_response(200)
                    self.send_header("Content-Length", str(outer.nbytes))
                    self.end_headers()
                    outer.drip(self.wfile)

                do_GET = do_POST = _slow

                def log_message(self, *a):
                    pass
            self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        else:
            class S(socketserver.BaseRequestHandler):
                def handle(self):
                    outer.connected.set()
                    outer.drip(self.request.makefile("wb", buffering=0), b"220 fixture ESMTP slow greeting\r\n"
                               if outer.nbytes == BYTES else b"220 " + b"x" * outer.nbytes + b"\r\n")
            self.server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), S)
        self.server.daemon_threads = True
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def drip(self, out, text=None):
        data = text or b"x" * self.nbytes
        try:
            for i in range(len(data)):
                time.sleep(GAP_S)
                out.write(data[i:i + 1])
                out.flush()
        except OSError:
            self.closed.set()  # the client shut the connection
            return
        time.sleep(1.0)  # all sent; keep the connection open a moment (a greeting needs more)

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(5)


def to_loopback(port, host="127.0.0.1"):
    """The HTTP transport's opener for the fixture https URL only, redirected to the loopback
    plain-HTTP server (through the transport's own resolve-then-connect step, S4BR-01). `host` is
    the name the transport looks up: test_outbound_cap holds some names in a fake DNS."""
    real = channels._open

    def local(request, sock_timeout):
        assert request.full_url == FIXTURE_URL, request.full_url
        return real(urllib.request.Request("http://%s:%d/" % (host, port), data=request.data,
                                           method=request.get_method()), sock_timeout)
    return mock.patch.object(channels, "_open", local)


class Transports(unittest.TestCase):
    def test_http_a_trickling_response_ends_at_the_deadline_and_the_socket_is_closed(self):
        """The audit's case: the response keeps arriving, so no inactivity timeout ever fires."""
        srv = Trickle("http")
        self.addCleanup(srv.close)
        with to_loopback(srv.port):
            t0 = time.monotonic()
            with self.assertRaises(channels.OperationTimeout):
                channels.http_transport("GET", FIXTURE_URL, {}, None, DEADLINE_S)
            elapsed = time.monotonic() - t0
        self.assertLess(elapsed, DEADLINE_S + 0.5, "the deadline was not enforced (%.3f s)" % elapsed)
        self.assertGreaterEqual(elapsed, DEADLINE_S - 0.05)
        self.assertTrue(srv.closed.wait(3), "the abandoned connection was not closed")

    def test_http_within_the_deadline_still_answers(self):
        srv = Trickle("http")
        self.addCleanup(srv.close)
        with to_loopback(srv.port):
            status, data = channels.http_transport("GET", FIXTURE_URL, {}, None, 10)
        self.assertEqual((status, data), (200, b"x" * BYTES))

    def test_smtp_a_trickling_server_ends_at_the_deadline_and_the_socket_is_closed(self):
        srv = Trickle("smtp")
        self.addCleanup(srv.close)
        t0 = time.monotonic()
        with self.assertRaises(channels.OperationTimeout):
            channels.smtp_transport("127.0.0.1", srv.port, "user", "pw", "user@example.invalid", b"x", DEADLINE_S,
                                    smtp_factory=lambda host, port, timeout: channels.GuardedSMTP(host, port,
                                                                                                  timeout=timeout))
        elapsed = time.monotonic() - t0
        self.assertLess(elapsed, DEADLINE_S + 0.5, "the deadline was not enforced (%.3f s)" % elapsed)
        self.assertTrue(srv.closed.wait(3), "the abandoned SMTP connection was not closed")

    def test_the_real_smtp_factory_is_tls_and_abortable(self):
        self.assertTrue(issubclass(channels.GuardedSMTPSSL, smtplib.SMTP_SSL))
        self.assertTrue(issubclass(channels.GuardedSMTP, smtplib.SMTP))

    def test_the_channels_record_the_attempt_as_timeout(self):
        srv = Trickle("http")
        self.addCleanup(srv.close)
        secrets = keystore.AlertSecrets(FakeSecretBackend({"Jarvis/alert/healthchecks_url": FIXTURE_URL}))
        hb = channels.HeartbeatChannel(secrets, transport=channels.http_transport)
        with to_loopback(srv.port), mock.patch.object(channels, "SEND_TIMEOUT_S", DEADLINE_S):
            t0 = time.monotonic()
            self.assertEqual(hb.ping("OK"), "timeout")
            self.assertLess(time.monotonic() - t0, DEADLINE_S + 0.5)
        smtp = Trickle("smtp")
        self.addCleanup(smtp.close)
        secrets = keystore.AlertSecrets(FakeSecretBackend({"Jarvis/alert/email": "cj@example.invalid",
                                                           "Jarvis/alert/gmail_app_password": "not-a-real-password"}))
        plain = lambda *a: channels.smtp_transport(  # noqa: E731
            *a, smtp_factory=lambda host, port, timeout: channels.GuardedSMTP(host, port, timeout=timeout))
        em = channels.EmailChannel(secrets, SimpleNamespace(smtp_host="127.0.0.1", smtp_port=smtp.port), transport=plain)
        with mock.patch.object(channels, "SEND_TIMEOUT_S", DEADLINE_S):
            t0 = time.monotonic()
            self.assertEqual(em.send("s", "b"), "timeout")
            self.assertLess(time.monotonic() - t0, DEADLINE_S + 0.5)

    def test_bounded_passes_results_and_errors_through(self):
        self.assertEqual(channels.bounded(lambda a, b: a + b, 2, 3, deadline_s=5), 5)
        with self.assertRaises(ValueError):
            channels.bounded(lambda: int("x"), deadline_s=5)


JOBS = {"self-check": {"function": "selfcheck", "every_s": 300, "parent": "jarvis", "effects": "none",
                       "runs_while_paused": True},
        "heartbeat": {"function": "heartbeat", "every_s": 300, "parent": "jarvis", "effects": "heartbeat",
                      "runs_while_paused": True},
        "digest": {"function": "digest", "daily": "07:00", "parent": "jarvis", "effects": "alerts"}}


class SlowJobs(CoreCase):
    """A heartbeat or digest that hangs in its send: the pause CJ records meanwhile is applied by the
    tick that is running, and that tick returns within its short wait."""

    def services_dict(self):
        return {"svc": self.fx.service("sleeper")}

    def setUp(self):
        super().setUp()
        self.reg = self.fx.load(self.services_dict(), jobs=JOBS, job_functions=tuple(core.JOB_FUNCTIONS))
        self.wall = FakeClock(dt.datetime(2026, 10, 21, 6, 59, 30).timestamp())
        self.ch = fake_channels()
        self.gate, self.entered = threading.Event(), threading.Event()
        self.addCleanup(self.gate.set)

    def pause_when_entered(self, c):
        def go():
            if self.entered.wait(10):
                with self.cj() as conn:
                    control.pause(conn, "all", "cj_cli", list(self.reg.entries),
                                  log=actionlog.ActionLog(conn, c.tree.nodes()))
                self.paused.set()
        self.paused = threading.Event()
        t = threading.Thread(target=go, daemon=True)
        t.start()
        return t

    def hang(self, answer):
        def slow(*a, **kw):
            self.entered.set()
            self.paused.wait(10)  # the pause is durable while this send is still in flight
            self.gate.wait(30)
            return answer
        return slow

    def assert_pause_applied_by_this_tick(self, c):
        self.assertEqual(self.running(c), {"svc"})
        t0 = time.monotonic()
        c.tick()
        elapsed = time.monotonic() - t0
        self.assertTrue(self.entered.is_set(), "the slow send never started")
        self.assertLess(elapsed, c.dispatch_wait_s + 2.5, "the tick waited for the slow send (%.2f s)" % elapsed)
        self.assertEqual(control.engine_state(c.conn), "paused")
        self.assertEqual(c.sup.status()["svc"]["state"], "paused", "the pause waited for a later tick")

    def test_a_slow_heartbeat_does_not_delay_the_pause(self):
        """codex_s4fix_pause_heartbeat.py: the ping hangs while CJ pauses."""
        self.ch.heartbeat.ping = self.hang("sent")
        c = self.new_core(wall=self.wall, channels=self.ch, cfg=config.load(config_dict()))
        self.pause_when_entered(c)
        self.assert_pause_applied_by_this_tick(c)
        self.assertTrue(c.heartbeat_worker.busy(), "the ping is still in flight on its worker")
        self.gate.set()
        self.assertTrue(c.settle(10))
        self.assertIn("sent_ok", [r["code"] for r in actionlog.rows(c.conn, limit=200) if r["kind"] == "heartbeat"])

    def test_a_slow_digest_does_not_delay_the_pause(self):
        c = self.new_core(wall=self.wall, channels=self.ch, cfg=config.load(config_dict()))
        c.tick()  # 06:59:30: the digest's slot is set for 07:00
        self.assertTrue(c.settle(10))
        self.ch.email.send = self.hang("sent")
        self.wall.advance(35)  # 07:00:05: the digest is due; the heartbeat is not
        self.clock.advance(1)
        self.pause_when_entered(c)
        self.assert_pause_applied_by_this_tick(c)
        self.assertTrue(c.digest_worker.busy())
        self.gate.set()
        self.assertTrue(c.settle(10))
        self.assertIn("sent", [r["code"] for r in actionlog.rows(c.conn, limit=200) if r["kind"] == "digest"])

    def test_a_trickling_watchdog_is_recorded_as_a_timeout_and_the_pause_still_applies(self):
        """The real HeartbeatChannel and HTTP transport against the loopback trickle server."""
        srv = Trickle("http")
        self.addCleanup(srv.close)
        secrets = keystore.AlertSecrets(FakeSecretBackend({"Jarvis/alert/healthchecks_url": FIXTURE_URL}))
        self.ch.heartbeat = channels.HeartbeatChannel(secrets, transport=channels.http_transport)
        with to_loopback(srv.port), mock.patch.object(channels, "SEND_TIMEOUT_S", 1.0):  # the trickle takes 2 s
            c = self.new_core(wall=self.wall, channels=self.ch, cfg=config.load(config_dict()))
            self.assertEqual(self.running(c), {"svc"})

            def pause_once_connected():
                if srv.connected.wait(10):
                    with self.cj() as conn:
                        control.pause(conn, "all", "cj_cli", list(self.reg.entries),
                                      log=actionlog.ActionLog(conn, c.tree.nodes()))
            threading.Thread(target=pause_once_connected, daemon=True).start()
            t0 = time.monotonic()
            c.tick()
            self.assertLess(time.monotonic() - t0, c.dispatch_wait_s + 2.5)
            self.assertEqual(c.sup.status()["svc"]["state"], "paused")
            self.assertTrue(c.settle(10))
        beats = [r["code"] for r in actionlog.rows(c.conn, limit=200) if r["kind"] == "heartbeat"]
        self.assertEqual(beats, ["send_timeout"])  # S4BR-01: a stalled send, not a DNS stall
        self.assertTrue(srv.closed.wait(3))


if __name__ == "__main__":
    unittest.main()
