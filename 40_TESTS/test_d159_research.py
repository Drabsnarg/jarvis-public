"""D159 "research with citations": a defect seen in the live component runs of 2026-12-09 (70_LOGS/d159/research_run_*.json).

Page text ran words of neighbouring blocks together ("Nafiul HasanAugust 20, 2026", "human.Sign in"): the reader put a space
only before p / br / li / h1-h3. Dates fused with names, and a sentence end without a space hid the sentence break.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_engine import cited_research as cr, research_desk as rd  # noqa: E402


def text_of(html):
    return rd.web_fetch("https://page.example.org/a", transport=lambda u, h: (
        200, {"content-type": "text/html"}, html.encode(), False))["text"]


class PageText(unittest.TestCase):
    def test_neighbouring_blocks_do_not_run_together(self):
        for tag in ("div", "section", "article", "header", "footer", "h4", "h5", "h6", "dt", "dd", "blockquote", "pre"):
            with self.subTest(tag=tag):
                self.assertEqual(text_of("<%s>Nafiul Hasan</%s><%s>August 20, 2026</%s>" % ((tag,) * 4)),
                                 "Nafiul Hasan August 20, 2026")

    def test_text_after_a_block_is_apart_from_it(self):
        self.assertEqual(text_of("<p>One sentence.</p>Another one."), "One sentence. Another one.")

    def test_table_cells_and_buttons_are_apart(self):
        self.assertEqual(text_of("<table><tr><th>Version</th><th>Date</th></tr><tr><td>3.15.3</td><td>Dec. 8</td></tr></table>"),
                         "Version Date 3.15.3 Dec. 8")
        self.assertEqual(text_of("<button>Contact us</button><button>Sign in</button>"), "Contact us Sign in")

    def test_inline_marks_never_split_a_word(self):
        self.assertEqual(text_of("<p><b>H</b>ello <span>wor</span>ld, 20<sup>th</sup></p>"), "Hello world, 20th")

    def test_hidden_parts_stay_out(self):
        self.assertEqual(text_of("<div>Seen</div><script>evil()</script><style><div>x</div></style><div>Also</div>"), "Seen Also")

    def test_a_flood_of_tags_still_stops_at_the_limit(self):
        parser = rd._Extractor()
        parser.feed("<div></div>" * 100000)
        self.assertLessEqual(len("".join(parser.parts)), rd.MAX_FETCH_TEXT + 1000)

    def test_a_quote_across_blocks_is_found_on_the_page(self):
        page = text_of("<div>Python 3.15.3</div><div>Release date: Dec. 8, 2026</div>")
        self.assertEqual(cr.quote_check("Python 3.15.3 Release date: Dec. 8, 2026", page), (True, None))


if __name__ == "__main__":
    unittest.main()
