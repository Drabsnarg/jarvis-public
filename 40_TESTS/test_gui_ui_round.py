"""D42 (UI round PART 3): the holoscape-first dashboard.

Static checks of the shipped page (one page, same-origin scripts only, no remote fonts or URLs, the
holoscape front and centre, the rail with Notifications / Board / Settings, folds that remember
their state, the overlay closing on Esc or a click outside, the legend's six states, motion only
through requestAnimationFrame and none with reduced motion, pulses only from real events, no markup
built from strings), the theme tokens equal to 10_DOCS/THEME_FROM_SITE.md, plain English (rule 11)
on the new visible text, and the layout API through the real server: token, Host and Origin
checked, every write validated and logged, damaged stored data never trusted.
"""
import http.client
import json
import re
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import remove_fixture, temp_home  # noqa: E402
from jarvis_engine import actionlog, brain, db  # noqa: E402
from jarvis_gui import plain, runtime, server  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
STATIC = REPO / "20_SRC" / "jarvis_gui" / "static"
NEW_JS = ("shell.js", "settings.js", "agents.js", "ui.js", "controls.js", "agent-console.js", "chat.js", "sphere-core.js",
          "sphere.js", "palette.js")  # A109C (P34-03): the command palette's words are checked too


def read(name):
    return (STATIC / name).read_text(encoding="utf-8")


class Page(unittest.TestCase):
    def setUp(self):
        self.html = read("index.html")

    def test_one_page_same_origin_only(self):
        self.assertNotRegex(self.html + read("theme.css"), r"https?://")
        for src in re.findall(r'(?:src|href)="([^"]+)"', self.html):
            self.assertTrue(src.startswith("/"), src)
        for name in NEW_JS + ("theme.css",):
            self.assertIn("/" + name, server.STATIC_ROUTES)
            text = read(name)
            self.assertNotRegex(text, r"https?://", name)
            self.assertNotIn("@import", text)
            self.assertNotIn("@font-face", text)
            self.assertNotIn("innerHTML", text, name)
            self.assertNotIn("eval(", text, name)
            self.assertNotIn("document.write", text, name)

    def test_the_sphere_is_front_and_centre(self):
        """D45/D47 (sphere round): the one 3D sphere fills the page; six side tabs open beside it."""
        self.assertIn('<main id="sphere" class="sphere-stage"', self.html)
        self.assertNotIn('id="scape"', self.html)
        for rail in ("rail-chat", "rail-notify", "rail-board", "rail-agents", "rail-settings", "rail-health"):
            self.assertIn('id="%s"' % rail, self.html)
        for section in ("AI brain", "AI calls", "Memory", "Skills", "Training", "Profiles", "Accounts and connectors",
                        "Daily operations and backups", "Notifications and automation", "Privacy and permissions",
                        "Appearance", "Scripts you run yourself", "Doctor", "Everything on the sphere"):
            self.assertIn('<summary class="fold-head">%s' % section, self.html)
        for st in ("running", "idle or scheduled", "off", "paused", "failed", "not mounted"):
            self.assertIn("</i>%s</span>" % st, self.html)
        self.assertIn('id="scrim"', self.html)
        self.assertIn('meta name="jarvis-api-base" content=""', self.html)

    def test_folds_remember_and_the_overlay_closes(self):
        shell = read("shell.js")
        self.assertIn('"jarvis.fold." + d.getAttribute("data-fold")', shell)
        self.assertIn('d.addEventListener("toggle"', shell)
        self.assertIn('scrim.addEventListener("click", function () { $("panel-close").click(); });', shell)
        self.assertIn('e.key === "Escape"', shell)
        self.assertIn("try {", shell)  # storage may be blocked: the default applies
        folds = re.findall(r'data-fold="([a-z-]+)"', self.html)
        self.assertEqual(len(folds), len(set(folds)), "each fold has its own name")

    def test_every_write_goes_through_the_token_helper(self):
        shell = read("shell.js")
        self.assertIn('"X-Jarvis-Token": TOKEN', shell)
        for name in ("settings.js", "controls.js", "agent-console.js", "chat.js", "sphere.js", "ui.js"):
            self.assertEqual(re.findall(r"fetch\(", read(name)), [], name)  # only through JarvisApi


class Theme(unittest.TestCase):
    def test_tokens_match_the_theme_document(self):
        # v1.1.28 (D137): CJ's Drabsnarg brand supersedes the site theme (THEME_FROM_SITE.md)
        doc = (REPO / "10_DOCS" / "THEME_BRAND_v1128.md").read_text(encoding="utf-8")
        block = doc.split("```css", 1)[1].split("```", 1)[0]
        want = dict(re.findall(r"(--[a-z0-9-]+):\s*([^;]+);", block))
        css = read("theme.css")
        dark = css.split(":root[data-theme=\"light\"]", 1)[0]
        got = dict(re.findall(r"(--[a-z0-9-]+):\s*([^;]+);", dark))
        for k, v in want.items():
            self.assertEqual(got.get(k), v.strip(), k)
        for brand in ("#0B1A18", "#163B35", "#ECE5D2", "#A8D8C0", "#3DF0A0", "#F5B040", "#FF4A2E", "#0E9F62"):
            self.assertIn(brand, block)


class PlainWords(unittest.TestCase):
    def texts(self):
        html = re.sub(r"<script.*?</script>|<style.*?</style>", " ", read("index.html"), flags=re.S)
        out = [re.sub(r"<[^>]+>", " ", html)]
        for name in NEW_JS:
            out += [m for m in re.findall(r'"([^"\\]*(?:\\.[^"\\]*)*)"', read(name)) if len(m.split()) >= 3]
        out += list(brain.WHY.values()) + list(brain.LABELS.values()) + list(runtime.RuntimeView.BRAIN_REFUSED.values())
        from jarvis_engine import alerts
        out += list(alerts.TEMPLATES["brain_forced_failed"].values())
        return out

    def test_rule11_on_the_new_text(self):
        for t in self.texts():
            self.assertEqual(plain.banned_words(t), [], t[:120])


class LayoutApi(unittest.TestCase):
    def test_the_2d_layout_routes_are_gone(self):
        """D45 PART 6: /api/layout and /api/layout/positions were replaced by /api/sphere/layout (test_sphere.py);
        a saved D42 layout is migrated on the sphere's first read and removed on its first write."""
        self.assertNotIn("/api/layout", server.POST_ROUTES)
        src = (REPO / "20_SRC" / "jarvis_gui" / "server.py").read_text(encoding="utf-8")
        self.assertNotIn('"/api/layout/positions"', src)
        for gone in ("/holoscape.js", "/holo.js", "/network.js"):
            self.assertNotIn(gone, server.STATIC_ROUTES)
            self.assertFalse((STATIC / gone[1:]).exists(), gone)

    def test_not_connected_refuses_writes(self):
        view = runtime.RuntimeView(None)
        self.assertEqual(view.sphere_layout(), {"connected": False, "positions": {}, "open": []})
        with self.assertRaises(runtime.RuntimeRefused) as cm:
            view.set_sphere_layout({"reset": True})
        self.assertEqual(cm.exception.code, 409)


if __name__ == "__main__":
    unittest.main()
