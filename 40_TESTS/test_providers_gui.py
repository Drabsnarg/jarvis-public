"""The AI Brains & Providers settings surface (/api/providers): registry CRUD through the
dashboard runtime, vault-only keys, redaction, Test Connection and role routing. Fake Credential
Manager and transport only; no network, no real key."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import forbid_network_and_spawn, temp_home  # noqa: E402
from jarvis_engine import brain_providers as bp, db  # noqa: E402
from jarvis_gui import runtime as gui_runtime  # noqa: E402


class MemoryBackend:
    def __init__(self):
        self.values = {}

    def read(self, target):
        return self.values.get(target)

    def write_application(self, target, blob):
        self.values[target] = bytes(blob)

    def delete_application(self, target):
        return self.values.pop(target, None) is not None


class FakeTransport:
    def __init__(self):
        self.requests = []
        self.answer = (200, {"data": [{"id": "claude-sonnet-4-5"}]})

    def __call__(self, url, headers, body, timeout, method=None):
        self.requests.append({"url": url, "headers": dict(headers), "method": method})
        status, payload = self.answer
        return status, json.dumps(payload).encode()


class ProvidersApi(unittest.TestCase):
    def test_providers_script_is_served_by_dashboard(self):
        from jarvis_gui import server
        self.assertEqual(server.STATIC_ROUTES["/providers.js"][0], "providers.js")
        self.assertTrue((server.STATIC_DIR / "providers.js").is_file())

    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        with db.Store(self.home, self.base, self.vols).connect():
            pass  # create the schema
        self.view = gui_runtime.RuntimeView(self.home, self.base, self.vols)
        self.addCleanup(self.view.close)
        self.backend = MemoryBackend()
        self.transport = FakeTransport()
        self.view._providers_backend = self.backend
        self.view._providers_transport = self.transport

    def test_full_lifecycle_without_a_key_ever_leaving_the_vault(self):
        out = self.view.providers()
        self.assertEqual((out["connected"], out["providers"]), (True, []))
        made = self.view.providers({"action": "save", "values": {"id": None, "preset": "anthropic"}})
        ident = made["id"]
        row = self.view.providers()["providers"][0]
        self.assertEqual((row["status"], row["vault"], row["enabled"]), ("setup_required", "missing", False))
        self.assertIn("docs.claude.com", row["docs"])
        saved = self.view.providers({"action": "set_key", "id": ident, "secret": "sk-GUI-SECRET-SENTINEL"})
        self.assertIn("never shown again", saved["message"])
        self.assertEqual(self.backend.values["Jarvis/provider/" + ident], b"sk-GUI-SECRET-SENTINEL")
        listing = self.view.providers()
        self.assertNotIn("sk-GUI-SECRET-SENTINEL", json.dumps(listing), "the key is never returned to the page")
        tested = self.view.providers({"action": "test", "id": ident})
        self.assertEqual((tested["ok"], tested["models"]), (True, ["claude-sonnet-4-5"]))
        self.view.providers({"action": "enable", "id": ident, "on": True})
        row = self.view.providers()["providers"][0]
        self.assertEqual((row["status"], row["models"]), ("connected", ["claude-sonnet-4-5"]))
        self.view.providers({"action": "set_role", "role": "general_chat",
                             "values": {"chain": [ident, "ollama"], "hosted_allowed": False}})
        roles = self.view.providers()["roles"]
        self.assertEqual(roles["general_chat"]["chain"], [ident, "ollama"])
        removed = self.view.providers({"action": "remove", "id": ident})
        self.assertIn("removed", removed["message"])
        self.assertEqual(self.backend.values, {}, "removal deleted the vault credential")
        self.assertEqual(self.view.providers()["roles"]["general_chat"]["chain"], ["ollama"],
                         "the role forgets the removed provider and keeps its local fallback")

    def test_errors_surface_as_plain_refusals(self):
        with self.assertRaises(gui_runtime.RuntimeRefused):
            self.view.providers({"action": "save", "values": {"id": None, "preset": "nope"}})
        made = self.view.providers({"action": "save", "values": {"id": None, "preset": "openai"}})
        with self.assertRaises(gui_runtime.RuntimeRefused) as caught:
            self.view.providers({"action": "test", "id": made["id"]})
        self.assertIn("key", caught.exception.message.lower())
        self.transport.answer = (401, {"error": "echo-sentinel"})
        self.view.providers({"action": "set_key", "id": made["id"], "secret": "sk-x"})
        tested = self.view.providers({"action": "test", "id": made["id"]})
        self.assertEqual(tested["ok"], False)
        self.assertNotIn("echo-sentinel", json.dumps(tested), "provider error text is redacted")
        self.assertIn("key was not accepted", tested["message"])

    def test_master_switches_and_custom_endpoint_guard(self):
        self.view.providers({"action": "local_only", "on": True})
        self.assertTrue(self.view.providers()["local_only"])
        self.view.providers({"action": "local_only", "on": False})
        self.view.providers({"action": "hosted_enabled", "on": False})
        self.assertFalse(self.view.providers()["hosted_enabled"])
        made = self.view.providers({"action": "save", "values": {
            "id": None, "preset": "custom", "base_url": "https://llm.example.com", "model": "m1"}})
        self.view.providers({"action": "set_key", "id": made["id"], "secret": "sk-x"})
        with self.assertRaises(gui_runtime.RuntimeRefused) as caught:
            self.view.providers({"action": "enable", "id": made["id"], "on": True})
        self.assertIn("trust", caught.exception.message.lower())
        self.view.providers({"action": "save", "values": {"id": made["id"], "acknowledge_remote": True}})
        self.assertEqual(self.view.providers({"action": "enable", "id": made["id"], "on": True})["ok"], True)


if __name__ == "__main__":
    unittest.main()
