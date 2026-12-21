"""Step 5, part 4: the sample-maker (STEP5_DESIGN sections 3, 5, 6).

Real guarded DB and data root, the fixture source, a real wrapper Engine with FAKE providers, the
placeholder renderer; every test runs under an audit hook that refuses sockets, URL requests and
process starts. Covers: the page (escaped, no script, no outside resource, mobile-ready, labelled a
concept), the placeholder screenshots, files only in the team's folder through the guard, the queue
item (ready, waiting for AI, held), the AI step through the wrapper and its refusals (lane off,
provider off, the node's own budget and its parent's ceiling, an unusable reply), and that the AI can
never touch the CAN-SPAM text.
"""
import os
import re
import struct
import sys
import unittest
import zlib
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import config_dict, forbid_network_and_spawn, temp_home  # noqa: E402
from team_support import AREA, CATEGORY, INTRO, fake_engine, fixture_data, set_limits, team_config  # noqa: E402
from jarvis_engine import actionlog, approval_queue as aq, config, db, team, trace  # noqa: E402
from jarvis_engine.lanes import Tagged  # noqa: E402
from jarvis_services.prospecting import finder, sample, sources  # noqa: E402

MAKER, MANAGER = team.MAKER, team.MANAGER
T0 = 1_792_000_000.0


class MakerCase(unittest.TestCase):
    ai_step = True

    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        self._h = temp_home()
        self.base, self.home, self.vols = self._h.__enter__()
        self.addCleanup(self._h.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)
        self.conn = self.store.open()
        self.addCleanup(self.conn.close)
        self.log = actionlog.ActionLog(self.conn, team.MEMBERS)
        self.cfg = config.load(team_config(ai_step=self.ai_step))
        self.settings = self.cfg.prospecting
        finder.run_search(self.conn, AREA, CATEGORY, sources.FixtureSource(data=fixture_data()), self.settings, year=2026)
        self.ids = finder.flagged_without_item(self.conn)
        set_limits(self.conn, MAKER, [[MAKER, 3], [MANAGER, 5], ["jarvis", 5]])
        self.files = sample.SampleFiles(self.home, self.base, self.vols)
        self.engine = fake_engine(self.store, self.cfg)

    def ai_for(self, pid, engine=None):
        return lambda p: sample.ai_intro(self.conn, self.log, MAKER, p, engine or self.engine,
                                         lambda: team.ai_reserve(self.conn, MAKER), "public")

    def build(self, pid, renderer=None, ai=None, settings=None):
        return sample.build(self.conn, self.log, MAKER, pid, self.files, renderer or sample.PlaceholderRenderer(),
                            settings or self.settings, ai=ai if ai is not None else self.ai_for(pid), now=T0)

    def item(self, pid):
        return aq.get(self.conn, self.conn.execute("SELECT id FROM approval_item WHERE prospect_id = ?",
                                                   (pid,)).fetchone()[0])


