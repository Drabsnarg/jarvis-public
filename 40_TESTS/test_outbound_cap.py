"""Audit S4BR-01, CJ decision D31: bounded outbound workers.

Python cannot interrupt a blocked getaddrinfo or socket call, so a deadline abandons the call
(S4B-03) and a GLOBAL cap bounds how many outbound workers exist at once (default 4, all outbound
work together). An abandoned worker keeps its place until its thread really ends. With the cap
full no new worker starts: the send stays queued (its alert, due and escalation state untouched)
and, once the stall clears, the queue drains in order, each message once. A cap full for longer
than stuck_warn_min records ONE "network stuck" event and raises ONE WARN with the number of
waiting sends, shown at once in the action log and the GUI's health tile. A DNS lookup has its own
short deadline inside the operation's, so a DNS stall is recorded as "dns_timeout", apart from
"send_timeout". A pause still applies on the first tick however many workers are stuck.

Only 127.0.0.1: DNS is replaced by a held fake that maps every name to the numeric address
127.0.0.1 (no name is ever looked up for real), HTTP goes to a loopback plain server and SMTP to
a loopback fake. No secret, real address or provider is used. A1-05: an SMTP session names itself
channels.EHLO_NAME, so it never asks for this PC's own name either (EhloName)."""
import collections
import ctypes
import datetime as dt
import email
import gc
import os
import socket
import socketserver
import struct
import sys
import threading
import time
import unittest
from ctypes import wintypes
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import FakeChannels, FakeSecretBackend, fake_channels  # noqa: E402
from engine_support import config_dict, home_epoch  # noqa: E402
from runtime_support import FakeClock  # noqa: E402
from test_alerts_model import CFG, Base  # noqa: E402
from test_alerts_policy import at  # noqa: E402
from test_outbound_deadlines import FIXTURE_URL, JOBS, Trickle, to_loopback  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from jarvis_engine import actionlog, alerts, channels, config, control, core, digest, keystore, openai_compat, outbound  # noqa: E402
from jarvis_gui.runtime import RuntimeView  # noqa: E402

DEADLINE_S = 0.5  # a busy computer can need more than 0.15 s just to start the worker and reach the lookup
CAP = outbound.DEFAULT_MAX_WORKERS
STALL_URL = "https://127.0.0.1:9/stalled"  # numeric: even an unpatched lookup could not leave the PC


def outbound_threads():
    return sum(t.name == "jarvis-outbound" for t in threading.enumerate())


