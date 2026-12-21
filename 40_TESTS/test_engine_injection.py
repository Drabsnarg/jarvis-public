"""No default real transport or runner (audit S2-5, design 2.8).

HttpProvider, ClaudeCli, providers.build/build_all and Engine refuse to be built without an explicit
transport and runner, so a test or caller that forgets to inject one fails loudly instead of reaching
the network or starting `claude`. The real urllib transport and subprocess runner are wired in ONE
place, jarvis_engine/production.py, which no test imports (checked here by reading the test files'
text and production.py's syntax tree; this module never imports it either)."""
import ast
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import FakeKeyBackend, config_dict, forbid_network_and_spawn, temp_home  # noqa: E402
from jarvis_engine import claude_cli, config, db, openai_compat, pause, providers  # noqa: E402
from jarvis_engine.keystore import KeyStore  # noqa: E402
from jarvis_engine.wrapper import Engine  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
ENGINE_SRC = REPO / "20_SRC" / "jarvis_engine"
PRODUCTION = "jarvis_engine." + "production"  # built, so this file's text is not an import of it
# Any import of it: from/import statements, or the dotted name as a string (importlib, __import__).
IMPORTS_PRODUCTION = re.compile(r"^\s*(from\s+jarvis_engine\s+import\s+[^\n]*\bproduction\b|from\s+jarvis_engine\.production\b|"
                                r"import\s+jarvis_engine\.production\b)|[\"']jarvis_engine\.production[\"']|"
                                r"^\s*(from|import)\s+production\b", re.M)


def fake_transport(url, headers, body, timeout):
    raise AssertionError("not expected to be called")


def fake_runner(argv, stdin_text, env, timeout):
    raise AssertionError("not expected to be called")


class InjectionRequired(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.cfg = config.load(config_dict(claude_enabled=True))

    def tearDown(self):
        self._iso.__exit__(None, None, None)

    def test_http_provider_needs_a_transport(self):
        for kw in ({}, {"transport": None}):
            with self.subTest(kw=kw), self.assertRaises(openai_compat.InjectionRequired):
                openai_compat.HttpProvider(self.cfg.providers["groq"], **kw)
        self.assertIs(openai_compat.HttpProvider(self.cfg.providers["groq"], transport=fake_transport).transport,
                      fake_transport)

    def test_claude_needs_a_runner(self):
        for kw in ({}, {"runner": None}):
            with self.subTest(kw=kw), self.assertRaises(openai_compat.InjectionRequired):
                claude_cli.ClaudeCli(self.cfg.providers["claude"], **kw)

    def test_build_needs_both(self):
        for pid in ("groq", "claude"):
            with self.subTest(pid=pid), self.assertRaises(openai_compat.InjectionRequired):
                providers.build(self.cfg.providers[pid])
        with self.assertRaises(openai_compat.InjectionRequired):
            providers.build_all(self.cfg, transport=fake_transport)
        with self.assertRaises(openai_compat.InjectionRequired):
            providers.build_all(self.cfg, runner=fake_runner)

    def test_engine_needs_both_unless_adapters_are_given(self):
        with temp_home() as (base, home, vols):
            store = db.Store(home, base, vols)
            parts = (self.cfg, store, pause.PauseSwitch(store), KeyStore(FakeKeyBackend()))
            for kw in ({}, {"transport": fake_transport}, {"runner": fake_runner}, {"transport": None, "runner": None}):
                with self.subTest(kw=sorted(kw)), self.assertRaises(openai_compat.InjectionRequired):
                    Engine(*parts, **kw)
            eng = Engine(*parts, transport=fake_transport, runner=fake_runner, environ={})
            self.assertIs(eng.providers["groq"].transport, fake_transport)
            self.assertIs(eng.providers["claude"].runner, fake_runner)
            self.assertEqual(Engine(*parts, adapters={}).providers, {})  # fakes given directly need neither


class OneCompositionPoint(unittest.TestCase):
    def test_no_test_module_imports_production(self):
        files = sorted((REPO / "40_TESTS").rglob("*.py"))
        self.assertIn(Path(__file__).resolve(), [f.resolve() for f in files])  # the scan covers this file too
        hits = [f.name for f in files if IMPORTS_PRODUCTION.search(f.read_text(encoding="utf-8"))]
        self.assertEqual(hits, [])
        self.assertNotIn(PRODUCTION, sys.modules)

    def test_scan_catches_an_import(self):
        """The pattern is not vacuous (samples are built at run time so this file stays clean)."""
        mod, name = "jarvis_engine", "production"
        samples = ["from %s import %s" % (mod, name), "from %s import config, %s" % (mod, name),
                   "import %s.%s" % (mod, name), "from %s.%s import real_engine" % (mod, name),
                   "importlib.import_module('%s.%s')" % (mod, name)]
        for s in samples:
            with self.subTest(s=s):
                self.assertTrue(IMPORTS_PRODUCTION.search(s))

    def test_real_transport_and_runner_are_wired_only_in_production(self):
        prod = ENGINE_SRC / "production.py"
        self.assertTrue(prod.is_file(), "jarvis_engine/production.py is the one composition point")
        def code_names(path):
            """Identifiers the code itself uses or defines (docstrings and comments do not count)."""
            out = []
            for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(n, ast.Name):
                    out.append(("use", n.id))
                elif isinstance(n, ast.Attribute):
                    out.append(("use", n.attr))
                elif isinstance(n, ast.FunctionDef):
                    out.append(("def", n.name))
                elif isinstance(n, ast.alias):
                    out.append(("use", n.name))
            return out

        for name, home in (("urllib_transport", "openai_compat.py"), ("subprocess_runner", "claude_cli.py")):
            with self.subTest(name=name):
                users = {p.name: [k for k, v in code_names(p) if v == name] for p in ENGINE_SRC.rglob("*.py")}
                users = {k: v for k, v in users.items() if v}
                self.assertEqual(users, {home: ["def"], "production.py": ["use"]})  # defined once, used once


if __name__ == "__main__":
    unittest.main()
