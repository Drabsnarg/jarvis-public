"""v1.1.29 r4 (D144, CJ via chat 2026-11-29 22:26-22:27 EST): the private-run fetch boundary is provenance-based.

Resolves AUDIT_20261129_v1129_r2 HIGH: query_privacy.url_words read only a URL's path, query and fragment, so a private
detail in the HOSTNAME (the auditor's synthetic `https://123-main-street.example.org/`) passed the private-run check on
the fixed workflow's result filter and on every web_fetch / fetch_public_url hop.

D144, like D100r1 (who wrote it decides): a host taken from THIS run's own search results is a public site's name and
may be fetched (its path, query and fragment are still checked); any other URL (model-built, from the question or from
memory) is checked in full, hostname included, and refused if it carries a private detail; every redirect hop is
checked the same way, before it is requested. Public runs are unchanged.

Fakes only: the in-memory web of test_v1129_research (no network, no DNS), fake provider adapters, a scratch DB.
RED on fab6662 (D144 recorded, no code).
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1129_research as v129  # noqa: E402
import test_v1129c_private_research as v129c  # noqa: E402
from jarvis_engine import agent_work, grants, query_privacy, wrapper  # noqa: E402

AGENT = v129c.AGENT
NAMES = [v129c.CONTACT]
PRIVATE_HOST_URL = "https://123-main-street.example.org/"  # the auditor's synthetic case (never a real request)
CONTACT_HOST_URL = "https://robert-examplesen.example.org/profile"
PHONE_HOST_URL = "https://555-867-5309.example.org/"
STORY = "https://news.example.org/story"
REPORT_ON_PRIVATE_LOOKING_HOST = "https://123-main-street.example.org/report"
ALLOW = (query_privacy.ALLOW, None)


class RedirectWeb(v129.FakeWeb):
    """FakeWeb plus 302 answers for the URLs in `redirects`; every request is still recorded in calls."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.redirects = {}

    def __call__(self, url, host):
        if url in self.redirects:
            self.calls.append(url)
            self.pages.append(url)
            return 302, {"location": self.redirects[url], "content-type": "text/html"}, b"", False
        return super().__call__(url, host)


# ---------------------------------------------------------------- the rule itself (pure)
class HostRule(unittest.TestCase):
    def test_the_auditors_synthetic_hostname_is_refused_when_the_host_is_not_from_search_results(self):
        for url in (PRIVATE_HOST_URL, CONTACT_HOST_URL, PHONE_HOST_URL, "https://123.main.street.example.org/x"):
            self.assertNotEqual(query_privacy.private_url(url, NAMES)[0], query_privacy.ALLOW, url)

    def test_the_path_query_and_fragment_are_still_checked(self):
        for url in (v129c.URL_WITH_ADDRESS, "https://x.example.org/p?owner=Robert+Examplesen",
                    "https://x.example.org/p#123-main-street"):
            self.assertNotEqual(query_privacy.private_url(url, NAMES)[0], query_privacy.ALLOW, url)
            self.assertNotEqual(query_privacy.private_url(url, NAMES, result_hosts={"homes.example.org",
                                                                                   "x.example.org"})[0],
                                query_privacy.ALLOW, "a search-result host never excuses the path: " + url)

    def test_a_public_url_is_allowed(self):
        for url in ("https://docs.example.org/retention", "https://www.example.org/2026/11/news",
                    "https://support.google.com/mail/answer/7015314"):
            self.assertEqual(query_privacy.private_url(url, NAMES), ALLOW, url)

    def test_a_host_from_this_runs_search_results_may_be_fetched(self):
        self.assertEqual(query_privacy.private_url(REPORT_ON_PRIVATE_LOOKING_HOST, NAMES,
                                                   result_hosts={"123-main-street.example.org"}), ALLOW)

    def test_only_the_exact_result_host_counts(self):
        for hosts in ({"example.org"}, {"main-street.example.org"}, {"123-main-street.example.com"}):
            self.assertNotEqual(query_privacy.private_url(PRIVATE_HOST_URL, NAMES, result_hosts=hosts)[0],
                                query_privacy.ALLOW, hosts)

    def test_url_words_with_the_host_reads_its_labels_as_words(self):
        words = query_privacy.url_words(PRIVATE_HOST_URL, host=True)
        self.assertIn("123 main street", words)
        self.assertNotIn("123", query_privacy.url_words(PRIVATE_HOST_URL), "the default (path only) is unchanged")