class Page(MakerCase):
    ai_step = False

    def test_the_page_is_static_escaped_mobile_ready_and_labelled_a_concept(self):
        p = finder.prospect(self.conn, self.ids[0])
        p["name"] = '<script>alert("x")</script> & <img src=x onerror=alert(1)>'
        p["facts"]["headings"] = ['<a href="javascript:alert(1)">Menu</a>', "Cakes"]
        p["facts"]["phone"] = '"><svg onload=alert(1)>'
        data = sample.page_html(p, "Hi <b>there</b> javascript:alert(1)")
        text = data.decode("utf-8")
        for bad in ("<script", "<img", "<svg", "<a ", "<b>"):
            self.assertNotIn(bad, text, "every piece of text is escaped, never markup")
        self.assertIn("&lt;script&gt;", text)
        self.assertEqual(sample.active_content(data), [], "escaped text is only text (D33 part 1)")
        self.assertIn('<meta name="viewport" content="width=device-width, initial-scale=1">', text)
        self.assertIn("A concept built only from public information on", text)
        self.assertNotIn("web designer", text)  # audit A1-02: no unverified claim about who made it
        self.assertIn("Not affiliated with", text)

    def test_a_normal_page_has_no_active_content_and_the_ai_reply_rules(self):
        p = finder.prospect(self.conn, self.ids[0])
        self.assertEqual(sample.active_content(sample.page_html(p, sample.template_intro(p))), [])
        for bad in (b"<p>x</p><script>1</script>", b'<p onclick="x()">x</p>', b'<img src="http://e.example/x">',
                    b'<meta http-equiv="refresh" content="0">', b"<style>body{background:url(x)}</style>",
                    b"<style>@import 'x';</style>", b'<iframe src="x"></iframe>', b"<svg><script>1</script></svg>",
                    b'<a href="javascript:x">x</a>', b'<meta name="referrer" content="x">', b"<?xml x?>"):
            with self.subTest(page=bad):
                self.assertTrue(sample.active_content(bad), "the structural check catches it")
        self.assertEqual(sample.clean_reply("  Fresh bread.\n Daily!  "), "Fresh bread. Daily!")
        for bad in ("<b>x</b>", "Visit https://x.example", "see www.x.example", "x" * 401, "", None, 3, "[link]"):
            with self.subTest(reply=bad):
                self.assertIsNone(sample.clean_reply(bad))

    def test_placeholder_screenshots_are_real_pngs_of_the_asked_size(self):
        png = sample.PlaceholderRenderer().render(b"<p>x</p>", 390, 844)
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", png[16:24]), (390, 844))
        self.assertEqual(png, sample.PlaceholderRenderer().render(b"<p>x</p>", 390, 844))
        idat = png[png.index(b"IDAT") + 4:png.index(b"IEND") - 8]
        self.assertEqual(len(zlib.decompress(idat)), 844 * (1 + 390 * 3))
        with self.assertRaises(sample.Refused):
            sample.NoRenderer().render(b"", 1, 1)
        self.assertIsInstance(sample.renderer_from_arg("none"), sample.NoRenderer)
        with self.assertRaises(sample.Refused):
            sample.renderer_from_arg("edge")

    def test_files_go_only_to_the_team_folder_and_only_with_its_fs_write(self):
        sha = self.files.write("sample-7.html", b"<p>x</p>")
        self.assertTrue(os.path.isfile(os.path.join(self.home, "prospecting", "sample-7.html")))
        self.assertEqual(len(sha), 64)
        for name in ("..\\x.html", "sample-7.exe", "jarvis.db", "sample-x.html"):
            with self.subTest(name=name), self.assertRaises(sample.Refused):
                self.files.write(name, b"x")
        denied = []
        no = sample.SampleFiles(self.home, self.base, self.vols, fs_write=(), on_denied=lambda: denied.append(1))
        with self.assertRaises(sample.Refused):
            no.write("sample-8.html", b"x")
        self.assertEqual(denied, [1])
        self.assertFalse(os.path.exists(os.path.join(self.home, "prospecting", "sample-8.html")))