def wait_idle(timeout=10.0):
    """True once no outbound worker thread is left (abandoned ones included)."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if outbound_threads() == 0 and outbound.live_count() == 0:
            return True
        time.sleep(0.02)
    return False


def client_sockets(port):
    """Open Python sockets in this process connected TO `port` (the client side)."""
    n = 0
    for o in gc.get_objects():
        if isinstance(o, socket.socket) and o.fileno() != -1:
            try:
                if o.getpeername()[1] == port:
                    n += 1
            except OSError:
                pass
    return n


def tcp_open(port):
    """This process's TCP connections to `port` that are still open in the OS table (SYN_SENT,
    ESTABLISHED or CLOSE_WAIT), read-only through iphlpapi."""
    iphlp = ctypes.WinDLL("iphlpapi")
    size = wintypes.DWORD(0)
    TCP_TABLE_OWNER_PID_ALL, AF_INET = 5, 2
    iphlp.GetExtendedTcpTable(None, ctypes.byref(size), False, AF_INET, TCP_TABLE_OWNER_PID_ALL, 0)
    buf = ctypes.create_string_buffer(size.value + 4096)
    if iphlp.GetExtendedTcpTable(buf, ctypes.byref(size), False, AF_INET, TCP_TABLE_OWNER_PID_ALL, 0) != 0:
        return -1
    n, out = struct.unpack_from("<I", buf, 0)[0], 0
    for i in range(n):
        state, _laddr, _lport, _raddr, rport, owner = struct.unpack_from("<IIIIII", buf, 4 + i * 24)
        if owner == os.getpid() and socket.ntohs(rport & 0xFFFF) == port and state in (3, 5, 8):
            out += 1
    return out


class HeldDns:
    """socket.getaddrinfo as the transports call it: a lookup of a held name waits until release()
    (or hold_s), then every name is answered with the numeric 127.0.0.1 (never a real lookup)."""

    def __init__(self, hold_s=None, hosts=None):
        self.gate, self.hold_s, self.hosts = threading.Event(), hold_s, hosts
        self.entered = []
        self.real = socket.getaddrinfo

    def __call__(self, host, port, *a, **kw):
        if self.hosts is None or host in self.hosts:
            self.entered.append(host)
            self.gate.wait(self.hold_s if self.hold_s is not None else 60)
        return self.real("127.0.0.1", port, *a, **kw)

    def release(self):
        self.gate.set()

    def patch(self):
        return mock.patch("socket.getaddrinfo", self)


class SmtpSink:
    """A loopback SMTP fake (AUTH PLAIN accepted) that records each message's subject in order."""

    def __init__(self):
        self.subjects, self.connections, lock = [], 0, threading.Lock()
        self.names = []  # the name each EHLO/HELO gave (A1-05)
        outer = self

        class H(socketserver.StreamRequestHandler):
            def say(self, text):
                self.wfile.write(text.encode("ascii") + b"\r\n")

            def handle(self):
                with lock:
                    outer.connections += 1
                self.say("220 sink")
                while True:
                    line = self.rfile.readline()
                    if not line:
                        return
                    cmd = line.decode("ascii", "replace").strip().upper()
                    if cmd.startswith(("EHLO", "HELO")):
                        with lock:
                            outer.names.append(line.decode("ascii", "replace").strip()[5:])
                        self.wfile.write(b"250-sink\r\n250 AUTH PLAIN\r\n")
                    elif cmd.startswith("AUTH"):
                        self.say("235 ok")
                    elif cmd == "DATA":
                        self.say("354 go")
                        data = []
                        while True:
                            part = self.rfile.readline()
                            if not part or part in (b".\r\n", b".\n"):
                                break
                            data.append(part)
                        with lock:
                            outer.subjects.append(email.message_from_bytes(b"".join(data))["Subject"])
                        self.say("250 queued")
                    elif cmd == "QUIT":
                        self.say("221 bye")
                        return
                    else:
                        self.say("250 ok")
        self.server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), H)
        self.server.daemon_threads = True
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(5)


def email_channel(port, host="127.0.0.1"):
    secrets = keystore.AlertSecrets(FakeSecretBackend({"Jarvis/alert/email": "cj@example.invalid",
                                                       "Jarvis/alert/gmail_app_password": "not-a-real-password"}))
    plain = lambda *a: channels.smtp_transport(  # noqa: E731
        *a, smtp_factory=lambda h, p, t: channels.GuardedSMTP(h, p, timeout=t))
    return channels.EmailChannel(secrets, SimpleNamespace(smtp_host=host, smtp_port=port), transport=plain)


def http_channels(url=STALL_URL):
    """The real heartbeat and push channels over the real HTTP transport."""
    secrets = keystore.AlertSecrets(FakeSecretBackend({"Jarvis/alert/healthchecks_url": url,
                                                       "Jarvis/alert/ntfy_topic": "fixture-topic-0123456789"}))
    return (channels.HeartbeatChannel(secrets, transport=channels.http_transport),
            channels.PushChannel(secrets, SimpleNamespace(ntfy_server=url.rsplit("/", 1)[0]),
                                 transport=channels.http_transport))


