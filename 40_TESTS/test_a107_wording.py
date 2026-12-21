"""A107-02: two go-live wording fixes.

(a) A Gmail login refused with 535 was reported "failed": smtplib's login() tries the next
    advertised AUTH method after the refusal, and Gmail hangs up on that second try, so the error
    that surfaced was SMTPServerDisconnected. The engine now logs in with ONE method and reports
    the 535 as "auth_error". A loopback fake behaves like Gmail (PLAIN refused with 535, the
    connection dropped on AUTH LOGIN).
(b) A certificate that does not verify was "network_error". It is now "certificate_error", with a
    plain-English line in test-alert, the doctor and the dashboard; the alert_delivery table
    accepts it (migration 12, every row kept).

Loopback only; the TLS cases use the run-time test PKI from tls_support.
"""
import base64
import io
import socketserver
import sqlite3
import ssl
import sys
import threading
import unittest
import urllib.error
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine_support  # noqa: E402,F401 - puts 20_SRC on the path
import tls_support  # noqa: E402
from alert_support import MARK_EMAIL, FakeSecretBackend, fake_channels  # noqa: E402
from engine_support import config_dict  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from jarvis_engine import actionlog, channels, cli, config, control, db, keystore  # noqa: E402
from jarvis_gui import plain, runtime as gui_runtime  # noqa: E402

PASSWORD = "right-app-password"


class FakeGmail:
    """A loopback SMTP server. auth="gmail": AUTH PLAIN checks the password (535 when wrong) and
    AUTH LOGIN drops the connection, as Gmail did at go-live. auth="login": only LOGIN, answered
    properly. Records each AUTH attempt and each message."""

    def __init__(self, auth="gmail"):
        self.attempts, self.messages = [], []
        outer = self

        class H(socketserver.StreamRequestHandler):
            def say(self, text):
                self.wfile.write(text.encode("ascii") + b"\r\n")

            def handle(self):
                self.say("220 fixture ESMTP")
                while True:
                    line = self.rfile.readline().decode("ascii", "replace").strip()
                    if not line:
                        return
                    verb = line.split(" ")[0].upper()
                    if verb in ("EHLO", "HELO"):
                        methods = "LOGIN PLAIN XOAUTH2" if auth == "gmail" else "LOGIN"
                        self.say("250-fixture")
                        self.say("250-AUTH " + methods)
                        self.say("250 8BITMIME")
                    elif line.upper().startswith("AUTH PLAIN"):
                        outer.attempts.append("PLAIN")
                        raw = base64.b64decode(line.split(" ", 2)[2]).split(b"\0")
                        self.say("235 ok" if raw[-1] == PASSWORD.encode() else "535 5.7.8 Username and Password not accepted")
                    elif line.upper().startswith("AUTH LOGIN"):
                        outer.attempts.append("LOGIN")
                        if auth == "gmail":
                            return  # Gmail hangs up
                        self.say("334 VXNlcm5hbWU6")
                        self.rfile.readline()
                        self.say("334 UGFzc3dvcmQ6")
                        pw = base64.b64decode(self.rfile.readline().strip())
                        self.say("235 ok" if pw == PASSWORD.encode() else "535 5.7.8 Username and Password not accepted")
                    elif verb in ("MAIL", "RCPT", "RSET", "NOOP"):
                        self.say("250 ok")
                    elif verb == "DATA":
                        self.say("354 go ahead")
                        body = []
                        while True:
                            d = self.rfile.readline()
                            if d in (b".\r\n", b""):
                                break
                            body.append(d)
                        outer.messages.append(b"".join(body))
                        self.say("250 queued")
                    elif verb == "QUIT":
                        self.say("221 bye")
                        return
                    else:
                        self.say("502 no")

        self.server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), H)
        self.server.daemon_threads = True
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(5)


def email_channel(port, password, factory=None, host="127.0.0.1"):
    secrets = keystore.AlertSecrets(FakeSecretBackend({"Jarvis/alert/email": MARK_EMAIL,
                                                       "Jarvis/alert/gmail_app_password": password}))
    factory = factory or (lambda h, p, t: channels.GuardedSMTP(h, p, timeout=t))
    return channels.EmailChannel(secrets, SimpleNamespace(smtp_host=host, smtp_port=port),
                                 transport=lambda *a: channels.smtp_transport(*a, smtp_factory=factory))


