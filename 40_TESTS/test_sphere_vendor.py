"""D45/D46 (sphere round PART 1): the vendored three.js and fonts, and the component library.

Each vendored file's SHA-256 equals 10_DOCS/THIRD_PARTY.md, its license text ships beside it, the
server serves it byte for byte with the right type, the page's CSP lets fonts and scripts come
from the dashboard itself only, and the new component code builds no markup from strings and names
no outside address.
"""
import hashlib
import http.client
import re
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine_support  # noqa: E402,F401  (puts 20_SRC on the path)
from jarvis_gui import plain, server  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
STATIC = REPO / "20_SRC" / "jarvis_gui" / "static"
DOC = (REPO / "10_DOCS" / "THIRD_PARTY.md").read_text(encoding="utf-8")


def recorded():
    """{shipped file: sha256} from the THIRD_PARTY.md table."""
    return dict(re.findall(r"^\| `((?:vendor|fonts|brand)/[^`]+)` \| `([0-9a-f]{64})` \|", DOC, re.M))  # v1.1.28: + brand


class Vendored(unittest.TestCase):
    def test_every_file_matches_its_recorded_hash(self):
        rows = recorded()
        self.assertEqual(len(rows), 18)  # v1.1.28 (D137): + Inter, Big Shoulders Display and Stencil (with OFL), CJ's 5 marks
        on_disk = {p.relative_to(STATIC).as_posix() for d in ("vendor", "fonts", "brand") for p in (STATIC / d).iterdir()}
        self.assertEqual(on_disk, set(rows), "every shipped file is in the table and nothing else ships")
        for name, want in rows.items():
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256((STATIC / name).read_bytes()).hexdigest(), want)

    def test_licenses_ship_beside_the_files(self):
        self.assertIn("The MIT License", (STATIC / "vendor" / "three.LICENSE.txt").read_text(encoding="utf-8"))
        for f in ("Manrope-OFL.txt", "IBMPlexMono-OFL.txt", "Inter-OFL.txt", "BigShouldersDisplay-OFL.txt",
                  "BigShouldersStencilDisplay-OFL.txt"):
            self.assertIn("SIL OPEN FONT LICENSE Version 1.1", (STATIC / "fonts" / f).read_text(encoding="utf-8"))
        js = (STATIC / "vendor" / "three.module.min.js").read_bytes()
        self.assertIn(b'const t="170"', js[:400], "three.js r170 as recorded")
        self.assertIn(b"SPDX-License-Identifier: MIT", js[:400])
        self.assertNotRegex(js, rb"\bimport\s*[\"'{*]", "one self-contained module: nothing else is loaded")
        for f in ("Manrope-wght.ttf", "IBMPlexMono-Regular.ttf", "IBMPlexMono-Medium.ttf", "Inter-wght.ttf",
                  "BigShouldersDisplay-wght.ttf", "BigShouldersStencilDisplay-wght.ttf"):
            self.assertEqual((STATIC / "fonts" / f).read_bytes()[:4], b"\x00\x01\x00\x00", f)

    def test_kept_byte_for_byte_by_git(self):
        attrs = (REPO / ".gitattributes").read_text(encoding="utf-8")
        for d in ("vendor", "fonts", "brand"):
            self.assertIn("20_SRC/jarvis_gui/static/%s/** -text" % d, attrs)

    def test_fonts_css_uses_only_the_vendored_files(self):
        css = (STATIC / "fonts.css").read_text(encoding="utf-8")
        self.assertEqual(sorted(re.findall(r'url\("([^"]+)"\)', css)),
                         ["/fonts/BigShouldersDisplay-wght.ttf", "/fonts/BigShouldersStencilDisplay-wght.ttf",
                          "/fonts/IBMPlexMono-Medium.ttf", "/fonts/IBMPlexMono-Regular.ttf", "/fonts/Inter-wght.ttf"])
        # v1.1.29 (D140 fix D): Manrope's @font-face is gone; its file and licence stay vendored (checked above)
        self.assertNotRegex(css, r"https?://")
        theme = (STATIC / "theme.css").read_text(encoding="utf-8")
        self.assertIn('--font: "Inter",', theme)  # v1.1.28 (D137): the brand's reading face
        self.assertIn('--display: "Big Shoulders Display",', theme)
        self.assertIn('--stencil: "Big Shoulders Stencil Display",', theme)
        self.assertIn('--mono: "IBM Plex Mono",', theme)