class Isolated:
    """Each test starts with no outbound worker and the default cap, and leaves it so."""

    def isolate(self):
        self.assertTrue(wait_idle(), "an earlier test left outbound workers running")
        self.addCleanup(outbound.configure, CAP)
        self.dns = HeldDns()
        self.addCleanup(self._release_and_wait)

    def _release_and_wait(self):
        self.dns.release()
        self.assertTrue(wait_idle(), "outbound workers were left running")

    def fill_cap(self, n=CAP):
        """`n` real HTTP sends held in DNS past their deadline: `n` abandoned workers."""
        with self.dns.patch():
            for _ in range(n):
                with self.assertRaises(outbound.DnsTimeout):
                    channels.http_transport("GET", STALL_URL, {}, None, DEADLINE_S)
        self.assertEqual(outbound.live_count(), n)


class Cap(Isolated, unittest.TestCase):
    def setUp(self):
        self.isolate()

    def test_twenty_dns_stalls_never_exceed_the_cap(self):
        """The audit's codex_s4b_dns_workers.py case, as a regression."""
        self.assertEqual(CAP, 4)
        seen, kinds = [], collections.Counter()
        with self.dns.patch():
            for _ in range(20):
                t0 = time.monotonic()
                try:
                    channels.http_transport("GET", STALL_URL, {}, None, DEADLINE_S)
                    self.fail("no timeout")
                except outbound.DnsTimeout:
                    kinds["dns_timeout"] += 1
                except outbound.OutboundBusy:
                    kinds["busy"] += 1
                    self.assertLess(time.monotonic() - t0, 0.05, "a full cap must refuse at once")
                seen.append(outbound_threads())
        self.assertEqual(max(seen), CAP, seen)
        self.assertEqual(kinds, {"dns_timeout": CAP, "busy": 20 - CAP})
        self.assertEqual(len(self.dns.entered), CAP, "a refused send started a lookup")
        self.dns.release()
        self.assertTrue(wait_idle())
        self.assertEqual((outbound._aborters, outbound._abandoned), ({}, set()))

    def test_a_full_cap_starts_nothing_and_frees_a_place_only_when_a_thread_ends(self):
        gate, calls = threading.Event(), []
        self.addCleanup(gate.set)

        def held():
            calls.append(1)
            gate.wait(30)
        for _ in range(CAP):
            with self.assertRaises(outbound.OperationTimeout):
                outbound.bounded(held, deadline_s=0.05)
        with self.assertRaises(outbound.OutboundBusy):
            outbound.bounded(calls.append, 2, deadline_s=5)
        self.assertEqual((len(calls), outbound_threads()), (CAP, CAP))
        gate.set()
        self.assertTrue(wait_idle())
        self.assertEqual(outbound.bounded(lambda: "ok", deadline_s=5), "ok")

    def test_the_cap_is_configurable_and_checked(self):
        outbound.configure(2)
        self.fill_cap(2)
        with self.dns.patch(), self.assertRaises(outbound.OutboundBusy):
            channels.http_transport("GET", STALL_URL, {}, None, DEADLINE_S)
        for bad in (0, 17, "4", True):
            with self.assertRaises(ValueError):
                outbound.configure(bad)

    def test_a_dns_stall_has_its_own_shorter_deadline_and_its_own_name(self):
        with self.dns.patch(), mock.patch.object(channels, "DNS_TIMEOUT_S", 0.2):
            t0 = time.monotonic()
            with self.assertRaises(outbound.DnsTimeout):
                channels.http_transport("GET", STALL_URL, {}, None, 5)
            elapsed = time.monotonic() - t0
        self.assertLess(elapsed, 1.0, "the DNS deadline was not applied (%.2f s)" % elapsed)
        self.assertGreaterEqual(elapsed, 0.15)

    def test_an_abandoned_lookup_never_goes_on_to_connect(self):
        sink = SmtpSink()
        self.addCleanup(sink.close)
        with self.dns.patch():
            with self.assertRaises(outbound.DnsTimeout):
                channels.smtp_transport("127.0.0.1", sink.port, "u", "pw", "u@example.invalid", b"x", DEADLINE_S,
                                        smtp_factory=lambda h, p, t: channels.GuardedSMTP(h, p, timeout=t))
            self.dns.release()
            self.assertTrue(wait_idle())
        self.assertEqual(sink.connections, 0, "the abandoned worker connected after its lookup returned")


