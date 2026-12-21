"""D33 part 10 (self-found): every Python file of this project compiles without a warning (for example
an invalid escape such as "\\<" in a docstring, which Python 3.12 warns about and a later Python refuses;
found in jarvis_engine/bench.py by the full run's stress log)."""
import unittest
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class SourceWarnings(unittest.TestCase):
    def test_every_source_compiles_without_a_warning(self):
        found, checked = [], 0
        for folder in ("20_SRC", "30_SCRIPTS", "40_TESTS"):
            for p in sorted((ROOT / folder).rglob("*.py")):
                with warnings.catch_warnings(record=True) as w:
                    warnings.simplefilter("always")
                    compile(p.read_text(encoding="utf-8"), str(p), "exec")
                checked += 1
                found += ["%s:%s %s" % (p.relative_to(ROOT), x.lineno, x.message) for x in w]
        self.assertGreater(checked, 100)
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