# ---------------------------------------------------------------- the tools, every hop (private run)
class PrivateHops(v129c.PrivateBase):
    def setUp(self):
        super().setUp()
        self.web = RedirectWeb()
        self.core.agent_fetch = self.web
        # a wide CJ grant, so the grant checks pass and only the D144 privacy check can refuse the hop
        grants.give(self.conn, self.log, AGENT, "web_fetch",
                    {"domains": ["*.example.org"], "follow_search_results": True}, "cj_gui")
        grants.give(self.conn, self.log, AGENT, "fetch_public_url", {"domains": ["*.example.org"]}, "cj_gui")

    def run_ctx(self, question=v129c.ADDRESS_Q):
        ctx = agent_work._context(self.core, self.conn)
        ctx.engine, ctx.call = self.core.models_engine, wrapper.call
        self.cr.guard(ctx, self.core.models_engine.cfg, AGENT, "Quick research: " + question)
        return ctx

    def search(self, ctx, results):
        self.web.results = results
        out = grants.use(ctx, AGENT, "web_search", {"query": "home security tips for families"})
        self.assertTrue(out["ok"], out)

    def assert_refused_unsent(self, out, url):
        self.assertFalse(out["ok"], out)
        self.assertEqual(out.get("why"), "private_detail_in_url", out)
        self.assertNotIn(url, self.web.calls, "never requested")

    def test_the_route_is_private(self):
        self.assertTrue(self.run_ctx().research_route.private)

    def test_a_model_built_url_with_a_private_hostname_is_refused_by_fetch_public_url(self):
        ctx = self.run_ctx()
        self.assert_refused_unsent(grants.use(ctx, AGENT, "fetch_public_url", {"url": PRIVATE_HOST_URL}),
                                   PRIVATE_HOST_URL)

    def test_a_model_built_url_with_a_private_hostname_is_refused_by_web_fetch(self):
        ctx = self.run_ctx()
        for url in (PRIVATE_HOST_URL, CONTACT_HOST_URL, PHONE_HOST_URL):
            self.assert_refused_unsent(grants.use(ctx, AGENT, "web_fetch", {"url": url}), url)

    def test_a_contact_name_in_a_hostname_is_refused_in_a_contact_question(self):
        ctx = self.run_ctx(v129c.CONTACT_Q)
        self.assert_refused_unsent(grants.use(ctx, AGENT, "web_fetch", {"url": CONTACT_HOST_URL}), CONTACT_HOST_URL)

    def test_a_redirect_to_a_private_hostname_is_refused_before_it_is_requested(self):
        ctx = self.run_ctx()
        self.search(ctx, [STORY])
        self.web.redirects[STORY] = PRIVATE_HOST_URL
        out = grants.use(ctx, AGENT, "web_fetch", {"url": STORY})
        self.assertIn(STORY, self.web.calls, "the search result itself is read")
        self.assert_refused_unsent(out, PRIVATE_HOST_URL)

    def test_a_search_result_host_is_fetched_even_when_its_name_reads_like_a_private_detail(self):
        v129.PAGES[REPORT_ON_PRIVATE_LOOKING_HOST] = "<p>The city crime report for the district this year.</p>"
        self.addCleanup(v129.PAGES.pop, REPORT_ON_PRIVATE_LOOKING_HOST, None)
        ctx = self.run_ctx()
        self.search(ctx, [REPORT_ON_PRIVATE_LOOKING_HOST])
        out = grants.use(ctx, AGENT, "web_fetch", {"url": REPORT_ON_PRIVATE_LOOKING_HOST})
        self.assertTrue(out["ok"], out)
        self.assertIn(REPORT_ON_PRIVATE_LOOKING_HOST, self.web.pages)

    def test_a_redirect_onto_another_search_result_host_is_allowed(self):
        v129.PAGES[REPORT_ON_PRIVATE_LOOKING_HOST] = "<p>The city crime report for the district this year.</p>"
        self.addCleanup(v129.PAGES.pop, REPORT_ON_PRIVATE_LOOKING_HOST, None)
        ctx = self.run_ctx()
        self.search(ctx, [STORY, REPORT_ON_PRIVATE_LOOKING_HOST])
        self.web.redirects[STORY] = REPORT_ON_PRIVATE_LOOKING_HOST
        out = grants.use(ctx, AGENT, "web_fetch", {"url": STORY})
        self.assertTrue(out["ok"], out)
        self.assertIn(REPORT_ON_PRIVATE_LOOKING_HOST, self.web.pages)

    def test_a_redirect_with_a_private_path_on_a_result_host_is_refused(self):
        ctx = self.run_ctx()
        self.search(ctx, [STORY])
        target = "https://news.example.org/listing/123-main-street-crime"
        self.web.redirects[STORY] = target
        self.assert_refused_unsent(grants.use(ctx, AGENT, "web_fetch", {"url": STORY}), target)

    def test_the_fixed_workflow_still_reads_a_result_host_whose_name_reads_like_a_detail(self):
        v129.PAGES[REPORT_ON_PRIVATE_LOOKING_HOST] = ("<p>Crime in the district this year was low according to the "
                                                      "city report published by the police department.</p>")
        self.addCleanup(v129.PAGES.pop, REPORT_ON_PRIVATE_LOOKING_HOST, None)
        self.web.results = [REPORT_ON_PRIVATE_LOOKING_HOST] + v129.RESULTS
        self.work(self.queue("Quick research: " + v129c.ADDRESS_Q))
        self.assertIn(REPORT_ON_PRIVATE_LOOKING_HOST, self.web.pages, "a search-result host may be fetched (D144)")
        self.assert_only()