class EhloName(Isolated, unittest.TestCase):
    """A1-05: without local_hostname smtplib names itself with socket.getfqdn() (a reverse lookup of
    this PC), and for a dotless answer with gethostbyname(gethostname()), outside the D31/S4B-03
    deadlines. Every SMTP session here gives channels.EHLO_NAME instead, so a send never asks for
    this PC's own name: it succeeds when those calls raise and does not wait when they hang."""

    HANG_S = 3.0

    def setUp(self):
        self.isolate()
        self.sink = SmtpSink()
        self.addCleanup(self.sink.close)

    def test_a_send_succeeds_when_getfqdn_raises(self):
        asked = []

        def refuse(name):
            def f(*a, **kw):
                asked.append(name)
                raise OSError("A1-05: %s was called during a send" % name)
            return f
        with mock.patch("socket.getfqdn", refuse("getfqdn")), mock.patch("socket.gethostbyaddr", refuse("gethostbyaddr")), \
                mock.patch("socket.gethostname", refuse("gethostname")):
            self.assertEqual(email_channel(self.sink.port).send("ehlo-raise", "b"), "sent")
        self.assertEqual(asked, [])
        self.assertEqual(self.sink.subjects, ["ehlo-raise"])
        self.assertEqual(self.sink.names, [channels.EHLO_NAME])

    def test_a_blocking_getfqdn_does_not_block_a_send(self):
        gate, entered = threading.Event(), []
        self.addCleanup(gate.set)

        def hang(*a, **kw):
            entered.append(1)
            gate.wait(self.HANG_S)
            return "late.example"
        with mock.patch("socket.getfqdn", hang), mock.patch("socket.gethostbyaddr", hang):
            t0 = time.monotonic()
            out = email_channel(self.sink.port).send("ehlo-block", "b")
            elapsed = time.monotonic() - t0
        self.assertEqual((out, entered), ("sent", []))
        self.assertLess(elapsed, 2.0, "the send waited for a name lookup (%.2f s)" % elapsed)
        self.assertEqual(self.sink.subjects, ["ehlo-block"])

    def test_both_smtp_classes_and_the_real_factory_use_the_fixed_name(self):
        self.assertEqual(channels.EHLO_NAME, "jarvis.local")
        with mock.patch("socket.getfqdn", side_effect=AssertionError("getfqdn")):
            self.assertEqual(channels.GuardedSMTP().local_hostname, channels.EHLO_NAME)
            self.assertEqual(channels.GuardedSMTPSSL(context=channels.client_context()).local_hostname,
                             channels.EHLO_NAME)
        made = []

        class Recorder:  # stands in for GuardedSMTPSSL: records how the real factory builds it, connects nowhere
            def __init__(self, *a, **kw):
                made.append(kw)

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def login(self, *a):
                pass

            def sendmail(self, *a):
                pass
        with mock.patch.object(channels, "GuardedSMTPSSL", Recorder):
            channels.smtp_transport("smtp.example", 465, "u", "p", "u@x.example", b"m", 5)
        self.assertEqual([kw.get("local_hostname") for kw in made], [channels.EHLO_NAME])


