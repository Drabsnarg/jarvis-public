"""Step 4 component 4: the email channel (STEP4_DESIGN section 3). Fake transport and fake
Credential Manager only; an audit hook refuses any socket while these run."""
import email
import re
import smtplib
import socket
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import MARK_EMAIL, MARK_PASSWORD, SECRETS, FakeSecretBackend  # noqa: E402
from engine_support import config_dict, forbid_network_and_spawn  # noqa: E402
from jarvis_engine import channels, config, keystore  # noqa: E402
from jarvis_engine.openai_compat import InjectionRequired  # noqa: E402

CFG = config.load(config_dict()).alerts
SRC = Path(__file__).resolve().parents[1] / "20_SRC"


class FakeSmtp:
    def __init__(self, raises=None):
        self.calls, self.raises = [], raises

    def __call__(self, host, port, user, password, to, message_bytes, timeout):
        self.calls.append(dict(host=host, port=port, user=user, password=password, to=to, msg=message_bytes,
                               timeout=timeout))
        if self.raises is not None:
            raise self.raises


class Email(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.backend = FakeSecretBackend()
        self.smtp = FakeSmtp()
        self.ch = channels.EmailChannel(keystore.AlertSecrets(self.backend), CFG, transport=self.smtp)

    def tearDown(self):
        self._iso.__exit__(None, None, None)

    def test_sends_one_tls_message_to_cj_only(self):
        self.assertEqual(self.ch.send("[Jarvis WARN] x", "What broke: y\n"), "sent")
        c = self.smtp.calls[0]
        self.assertEqual((c["host"], c["port"], c["user"], c["password"], c["to"]),
                         ("smtp.gmail.com", 465, MARK_EMAIL, MARK_PASSWORD, MARK_EMAIL))
        m = email.message_from_bytes(c["msg"])
        self.assertEqual((m["From"], m["To"], m["Subject"]), (MARK_EMAIL, MARK_EMAIL, "[Jarvis WARN] x"))
        self.assertIn("What broke: y", m.get_payload())
        self.assertNotIn(MARK_PASSWORD.encode(), c["msg"])
        self.assertTrue(self.ch.ready())

    def test_any_other_recipient_is_refused_before_the_transport(self):
        for to in ("someone@else.com", MARK_EMAIL + ".evil.com", "", "x@example.invalid"):
            with self.subTest(to=to):
                self.assertEqual(self.ch.send("s", "b", to=to), "refused_recipient")
        self.assertEqual(self.smtp.calls, [])
        self.assertEqual(self.ch.send("s", "b", to=MARK_EMAIL.upper()), "sent")  # the same address

    def test_subject_cannot_inject_headers(self):
        self.ch.send("hi\r\nBcc: other@example.com", "b")
        m = email.message_from_bytes(self.smtp.calls[0]["msg"])
        self.assertIsNone(m["Bcc"])
        self.assertNotIn(b"\r\nBcc:", self.smtp.calls[0]["msg"])

    def test_missing_or_bad_secrets_send_nothing(self):
        for values in ({}, dict(SECRETS, **{"Jarvis/alert/gmail_app_password": None}),
                       dict(SECRETS, **{"Jarvis/alert/email": "not an address\r\nBcc: x@y.z"})):
            with self.subTest(values=sorted(k for k, v in values.items() if v)):
                ch = channels.EmailChannel(keystore.AlertSecrets(FakeSecretBackend(
                    {k: v for k, v in values.items() if v})), CFG, transport=self.smtp)
                self.assertEqual(ch.send("s", "b"), "no_secret")
        self.assertEqual(self.smtp.calls, [])

        class Broken:
            def read(self, target):
                raise keystore.KeyStoreUnavailable("CredReadW error 5")
        ch = channels.EmailChannel(keystore.AlertSecrets(Broken()), CFG, transport=self.smtp)
        self.assertEqual(ch.send("s", "b"), "no_secret")
        self.assertFalse(ch.ready())

    def test_failures_become_fixed_words_without_their_text(self):
        cases = [(smtplib.SMTPAuthenticationError(535, ("bad " + MARK_PASSWORD).encode()), "auth_error"),
                 (socket.timeout("timed out " + MARK_EMAIL), "timeout"),
                 (ConnectionRefusedError("refused " + MARK_EMAIL), "network_error"),
                 (smtplib.SMTPRecipientsRefused({MARK_EMAIL: (550, b"no")}), "failed"),
                 (RuntimeError(MARK_PASSWORD), "failed")]
        for ex, want in cases:
            with self.subTest(want=want):
                ch = channels.EmailChannel(keystore.AlertSecrets(self.backend), CFG, transport=FakeSmtp(ex))
                self.assertEqual(ch.send("s", "b"), want)

    def test_a_transport_is_required(self):
        for kw in ({}, {"transport": None}):
            with self.subTest(kw=kw), self.assertRaises(InjectionRequired):
                channels.EmailChannel(keystore.AlertSecrets(self.backend), CFG, **kw)
        self.assertNotIn(MARK_PASSWORD, repr(self.ch))


class Secrets(unittest.TestCase):
    def test_targets_and_presence(self):
        s = keystore.AlertSecrets(FakeSecretBackend())
        self.assertEqual([s.target(n) for n in keystore.ALERT_SECRETS],
                         [t for t in SECRETS if t.startswith(keystore.ALERT_PREFIX)])
        self.assertTrue(all(s.present(n) for n in keystore.ALERT_SECRETS))
        with self.assertRaises(keystore.KeyStoreUnavailable):
            s.target("groq")  # never a provider key through this door
        self.assertEqual(repr(s), "AlertSecrets(FakeSecretBackend)")

    def test_real_transports_are_wired_only_in_production(self):
        for name in ("smtp_transport", "http_transport"):
            users = sorted(py.relative_to(SRC).as_posix() for py in SRC.rglob("*.py")
                           if re.search(r"\b%s\b" % name, py.read_text(encoding="utf-8")))
            with self.subTest(name=name):
                self.assertLessEqual(set(users), {"jarvis_engine/channels.py", "jarvis_engine/production.py"})

    def test_only_channels_reads_alert_secrets(self):
        callers = []
        for py in SRC.rglob("*.py"):
            text = py.read_text(encoding="utf-8")
            if re.search(r"secrets\.read\(|AlertSecrets\([^)]*\)\.read\(", text):
                callers.append(py.relative_to(SRC).as_posix())
        self.assertEqual(set(callers), {"jarvis_engine/channels.py"})


if __name__ == "__main__":
    unittest.main()
