"""Key store (D9, D21, D25 #5-6) with a FAKE backend only; the real Credential Manager is never
touched by automated tests (the real probe is CJ's 30_SCRIPTS\\probe-credential-store.ps1).
(Key-sink scans through the real wrapper are in test_engine_keys.py.)"""
import os
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import FakeKeyBackend  # noqa: E402
from jarvis_engine import keystore  # noqa: E402
from jarvis_engine.keystore import KeyStore, KeyStoreUnavailable  # noqa: E402

SRC = Path(__file__).resolve().parents[1] / "20_SRC"


class FakeBacked(unittest.TestCase):
    def test_present_absent_and_read(self):
        ks = KeyStore(FakeKeyBackend({"groq": "gsk-test-value"}))
        self.assertTrue(ks.present("groq"))
        self.assertFalse(ks.present("cerebras"))
        self.assertEqual(ks.read("groq"), "gsk-test-value")
        self.assertIsNone(ks.read("cerebras"))
        self.assertEqual(KeyStore.target("groq"), "Jarvis/provider/groq")
        self.assertNotIn("gsk", repr(ks))

    def test_unavailable_fails_closed(self):
        ks = KeyStore(FakeKeyBackend({"groq": "x"}, fail=True))
        with self.assertRaises(KeyStoreUnavailable):
            ks.present("groq")
        with self.assertRaises(KeyStoreUnavailable):
            ks.read("groq")

    def test_bad_ids_and_blobs(self):
        ks = KeyStore(FakeKeyBackend())
        for bad in ("", "../x", "Groq", None, "a" * 40):
            with self.subTest(bad=bad), self.assertRaises(KeyStoreUnavailable):
                ks.present(bad)
        b = FakeKeyBackend()
        b.keys["Jarvis/provider/groq"] = b"\xff\xfe"
        with self.assertRaises(KeyStoreUnavailable):
            KeyStore(b).read("groq")

    def test_no_environment_fallback(self):
        os.environ["GROQ_API_KEY"] = "env-should-never-be-used"
        try:
            ks = KeyStore(FakeKeyBackend())
            self.assertFalse(ks.present("groq"))
            self.assertIsNone(ks.read("groq"))
        finally:
            del os.environ["GROQ_API_KEY"]
        text = (SRC / "jarvis_engine" / "keystore.py").read_text(encoding="utf-8")
        self.assertNotIn("os.environ", text)
        self.assertNotIn("getenv", text)


class RealBackendNeverCalledHere(unittest.TestCase):
    def test_python_may_write_or_delete_only_probe_entries(self):
        b = keystore.WinCredBackend()
        for target in ("Jarvis/provider/groq", "jarvistest:x", "", "Other"):
            with self.subTest(target=target):
                with self.assertRaises(KeyStoreUnavailable):
                    b.write(target, b"x")  # refused before any Windows call
                with self.assertRaises(KeyStoreUnavailable):
                    b.delete(target)
        self.assertIsNone(b._api)  # advapi32 was never even loaded

    def test_only_the_wrapper_reads_keys(self):
        callers = []
        for py in SRC.rglob("*.py"):
            text = py.read_text(encoding="utf-8")
            if re.search(r"keystore\.read\(|\.keystore\.read\(", text):
                callers.append(py.relative_to(SRC).as_posix())
        self.assertLessEqual(set(callers), {"jarvis_engine/wrapper.py"})  # nobody else, ever

    def test_probe_uses_the_approved_name_and_never_prints_the_value(self):
        text = (SRC / "jarvis_engine" / "credprobe.py").read_text(encoding="utf-8")
        self.assertEqual(keystore.TEST_PREFIX, "JarvisTest:")
        self.assertIn("TEST_PREFIX + secrets.token_hex(8)", text)
        import ast
        names_printed = set()
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "print":
                names_printed |= {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
        self.assertFalse(names_printed & {"value", "got", "blob"}, names_printed)


if __name__ == "__main__":
    unittest.main()