class Outcomes(Isolated, unittest.TestCase):
    def setUp(self):
        self.isolate()

    def test_channels_name_a_dns_stall_and_a_stalled_send_apart(self):
        hb, _ = http_channels()
        with self.dns.patch(), mock.patch.object(channels, "SEND_TIMEOUT_S", DEADLINE_S):
            out = hb.ping("OK")
        self.assertEqual((out, out.why), ("timeout", "dns_timeout"))
        self.dns.release()
        self.assertTrue(wait_idle())
        srv = Trickle("http")
        self.addCleanup(srv.close)
        secrets = keystore.AlertSecrets(FakeSecretBackend({"Jarvis/alert/healthchecks_url": FIXTURE_URL}))
        hb = channels.HeartbeatChannel(secrets, transport=channels.http_transport)
        with to_loopback(srv.port), mock.patch.object(channels, "SEND_TIMEOUT_S", DEADLINE_S):
            out = hb.ping("OK")
        self.assertEqual((out, out.why), ("timeout", "send_timeout"))

    def test_every_channel_answers_busy_with_the_cap_full(self):
        self.fill_cap()
        hb, push = http_channels()
        em = email_channel(9)
        with self.dns.patch():
            self.assertEqual(hb.ping("OK"), "busy")
            self.assertEqual(push.send("t", "b", 4, "warning"), "busy")
            self.assertEqual(em.send("s", "b"), "busy")
            self.assertEqual(push.poll_acks("abc"), ([], "abc"))
        self.assertEqual(len(self.dns.entered), CAP)

    def test_a_provider_call_is_refused_as_a_network_error(self):
        self.fill_cap()
        with self.assertRaises(openai_compat.ProviderError) as cm:
            openai_compat.urllib_transport(STALL_URL, {}, b"{}", 5)
        self.assertEqual(cm.exception.category, "network_error")


class Queue(Isolated, Base):
    """Sends beyond the cap stay queued, untouched, and drain in order, each once, after the stall."""

    def setUp(self):
        super().setUp()
        self.isolate()
        self.sink = SmtpSink()
        self.addCleanup(self.sink.close)
        self.wall = at(12)
        self.ch = FakeChannels(email=email_channel(self.sink.port))
        self.ids = [alerts.raise_alert(self.conn, self.log, "svc", "case%d" % i, "warn", wall=self.wall) for i in range(8)]

    def run_pass(self):
        return alerts.Dispatcher(self.conn, self.log, self.ch, CFG, wall=self.wall).run()

    def state(self):
        return ([alerts.get(self.conn, i) for i in self.ids],
                self.conn.execute("SELECT alert_id, channel, outcome, detail FROM alert_delivery ORDER BY id").fetchall())

    def test_queued_sends_are_kept_and_drain_in_order_once(self):
        with self.dns.patch(), mock.patch.object(channels, "SEND_TIMEOUT_S", DEADLINE_S):
            # CJ D58 aggregates these eight warnings into one bounded message. Fill all four
            # real outbound places across separately logged retry passes, retaining every event.
            for _ in range(CAP):
                res=self.run_pass()
                self.assertEqual(res['failed'],len(self.ids))
                self.wall.advance(CFG.retry_min*60)
            res = self.run_pass()
            self.assertEqual(res["stopped"], "busy")
            self.assertEqual(len(self.dns.entered), CAP)
            self.assertLessEqual(outbound_threads(), CAP)
            rows, deliveries = self.state()
            self.assertEqual(deliveries, [(i, "email", "timeout", "dns_timeout") for _ in range(CAP) for i in self.ids])
            for a in rows:
                self.assertEqual((a["state"], a["attempts"], a["email_ts"], a["held"]), ("open", CAP, None, ""))
            self.assertEqual(len([r for r in self.rows("deliver") if r[3] == "stopped_busy"]), 1)
            # still stuck: a later pass starts no worker and changes nothing
            before = self.state()
            self.wall.advance(CFG.retry_min * 60)
            self.assertEqual(self.run_pass()["stopped"], "busy")
            self.assertEqual(self.state(), before)
            self.assertEqual(len(self.dns.entered), CAP)
            self.assertEqual(len([r for r in self.rows("deliver") if r[3] == "stopped_busy"]), 1, "logged once")
            # the stall clears: the abandoned workers end without sending anything
            self.dns.release()
            self.assertTrue(wait_idle())
            self.assertEqual(self.sink.connections, 0)
            self.wall.advance(CFG.retry_min * 60)
            res = self.run_pass()
        self.assertEqual(res["sent"], 8)
        self.assertEqual(len(self.sink.subjects),1)
        self.assertIn('8 warnings',self.sink.subjects[0])
        self.wall.advance(3600)
        self.run_pass()
        self.assertEqual(len(self.sink.subjects), 1, "a message was sent twice")
        self.assertEqual({alerts.get(self.conn, i)["state"] for i in self.ids}, {"closed"})

    def test_a_busy_push_leaves_the_alert_exactly_as_it_was(self):
        cid = alerts.raise_alert(self.conn, self.log, "svc", "urgent", "critical", wall=self.wall)
        _, push = http_channels()
        self.ch = FakeChannels(push=push)
        self.fill_cap()
        before = alerts.get(self.conn, cid)
        with self.dns.patch():
            self.assertEqual(self.run_pass()["stopped"], "busy")
        self.assertEqual(alerts.get(self.conn, cid), before)


