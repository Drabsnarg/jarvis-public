"""Step 4 component 5: the ntfy push channel (STEP4_DESIGN sections 2-3). Fake HTTP transport and
fake Credential Manager only; sockets refused while these run."""
import json
import socket
import sys
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import MARK_TOPIC, SECRETS, FakeChannels, FakeEmail, FakeSecretBackend  # noqa: E402
from engine_support import forbid_network_and_spawn  # noqa: E402
from test_alerts_model import CFG, Base  # noqa: E402
from test_alerts_policy import at  # noqa: E402
from jarvis_engine import alerts, channels, keystore  # noqa: E402
from jarvis_engine.openai_compat import InjectionRequired  # noqa: E402


class FakeHttp:
    def __init__(self, status=200, body=b"{}", raises=None):
        self.calls, self.status, self.body, self.raises = [], status, body, raises

    def __call__(self, method, url, headers, body, timeout):
        self.calls.append(dict(method=method, url=url, headers=headers, body=body, timeout=timeout))
        if self.raises is not None:
            raise self.raises
        return self.status, self.body


def push(http, values=None):
    return channels.PushChannel(keystore.AlertSecrets(FakeSecretBackend(values)), CFG, transport=http)


class Push(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()

    def tearDown(self):
        self._iso.__exit__(None, None, None)

    def test_publishes_json_to_cj_topic_with_the_ack_button(self):
        http = FakeHttp()
        self.assertEqual(push(http).send("Jarvis CRITICAL: x", "What broke", 5, "rotating_light",
                                         ack={"id": 12, "token": "t" * 32}), "sent")
        c = http.calls[0]
        self.assertEqual((c["method"], c["url"]), ("POST", "https://ntfy.sh/"))
        doc = json.loads(c["body"])
        self.assertEqual((doc["topic"], doc["priority"], doc["tags"]), (MARK_TOPIC, 5, ["rotating_light"]))
        act = doc["actions"][0]
        self.assertEqual((act["action"], act["method"], act["url"], act["body"]),
                         ("http", "POST", "https://ntfy.sh/%s-ack" % MARK_TOPIC, "ack 12 " + "t" * 32))

    def test_only_cj_topic(self):
        http = FakeHttp()
        self.assertEqual(push(http).send("t", "b", 4, "warning", topic="someone-elses-topic-123"), "refused_recipient")
        self.assertEqual(http.calls, [])
        for values in ({}, dict(SECRETS, **{"Jarvis/alert/ntfy_topic": "short"}),
                       dict(SECRETS, **{"Jarvis/alert/ntfy_topic": "has/slash-and-more-chars"})):
            with self.subTest(values=values.get("Jarvis/alert/ntfy_topic")):
                self.assertEqual(push(http, values).send("t", "b", 4, "warning"), "no_secret")
        self.assertEqual(http.calls, [])

    def test_failures_become_fixed_words(self):
        for http, want in ((FakeHttp(status=403), "auth_error"), (FakeHttp(status=429), "http_error"),
                           (FakeHttp(raises=urllib.error.URLError(socket.timeout("t " + MARK_TOPIC))), "timeout"),
                           (FakeHttp(raises=urllib.error.URLError("dns " + MARK_TOPIC)), "network_error"),
                           (FakeHttp(raises=ValueError(MARK_TOPIC)), "failed")):
            with self.subTest(want=want):
                self.assertEqual(push(http).send("t", "b", 4, "warning"), want)

    def test_poll_reads_only_the_ack_topic(self):
        body = "\n".join(json.dumps(m) for m in (
            {"id": "a1", "event": "open"}, {"id": "a2", "event": "message", "message": "ack 3 " + "k" * 32},
            {"id": "../x", "event": "message", "message": "bad id"}, "not json")).encode() + b"\n{broken"
        http = FakeHttp(body=body)
        msgs, since = push(http).poll_acks(None)
        self.assertEqual(msgs, [{"id": "a2", "message": "ack 3 " + "k" * 32}])
        self.assertEqual(since, "a2")
        self.assertEqual(http.calls[0]["method"], "GET")
        self.assertTrue(http.calls[0]["url"].startswith("https://ntfy.sh/%s-ack/json?poll=1&since=10m" % MARK_TOPIC))
        push(http).poll_acks("a2")
        self.assertTrue(http.calls[1]["url"].endswith("since=a2"))
        self.assertEqual(push(FakeHttp(status=500)).poll_acks("a2"), ([], "a2"))
        self.assertEqual(push(FakeHttp(raises=OSError("x"))).poll_acks("a2"), ([], "a2"))

    def test_a_transport_is_required_and_the_real_one_is_https_only(self):
        with self.assertRaises(InjectionRequired):
            channels.PushChannel(keystore.AlertSecrets(FakeSecretBackend()), CFG)
        with self.assertRaises(ValueError):
            channels.http_transport("GET", "http://ntfy.sh/x", {}, None, 1)  # refused before any socket


class PhoneAckEndToEnd(Base):
    def test_push_then_phone_ack_through_the_real_channel(self):
        """The dispatcher, the real PushChannel and a fake ntfy server: the button's body acks."""
        published = []

        def server(method, url, headers, body, timeout):
            if method == "POST":
                published.append(json.loads(body))
                return 200, b"{}"
            acks = [{"id": "p%d" % i, "event": "message", "message": d["actions"][0]["body"]}
                    for i, d in enumerate(published[:1])]
            return 200, "\n".join(json.dumps(a) for a in acks).encode()
        wall = at(12)
        ch = FakeChannels(email=FakeEmail(), push=push(server))
        d = alerts.Dispatcher(self.conn, self.log, ch, CFG, wall=wall)
        i = alerts.raise_alert(self.conn, self.log, "svc", "max_restarts", "critical", wall=wall)
        d.run()
        self.assertEqual(alerts.get(self.conn, i)["state"], "open")
        wall.advance(60)
        d.run()  # the poll finds the phone's post
        self.assertEqual(alerts.get(self.conn, i)["acked_by"], "cj_phone")
        self.assertEqual(len(published), 1)


if __name__ == "__main__":
    unittest.main()
