"""Engine config (D3, D8, D16, D18, D21, D25): chain length, disabled entries, the $0 spend policy
and the agent tree. Every refusal refuses the whole config (fail closed)."""
import copy
import dataclasses
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import config_dict  # noqa: E402
from jarvis_engine import config  # noqa: E402
from jarvis_engine.config import ConfigError  # noqa: E402


class Chain(unittest.TestCase):
    def test_four_entry_chain_loads(self):
        cfg = config.load(config_dict())
        self.assertEqual(cfg.lanes["web"].chain, ("groq", "cerebras", "openrouter", "claude"))
        self.assertEqual(config.MAX_CHAIN, 6)  # v1.1.23 (D121; was 5, D34): local, Groq, Cerebras, OpenRouter, Claude, Codex
        self.assertFalse(cfg.providers["claude"].enabled)
        self.assertEqual(cfg.providers["claude"].cap_per_day, 0)

    def test_disabled_entries_still_load_and_count_toward_the_length(self):
        cfg = config.load(config_dict(enabled=False))
        self.assertEqual(len(cfg.lanes["web"].chain), 4)
        self.assertTrue(all(not p.enabled for p in cfg.providers.values()))

    def test_overlong_chain_is_refused_not_truncated(self):
        d = config_dict()
        d["providers"]["extra"] = dict(d["providers"]["groq"])
        d["providers"]["extra2"] = dict(d["providers"]["groq"])
        d["providers"]["extra3"] = dict(d["providers"]["groq"])
        d["lanes"]["web"]["chain"] = ["groq", "cerebras", "openrouter", "extra", "extra2", "extra3", "claude"]  # 7 > 6
        with self.assertRaises(ConfigError) as cm:
            config.load(d)
        self.assertIn("Refused, not truncated", str(cm.exception))

    def test_other_chain_problems(self):
        for chain, word in (([], "non-empty"), (["groq", "groq"], "repeats"), (["nope"], "unknown provider")):
            d = config_dict()
            d["lanes"]["web"]["chain"] = chain
            with self.subTest(chain=chain), self.assertRaisesRegex(ConfigError, word):
                config.load(d)


class SpendPolicy(unittest.TestCase):
    def test_ceiling_must_be_zero_until_v1(self):
        for sp in ({"max_usd": 1, "until": "v1"}, {"max_usd": 0.01, "until": "v1"}, {"max_usd": 0, "until": "v2"},
                   {"max_usd": 0}, {"max_usd": False, "until": "v1"}, {"max_usd": "0", "until": "v1"}, None):
            d = config_dict()
            d["spend_policy"] = sp
            with self.subTest(sp=sp), self.assertRaisesRegex(ConfigError, "paid routing is refused"):
                config.load(d)

    def test_paid_provider_or_priced_model_refused_at_load(self):
        mutations = [lambda d: d["providers"]["groq"].update(kind="paid_cloud"),
                     lambda d: d["providers"]["groq"].update(price_in_per_mtok=0.05),
                     lambda d: d["providers"]["cerebras"].update(price_out_per_mtok=1),
                     lambda d: d["providers"]["cerebras"].pop("price_out_per_mtok"),
                     lambda d: d["providers"]["openrouter"].update(model="meta-llama/llama-3.1-8b-instruct"),
                     lambda d: d["providers"]["claude"].update(price_in_per_mtok=float("nan"))]
        for i, m in enumerate(mutations):
            d = config_dict()
            m(d)
            with self.subTest(case=i), self.assertRaisesRegex(ConfigError, r"\$0 spend policy"):
                config.load(d)

    def test_spend_problem_is_the_call_time_rule_too(self):
        cfg = config.load(config_dict())
        g, o = cfg.providers["groq"], cfg.providers["openrouter"]
        self.assertEqual(config.spend_problem(g), "")
        self.assertEqual(config.spend_problem(dataclasses.replace(g, kind="paid_cloud")), "a paid provider")
        self.assertEqual(config.spend_problem(dataclasses.replace(g, price_out_per_mtok=0.1)), "its price is not $0")
        self.assertEqual(config.spend_problem(dataclasses.replace(o, model="x/y")), "not an OpenRouter free model")
        self.assertEqual(config.spend_problem(g, spend_max_usd=5), "the spend ceiling is not $0")


class Providers(unittest.TestCase):
    def test_local_entries_must_stay_on_this_pc_d34(self):
        """D34 supersedes D16's block: a local provider may be enabled, but only on 127.0.0.1."""
        d = config_dict()
        d["providers"]["ollama"] = {"kind": "local", "model": "qwen3", "enabled": True,
                                    "price_in_per_mtok": 0, "price_out_per_mtok": 0}
        with self.assertRaisesRegex(ConfigError, "127.0.0.1"):
            config.load(d)
        d["providers"]["ollama"]["base_url"] = "http://127.0.0.1:11434"
        self.assertTrue(config.load(d).providers["ollama"].enabled)

    def test_https_only_and_claude_rules(self):
        for mutate, word in ((lambda d: d["providers"]["groq"].update(base_url="http://api.groq.com/openai/v1"), "https"),
                             (lambda d: d["providers"]["claude"].update(executable="claude"), "absolute"),
                             (lambda d: d["providers"]["claude"].update(needs_key=True), "never a key"),
                             (lambda d: d["providers"]["groq"].update(secret="x"), "unknown keys"),
                             (lambda d: d.update(extra=1), "unknown top-level")):
            d = config_dict()
            mutate(d)
            with self.subTest(word=word), self.assertRaisesRegex(ConfigError, word):
                config.load(d)


