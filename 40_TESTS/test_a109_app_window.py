"""A109 PART 2: the standalone "Jarvis" app window (CJ CONFIRMED: the tray and the shortcut open it).

Regression guard for its launch arguments, in Windows PowerShell 5.1 and PowerShell 7: the tray's
"Open dashboard" and the Start menu / Desktop shortcuts start Edge with exactly
"--app=http://127.0.0.1:8765/" (no other switch: no --kiosk, no profile, no remote address), and the
shortcuts carry Jarvis's own icon. Nothing is written or opened: the library functions only return
their plans. The page itself: its window icon (icon.svg, favicon.ico) is served from this server, and
the window-size memory keeps four numbers only, in the app window only, inside try/catch.
"""
import json
import os
import struct
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_deploy_ps import shells  # noqa: E402
from jarvis_gui import server  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
STATIC = REPO / "20_SRC" / "jarvis_gui" / "static"
APP = "--app=http://127.0.0.1:8765/"
PROBE = r"""
$ErrorActionPreference = 'Stop'
. '%(repo)s\20_SRC\jarvis_tray\jarvis-tray-lib.ps1'
. '%(repo)s\30_SCRIPTS\jarvis-install-lib.ps1'
$open = Get-JarvisOpenCommand -Edge 'C:\Edge\msedge.exe'
$none = Get-JarvisOpenCommand -Edge ''
$specs = @(Get-JarvisShortcutSpecs -Root 'C:\Jarvis' -Python 'C:\Py\python.exe' -Edge 'C:\Edge\msedge.exe' `
          -StartMenuDir 'S:\menu' -DesktopDir 'S:\desk' -StartupDir 'S:\startup')
@{ open = $open; none = $none; specs = $specs } | ConvertTo-Json -Depth 4 -Compress
"""


@unittest.skipUnless(os.name == "nt", "Windows only")
class LaunchArguments(unittest.TestCase):
    def test_in_both_shells(self):
        found = shells()
        if not found:
            self.skipTest("no PowerShell")
        for shell in found:
            with self.subTest(shell=os.path.basename(shell)):
                cp = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", PROBE % {"repo": REPO}],
                                    capture_output=True, text=True, timeout=120)
                self.assertEqual((cp.returncode, cp.stderr.strip()), (0, ""), cp.stdout)
                d = json.loads(cp.stdout.strip().splitlines()[-1])
                self.assertEqual((d["open"]["File"], d["open"]["Arguments"], d["open"]["Kind"]),
                                 ("C:\\Edge\\msedge.exe", APP, "edge-app"))
                self.assertEqual((d["none"]["File"], d["none"]["Arguments"]), ("http://127.0.0.1:8765/", ""),
                                 "no Edge: the default browser, same address")
                lnks = [s for s in d["specs"] if s["Id"] in ("start-menu", "desktop")]
                self.assertEqual(len(lnks), 2)
                for s in lnks:
                    self.assertEqual((s["Target"], s["Arguments"]), ("C:\\Edge\\msedge.exe", APP))
                    self.assertEqual(s["IconLocation"], "C:\\Jarvis\\current\\20_SRC\\jarvis_gui\\static\\jarvis.ico,0")


class PageIcon(unittest.TestCase):
    def test_served_from_this_server_only(self):
        html = (STATIC / "index.html").read_text(encoding="utf-8")
        # v1.1.28 (D137): CJ's brand pack: the web favicons in the page, the app icon for the window and jarvis.ico
        self.assertIn('<link rel="icon" href="/favicon.ico" sizes="any">', html)
        self.assertIn('<link rel="icon" href="/favicon.svg" type="image/svg+xml">', html)
        self.assertEqual(server.STATIC_ROUTES["/favicon.ico"], ("brand/favicon.ico", "image/x-icon"))
        self.assertEqual(server.STATIC_ROUTES["/favicon.svg"], ("brand/favicon.svg", "image/svg+xml"))
        self.assertEqual(server.STATIC_ROUTES["/icon.svg"], ("brand/drabsnarg-app-icon.svg", "image/svg+xml"))
        svg = (STATIC / "brand" / "drabsnarg-app-icon.svg").read_text(encoding="utf-8")
        self.assertNotIn("<script", svg)
        self.assertNotIn("href=", svg.replace('xmlns="http://www.w3.org/2000/svg"', ""), "nothing is loaded from it")
        ico = (STATIC / "jarvis.ico").read_bytes()
        self.assertEqual(struct.unpack("<HHH", ico[:6])[:2], (0, 1))
        n = struct.unpack("<H", ico[4:6])[0]
        sizes = sorted(ico[6 + 16 * i] or 256 for i in range(n))
        self.assertEqual(sizes, [16, 24, 32, 48, 64, 256])

    def test_the_window_memory_is_harmless(self):
        js = (STATIC / "shell.js").read_text(encoding="utf-8")
        block = js[js.index("A109: the app window's size and place"):js.index("// ---------------------------------------------------------------- drawers")]
        self.assertIn("window.toolbar.visible === false", block, "only in the app window")
        self.assertIn('"jarvis.window"', block)
        self.assertIn("w: window.outerWidth, h: window.outerHeight, x: window.screenX, y: window.screenY", block)
        self.assertIn("try {", block)
        self.assertNotIn("token", block.lower())


if __name__ == "__main__":
    unittest.main()
