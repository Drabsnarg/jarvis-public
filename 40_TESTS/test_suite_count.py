"""UI round PART 1: the suite reports the same "Ran <N> tests" in the non-live run (deploy's D4, which
requires exactly the tag's "Tests:" count) and the live run.

unittest does not count a test whose class raised SkipTest in setUpClass (A108's 1004 non-live vs
1005 live came from test_install_real_dryrun doing that). So no setUpClass may raise SkipTest, except
in a class that only ever runs in the live mode (its class decorator skips it in the non-live run, so
the non-live count includes it either way)."""
import ast
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
LIVE_ONLY = {("test_gui_live.py", "LiveSmokeAndReadOnlyProof")}


def setupclass_skips():
    found = []
    for path in sorted(TESTS.glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), str(path))
        for cls in [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]:
            for fn in cls.body:
                if isinstance(fn, ast.FunctionDef) and fn.name == "setUpClass":
                    for node in ast.walk(fn):
                        if isinstance(node, ast.Raise) and "SkipTest" in ast.unparse(node.exc or node):
                            found.append((path.name, cls.name))
                        if isinstance(node, ast.Call) and ast.unparse(node.func).endswith("skipTest"):
                            found.append((path.name, cls.name))
    return found


class SameCountInBothModes(unittest.TestCase):
    def test_no_setupclass_skips(self):
        bad = [f for f in setupclass_skips() if f not in LIVE_ONLY]
        self.assertEqual(bad, [], "skip in setUp instead, so every mode counts the test")

    def test_the_checker_sees_one(self):
        src = "class A:\n    @classmethod\n    def setUpClass(cls):\n        raise unittest.SkipTest('x')\n"
        tree = ast.parse(src)
        raises = [n for n in ast.walk(tree) if isinstance(n, ast.Raise) and "SkipTest" in ast.unparse(n.exc)]
        self.assertEqual(len(raises), 1)


if __name__ == "__main__":
    unittest.main()