class CoreWithFullCap(Isolated, CoreCase):
    def services_dict(self):
        return {"svc": self.fx.service("sleeper")}

    def setUp(self):
        super().setUp()
        self.isolate()
        self.reg = self.fx.load(self.services_dict(), jobs=dict(JOBS, dispatch={
            "function": "alert_dispatch", "every_s": 30, "parent": "jarvis", "effects": "alerts"}),
            job_functions=tuple(core.JOB_FUNCTIONS))
        self.wall = FakeClock(home_epoch(2026, 10, 20, 12, 0))

    def test_pause_applies_on_the_first_tick_with_the_cap_full(self):
        ch = fake_channels()
        ch.heartbeat, ch.push = http_channels()
        c = self.new_core(wall=self.wall, channels=ch, cfg=config.load(config_dict()))
        alerts.raise_alert(c.conn, c.alog, "svc", "urgent", "critical")
        self.assertEqual(self.running(c), {"svc"})
        self.fill_cap()
        with self.cj() as conn:
            control.pause(conn, "all", "cj_cli", list(self.reg.entries), log=actionlog.ActionLog(conn, c.tree.nodes()))
        with self.dns.patch():
            t0 = time.monotonic()
            c.tick()
            elapsed = time.monotonic() - t0
            self.assertTrue(c.settle(10))
        self.assertLess(elapsed, c.grace_s + c.dispatch_wait_s, "the tick waited on the stuck network (%.2f s)" % elapsed)
        self.assertEqual(control.engine_state(c.conn), "paused")
        self.assertEqual(c.sup.status()["svc"]["state"], "paused")
        self.assertEqual((outbound_threads(), len(self.dns.entered)), (CAP, CAP), "a new worker was started")
        self.assertIn("busy", [r["code"] for r in actionlog.rows(c.conn, limit=500) if r["kind"] == "heartbeat"])

    def test_one_network_stuck_warn_after_the_threshold_shown_at_once(self):
        cfg = config.load(dict(config_dict(), outbound={"max_workers": 4, "stuck_warn_min": 5}))
        ch = fake_channels()
        ch.email.answer = ch.push.answer = "busy"  # what the real channels answer with the cap full
        c = self.new_core(wall=self.wall, channels=ch, cfg=cfg)
        alerts.raise_alert(c.conn, c.alog, "svc", "urgent", "critical")  # a push and an email wait
        view = RuntimeView(self.home, self.base, self.vols, self.reg, cfg)
        self.fill_cap()

        def stuck_rows():
            rows = actionlog.rows(c.conn, limit=1000)
            return ([r for r in rows if (r["kind"], r["code"]) == ("deliver", "network_stuck")],
                    [r for r in rows if (r["kind"], r["code"]) == ("alert", "network_stuck")])
        c.tick()
        self.clock.advance(299)
        self.wall.advance(299)
        c.tick()
        self.assertEqual(stuck_rows(), ([], []), "warned before the threshold")
        self.assertFalse(view.graph()["health"]["network"]["stuck"])
        self.clock.advance(2)
        self.wall.advance(2)
        c.tick()
        events, raised = stuck_rows()
        self.assertEqual(len(events), 1)
        self.assertIn("waiting=2", events[0]["detail"])
        self.assertEqual(len(raised), 1)
        warn = [a for a in alerts.listing(c.conn, ("open",)) if a["code"] == "network_stuck"]
        self.assertEqual([(a["level"], a["node"]) for a in warn], [("warn", "jarvis")])
        health = view.graph()["health"]
        self.assertTrue(health["network"]["stuck"])
        self.assertEqual(health["network"]["waiting"], 2)
        self.assertNotEqual(health["status"], "green")
        self.assertIn("2 messages are waiting", health["text"])
        self.assertIn(warn[0]["id"], [a["id"] for a in view.graph()["alerts"]])
        for _ in range(3):  # still stuck: no second event or WARN
            self.clock.advance(600)
            self.wall.advance(600)
            c.tick()
        self.assertTrue(c.settle(10))
        events, raised = stuck_rows()
        self.assertEqual((len(events), len(raised)), (1, 1))
        self.assertEqual(c.conn.execute("SELECT COUNT(*) FROM alert_delivery WHERE alert_id = ?", (warn[0]["id"],))
                         .fetchone()[0], 0, "the WARN was not queued behind the cap")
        self.dns.release()
        self.assertTrue(wait_idle())
        c.tick()
        self.assertIn(("deliver", "network_ok"), [(r["kind"], r["code"]) for r in actionlog.rows(c.conn, limit=1000)])
        health = view.graph()["health"]
        self.assertFalse(health["network"]["stuck"])
        self.assertNotIn("waiting", health["text"])

    def test_a_busy_digest_is_not_counted_as_a_failed_try(self):
        ch = fake_channels()
        self.wall = FakeClock(home_epoch(2026, 10, 21, 6, 59, 30))
        c = self.new_core(wall=self.wall, channels=ch, cfg=config.load(config_dict()))
        c.tick()
        self.assertTrue(c.settle(10))
        ch.email.answer = "busy"
        self.wall.advance(35)
        self.clock.advance(1)
        c.tick()
        self.assertTrue(c.settle(10))
        day, state, fails, _ = digest._read_state(c.conn)
        self.assertEqual((state, fails), ("pending", 0))
        ch.email.answer = "sent"
        for _ in range(3):
            self.wall.advance(digest.BUSY_RETRY_S)
            self.clock.advance(digest.BUSY_RETRY_S)
            c.tick()
            self.assertTrue(c.settle(10))
        codes = [r["code"] for r in actionlog.rows(c.conn, limit=500) if r["kind"] == "digest"]
        self.assertEqual(codes, ["busy", "sent"])


