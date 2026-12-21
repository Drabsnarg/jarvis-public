"""v1.1.29 (D140) fixes A and D, static checks of the served stylesheets (the real-Edge check is test_v1129_ui_browser).

A. Status tags (running / idle / paused / failed / on / off, the top status pill, badges): Inter 600, uppercase, larger
   than v1.1.28's 13.5 px, with the same colour tokens. Big Shoulders Stencil only at 20 px or more.
D. The unused Manrope @font-face is gone (audit LOW, AUDIT_20261126_v1128.md): no served stylesheet, page or script
   names Manrope. The font file and its OFL licence stay vendored (test_sphere_vendor), declared nowhere.

Tests marked RED fail on the v1.1.28 code (c5630e2) and pass after the change.
"""
import re
import unittest
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_gui" / "static"
TAGS = (".g-badge", ".g-chip.g-on", ".g-chip.g-warn", ".g-chip.g-bad", ".pill", ".status", ".sphere-legend .lgd", ".badge")
COUNTS = (".rail-badge", ".s-badge")  # number counters in fixed 18 px circles
WORD_TAG_MIN_PX = 14.5


def rules(css):
    """(selector text, declarations) for every plain rule, comments removed, @media blocks flattened."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out = []
    for m in re.finditer(r"([^{}@]+)\{([^{}]*)\}", css):
        out.append((" ".join(m.group(1).split()), m.group(2)))
    return out


def decl(body, prop):
    found = re.findall(r"(?:^|;)\s*%s\s*:\s*([^;]+)" % re.escape(prop), body)
    return found[-1].strip() if found else None


def px(value):
    m = re.search(r"(\d+(?:\.\d+)?)px", value or "")
    return float(m.group(1)) if m else None


def brand_tag_rule():
    for sel, body in rules((STATIC / "brand.css").read_text(encoding="utf-8")):
        parts = [s.strip() for s in sel.split(",")]
        if "body.app .g-badge" in parts and "body.app .pill" in parts:
            return parts, body
    raise AssertionError("brand.css has no status-tag rule")


class StatusTags(unittest.TestCase):
    def test_word_tags_are_inter_600_uppercase_and_larger(self):  # RED: Stencil 800 13.5px
        parts, body = brand_tag_rule()
        for tag in TAGS:
            self.assertIn("body.app " + tag, parts, tag)
        self.assertEqual(decl(body, "font-family"), "var(--font)", "Inter (theme.css --font)")
        self.assertEqual(decl(body, "font-weight"), "600")
        self.assertEqual(decl(body, "text-transform"), "uppercase")
        self.assertGreaterEqual(px(decl(body, "font-size")), WORD_TAG_MIN_PX, "larger than v1.1.28's 13.5 px")

    def test_count_badges_are_inter_600_and_fit_their_circles(self):  # RED: Stencil on the counters too
        css = rules((STATIC / "brand.css").read_text(encoding="utf-8"))
        for tag in COUNTS:
            mine = [body for sel, body in css if "body.app " + tag in [s.strip() for s in sel.split(",")]]
            fam = [decl(b, "font-family") for b in mine if decl(b, "font-family")]
            self.assertTrue(fam and fam[-1] == "var(--font)", (tag, fam))
            sizes = [px(decl(b, "font-size")) for b in mine if decl(b, "font-size")]
            self.assertTrue(sizes and 12 <= sizes[-1] <= 13.5, (tag, sizes))

    def test_stencil_only_at_20px_or_more(self):  # RED: brand.css used it at 13.5 px
        for sheet in sorted(STATIC.glob("*.css")):
            for sel, body in rules(sheet.read_text(encoding="utf-8")):
                uses = "var(--stencil)" in body or "Big Shoulders Stencil" in body
                if not uses or sel.strip().startswith(":root") or sel.strip() == "font-face":  # the token, the face
                    continue
                font = decl(body, "font") or ""
                size = px(decl(body, "font-size")) or px(font)
                with self.subTest(sheet=sheet.name, rule=sel[:80]):
                    self.assertIsNotNone(size, "a Stencil rule must state its size")
                    self.assertGreaterEqual(size, 20)

    def test_the_colour_tokens_are_unchanged(self):
        css = (STATIC / "brand.css").read_text(encoding="utf-8")
        for line in ("body.app .g-badge.gs-running { color: var(--accent); }", "body.app .g-badge.gs-idle { color: var(--muted); }",
                     "body.app .g-badge.gs-paused { color: var(--amber); }", "body.app .g-badge.gs-failed { color: var(--red); }",
                     # D141 item 3: the label on the red fill is the new --on-failed role (white in the light theme)
                     "body.app .rail-badge { background: var(--st-failed); color: var(--on-failed); }"):
            self.assertIn(line, css)
        ui = (STATIC / "ui.css").read_text(encoding="utf-8")
        self.assertIn(".g-chip.g-on { color: var(--accent);", ui)


class NoManrope(unittest.TestCase):
    def test_no_manrope_font_face(self):  # RED: fonts.css:12
        css = re.sub(r"/\*.*?\*/", "", (STATIC / "fonts.css").read_text(encoding="utf-8"), flags=re.S)
        self.assertNotIn("Manrope", css)

    def test_no_served_page_style_or_script_names_manrope(self):  # RED: fonts.css
        for f in sorted(list(STATIC.glob("*.css")) + list(STATIC.glob("*.html")) + list(STATIC.glob("*.js"))):
            text = re.sub(r"/\*.*?\*/", "", f.read_text(encoding="utf-8"), flags=re.S)
            with self.subTest(f=f.name):
                self.assertNotIn("Manrope", text)


if __name__ == "__main__":
    unittest.main()
