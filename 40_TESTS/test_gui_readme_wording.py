"""K3: the GUI README must say what the guard really does about hard links (text check only)."""
import unittest
from pathlib import Path

README = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_gui" / "README.md"


class HardLinkWording(unittest.TestCase):
    def setUp(self):
        self.text = README.read_text(encoding="utf-8")

    def test_the_outdated_claim_is_gone(self):
        self.assertNotIn("cannot tell one from a normal file", self.text)

    def test_the_readme_states_the_refusal(self):
        self.assertIn("Containment: a file with more than one hard link is refused", self.text)


if __name__ == "__main__":
    unittest.main()
