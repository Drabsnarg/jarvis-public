"""Groq, Cerebras and OpenRouter adapters against fake transports (D24 Step 2 item 12, D25 #2).
No socket is opened: every test runs inside engine_support.forbid_network_and_spawn()."""
import json
import socket
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import config_dict, forbid_network_and_spawn  # noqa: E402
from jarvis_engine import config, openai_compat, providers  # noqa: E402
from jarvis_engine.openai_compat import AttemptRequest, ProviderError  # noqa: E402

KEY = "KEY-MARKER-http-5be1"
OK_BODY = json.dumps({"choices": [{"message": {"content": "hello"}}],
                      "usage": {"prompt_tokens": 7, "completion_tokens": 2}}).encode()


class FakeTransport:
    def __init__(self, status=200, body=OK_BODY, raise_=None):
        self.status, self.body, self.raise_, self.calls = status, body, raise_, []

    def __call__(self, url, headers, body, timeout):
        self.calls.append({"url": url, "headers": dict(headers), "body": json.loads(body), "timeout": timeout})
        if self.raise_:
            raise self.raise_
        return self.status, self.body


EXPECTED_URLS = {"groq": "https://api.groq.com/openai/v1/chat/completions",
                 "cerebras": "https://api.cerebras.ai/v1/chat/completions",
                 "openrouter": "https://openrouter.ai/api/v1/chat/completions"}


class Adapters(unittest.TestCase):
    def setUp(self):
        self.cfg = config.load(config_dict())
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()

    def tearDown(self):
        self._iso.__exit__(None, None, None)

    def adapter(self, pid, transport):
        return providers.build(self.cfg.providers[pid], transport=transport)

    def test_request_shape_for_each_provider(self):
        for pid, url in EXPECTED_URLS.items():
            with self.subTest(pid=pid):
                t = FakeTransport()
                reply = self.adapter(pid, t).attempt(AttemptRequest("say hi", system="be brief", max_tokens=50,
                                                                    timeout_s=9), KEY)
                self.assertEqual((reply.text, reply.tokens_in, reply.tokens_out, reply.cost_usd), ("hello", 7, 2, 0.0))
                (c,) = t.calls
                self.assertEqual(c["url"], url)
                self.assertEqual(c["headers"]["Authorization"], "Bearer " + KEY)
                self.assertEqual(c["headers"]["Content-Type"], "application/json")
                self.assertEqual(c["body"], {"model": self.cfg.providers[pid].model, "max_tokens": 50,
                                             "messages": [{"role": "system", "content": "be brief"},
                                                          {"role": "user", "content": "say hi"}]})
                self.assertEqual(c["timeout"], 9)
        self.assertTrue(self.cfg.providers["openrouter"].model.endswith(":free"))

    def test_error_map(self):
        cases = [(401, OK_BODY, "auth_error"), (403, OK_BODY, "auth_error"), (429, OK_BODY, "rate_limited"),
                 (500, OK_BODY, "http_error"), (404, OK_BODY, "http_error"), (200, b"not json", "bad_response"),
                 (200, b"{}", "bad_response"), (200, json.dumps({"choices": [{"message": {"content": 5}}]}).encode(),
                                                "bad_response")]
        for status, body, cat in cases:
            with self.subTest(status=status, body=body[:12]):
                with self.assertRaises(ProviderError) as cm:
                    self.adapter("groq", FakeTransport(status, body)).attempt(AttemptRequest("x"), KEY)
                self.assertEqual(cm.exception.category, cat)
                if status != 200:
                    self.assertEqual(cm.exception.http_status, status)

    def test_transport_failures_carry_no_text(self):
        for exc, cat in ((socket.timeout("timed out " + KEY), "timeout"), (TimeoutError(KEY), "timeout"),
                         (OSError("connection refused " + KEY), "network_error"),
                         (RuntimeError("echo of Authorization: Bearer " + KEY), "network_error"),
                         (ProviderError("network_error"), "network_error")):
            with self.subTest(exc=type(exc).__name__):
                with self.assertRaises(ProviderError) as cm:
                    self.adapter("cerebras", FakeTransport(raise_=exc)).attempt(AttemptRequest("x"), KEY)
                self.assertEqual(cm.exception.category, cat)
                self.assertNotIn(KEY, str(cm.exception) + repr(cm.exception))
                self.assertIsNone(cm.exception.__cause__)
                self.assertTrue(cm.exception.__suppress_context__ or cm.exception.__context__ is None)

    def test_https_only_and_no_key(self):
        import dataclasses
        p = dataclasses.replace(self.cfg.providers["groq"], base_url="http://api.groq.com/openai/v1")
        t = FakeTransport()
        with self.assertRaises(ProviderError):
            openai_compat.HttpProvider(p, transport=t).attempt(AttemptRequest("x"), KEY)
        with self.assertRaises(ProviderError) as cm:
            self.adapter("groq", t).attempt(AttemptRequest("x"), "")
        self.assertEqual(cm.exception.category, "auth_error")
        self.assertEqual(t.calls, [])

    def test_unknown_category_becomes_bad_response(self):
        self.assertEqual(ProviderError("something " + KEY).category, "bad_response")

    def test_prompt_never_in_request_repr(self):
        self.assertNotIn("secret prompt", repr(AttemptRequest("secret prompt")))

    def test_real_transport_refuses_plain_http_without_a_socket(self):
        with self.assertRaises(ProviderError):
            openai_compat.urllib_transport("http://example.invalid/x", {}, b"{}", 1)

    def test_socket_is_really_blocked_here(self):
        with self.assertRaises(PermissionError):
            socket.create_connection(("127.0.0.1", 9), timeout=1)
        openai_compat_violations = __import__("engine_support")._violations
        openai_compat_violations.pop()  # this one was deliberate


if __name__ == "__main__":
    unittest.main()