class Build(MakerCase):
    ai_step = False

    def test_template_only_goes_straight_to_review_with_two_screenshots(self):
        r = self.build(self.ids[0])
        self.assertEqual((r["state"], r["ai"], r["shots"]), ("ready_for_review", "ai_off", 2))
        it = self.item(self.ids[0])
        files = it["payload"]["sample"]["files"]
        self.assertEqual([f["name"] for f in files], ["sample-%d.html" % self.ids[0], "sample-%d-desktop.png" % self.ids[0],
                                                      "sample-%d-mobile.png" % self.ids[0]])
        self.assertTrue(aq.files_ok(self.home, self.base, self.vols, it["payload"]))
        self.assertEqual(aq.payload_problems(it["payload"]), [])
        self.assertEqual(it["destination"], "http://rosas-bakery.example/")
        body = it["payload"]["draft"]["body"]
        self.assertIn("The page took 4.2 seconds to load in Jarvis's check.", body)
        self.assertIn(aq.CONCEPT_NOTICE.format(business="Rosa's Bakery"), body)
        self.assertIn("[ATTACH THE SCREENSHOTS", body)
        self.assertEqual(sorted(os.listdir(os.path.join(self.home, "prospecting"))), sorted(f["name"] for f in files))

    def test_no_renderer_means_no_screenshots_but_still_reviewable(self):
        r = self.build(self.ids[1], renderer=sample.NoRenderer())
        self.assertEqual((r["state"], r["shots"]), ("ready_for_review", 0))
        self.assertNotIn("[ATTACH THE SCREENSHOTS", self.item(self.ids[1])["payload"]["draft"]["body"])

    def test_only_flagged_businesses_and_only_once(self):
        self.build(self.ids[0])
        for pid, code in ((self.ids[0], "already_queued"), (4, "not_flagged"), (999, "not_flagged")):
            with self.subTest(pid=pid), self.assertRaises(sample.Refused) as cm:
                self.build(pid)
            self.assertEqual(cm.exception.code, code)


