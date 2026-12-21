"""v1.1.42 part F (D169/D170; ACC_PLAN section 8 part F, r1 L12, r7 L4): Settings > Help and the shared words.

The Help page is static text in static/help.js (no AI call, no data). A control name is written in [square brackets];
this test checks that every one of them is a real control label on the page: a quoted label in ANOTHER shipped static
file, or a button of the phone banner (private_access.SESSION_SCRIPT). It never accepts the help file as its own proof.
"""
import re
import unittest
from pathlib import Path
import engine_support  # noqa: F401  (must come before jarvis_engine / jarvis_gui: fixture paths)
from jarvis_gui import private_access as access, server

STATIC = Path(server.STATIC_DIR)
HELP = (STATIC / "help.js").read_text(encoding="utf-8")
AREAS = ("Chat", "Mail and mail rules", "Agents", "Research", "Control Center and Stop everything",
         "The three new freedoms and the trusted list", "Phone access", "Backups")


def guide_text():
    """Only the GUIDES literal (the text CJ reads), not the code around it."""
    start = HELP.index("var GUIDES = [")
    return HELP[start:HELP.index("\n  ];", start)]


def other_sources():
    out = []
    for name in sorted(p.name for p in STATIC.iterdir() if p.suffix in (".js", ".html") and p.name != "help.js"):
        out.append((name, (STATIC / name).read_text(encoding="utf-8")))
    out.append(("SESSION_SCRIPT", access.SESSION_SCRIPT))
    return out


def label_exists(label):
    q = re.escape(label)
    pat = re.compile(r"""(["'])%s\1|>\s*%s\s*<""" % (q, q))
    return [name for name, text in other_sources() if pat.search(text)]


class Guides(unittest.TestCase):
    def test_one_guide_per_area(self):
        areas = re.findall(r'area: "([^"]+)"', guide_text())
        self.assertEqual(tuple(areas), AREAS)

    def test_every_named_control_exists_on_the_page(self):
        names = sorted(set(re.findall(r"\[([^\]\[]+)\]", guide_text())))
        self.assertGreater(len(names), 20)
        for name in names:
            with self.subTest(control=name):
                self.assertTrue(label_exists(name), "the Help page names a control that does not exist: %s" % name)

    def test_the_checker_rejects_a_made_up_control(self):
        self.assertEqual(label_exists("Launch the rockets"), [])
        self.assertEqual(label_exists("Turn on the rockets"), [])

    def test_says_what_must_be_said(self):
        t = guide_text()
        for words in ("10 minutes", "whoever holds that phone's signed-in session", "[Forget now]", "30 days",
                      "does not stop a held email", "Auto-send to me", "[Stop everything]", "[Sign out everywhere]",
                      "removing the address from the list", "Agents, Mail or Sending area", "Undo"):
            self.assertIn(words, t)

    def test_static_text_only(self):
        for bad in ("fetch(", "XMLHttpRequest", "/api/", "innerHTML", "eval(", "localStorage", "sessionStorage",
                    "http://", "https://", "style.", "#"):
            self.assertNotIn(bad, HELP.split("*/", 1)[1], bad)


class Placement(unittest.TestCase):
    def test_settings_help_fold_and_script(self):
        html = (STATIC / "index.html").read_text(encoding="utf-8")
        self.assertIn('data-fold="set-help"><summary class="fold-head">Help</summary>', html)
        self.assertIn('<section id="help-panel" class="settings-card"', html)
        self.assertIn('<script src="/help.js"></script>', html)
        self.assertEqual(server.STATIC_ROUTES["/help.js"], ("help.js", "text/javascript; charset=utf-8"))
        settings = html.index('data-group="settings"')
        self.assertGreater(html.index('data-fold="set-help"'), settings)

    def test_reachable_from_the_phone_page(self):
        # design review r2 (D169): Help is an item of the banner's Phone menu and opens the Phone access guide
        self.assertIn("{label:'Help',run:openHelp}", access.SESSION_SCRIPT)
        self.assertIn("window.JarvisHelp.open('Phone access')", access.SESSION_SCRIPT)
        self.assertIn("window.JarvisHelp = { open: open }", HELP)

    def test_uses_the_existing_fold_and_card_patterns_only(self):
        self.assertIn('el("details", "fold")', HELP)
        self.assertIn('el("summary", "fold-head"', HELP)
        self.assertNotIn("className =", HELP.replace("if (cls) e.className = cls;", ""))


class SharedWords(unittest.TestCase):
    """F2: one word per action, the same everywhere (Turn on, Turn off, Undo, Stop everything, Start again, Sign out,
    Sign out everywhere, Forget now)."""

    def test_the_words_are_the_labels(self):
        for word in ("Turn on", "Turn off", "Undo", "Add", "Remove", "Stop everything", "Start again", "Sign out",
                     "Sign out everywhere", "Forget now"):
            with self.subTest(word=word):
                self.assertTrue(label_exists(word), word)

    def test_no_second_word_for_sign_out(self):
        for name, text in other_sources():
            self.assertNotIn("Sign out private session", text, name)
            self.assertNotIn("Log out", text, name)

    def test_phone_buttons_use_the_shared_helper(self):
        self.assertIn("window.UI.btn(label,'g-btn-sm',onClick)", access.SESSION_SCRIPT)


if __name__ == "__main__":
    unittest.main()
