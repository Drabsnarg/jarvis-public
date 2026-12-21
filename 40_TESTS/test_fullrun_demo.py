"""D33 part 10: the full-run demo's made-up data fills every new panel, with nothing leaving the PC
(an audit hook refuses every socket and process start while it is seeded)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import forbid_network_and_spawn, temp_home  # noqa: E402
from fullrun_fixtures import FAKE_KEY, seed  # noqa: E402
from jarvis_gui import runtime  # noqa: E402


class Demo(unittest.TestCase):
    def test_every_new_panel_has_data(self):
        with temp_home() as (base, home, vols):
            with forbid_network_and_spawn() as v:
                s = seed(home, base, vols)
            self.assertEqual(v, [])
            self.assertEqual((len(s["website_items"]), s["memory_staged"], s["memory_flagged"], s["local_calls_ok"]),
                             (3, 3, 1, 3))
            rv = runtime.RuntimeView(home, base, vols)
            items = rv.approvals()["items"]
            self.assertEqual(sorted(i.get("kind", "draft") for i in items), ["draft", "draft", "draft", "idea"])
            mem = rv.memory()
            self.assertNotIn(FAKE_KEY, str(mem), "the fake key is shown redacted")
            self.assertEqual([x["state"] for x in rv.skills()["skills"]], ["quarantined"])
            tried = [(r["provider"], r["attempts"], r["ok"]) for r in rv.calls()["all"] if r["attempts"]]
            self.assertEqual({p for p, _, _ in tried}, {"ollama"}, "only the fake local model was tried (Claude is skipped, off)")
            self.assertEqual(sorted(tried), [("ollama", 1, 1), ("ollama", 3, 3)], "3 demo calls + the seeded agent's run")
            self.assertEqual(s["agents"], ["week-planner", "site-reader"])
            self.assertIn("Local AI: switched on", " ".join(l["text"] for l in rv.doctor()["lines"]))


if __name__ == "__main__":
    unittest.main()
