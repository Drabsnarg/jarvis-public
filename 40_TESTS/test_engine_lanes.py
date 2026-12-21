"""Lanes and data classes (D8, D21, audit O1): the effective class over the trusted ancestry and
carried context, the provider kinds each class may use, delegation and retrieval tagging.
(The end-to-end O1 cases with a provider and the call log are in test_engine_wrapper.py.)"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import config_dict  # noqa: E402
from jarvis_engine import config, lanes  # noqa: E402
from jarvis_engine.lanes import Tagged  # noqa: E402


def cfg_with(root="public", manager="public", worker="public", lane="public"):
    d = config_dict(root_class=root, lane_class=lane)
    d["agents"]["manager"]["data_class"] = manager
    d["agents"]["worker"]["data_class"] = worker
    return config.load(d)


class EffectiveClass(unittest.TestCase):
    def test_all_public(self):
        self.assertEqual(lanes.effective_class(cfg_with(), "web", "worker"), ("public", ["worker", "manager", "jarvis"]))

    def test_a_sensitive_ancestor_makes_a_public_child_lane_sensitive(self):
        # a sensitive parent: the worker below it is (and must be declared) sensitive too
        cfg = cfg_with(manager="sensitive", worker="sensitive")
        self.assertEqual(lanes.effective_class(cfg, "web", "worker")[0], "sensitive")
        self.assertEqual(lanes.effective_class(cfg, "web", "jarvis")[0], "public")

    def test_widening_is_impossible_even_if_config_were_bypassed(self):
        cfg = cfg_with(manager="sensitive", worker="sensitive")
        import dataclasses
        agents = dict(cfg.agents)
        agents["worker"] = dataclasses.replace(agents["worker"], data_class="public")  # a forged child
        forged = dataclasses.replace(cfg, agents=agents)
        self.assertEqual(lanes.effective_class(forged, "web", "worker")[0], "sensitive")
        self.assertEqual(lanes.agent_class(forged, "worker"), "sensitive")

    def test_sensitive_lane(self):
        self.assertEqual(lanes.effective_class(cfg_with(lane="sensitive"), "web", "worker")[0], "sensitive")

    def test_carried_context(self):
        cfg = cfg_with()
        self.assertEqual(lanes.effective_class(cfg, "web", "worker", [Tagged("a", "public")])[0], "public")
        self.assertEqual(lanes.effective_class(cfg, "web", "worker", [Tagged("a", "public"),
                                                                       Tagged("b", "sensitive")])[0], "sensitive")
        self.assertEqual(lanes.effective_class(cfg, "web", "worker", ["plain string"])[0], "sensitive")
        self.assertEqual(Tagged("x", "bogus").data_class, "sensitive")

    def test_unknowns(self):
        cfg = cfg_with()
        with self.assertRaises(lanes.UnknownAgent):
            lanes.effective_class(cfg, "web", "ghost")
        with self.assertRaises(lanes.UnknownLane):
            lanes.effective_class(cfg, "nope", "worker")
        self.assertEqual(lanes.most_restrictive("public", "weird"), "sensitive")
        self.assertEqual(lanes.most_restrictive(), "public")


class Kinds(unittest.TestCase):
    def test_who_may_serve_what(self):
        self.assertTrue(lanes.allowed("free_cloud", "public"))
        self.assertTrue(lanes.allowed("claude", "public"))
        self.assertTrue(lanes.allowed("claude", "sensitive"))
        self.assertTrue(lanes.allowed("local", "sensitive"))  # D34: local counts as private
        self.assertTrue(lanes.allowed("local", "public"))  # D34 (D16's block lifted)
        self.assertTrue(lanes.allowed("free_cloud", "sensitive"))  # D106 (CJ): all sensitive data may use free cloud
        self.assertFalse(lanes.allowed("paid_cloud", "sensitive"))  # D25 #4 is unchanged by D106
        self.assertFalse(lanes.allowed("paid_cloud", "public"))  # D25 #4
        # an unknown class is still read as sensitive (fail closed), which now includes free cloud (D106)
        self.assertTrue(lanes.allowed("free_cloud", "unknown-class"))
        self.assertFalse(lanes.allowed("paid_cloud", "unknown-class"))


class Delegation(unittest.TestCase):
    def test_delegated_payload_carries_the_delegators_class(self):
        cfg = cfg_with(manager="sensitive", worker="sensitive")
        handed = lanes.delegate(cfg, "manager", Tagged("plan", "public"))
        self.assertEqual(handed.data_class, "sensitive")
        self.assertEqual(handed.text, "plan")
        self.assertEqual(lanes.delegate(cfg_with(), "manager", Tagged("plan", "public")).data_class, "public")
        self.assertEqual(lanes.delegate(cfg_with(), "manager", Tagged("plan", "public"), lane_id="web").data_class, "public")
        self.assertEqual(lanes.delegate(cfg_with(lane="sensitive"), "manager", Tagged("p", "public"), "web").data_class,
                         "sensitive")
        self.assertEqual(lanes.delegate(cfg_with(), "manager", "untagged").data_class, "sensitive")

    def test_retrieval_carries_its_source_class(self):
        self.assertEqual(lanes.retrieved("note", "sensitive").data_class, "sensitive")
        self.assertEqual(lanes.retrieved("page", "public").data_class, "public")
        self.assertEqual(lanes.retrieved("x", None).data_class, "sensitive")


if __name__ == "__main__":
    unittest.main()