class RejectedLogin(unittest.TestCase):
    def server(self, auth="gmail"):
        s = FakeGmail(auth)
        self.addCleanup(s.close)
        return s

    def test_the_fake_behaves_like_gmail_with_smtplib_alone(self):
        """The go-live symptom: stdlib login() moves on to LOGIN and the hang-up is what surfaces."""
        s = self.server()
        with smtplib_client(s.port) as c, self.assertRaises(channels.smtplib.SMTPServerDisconnected):
            c.login(MARK_EMAIL, "wrong")
        self.assertEqual(s.attempts, ["PLAIN", "LOGIN"])

    def test_a_refused_login_is_auth_error(self):
        s = self.server()
        self.assertEqual(email_channel(s.port, "wrong").send("subject", "body"), "auth_error")
        self.assertEqual(s.attempts, ["PLAIN"], "one AUTH attempt only")
        self.assertEqual(s.messages, [])

    def test_the_right_password_still_sends(self):
        s = self.server()
        self.assertEqual(email_channel(s.port, PASSWORD).send("subject", "body"), "sent")
        self.assertEqual((s.attempts, len(s.messages)), (["PLAIN"], 1))

    def test_a_login_only_server_works_and_refuses_the_same_way(self):
        s = self.server("login")
        self.assertEqual(email_channel(s.port, "wrong").send("s", "b"), "auth_error")
        self.assertEqual(email_channel(s.port, PASSWORD).send("s", "b"), "sent")
        self.assertEqual(s.attempts, ["LOGIN", "LOGIN"])

    def test_the_real_tls_class_logs_in_the_same_way(self):
        self.assertTrue(issubclass(channels.GuardedSMTPSSL, channels._OneLogin))
        self.assertIs(channels.GuardedSMTPSSL.login, channels._OneLogin.login)
        self.assertIs(channels.GuardedSMTP.login, channels._OneLogin.login)


def smtplib_client(port):
    return channels.smtplib.SMTP("127.0.0.1", port, local_hostname="jarvis.local", timeout=5)


class CertificateCategory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pki = tls_support.Pki()
        cls.server = tls_support.TlsServer(cls.pki)

    @classmethod
    def tearDownClass(cls):
        cls.server.close()
        cls.pki.cleanup()

    def test_category_words(self):
        err = ssl.SSLCertVerificationError(1, "certificate verify failed")
        self.assertEqual(channels._category(err), "certificate_error")
        self.assertEqual(channels._category(urllib.error.URLError(err)), "certificate_error")
        self.assertEqual(channels._category(ssl.SSLError(1, "handshake failure")), "network_error")
        self.assertEqual(channels._category(ConnectionRefusedError()), "network_error")

    def test_the_watchdog_ping_reports_certificate_error(self):
        url = "https://localhost:%d/ping" % self.server.port
        hb = channels.HeartbeatChannel(keystore.AlertSecrets(FakeSecretBackend({"Jarvis/alert/healthchecks_url": url})),
                                       transport=channels.http_transport)
        with mock.patch.object(ssl, "enum_certificates", tls_support.fake_stores(), create=True):
            self.assertEqual(hb.ping("OK"), "certificate_error")
        with mock.patch.object(ssl, "enum_certificates", tls_support.fake_stores(root=[self.pki.U]), create=True):
            self.assertEqual(hb.ping("OK"), "sent")

    def test_the_email_reports_certificate_error(self):
        factory = lambda h, p, t: channels.GuardedSMTPSSL(  # noqa: E731
            h, p, context=channels.client_context(enum=tls_support.fake_stores()), timeout=t)
        ch = email_channel(self.server.port, PASSWORD, factory=factory, host="localhost")
        self.assertEqual(ch.send("s", "b"), "certificate_error")

    def test_every_failure_word_has_a_plain_line(self):
        for word in ("auth_error", "certificate_error", "network_error", "timeout", "http_error", "no_secret",
                     "no_channel", "refused_recipient", "busy", "failed"):
            with self.subTest(word=word):
                self.assertTrue(channels.explain(word))
                self.assertEqual(plain.banned_words(channels.explain(word)), [])
        self.assertEqual(channels.explain("sent"), "")
        self.assertEqual(channels.explain(channels._timeout("dns_timeout")), channels.explain("timeout"))
        self.assertIn("check-tls.ps1", channels.explain("certificate_error"))

    def test_the_dashboard_line(self):
        text = gui_runtime.heartbeat_text("certificate_error")
        self.assertIn("certificate", text)
        self.assertEqual(plain.banned_words(text), [])
        self.assertEqual(gui_runtime.heartbeat_text("network_error"), "The watchdog could not be reached.")


