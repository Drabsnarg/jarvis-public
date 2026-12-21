"""AI Brains & Providers (slice 2): the runtime provider registry, the credential vault boundary,
the Anthropic adapter, custom-endpoint checks and brain-role routing through the one wrapper.
Fake transports and a fake Credential Manager only; no network, no real key, no real provider."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import FakeKeyBackend, config_dict, forbid_network_and_spawn, temp_home  # noqa: E402
from test_local_lane import FakeLocal  # noqa: E402
from jarvis_engine import (actionlog, anthropic_api, brain_providers as bp, config, db, local, pause,  # noqa: E402
                           wrapper)
from jarvis_engine.keystore import KeyStore  # noqa: E402
from jarvis_engine.openai_compat import ProviderError  # noqa: E402


class MemoryBackend:
    """Both the keystore backend (wrapper reads) and the application vault (registry writes)."""

    def __init__(self):
        self.values = {}
        self.fail_delete = False

    def read(self, target):
        return self.values.get(target)

    def write_application(self, target, blob):
        self.values[target] = bytes(blob)

    def delete_application(self, target):
        if self.fail_delete:
            raise RuntimeError("vault failure fixture")
        return self.values.pop(target, None) is not None


class FakeHosted:
    """One scripted hosted endpoint: records every request, answers per URL."""

    def __init__(self):
        self.requests = []
        self.replies = {}  # url prefix -> (status, payload dict) or Exception

    def __call__(self, url, headers, body, timeout, method=None):
        self.requests.append({"url": url, "method": method or ("POST" if body is not None else "GET"),
                              "headers": dict(headers), "timeout": timeout,
                              "body": json.loads(body) if body else None})
        for prefix, answer in self.replies.items():
            if url.startswith(prefix):
                if isinstance(answer, Exception):
                    raise answer
                status, payload = answer
                return status, json.dumps(payload).encode()
        return 200, json.dumps({"choices": [{"message": {"content": "hosted answer"}},],
                                "usage": {"prompt_tokens": 3, "completion_tokens": 5}}).encode()


def anthropic_ok(text="claude answer", stop="end_turn"):
    return (200, {"content": [{"type": "text", "text": text}], "stop_reason": stop,
                  "usage": {"input_tokens": 11, "output_tokens": 7}})


class Case(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)
        self.conn = self.store.open()
        self.addCleanup(self.conn.close)
        self.log = actionlog.ActionLog(self.conn, ["jarvis"])
        self.backend = MemoryBackend()
        self.hosted = FakeHosted()
        self.local = FakeLocal("local answer")

    def cfg(self):
        d = config_dict(caps=50)
        d["providers"]["ollama"] = {"kind": "local", "model": "llama3.1:8b", "enabled": True, "needs_key": False,
                                    "base_url": "http://127.0.0.1:11434", "price_in_per_mtok": 0,
                                    "price_out_per_mtok": 0, "cap_per_day": 0, "timeout_s": 30}
        d["lanes"]["private"] = {"data_class": "sensitive", "enabled": True, "cap_per_day": 50,
                                 "chain": ["ollama", "claude"]}
        d["lanes"]["open"] = {"data_class": "public", "enabled": True, "cap_per_day": 50,
                              "chain": ["ollama", "claude"]}
        d["agents"]["jarvis"]["cap_per_day"] = 50
        return config.load(d)

    def engine(self):
        def runtime(conn, role, cls):
            return bp.candidates(conn, role, cls, transport=self.hosted, clock=lambda: self.nowv)
        self.nowv = 1000.0
        return wrapper.Engine(self.cfg(), self.store, pause.PauseSwitch(self.store), KeyStore(self.backend),
                              transport=self.hosted, runner=lambda *a: (1, ""), local_transport=self.local,
                              runtime=runtime)

    def add_provider(self, preset="anthropic", secret="sk-fixture-key", enabled=True, **extra):
        ident = bp.save(self.conn, self.log, dict({"id": None, "preset": preset}, **extra), "cj_gui")
        if secret:
            bp.set_secret(self.conn, self.log, ident, secret, "cj_gui", self.backend)
        if enabled:
            bp.set_enabled(self.conn, self.log, ident, True, "cj_gui")
        return ident

    def call(self, eng, lane="private", role="general_chat"):
        return wrapper.call(lane, "hello", agent="jarvis", purpose="summary", engine=eng, role=role)


class RegistryAndVault(Case):
    def test_keys_live_only_in_the_vault_and_are_never_in_db_or_listing(self):
        ident = self.add_provider(secret="sk-SECRET-SENTINEL-VALUE")
        for (value,) in self.conn.execute("SELECT value FROM engine_state"):
            self.assertNotIn("sk-SECRET-SENTINEL-VALUE", value, "no plaintext key in the database")
        shown = bp.listing(self.conn, self.backend)
        self.assertNotIn("sk-SECRET-SENTINEL-VALUE", json.dumps(shown))
        row = shown["providers"][0]
        self.assertEqual((row["vault"], row["status"]), ("saved", "connected"))
        self.assertEqual(self.backend.values["Jarvis/provider/" + ident], b"sk-SECRET-SENTINEL-VALUE")
        bp.set_secret(self.conn, self.log, ident, "sk-ROTATED", "cj_gui", self.backend)
        self.assertEqual(self.backend.values["Jarvis/provider/" + ident], b"sk-ROTATED", "replace rotates in place")

    def test_setup_required_before_a_key_exists_and_remove_deletes_the_credential(self):
        ident = self.add_provider(secret=None, enabled=False)
        row = bp.listing(self.conn, self.backend)["providers"][0]
        self.assertEqual(row["status"], "setup_required", "not merely Disabled")
        bp.set_secret(self.conn, self.log, ident, "sk-x", "cj_gui", self.backend)
        bp.set_role(self.conn, self.log, "general_chat", {"chain": [ident], "hosted_allowed": False}, "cj_gui")
        bp.remove(self.conn, self.log, ident, "cj_gui", self.backend)
        self.assertEqual(self.backend.values, {}, "removing the provider removed its vault credential")
        self.assertEqual(bp.registry(self.conn), [])
        self.assertEqual(bp.roles(self.conn)["general_chat"]["chain"], [], "roles forget a removed provider")

    def test_failed_vault_delete_keeps_the_entry_and_reports(self):
        ident = self.add_provider()
        self.backend.fail_delete = True
        with self.assertRaises(bp.ProvidersRefused):
            bp.remove(self.conn, self.log, ident, "cj_gui", self.backend)
        self.assertEqual(len(bp.registry(self.conn)), 1, "nothing was half-removed")

    def test_only_cj_and_only_valid_values(self):
        with self.assertRaises(bp.ProvidersRefused):
            bp.save(self.conn, self.log, {"id": None, "preset": "anthropic"}, "core")
        with self.assertRaises(bp.ProvidersRefused):
            bp.save(self.conn, self.log, {"id": None, "preset": "surprise"}, "cj_gui")
        ident = self.add_provider(secret=None, enabled=False)
        with self.assertRaises(bp.ProvidersRefused):
            bp.save(self.conn, self.log, {"id": ident, "name": "key sk-ABCDEFGHIJKLMNOPQRSTUVWX12345"}, "cj_gui")
        with self.assertRaises(bp.ProvidersRefused):
            bp.save(self.conn, self.log, {"id": ident, "base_url": "https://evil.example"}, "cj_gui")

    def test_custom_endpoint_validation_and_remote_acknowledgement(self):
        for bad in ("ftp://x", "https://user:pw@host", "https://h/#frag", "http://api.example.com", "not a url"):
            with self.subTest(bad=bad):
                with self.assertRaises(bp.ProvidersRefused):
                    bp.classify_endpoint(bad)
        self.assertEqual(bp.classify_endpoint("http://127.0.0.1:8080"), "local")
        self.assertEqual(bp.classify_endpoint("http://192.168.1.20:5000"), "lan")
        self.assertEqual(bp.classify_endpoint("https://llm.example.com"), "internet")
        ident = bp.save(self.conn, self.log, {"id": None, "preset": "custom",
                                              "base_url": "https://llm.example.com", "model": "my-model"}, "cj_gui")
        bp.set_secret(self.conn, self.log, ident, "sk-x", "cj_gui", self.backend)
        with self.assertRaises(bp.ProvidersRefused) as caught:
            bp.set_enabled(self.conn, self.log, ident, True, "cj_gui")
        self.assertEqual(caught.exception.code, "acknowledge_remote", "a non-local custom endpoint warns first")
        bp.save(self.conn, self.log, {"id": ident, "acknowledge_remote": True}, "cj_gui")
        self.assertTrue(bp.set_enabled(self.conn, self.log, ident, True, "cj_gui"))


class TestConnection(Case):
    def test_models_are_listed_errors_redacted_and_manual_model_kept(self):
        ident = self.add_provider()
        self.hosted.replies["https://api.anthropic.com/v1/models"] = (
            200, {"data": [{"id": "claude-sonnet-4-5"}, {"id": "claude-haiku-4-5"}]})
        out = bp.test_connection(self.conn, self.log, ident, self.hosted, self.backend, "cj_gui")
        self.assertEqual((out["ok"], out["models"]), (True, ["claude-haiku-4-5", "claude-sonnet-4-5"]))
        sent = self.hosted.requests[-1]
        self.assertEqual(sent["method"], "GET")
        self.assertEqual(sent["headers"].get("x-api-key"), "sk-fixture-key")
        row = [r for r in bp.listing(self.conn, self.backend)["providers"] if r["id"] == ident][0]
        self.assertEqual(row["models"], ["claude-haiku-4-5", "claude-sonnet-4-5"])
        bp.save(self.conn, self.log, {"id": ident, "model": "claude-opus-4-6-manual"}, "cj_gui")
        row = [r for r in bp.listing(self.conn, self.backend)["providers"] if r["id"] == ident][0]
        self.assertEqual(row["model"], "claude-opus-4-6-manual", "a manual model id is kept as typed")
        self.hosted.replies["https://api.anthropic.com/v1/models"] = (401, {"error": "secret-echo-sentinel"})
        out = bp.test_connection(self.conn, self.log, ident, self.hosted, self.backend, "cj_gui")
        self.assertEqual((out["ok"], out["why"]), (False, "auth_error"))
        row = [r for r in bp.listing(self.conn, self.backend)["providers"] if r["id"] == ident][0]
        self.assertNotIn("secret-echo-sentinel", json.dumps(row), "provider error text never surfaces")
        self.assertIn("key was not accepted", row["last_failure"])

    def test_without_a_key_the_test_says_so(self):
        ident = self.add_provider(secret=None, enabled=False)
        with self.assertRaises(bp.ProvidersRefused):
            bp.test_connection(self.conn, self.log, ident, self.hosted, self.backend, "cj_gui")


class AnthropicAdapter(Case):
    def pcfg(self, **kw):
        values = dict(id="afixture0" + "0" * 23, kind="claude", model="claude-sonnet-4-5",
                      base_url="https://api.anthropic.com")
        values.update(kw)
        return bp.RuntimeProviderConfig(**values)

    def test_request_and_reply_shape(self):
        provider = anthropic_api.AnthropicProvider(self.pcfg(), transport=self.hosted)
        self.hosted.replies["https://api.anthropic.com/v1/messages"] = anthropic_ok()
        from jarvis_engine.openai_compat import AttemptRequest
        reply = provider.attempt(AttemptRequest("hi", system="be brief", max_tokens=99, timeout_s=10), "sk-k")
        self.assertEqual((reply.text, reply.tokens_in, reply.tokens_out, reply.cut_off),
                         ("claude answer", 11, 7, False))
        sent = self.hosted.requests[-1]
        self.assertEqual(sent["headers"]["x-api-key"], "sk-k")
        self.assertEqual(sent["body"]["system"], "be brief")
        self.assertEqual(sent["body"]["max_tokens"], 99)
        self.hosted.replies["https://api.anthropic.com/v1/messages"] = anthropic_ok(stop="max_tokens")
        self.assertTrue(provider.attempt(AttemptRequest("hi", timeout_s=10), "sk-k").cut_off)

    def test_errors_are_categories_only(self):
        provider = anthropic_api.AnthropicProvider(self.pcfg(), transport=self.hosted)
        from jarvis_engine.openai_compat import AttemptRequest
        for status, category in ((401, "auth_error"), (429, "rate_limited"), (500, "http_error"),
                                 (302, "http_error")):
            self.hosted.replies["https://api.anthropic.com/v1/messages"] = (status, {"detail": "body-sentinel"})
            with self.assertRaises(ProviderError) as caught:
                provider.attempt(AttemptRequest("hi", timeout_s=10), "sk-k")
            self.assertEqual(caught.exception.category, category)
            self.assertNotIn("body-sentinel", str(caught.exception))
        with self.assertRaises(ProviderError) as caught:
            provider.attempt(AttemptRequest("hi", timeout_s=10), "")
        self.assertEqual(caught.exception.category, "auth_error")
        self.hosted.replies["https://api.anthropic.com/v1/messages"] = TimeoutError("slow fixture")
        with self.assertRaises(ProviderError) as caught:
            provider.attempt(AttemptRequest("hi", timeout_s=10), "sk-k")
        self.assertEqual(caught.exception.category, "timeout")
        with self.assertRaises(ProviderError):
            anthropic_api.AnthropicProvider(self.pcfg(base_url="http://api.anthropic.com"),
                                            transport=self.hosted).attempt(AttemptRequest("hi"), "sk-k")


class RoleRouting(Case):
    def test_claude_becomes_the_active_chat_brain_with_ollama_fallback(self):
        local.switch(self.conn, self.log, True, "cj_cli")
        ident = self.add_provider()
        bp.set_role(self.conn, self.log, "general_chat", {"chain": [ident, "ollama"], "hosted_allowed": False},
                    "cj_gui")
        self.hosted.replies["https://api.anthropic.com/v1/messages"] = anthropic_ok()
        eng = self.engine()
        res = self.call(eng)
        self.assertEqual((res.ok, res.provider, res.text), (True, ident, "claude answer"))
        self.assertEqual(self.local.calls, [], "the primary answered; the fallback was not touched")
        row = self.conn.execute("SELECT provider, provider_kind, outcome FROM call_log WHERE attempt_no > 0 "
                                "ORDER BY id DESC LIMIT 1").fetchone()
        self.assertEqual(tuple(row), (ident, "claude", "ok"), "logged like every call")
        self.hosted.replies["https://api.anthropic.com/v1/messages"] = (500, {"oops": 1})
        res = self.call(eng)
        self.assertEqual((res.ok, res.provider, res.text), (True, "ollama", "local answer"),
                         "a failed primary falls back to Ollama")

    def test_sensitive_content_needs_the_roles_hosted_permission(self):
        local.switch(self.conn, self.log, True, "cj_cli")
        ident = self.add_provider(preset="openai")
        bp.set_role(self.conn, self.log, "general_chat", {"chain": [ident, "ollama"], "hosted_allowed": False},
                    "cj_gui")
        eng = self.engine()
        res = self.call(eng, lane="private")
        self.assertEqual((res.ok, res.provider), (True, "ollama"),
                         "a hosted non-Anthropic provider never sees sensitive content without the role permission")
        self.assertEqual([r for r in self.hosted.requests if "openai" in r["url"]], [])
        bp.set_role(self.conn, self.log, "general_chat", {"chain": [ident, "ollama"], "hosted_allowed": True},
                    "cj_gui")
        res = self.call(eng, lane="private")
        self.assertEqual((res.ok, res.provider, res.text), (True, ident, "hosted answer"))

    def test_local_only_mode_and_hosted_master_switch_cut_every_hosted_provider(self):
        local.switch(self.conn, self.log, True, "cj_cli")
        ident = self.add_provider()
        bp.set_role(self.conn, self.log, "general_chat", {"chain": [ident, "ollama"], "hosted_allowed": True},
                    "cj_gui")
        bp.set_local_only(self.conn, self.log, True, "cj_gui")
        res = self.call(self.engine())
        self.assertEqual(res.provider, "ollama")
        bp.set_local_only(self.conn, self.log, False, "cj_gui")
        bp.set_hosted_enabled(self.conn, self.log, False, "cj_gui")
        res = self.call(self.engine())
        self.assertEqual(res.provider, "ollama")
        self.assertEqual([r for r in self.hosted.requests if "anthropic" in r["url"]], [])

    def test_disabled_provider_and_removed_credential_never_receive_requests(self):
        local.switch(self.conn, self.log, True, "cj_cli")
        ident = self.add_provider()
        bp.set_role(self.conn, self.log, "general_chat", {"chain": [ident, "ollama"], "hosted_allowed": False},
                    "cj_gui")
        bp.set_enabled(self.conn, self.log, ident, False, "cj_gui")
        res = self.call(self.engine())
        self.assertEqual(res.provider, "ollama")
        self.assertEqual(self.hosted.requests, [], "a disabled provider received nothing")
        bp.set_enabled(self.conn, self.log, ident, True, "cj_gui")
        del self.backend.values["Jarvis/provider/" + ident]  # credential removed: unavailable immediately
        res = self.call(self.engine())
        self.assertEqual(res.provider, "ollama")
        self.assertEqual(self.hosted.requests, [], "no key, no request")
        refusal = self.conn.execute("SELECT outcome FROM call_log WHERE provider = ? AND attempt_no = 0 "
                                    "ORDER BY id DESC LIMIT 1", (ident,)).fetchone()
        self.assertEqual(refusal[0], "refused_no_key", "the refusal is visible in the call log")

    def test_budget_exhaustion_falls_through_and_cooldown_rests_a_failing_provider(self):
        local.switch(self.conn, self.log, True, "cj_cli")
        ident = self.add_provider()
        bp.save(self.conn, self.log, {"id": ident, "budget_day": 1}, "cj_gui")
        bp.set_role(self.conn, self.log, "general_chat", {"chain": [ident, "ollama"], "hosted_allowed": False},
                    "cj_gui")
        self.hosted.replies["https://api.anthropic.com/v1/messages"] = anthropic_ok()
        eng = self.engine()
        self.assertEqual(self.call(eng).provider, ident)
        res = self.call(eng)
        self.assertEqual(res.provider, "ollama", "over budget: the call falls through, never refuses outright")
        bp.save(self.conn, self.log, {"id": ident, "budget_day": 100}, "cj_gui")
        self.hosted.replies["https://api.anthropic.com/v1/messages"] = (500, {"oops": 1})
        for _ in range(bp.COOLDOWN_AFTER):
            self.assertEqual(self.call(eng).provider, "ollama")
        self.assertTrue(bp.cooling_down(self.conn, ident, clock=lambda: self.nowv))
        count_before = len([r for r in self.hosted.requests if "anthropic" in r["url"]])
        self.call(eng)
        count_after = len([r for r in self.hosted.requests if "anthropic" in r["url"]])
        self.assertEqual(count_before, count_after, "a cooling-down provider is rested")
        import time as _time
        self.nowv = _time.time() + bp.COOLDOWN_S + 1  # the cooldown stamp uses wall time
        self.hosted.replies["https://api.anthropic.com/v1/messages"] = anthropic_ok()
        self.assertEqual(self.call(eng).provider, ident, "after the cooldown it is tried again")

    def test_without_a_role_or_runtime_everything_behaves_as_before(self):
        local.switch(self.conn, self.log, True, "cj_cli")
        self.add_provider()
        res = self.call(self.engine(), role=None)
        self.assertEqual(res.provider, "ollama", "no role, no runtime chain")
        eng = wrapper.Engine(self.cfg(), self.store, pause.PauseSwitch(self.store), KeyStore(self.backend),
                             transport=self.hosted, runner=lambda *a: (1, ""), local_transport=self.local)
        res = wrapper.call("private", "hello", agent="jarvis", purpose="summary", engine=eng, role="general_chat")
        self.assertEqual(res.provider, "ollama", "an engine without runtime support ignores roles")


if __name__ == "__main__":
    unittest.main()