class Agents(unittest.TestCase):
    def test_tree_rules(self):
        cases = []
        d = config_dict(); d["agents"]["other"] = {"parent": None}; cases.append((d, "exactly one root"))
        d = config_dict(); d["agents"]["jarvis"]["parent"] = "worker"; cases.append((d, "one root|loop"))
        d = config_dict(); d["agents"]["worker"]["parent"] = "ghost"; cases.append((d, "unknown parent"))
        d = config_dict(root_class="sensitive"); d["agents"]["manager"]["data_class"] = "public"
        cases.append((d, "less restricted"))
        d = config_dict(); d["agents"]["worker"]["cap_per_day"] = 99; cases.append((d, "cap may not exceed"))
        for d, word in cases:
            with self.subTest(word=word), self.assertRaisesRegex(ConfigError, word):
                config.load(d)

    def test_defaults_are_sensitive_and_zero(self):
        d = config_dict()
        d["agents"]["worker"] = {"parent": "manager"}
        d["lanes"]["web"] = {"chain": ["claude"]}
        cfg = config.load(d)
        self.assertEqual((cfg.agents["worker"].data_class, cfg.agents["worker"].cap_per_day), ("sensitive", 0))
        self.assertEqual((cfg.lanes["web"].data_class, cfg.lanes["web"].enabled, cfg.lanes["web"].cap_per_day),
                         ("sensitive", False, 0))


class Shipped(unittest.TestCase):
    def test_default_config_is_all_off(self):
        cfg = config.load()
        # D34: sensitive = local, then Claude; v1.1.23 (D121): then Codex
        self.assertEqual(cfg.lanes["general"].chain, ("ollama", "claude", "codex"))
        # v1.1.23 (D121): the two subscription lanes ship enabled with cap 0: CJ's runtime cap (default 0) is
        # their only switch, so as shipped they still serve nothing; every other non-local provider is off
        self.assertTrue(all(not p.enabled for p in cfg.providers.values() if p.kind not in ("local", "claude", "codex")))
        self.assertTrue(all(p.cap_per_day == 0 for p in cfg.providers.values() if p.kind != "local"))
        # D34: the local entry may be switched on, but runs only after CJ's `jarvis local on` (off by default,
        # test_local_lane.py). D48: every lane's cap is 0 (no cloud call can be made), and only the chat and
        # agents lanes are on, so that only local AI can answer them once CJ switches it on.
        # D101 (2026-11-14, revises D94, a policy change, not a weakened test): qwen3:8b only, so every lane,
        # the two agents lanes included, is back to a cloud cap of 0 (D94 had set those two to 100)
        self.assertTrue(all(ln.cap_per_day == 0 for k, ln in cfg.lanes.items() if k not in ("agents", "agents_public")))
        self.assertEqual((cfg.lanes["agents"].cap_per_day, cfg.lanes["agents_public"].cap_per_day), (0, 0))
        self.assertEqual(sorted(k for k, ln in cfg.lanes.items() if ln.enabled), ["agents", "agents_public", "chat"])
        for k in ("agents", "agents_public", "chat"):
            self.assertEqual(cfg.lanes[k].chain[0], "ollama", "local first")
        self.assertEqual(cfg.lanes["general"].data_class, "sensitive")
        self.assertEqual(cfg.agents[cfg.root_agent].data_class, "sensitive")
        self.assertEqual(cfg.spend_max_usd, 0)
        self.assertTrue(cfg.providers["openrouter"].model.endswith(":free"))

    def test_file_loading_and_bad_files(self):
        with tempfile.TemporaryDirectory() as t:
            good = Path(t) / "c.json"
            good.write_text(json.dumps(config_dict()), encoding="utf-8")
            self.assertIn("web", config.load(str(good)).lanes)
            bad = Path(t) / "bad.json"
            bad.write_text("{", encoding="utf-8")
            with self.assertRaisesRegex(ConfigError, "not valid JSON"):
                config.load(str(bad))
            with self.assertRaisesRegex(ConfigError, "unreadable"):
                config.load(str(Path(t) / "missing.json"))

    def test_load_does_not_change_its_input(self):
        d = config_dict()
        before = copy.deepcopy(d)
        config.load(d)
        self.assertEqual(d, before)


if __name__ == "__main__":
    unittest.main()
