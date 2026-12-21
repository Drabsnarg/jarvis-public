"""v1.1.35 (D152 item 4): Brave leaves the built-in SearXNG engine list; google cse and yahoo stay.

v1.1.34 live (`70_LOGS/v1134_live_6_engines.txt`, `..._probe2.txt`): brave refused every query of both probes upstream
("too many requests"), also 6 minutes after the runs and with the 3 s gap, while google cse (20) and yahoo (7) answered.
The gap between built-in searches stays (it spaces the engines that remain). Fakes only (test_v1134's clock and
transport); no network.
"""
import sys
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1134 as v1134  # noqa: E402
from jarvis_engine import research_desk  # noqa: E402


class Engines(unittest.TestCase):
    BODY = v1134.BuiltinSearch.BODY
    run_searches = v1134.BuiltinSearch.run_searches  # the helper only, not v1.1.34's tests

    def test_brave_is_no_longer_asked(self):  # RED: "google cse,yahoo,brave"
        (url, _), = self.run_searches(1)[0]
        engines = parse_qs(urlsplit(url).query)["engines"][0].split(",")
        self.assertEqual(engines, ["google cse", "yahoo"])
        self.assertEqual(research_desk.BUILTIN_ENGINES, "google cse,yahoo")

    def test_the_gap_between_builtin_searches_stays(self):
        seen, clock, _ = self.run_searches(2)
        self.assertGreaterEqual(seen[1][1] - seen[0][1], research_desk.SEARCH_GAP_S, clock.sleeps)


if __name__ == "__main__":
    unittest.main()
