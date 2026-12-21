"""Step 5, part 3: the site-finder (STEP5_DESIGN section 3).

An injected fixture source only (no network: every test runs under an audit hook that refuses
sockets, URL requests and process starts). Covers: the deterministic, explainable score and its
plain sentences; only public facts kept; dedupe across results and across searches (a known site is
not fetched again); unreachable and non-website addresses; the result limit; stopping between sites;
the shipped "no source" and the source argument; and the team's config section.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import config_dict, forbid_network_and_spawn, remove_fixture, temp_home  # noqa: E402
from team_support import AREA, CATEGORY, STRONG_HTML, WEAK_HTML, fixture_data, write_fixture  # noqa: E402
from jarvis_engine import config, db  # noqa: E402
from jarvis_services.prospecting import finder, scoring, sources  # noqa: E402

SETTINGS = config.ProspectingConfig()


def page(html, url="http://x.example/", ms=500, status=200):
    return sources.Page(status=status, final_url=url, html=html, elapsed_ms=ms)


class Scoring(unittest.TestCase):
    def test_a_weak_site_gets_every_reason_with_a_plain_sentence(self):
        a = scoring.analyze(page(WEAK_HTML.format(name="Rosa's Bakery", year=2014), ms=4200), 2026)
        self.assertEqual([(r["code"], r["points"]) for r in a["reasons"]],
                         [("no_https", 2), ("no_viewport", 2), ("old_copyright", 0), ("slow", 1), ("no_contact", 1)])
        self.assertEqual(a["score"], 6)
        texts = [r["text"] for r in a["reasons"]]
        self.assertIn("Copyright notice says 2014. This does not establish a practical website problem.", texts)
        self.assertIn("The page took 4.2 seconds to load in Jarvis's check.", texts)
        self.assertEqual(a, scoring.analyze(page(WEAK_HTML.format(name="Rosa's Bakery", year=2014), ms=4200), 2026),
                         "the same page and year always give the same answer")

    def test_a_good_site_scores_zero(self):
        a = scoring.analyze(page(STRONG_HTML.format(name="Good Cakes"), url="https://goodcakes.example/", ms=300), 2026)
        self.assertEqual((a["score"], a["reasons"]), (0, []))
        self.assertEqual(a["facts"]["phone"], "+1-555-010-0199")
        self.assertEqual(a["facts"]["description"], "Cakes and more.")

    def test_each_rule_on_its_own(self):
        base = '<meta name="viewport" content="width=device-width"><a href="mailto:a@b.example">mail</a>'
        cases = [("https://x.example/", base + "<p>(c) 2025</p>", 100, 0),
                 ("https://x.example/", base + "<p>Copyright 2022</p>", 100, 0),   # age alone is not a defect
                 ("https://x.example/", base + "<p>&copy; 2010-2019</p>", 100, 0),
                 ("https://x.example/", base, 3001, 1),
                 ("https://x.example/", '<meta name="viewport" content="width=device-width"><p>Call 555-010-0100</p>', 100, 0),
                 ("https://x.example/", '<meta name="viewport" content="width=device-width"><a href="/contact">x</a>', 100, 0),
                 ("https://x.example/", '<meta name="viewport" content="width=device-width"><p>hi</p>', 100, 1),
                 ("https://x.example/", '<meta name="viewport" content="initial-scale=1"><a href="mailto:a@b.example">m</a>',
                  100, 2)]
        for url, html, ms, want in cases:
            with self.subTest(html=html[-40:], ms=ms):
                self.assertEqual(scoring.analyze(page(html, url, ms), 2026)["score"], want)

    def test_scripts_are_not_read_as_text_and_only_public_facts_are_kept(self):
        html = ('<title>T</title><script>var x="&copy; 1999 555-010-0100";</script><h1>A</h1><h2>B</h2>'
                + "".join("<h2>h%d</h2>" % i for i in range(10)))
        a = scoring.analyze(page(html), 2026)
        self.assertNotIn("old_copyright", [r["code"] for r in a["reasons"]])
        self.assertIn("no_contact", [r["code"] for r in a["reasons"]])
        self.assertEqual(set(a["facts"]), {"title", "description", "headings", "phone", "email",'evidence_url','uncertainty'})
        self.assertEqual(len(a["facts"]["headings"]), scoring.MAX_HEADINGS)

    def test_a_broken_page_is_read_as_far_as_it_goes(self):
        a = scoring.analyze(page("<html><h1>Half <b>open"), 2026)
        self.assertGreater(a["score"], 0)


class HostKey(unittest.TestCase):
    def test_keys(self):
        for url, key in [("http://www.Rosas-Bakery.example:8080/menu", "rosas-bakery.example"),
                         ("https://rosas-bakery.example", "rosas-bakery.example"),
                         ("ftp://files.example/", None), ("http://10.0.0.1/", None), ("http://localhost/", None),
                         ("http://user:pw@x.example/", None), ("not a url", None), ("", None)]:
            with self.subTest(url=url):
                self.assertEqual(finder.host_key(url), key)


class Search(unittest.TestCase):
    def setUp(self):
        self._h = temp_home()
        self.base, self.home, self.vols = self._h.__enter__()
        self.addCleanup(self._h.__exit__, None, None, None)
        self.conn = db.Store(self.home, self.base, self.vols).open()
        self.addCleanup(self.conn.close)
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)

    def test_three_weak_sites_are_flagged_once_and_never_fetched_again(self):
        src = sources.FixtureSource(data=fixture_data())
        c = finder.run_search(self.conn, AREA, CATEGORY, src, SETTINGS, year=2026, work_id=7)
        self.assertEqual(c, {"results": 7, "checked": 4, "flagged": 3, "not_weak": 1, "unreachable": 1, "known": 1,
                             "bad_url": 1, "stopped": 0})
        rows = self.conn.execute("SELECT key, name, state, score, work_id FROM prospect ORDER BY id").fetchall()
        self.assertEqual([(k, s) for k, _n, s, _sc, _w in rows],
                         [("rosas-bakery.example", "flagged"), ("mainstreetbread.example", "flagged"),
                          ("corner-cakes.example", "flagged"), ("goodcakes.example", "not_weak"),
                          ("gone.example", "unreachable")])
        self.assertEqual({w for *_x, w in rows}, {7})
        self.assertEqual(len(finder.flagged_without_item(self.conn)), 3)
        p = finder.prospect(self.conn, 1)
        self.assertEqual(p["facts"]["website"], "http://rosas-bakery.example/")
        self.assertTrue(all(isinstance(r["text"], str) and r["text"] for r in p["reasons"]))
        fetched = list(src.fetched)
        again = finder.run_search(self.conn, AREA, CATEGORY, src, SETTINGS, year=2026)
        self.assertEqual((again["known"], again["checked"], again["flagged"]), (6, 0, 0))
        self.assertEqual(src.fetched, fetched, "a known site is not looked at again")

    def test_the_result_limit_and_stopping_between_sites(self):
        src = sources.FixtureSource(data=fixture_data())
        two = config.ProspectingConfig(max_results=2)
        self.assertEqual(finder.run_search(self.conn, AREA, CATEGORY, src, two, year=2026)["results"], 2)
        calls = []
        c = finder.run_search(self.conn, AREA, CATEGORY, sources.FixtureSource(data=fixture_data()), SETTINGS,
                              year=2026, should_stop=lambda: calls.append(1) or len(calls) > 3)
        self.assertEqual(c["stopped"], 1)

    def test_an_unknown_search_gives_nothing(self):
        src = sources.FixtureSource(data=fixture_data())
        self.assertEqual(finder.run_search(self.conn, "Nowhere", CATEGORY, src, SETTINGS)["results"], 0)

    def test_the_shipped_source_searches_nothing(self):
        with self.assertRaises(sources.SourceError) as cm:
            finder.run_search(self.conn, AREA, CATEGORY, sources.NoSource(), SETTINGS)
        self.assertEqual(cm.exception.code, "no_search_source")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM prospect").fetchone()[0], 0)


class SourceArg(unittest.TestCase):
    def test_only_none_or_a_fixture_file(self):
        self.assertIsInstance(sources.from_arg("none"), sources.NoSource)
        folder = tempfile.mkdtemp(prefix="jx-fixture-")
        self.addCleanup(remove_fixture, folder)
        self.assertIsInstance(sources.from_arg("fixture:" + write_fixture(folder)), sources.FixtureSource)
        for bad in ("http://search.example/", "fixture:", "real", "", None):
            with self.subTest(arg=bad), self.assertRaises(sources.SourceError):
                sources.from_arg(bad)
        with self.assertRaises(sources.SourceError) as cm:
            sources.from_arg("fixture:" + os.path.join(folder, "missing.json"))
        self.assertEqual(cm.exception.code, "fixture_unreadable")


class Config(unittest.TestCase):
    def test_the_shipped_section_searches_nothing_and_the_lane_is_off(self):
        cfg = config.load()
        p = cfg.prospecting
        self.assertEqual((p.areas, p.categories, p.ai_step, p.weak_score, p.review_days),
                         (('Queens, New York','Brooklyn, New York'),('Independent plumbers','HVAC businesses'), True, 3, 7))
        lane = cfg.lanes["prospecting"]
        self.assertEqual((lane.data_class, lane.enabled, lane.cap_per_day), ("public", False, 0))
        self.assertIn("sample_copy", cfg.purposes)

    def test_bad_values_refuse_the_config(self):
        for section in ({"areas": ["Spring<field>"]}, {"areas": "Springfield"}, {"weak_score": 0},
                        {"max_results": 51}, {"ai_step": "yes"}, {"send_email": True}, {"categories": ["a", "a"]}):
            d = config_dict()
            d["prospecting"] = section
            with self.subTest(section=section), self.assertRaises(config.ConfigError):
                config.load(d)
        d = config_dict()
        d["prospecting"] = {"areas": ["Springfield, IL"], "categories": ["bakery", "auto repair"], "max_results": 5}
        self.assertEqual(config.load(d).prospecting.categories, ("bakery", "auto repair"))


class Production(unittest.TestCase):
    """The real search and page fetch are NOT wired: production.py (never imported by a test, read
    here as text) only has stubs that refuse."""

    def test_the_real_wiring_only_refuses(self):
        import ast
        path = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_engine" / "production.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        fns = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        for name in ("site_fetch", "screenshot_renderer"):
            with self.subTest(name=name):
                body = [s for s in fns[name].body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
                self.assertEqual(len(body), 1)
                self.assertIsInstance(body[0], ast.Raise)
                self.assertEqual(body[0].exc.func.id, "NotEnabled")
        search=fns['prospecting_search']
        self.assertTrue(any(isinstance(n,ast.If) and any(isinstance(x,ast.Raise) for x in n.body) for n in search.body))
        self.assertTrue(any(isinstance(n,ast.Return) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Attribute) and n.value.func.attr=='Source' for n in search.body))
        # Configured search/page behavior uses injected transports in test_pilot_source. The
        # production composition module remains unimported by tests (test_engine_injection).


if __name__ == "__main__":
    unittest.main()