class Config(unittest.TestCase):
    def test_defaults_and_limits(self):
        cfg = config.load(config_dict())
        self.assertEqual((cfg.outbound.max_workers, cfg.outbound.stuck_warn_min), (4, 5))
        shipped = config.load()
        self.assertEqual((shipped.outbound.max_workers, shipped.outbound.stuck_warn_min), (4, 5))
        for bad in ({"max_workers": 0}, {"max_workers": 17}, {"stuck_warn_min": 0}, {"other": 1}, []):
            with self.subTest(bad=bad), self.assertRaises(config.ConfigError):
                config.load(dict(config_dict(), outbound=bad))


class ThirtySeconds(Isolated, unittest.TestCase):
    """S4B-03 regression: a server that keeps trickling bytes is still cut off at the real 30 s."""

    def setUp(self):
        self.isolate()

    def test_trickling_http_and_smtp_end_at_the_default_deadline(self):
        self.assertEqual(channels.SEND_TIMEOUT_S, 30)
        http_srv, smtp_srv = Trickle("http", nbytes=800), Trickle("smtp", nbytes=800)  # 40 s of bytes each
        self.addCleanup(http_srv.close)
        self.addCleanup(smtp_srv.close)
        secrets = keystore.AlertSecrets(FakeSecretBackend({"Jarvis/alert/healthchecks_url": FIXTURE_URL}))
        hb = channels.HeartbeatChannel(secrets, transport=channels.http_transport)
        em = email_channel(smtp_srv.port)
        results = {}

        def timed(name, fn):
            t0 = time.monotonic()
            out = fn()
            results[name] = (out, getattr(out, "why", ""), time.monotonic() - t0)
        with to_loopback(http_srv.port):
            threads = [threading.Thread(target=timed, args=("http", lambda: hb.ping("OK"))),
                       threading.Thread(target=timed, args=("smtp", lambda: em.send("s", "b")))]
            for t in threads:
                t.start()
            for t in threads:
                t.join(60)
        for name in ("http", "smtp"):
            out, why, elapsed = results[name]
            with self.subTest(name=name):
                self.assertEqual((out, why), ("timeout", "send_timeout"))
                self.assertTrue(29.5 < elapsed < 32, "%s ended after %.2f s" % (name, elapsed))
        self.assertTrue(http_srv.closed.wait(3) and smtp_srv.closed.wait(3), "a connection was left open")