class AiStep(MakerCase):
    def test_the_ai_intro_goes_through_the_wrapper_and_onto_the_page(self):
        r = self.build(self.ids[0])
        self.assertEqual((r["state"], r["ai"]), ("ready_for_review", "ai_ok"))
        it = self.item(self.ids[0])
        self.assertEqual(it["payload"]["sample"]["intro_from"], "ai")
        page = aq.read_file(self.home, self.base, self.vols, it["payload"], "sample-%d.html" % self.ids[0])
        self.assertIn(INTRO.replace("'", "&#x27;").encode(), page)
        rows = self.conn.execute("SELECT lane, purpose, agent, outcome, provider FROM call_log WHERE attempt_no > 0").fetchall()
        self.assertEqual(rows, [("prospecting", "sample_copy", "jarvis", "ok", "groq")])
        self.assertEqual(team.ai_used(self.conn, MAKER), 1)
        self.assertEqual(aq.payload_problems(it["payload"]), [], "the CAN-SPAM text is the template's, never the AI's")

    def test_an_ai_that_says_something_unusable_leaves_the_item_waiting(self):
        eng = fake_engine(self.store, self.cfg, ["<script>steal()</script>", "Visit https://evil.example now"])
        for pid in self.ids[:2]:
            r = self.build(pid, ai=self.ai_for(pid, eng))
            self.assertEqual((r["state"], r["ai"]), ("waiting_for_ai", "ai_bad_reply"))
            self.assertNotIn(b"steal", aq.read_file(self.home, self.base, self.vols, self.item(pid)["payload"],
                                                    "sample-%d.html" % pid))

    def test_lane_off_or_providers_off_is_refused_cleanly_and_logged(self):
        for name, d in (("lane off", team_config(lane_enabled=False)),
                        ("providers off", dict(team_config(), providers=config_dict(enabled=False)["providers"])),
                        ("shipped", None)):
            with self.subTest(name):
                cfg = config.load(d) if d is not None else config.load()
                before = self.conn.execute("SELECT COUNT(*) FROM call_log").fetchone()[0]
                intro, outcome = sample.ai_intro(self.conn, self.log, MAKER, finder.prospect(self.conn, self.ids[0]),
                                                 fake_engine(self.store, cfg), lambda: (True, ""), "public")
                self.assertIsNone(intro)
                self.assertTrue(outcome.startswith("ai_refused"), outcome)
                self.assertGreater(self.conn.execute("SELECT COUNT(*) FROM call_log").fetchone()[0], before,
                                   "the refusal is in the call log")
                self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM call_log WHERE attempt_no > 0").fetchone()[0], 0)

    def test_a_sensitive_node_class_may_use_free_providers_d106(self):
        intro, outcome = sample.ai_intro(self.conn, self.log, MAKER, finder.prospect(self.conn, self.ids[0]),
                                         self.engine, lambda: (True, ""), "sensitive")
        self.assertTrue(intro)
        self.assertEqual(outcome, "ai_ok")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM call_log WHERE outcome = 'refused_class'").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT data_class FROM call_log WHERE outcome = 'ok'").fetchone()[0], "sensitive")
        self.assertEqual(len(self.engine.providers["groq"].attempts), 1)  # D106: was [] (never attempted)

    def test_a_hostile_business_name_is_built_as_plain_text(self):
        self.conn.execute("UPDATE prospect SET name = ? WHERE id = ?", ("<img src=x onerror=alert(1)>", self.ids[0]))
        r = self.build(self.ids[0], ai=lambda p: (None, "ai_off"))
        page = aq.read_file(self.home, self.base, self.vols, self.item(self.ids[0])["payload"],
                            "sample-%d.html" % self.ids[0])
        self.assertEqual(sample.active_content(page), [])
        self.assertIn(b"&lt;img src=x onerror=alert(1)&gt;", page)
        self.assertEqual(r["state"], "waiting_for_ai")

    def test_hostile_pages_never_give_a_sample_with_active_content(self):
        """D33 part 1 (70_LOGS/hardening/probe_sample.py): script, event handlers, javascript:/data: URLs,
        meta refresh, CSS url()/@import, outside images and frames, SVG script."""
        from team_support import HOSTILE_PAGES
        sites, results = {}, []
        for n, html in enumerate(HOSTILE_PAGES.values()):
            url = "http://hostile%d.example/" % n
            sites[url] = {"status": 200, "final_url": url, "elapsed_ms": 100, "html": html}
            results.append({"name": "Hostile <b>%d</b> onerror=x javascript:y" % n, "url": url})
        finder.run_search(self.conn, "A", "B", sources.FixtureSource(data={"search": {"A|B": results}, "sites": sites}),
                          self.settings, year=2026)
        built = 0
        for (pid,) in self.conn.execute("SELECT id FROM prospect WHERE area = 'A' AND state = 'flagged'").fetchall():
            r = self.build(pid, ai=lambda p: (None, "ai_off"))
            page = aq.read_file(self.home, self.base, self.vols, aq.get(self.conn, r["item"])["payload"],
                                "sample-%d.html" % pid)
            self.assertEqual(sample.active_content(page), [], pid)
            built += 1
        self.assertEqual(built, len(HOSTILE_PAGES), "every hostile page gives a static sample")

    def test_no_engine_wired_means_waiting_for_ai(self):
        r = self.build(self.ids[0], ai=lambda p: sample.ai_intro(self.conn, self.log, MAKER, p, None, None, "public"))
        self.assertEqual((r["state"], r["ai"]), ("waiting_for_ai", "ai_not_wired"))

    def test_the_nodes_own_cap_and_its_parents_ceiling(self):
        set_limits(self.conn, MAKER, [[MAKER, 2], [MANAGER, 5], ["jarvis", 5]])
        out = [self.build(pid)["ai"] for pid in self.ids]
        self.assertEqual(out, ["ai_ok", "ai_ok", "ai_cap"])
        self.assertIn(("refuse", "ai_cap", "cap=sample-maker"), [(r["kind"], r["code"], r["detail"])
                                                                for r in actionlog.rows(self.conn, limit=500)])
        self.assertEqual(self.item(self.ids[2])["state"], "waiting_for_ai")
        # a sibling's use counts against the manager's ceiling and never adds to it
        set_limits(self.conn, team.FINDER, [[team.FINDER, 5], [MANAGER, 3], ["jarvis", 5]])
        self.assertEqual(team.ai_reserve(self.conn, team.FINDER), (True, ""))
        self.assertEqual(team.ai_reserve(self.conn, team.FINDER), (False, "cap=prospecting-manager"))
        self.assertEqual(team.ai_used(self.conn, MANAGER), 3)

    def test_no_limits_written_means_no_ai(self):
        self.conn.execute("DELETE FROM engine_state WHERE key = 'limits:sample-maker'")
        self.assertEqual(team.ai_reserve(self.conn, MAKER), (False, "no_limits"))
        self.assertEqual(self.build(self.ids[0])["ai"], "ai_cap")

    def test_a_waiting_item_is_rebuilt_once_the_ai_answers(self):
        silent = fake_engine(self.store, config.load(team_config(lane_enabled=False)))
        r = self.build(self.ids[0], ai=self.ai_for(self.ids[0], silent))
        self.assertEqual(r["state"], "waiting_for_ai")
        r2 = self.build(self.ids[0])
        self.assertEqual((r2["state"], r2["item"]), ("ready_for_review", r["item"]))
        it = self.item(self.ids[0])
        self.assertEqual(it["ai_tries"], 1)
        self.assertEqual([h["to_state"] for h in aq.history(self.conn, it["id"])],
                         ["new", "waiting_for_ai", "ready_for_review"])


