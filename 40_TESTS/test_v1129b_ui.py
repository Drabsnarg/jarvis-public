"""v1.1.29 fix round (D141 item 3): white text on the red fill in the light theme (test-first; static checks).

The v1.1.29 contrast table (70_LOGS/v1129_contrast.md) had two required light-theme pairs failing: the rail counter and
the critical alert badge, `--on-send` #0B1A18 on `--st-failed` #D83A20 = 3.87:1 (needs 4.5). CJ (D141): white text on the
red fill there; recheck contrast, all pass. One new role token, `--on-failed` (white in the light theme, the dark theme's
existing label colour in the dark theme), is used by every label on the failed fill: the rail counter, the sphere's
failed badge and the critical alert badge. `--on-send` (Send / confirm on Tally) is unchanged: it passes.

The real-Edge computed-colour check is test_v1129b_ui_browser. RED on 67c8948.
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_v1129_ui import STATIC, decl, rules  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def theme_blocks():
    css = re.sub(r"/\*.*?\*/", "", (STATIC / "theme.css").read_text(encoding="utf-8"), flags=re.S)
    out = {}
    for sel, body in rules(css):
        if sel == ':root, :root[data-theme="dark"]':
            out["dark"] = body
        elif sel == ':root[data-theme="light"]':
            out["light"] = body
    return out


class OnFailedToken(unittest.TestCase):
    def test_the_token_is_white_in_light_and_dark_text_in_dark(self):  # RED: no --on-failed
        blocks = theme_blocks()
        self.assertEqual(decl(blocks["light"], "--on-failed"), "#FFFFFF")
        self.assertEqual(decl(blocks["dark"], "--on-failed"), "var(--deep-water)", "dark keeps its passing label (5.34:1)")
        self.assertEqual(decl(blocks["light"], "--on-send"), "var(--ink)", "Send / confirm on Tally unchanged")

    def test_every_label_on_the_failed_fill_uses_it(self):  # RED: --on-send on the red fill
        found = []
        for sheet in sorted(STATIC.glob("*.css")):
            for sel, body in rules(sheet.read_text(encoding="utf-8")):
                back = decl(body, "background") or decl(body, "background-color") or ""
                if "var(--st-failed)" not in back or decl(body, "color") is None:
                    continue
                found.append((sheet.name, sel))
                with self.subTest(sheet=sheet.name, rule=sel[:70]):
                    self.assertEqual(decl(body, "color"), "var(--on-failed)")
        names = {sel for _, sel in found}
        for want in ("body.app .rail-badge", ".badge-critical", ".s-badge.sb-failed"):
            self.assertIn(want, names)

    def test_the_older_rail_badge_rule_uses_it_too(self):  # theme.css's pre-brand rule (red fill, before brand.css)
        for sel, body in rules((STATIC / "theme.css").read_text(encoding="utf-8")):
            if sel == ".rail-badge":
                self.assertEqual(decl(body, "color"), "var(--on-failed)")
                return
        self.fail("theme.css has no .rail-badge rule")


class ContrastRecheck(unittest.TestCase):
    def test_every_required_pair_passes_in_both_themes(self):  # RED: 2 light-theme pairs fail (exit 1)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "contrast.md"
            cp = subprocess.run([sys.executable, "-B", str(ROOT / "30_SCRIPTS" / "v1129_contrast.py"), "--out", str(out)],
                                capture_output=True, text=True, encoding="utf-8", timeout=120)
            table = out.read_text(encoding="utf-8") if out.exists() else ""
        self.assertEqual(cp.returncode, 0, cp.stdout[-1500:] + cp.stderr[-1500:])
        self.assertIn("Required pairs failing: 0", table)
        light = table.split("## Light theme", 1)[1]
        for label in ("Counter: rail badge label on the failed fill", "Counter: sphere badge label on the failed fill",
                      "Alert badge: critical label on its fill"):
            row = next((r for r in light.splitlines() if r.startswith("| " + label + " |")), None)
            self.assertIsNotNone(row, label)
            self.assertIn("`--on-failed` #FFFFFF", row)
            self.assertTrue(row.rstrip().endswith("| pass |"), row)


if __name__ == "__main__":
    unittest.main()