# ---------------------------------------------------------------- public runs: unchanged
class PublicUnchanged(PrivateHops):
    def test_a_public_run_fetches_a_hostname_that_reads_like_a_detail_as_before(self):
        ctx = self.run_ctx(v129c.PUBLIC_Q)
        self.assertFalse(ctx.research_route.private)
        for tool in ("fetch_public_url", "web_fetch"):
            grants.use(ctx, AGENT, tool, {"url": PRIVATE_HOST_URL})
        self.assertEqual(self.web.calls.count(PRIVATE_HOST_URL), 2, "both tools requested it, as before D144")

    def test_a_public_run_follows_a_redirect_to_it_as_before(self):
        ctx = self.run_ctx(v129c.PUBLIC_Q)
        self.search(ctx, [STORY])
        self.web.redirects[STORY] = PRIVATE_HOST_URL
        grants.use(ctx, AGENT, "web_fetch", {"url": STORY})
        self.assertIn(PRIVATE_HOST_URL, self.web.calls)

    # the private-run tests are not repeated here
    test_the_route_is_private = None
    test_a_model_built_url_with_a_private_hostname_is_refused_by_fetch_public_url = None
    test_a_model_built_url_with_a_private_hostname_is_refused_by_web_fetch = None
    test_a_contact_name_in_a_hostname_is_refused_in_a_contact_question = None
    test_a_redirect_to_a_private_hostname_is_refused_before_it_is_requested = None
    test_a_search_result_host_is_fetched_even_when_its_name_reads_like_a_private_detail = None
    test_a_redirect_onto_another_search_result_host_is_allowed = None
    test_a_redirect_with_a_private_path_on_a_result_host_is_refused = None
    test_the_fixed_workflow_still_reads_a_result_host_whose_name_reads_like_a_detail = None


if __name__ == "__main__":
    unittest.main()