class TestAlertOutput(unittest.TestCase):
    def test_each_failure_gets_its_line(self):
        ch = fake_channels()
        ch.email.answer, ch.heartbeat.answer = "auth_error", "certificate_error"
        out = io.StringIO()
        code = cli.main(["test-alert"], environ={}, cfg=config.load(config_dict()), channels=ch, out=out)
        text = out.getvalue()
        self.assertEqual(code, cli.EXIT_PROBLEM)
        self.assertIn("email:    auth_error - the server refused the login", text)
        self.assertIn("heartbeat: certificate_error - the server's certificate could not be checked", text)
        self.assertIn("push:     sent\n", text)


class Migration12(unittest.TestCase):
    def conn(self):
        c = sqlite3.connect(":memory:", isolation_level=None)
        self.addCleanup(c.close)
        c.execute("PRAGMA recursive_triggers = ON")
        return c

    def test_rows_kept_and_the_new_word_accepted(self):
        c = self.conn()
        upto = lambda n: [m for m in db.MIGRATIONS if m[0] <= n]  # noqa: E731 (later migrations exist: sphere round 13)
        with mock.patch.object(db, "MIGRATIONS", upto(11)), mock.patch.object(db, "SCHEMA_VERSION", 11):
            self.assertEqual(db.migrate(c), 11)
        for i, (ch, oc) in enumerate((("email", "sent"), ("push", "network_error"), ("email", "auth_error")), 1):
            c.execute("INSERT INTO alert_delivery (ts, alert_id, channel, outcome, detail) VALUES (?, ?, ?, ?, ?)",
                      ("2026-10-27T10:0%d:00Z" % i, 7, ch, oc, "d%d" % i))
        with self.assertRaises(sqlite3.IntegrityError):  # v1.0.2's table refuses the new word
            c.execute("INSERT INTO alert_delivery (ts, alert_id, channel, outcome) VALUES ('t', 1, 'email', "
                      "'certificate_error')")
        before = c.execute("SELECT * FROM alert_delivery ORDER BY id").fetchall()
        with mock.patch.object(db, "MIGRATIONS", upto(12)), mock.patch.object(db, "SCHEMA_VERSION", 12):
            self.assertEqual(db.migrate(c), 12)
        self.assertEqual(c.execute("SELECT * FROM alert_delivery ORDER BY id").fetchall(), before)
        c.execute("INSERT INTO alert_delivery (ts, alert_id, channel, outcome) VALUES ('t', 1, 'email', 'certificate_error')")
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("INSERT INTO alert_delivery (ts, alert_id, channel, outcome) VALUES ('t', 1, 'email', 'bogus')")
        for sql in ("UPDATE alert_delivery SET outcome = 'sent' WHERE id = 2", "DELETE FROM alert_delivery WHERE id = 1",
                    "INSERT OR REPLACE INTO alert_delivery (id, ts, alert_id, channel, outcome) VALUES (1, 't', 1, 'email', 'sent')"):
            with self.subTest(sql=sql[:20]), self.assertRaises(sqlite3.DatabaseError):
                c.execute(sql)
        names = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE tbl_name = 'alert_delivery'")}
        self.assertEqual(names, {"alert_delivery", "alert_delivery_channel", "alert_delivery_no_update",
                                 "alert_delivery_no_delete", "alert_delivery_no_replace"})
        self.assertEqual(c.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_a_fresh_database_is_at_12(self):
        self.assertGreaterEqual(db.SCHEMA_VERSION, 12)  # 13 since the sphere round (D48/D49: new tables only)
        self.assertEqual([m[0] for m in db.MIGRATIONS], list(range(1, db.SCHEMA_VERSION + 1)))
        self.assertIn("certificate_error", db.DELIVERY_OUTCOMES)


class DoctorLine(CoreCase):
    def services_dict(self):
        return {}

    def test_the_heartbeat_line_says_why(self):
        with self.cj() as conn:
            control.write_core_tick(conn)
            actionlog.ActionLog(conn, list(self.reg.entries)).write("heartbeat", "jarvis", "alerts", code="certificate_error")
        out = io.StringIO()
        secrets = keystore.AlertSecrets(FakeSecretBackend({}))
        cli.main(["doctor"], environ={"JARVIS_HOME": self.home}, allowed_base=self.base, resolver=self.vols,
                 reg=self.reg, cfg=config.load(config_dict()), out=out, require_release=False, secrets=secrets,
                 task_query=lambda: "not installed")
        self.assertIn("[PROBLEM] the last watchdog heartbeat went out (certificate_error): the server's certificate "
                      "could not be checked against this PC's trusted roots", out.getvalue())


if __name__ == "__main__":
    unittest.main()