class HundredStalls(Isolated, unittest.TestCase):
    """100 stalled sends in 10 rounds: 5 DNS stalls that clear late (4 fill the cap, the 5th is
    refused), then, once those workers have ended, 5 trickling replies. Threads and open sockets
    measured after every send stay within the cap, and all are gone at the end."""

    def setUp(self):
        self.isolate()

    def test_threads_and_sockets_stay_bounded(self):
        srv = Trickle("http", nbytes=400)
        self.addCleanup(srv.close)
        dns = HeldDns(hold_s=4.0, hosts={"localhost"})  # longer than the round's five 0.5 s deadlines
        kinds, peak = collections.Counter(), {"threads": 0, "sockets": 0, "os_sockets": 0}
        with dns.patch():
            for i in range(100):
                host = "localhost" if i % 10 < 5 else "127.0.0.1"
                if i % 10 == 5:
                    self.assertTrue(wait_idle(15), "the late lookups did not end")
                try:
                    with to_loopback(srv.port, host=host):
                        channels.http_transport("GET", FIXTURE_URL, {}, None, DEADLINE_S)
                    kinds["answered"] += 1
                except outbound.DnsTimeout:
                    kinds["dns_timeout"] += 1
                except outbound.OperationTimeout:
                    kinds["send_timeout"] += 1
                except outbound.OutboundBusy:
                    kinds["busy"] += 1
                peak["threads"] = max(peak["threads"], outbound_threads())
                peak["sockets"] = max(peak["sockets"], client_sockets(srv.port))
                peak["os_sockets"] = max(peak["os_sockets"], tcp_open(srv.port))
                time.sleep(0.05)
            self.assertTrue(wait_idle(10))
        time.sleep(0.3)
        final = {"threads": outbound_threads(), "sockets": client_sockets(srv.port), "os_sockets": tcp_open(srv.port)}
        print("\n  S4BR-01 100 stalls: %s; peak %s (cap %d); after %s"
              % (dict(sorted(kinds.items())), peak, CAP, final))
        self.assertEqual(kinds, {"dns_timeout": 40, "busy": 10, "send_timeout": 50})
        self.assertEqual(peak["threads"], CAP)  # the cap was reached, never passed
        self.assertLessEqual(peak["sockets"], CAP)
        self.assertLessEqual(peak["os_sockets"], CAP)
        self.assertEqual(final, {"threads": 0, "sockets": 0, "os_sockets": 0})
        self.assertEqual((outbound._aborters, outbound._abandoned), ({}, set()))


if __name__ == "__main__":
    unittest.main()