class Served(unittest.TestCase):
    def test_served_byte_for_byte_with_their_types_and_a_self_only_csp(self):
        srv = server.GuiServer(0, str(REPO), label_reader=lambda p: "AITOOLS", key_present=lambda p: False)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        try:
            want = {"/vendor/three.module.min.js": "text/javascript", "/fonts/Manrope-wght.ttf": "font/ttf",
                    "/fonts/IBMPlexMono-Regular.ttf": "font/ttf", "/fonts/IBMPlexMono-Medium.ttf": "font/ttf",
                    "/fonts.css": "text/css", "/ui.css": "text/css", "/ui.js": "text/javascript",
                    "/fonts/Manrope-OFL.txt": "text/plain", "/vendor/three.LICENSE.txt": "text/plain"}
            for path, ctype in want.items():
                c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
                c.request("GET", path, headers={"Host": "127.0.0.1:%d" % srv.server_port})
                r = c.getresponse()
                body = r.read()
                c.close()
                self.assertEqual(r.status, 200, path)
                self.assertEqual(body, (STATIC / path[1:]).read_bytes(), path)
                self.assertTrue(r.getheader("Content-Type").startswith(ctype), path)
                csp = r.getheader("Content-Security-Policy")
                for part in ("default-src 'none'", "script-src 'self'", "style-src 'self'", "font-src 'self'",
                             "connect-src 'self'"):
                    self.assertIn(part, csp)
            c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
            c.request("GET", "/vendor/../server.py", headers={"Host": "127.0.0.1:%d" % srv.server_port})
            self.assertEqual(c.getresponse().status, 404, "only the fixed table is served")
            c.close()
        finally:
            srv.shutdown()
            srv.server_close()


class Components(unittest.TestCase):
    def setUp(self):
        self.js = (STATIC / "ui.js").read_text(encoding="utf-8")
        self.css = (STATIC / "ui.css").read_text(encoding="utf-8")

    def test_no_markup_from_strings_and_no_outside_address(self):
        for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
            self.assertNotIn(bad, self.js)
        self.assertNotRegex(self.js + self.css, r"https?://")
        self.assertNotIn("@import", self.css)
        self.assertNotIn("fetch(", self.js, "writes go through window.JarvisApi")

    def test_the_library_has_every_component(self):
        for name in ("dialog", "confirm", "tabs", "menu", "toast", "chip", "badge", "field", "command", "write"):
            self.assertRegex(self.js, r"\b%s: %s\b" % (name, name))
        for cls in (".g-panel", ".g-tabs", ".g-menu", ".g-dialog", ".g-toast", ".g-chip", ".g-badge", ".g-btn-danger",
                    ".g-cmd", ".g-field"):
            self.assertIn(cls + " ", self.css)
        for st in ("running", "idle", "off", "paused", "failed", "unmounted"):
            self.assertIn(".g-badge.gs-%s" % st, self.css)
        self.assertIn("@media (prefers-reduced-motion: reduce)", self.css)

    def test_dialogs_trap_focus_and_close_on_escape_or_the_scrim(self):
        # v1.1.28 (D137): ONE Esc handler for every overlay (the layers), closing the top-most only
        self.assertIn('if (e.key !== "Escape" || e.defaultPrevented) return;', self.js)
        self.assertIn('e.stopImmediatePropagation();\n    top.close();', self.js)
        self.assertIn('if (e.key === "Tab") {  // the focus stays inside the open dialog', self.js)
        self.assertIn('scrim.addEventListener("click", shut);', self.js)
        self.assertIn('box.setAttribute("aria-modal", "true");', self.js)
        self.assertIn("if (!done) resolve(false);", self.js, "closing a confirm any other way is a No")

    def test_rule11_on_the_visible_text(self):
        for t in re.findall(r'"([^"\\]*(?:\\.[^"\\]*)*)"', self.js):
            if len(t.split()) >= 3:
                self.assertEqual(plain.banned_words(t), [], t)


if __name__ == "__main__":
    unittest.main()