class Draft(MakerCase):
    ai_step = False

    def test_h4_a_name_with_line_breaks_still_gives_a_one_line_subject_and_every_blank(self):
        from jarvis_services.prospecting import pitch
        p = finder.prospect(self.conn, self.ids[0])
        for name in ("Rosa\nBcc: victim@x.example", "Rosa\r\nSubject: win", "\x00Rosa\t\x1b[2J", "R" * 400):
            with self.subTest(name=name[:20]):
                d = pitch.draft(dict(p, name=name))
                self.assertEqual(aq.pitch_problems(d), [])
                self.assertNotRegex(d["subject"], r"[\x00-\x1f]")
                self.assertLessEqual(len(d["subject"]), 160)


class _PageFacts(HTMLParser):
    """The test's OWN reading of a built sample page (independent of sample.py): the viewport
    meta, the CSS, the header bar's texts and whether anything could load or run."""

    def __init__(self, page):
        super().__init__(convert_charrefs=True)
        self.viewport, self.css, self.bar, self.loads = "", "", [], False
        self._in, self._bar_depth = None, 0
        self.feed(page.decode("utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and a.get("name") == "viewport":
            self.viewport = a.get("content") or ""
        if tag in ("script", "img", "iframe", "link", "object", "embed") or any(k in a for k in ("src", "href")):
            self.loads = True
        if tag == "div" and a.get("class") == "bar":
            self._bar_depth = 1
        self._in = tag

    def handle_endtag(self, tag):
        if tag == "div":
            self._bar_depth = 0
        self._in = None

    def handle_data(self, data):
        if self._in == "style":
            self.css += data
        elif self._bar_depth and self._in == "span":
            self.bar.append(data)


def concept_claims(body):
    """The lines under "What the concept has:" (up to the next blank line)."""
    lines = body.split("\n")
    if "What the concept has:" not in lines:
        return []
    out = []
    for line in lines[lines.index("What the concept has:") + 1:]:
        if not line.strip():
            break
        out.append(line)
    return out


def claim_holds(claim, page):
    """True only if `claim` is one of the known sentences AND the page really has that feature."""
    f = _PageFacts(page)
    if claim == "- It is laid out for phones as well as computers.":
        return "width=device-width" in f.viewport and "@media" in f.css
    m = re.fullmatch(r"- It is one small page \(about (\d+) KB\) with no scripts and nothing loaded from other sites\.",
                     claim)
    if m:
        return (not f.loads and "url(" not in f.css and "@import" not in f.css
                and int(m.group(1)) == max(1, round(len(page) / 1024)))
    m = re.fullmatch(r"- Your phone number \((.+)\) and email address \((.+)\) are shown at the top of the page\.", claim)
    if m:
        return "Call " + m.group(1) in f.bar and m.group(2) in f.bar
    m = re.fullmatch(r"- Your phone number \((.+)\) is shown at the top of the page\.", claim)
    if m:
        return "Call " + m.group(1) in f.bar
    m = re.fullmatch(r"- Your email address \((.+)\) is shown at the top of the page\.", claim)
    if m:
        return m.group(1) in f.bar
    return False  # an unknown sentence is an unverified claim


class DraftMatchesSample(MakerCase):
    """Audit A1-02: every claim the draft makes about the concept maps to a feature the built
    sample really has (read back from the file); nothing about https, hosting or CJ is claimed, and
    what is not known stays an explicit blank for CJ."""
    ai_step = False

    def page_of(self, item):
        name = item["payload"]["sample"]["files"][0]["name"]
        return aq.read_file(self.home, self.base, self.vols, item["payload"], name)

    def assert_honest(self, body, page):
        claims = concept_claims(body)
        self.assertTrue(claims, "the draft lists what the concept has")
        for c in claims:
            self.assertTrue(claim_holds(c, page), "unverified claim: %r" % c)
        low = body.lower()
        for banned in ("https", "secure", "local web designer", "up to date", "loads quickly"):
            self.assertNotIn(banned, "\n".join(claims).lower())
        self.assertNotIn("local web designer", low)
        self.assertIn("[YOUR NAME / WHAT YOU DO]", body)
        self.assertIn("[YOUR CONTACT DETAILS - CJ fills this in before sending]", body)
        for blank in (aq.SENDER_PLACEHOLDER, aq.ADDRESS_PLACEHOLDER, aq.OPT_OUT_PLACEHOLDER):
            self.assertIn(blank, body)

    def test_fixture_without_contact_or_https_claims_neither(self):
        for pid in self.ids:
            with self.subTest(pid=pid):
                p = finder.prospect(self.conn, pid)
                self.assertEqual((p["facts"]["phone"], p["facts"]["email"]), ("", ""))
                self.assertTrue(p["url"].startswith("http://"))
                self.build(pid, renderer=sample.NoRenderer())
                it = self.item(pid)
                self.assertEqual(it["state"], "ready_for_review")
                body, page = it["payload"]["draft"]["body"], self.page_of(it)
                self.assert_honest(body, page)
                claims = "\n".join(concept_claims(body)).lower()
                self.assertNotIn("phone number", claims)
                self.assertNotIn("email", claims)
                self.assertIn("[THEIR PHONE / EMAIL - not found on their website", body)
                self.assertNotIn("independent web designer", page.decode("utf-8"))

    def test_contact_found_on_their_site_is_claimed_only_as_the_page_shows_it(self):
        from jarvis_services.prospecting import pitch
        base = finder.prospect(self.conn, self.ids[0])
        for phone, email in (("555-010-0199", ""), ("", "hello@rosa.example"), ("555-010-0199", "hello@rosa.example")):
            with self.subTest(phone=phone, email=email):
                p = dict(base, facts=dict(base["facts"], phone=phone, email=email))
                page = sample.page_html(p, sample.template_intro(p))
                body = pitch.draft(p, 0, sample.features(page))["body"]
                self.assert_honest(body, page)
                claims = "\n".join(concept_claims(body))
                self.assertEqual(bool(phone), "phone number (%s)" % phone in claims)
                self.assertEqual(bool(email), "email address (%s)" % email in claims)
                self.assertNotIn("[THEIR PHONE / EMAIL", body)

    def test_a_page_without_a_feature_gets_no_sentence_for_it(self):
        from jarvis_services.prospecting import pitch
        p = finder.prospect(self.conn, self.ids[0])
        page = sample.page_html(p, "Hi.").replace(b'<meta name="viewport" content="width=device-width, initial-scale=1">',
                                                  b"")
        body = pitch.draft(p, 0, sample.features(page))["body"]
        self.assertNotIn("laid out for phones", body)
        self.assert_honest(body, page)


if __name__ == "__main__":
    unittest.main()
