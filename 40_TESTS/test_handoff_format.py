"""D176: builder handoffs stay short and complete (10_DOCS/HANDOFF_TEMPLATE.md).

Checks every 50_HANDOFF/HANDOFF_<YYYYMMDD>_*.md dated START or later, by the date in its name and at its present size,
so one that grows later is caught too. Older handoffs are history and are left as they are."""
import datetime as dt
import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "20_SRC"))
from jarvis_gui import plainfields  # noqa: E402

START = "20261222"
MAX_LINES, MAX_BYTES = 80, 6000
HEADINGS = ("Outcome", "Changes", "How to test", "Proof", "One-way doors", "Needs CJ's decision", "Open")
LABELS = ("CONFIRMED", "UNVERIFIED", "HYPOTHESIS")
NAME = re.compile(r"HANDOFF_(\d{8})_[A-Za-z0-9._-]+\.md")
PLACEHOLDERS = ("abc1234", "def5678", "D000", "test_name", "one or two sentences", "path/of/file.py")
HOW = " (see 10_DOCS/HANDOFF_TEMPLATE.md)"


def sections(text):
    out, name = {}, None
    for line in text.split("\n"):
        if line.startswith("## "):
            name = line[3:].strip()
            out[name] = []
        elif name:
            out[name].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def problems(data):
    """What is wrong with one handoff (its bytes), as plain sentences."""
    data = data.replace(b"\r\n", b"\n")
    text = data.decode("utf-8")
    out = []
    lines = text.count("\n") + (not text.endswith("\n"))
    if lines > MAX_LINES or len(data) > MAX_BYTES:
        out.append("too long: %d lines and %d bytes, at most %d and %d; move evidence to 70_LOGS or the audit file"
                   % (lines, len(data), MAX_LINES, MAX_BYTES))
    have = sections(text)
    out += ["the part '## %s' is missing or empty" % h for h in HEADINGS if not have.get(h)]
    out += ["the part '## %s' is there twice" % h for h in HEADINGS if text.count("\n## %s\n" % h) > 1]
    rows = [[c.strip() for c in re.split(r"(?<!\\)\|", r.strip()[1:].removesuffix("|"))]
            for r in have.get("Proof", "").split("\n") if r.strip().startswith("|")][2:]
    if not rows:
        out.append("Proof has no table row")
    out += ["Proof row %d needs four cells: check, answer (Yes, No or Not known), label, evidence; write a pipe in a cell as \\|"
            % (i + 1) for i, r in enumerate(rows)
            if len(r) != 4 or r[1] not in ("Yes", "No", "Not known") or r[2] not in LABELS or not r[3]]
    if not re.match(r"(No|Yes)\b", have.get("One-way doors", "")):
        out.append("One-way doors must start with Yes or No")
    elif have["One-way doors"].startswith("Yes") and not re.search(r"\bD\d{2,}", have["One-way doors"]):
        out.append("a Yes under One-way doors names CJ's decision")
    need = have.get("Needs CJ's decision", "")
    if need and need.rstrip(".") != "None" and not plainfields.parse_handoff_needs(text)["items"]:
        out.append("write each question for CJ as a list line ('- ...'): the dashboard shows only those")
    out += ["the template's example '%s' is still in it" % p for p in PLACEHOLDERS
            if re.search(r"\b%s\b" % re.escape(p), text)]
    if re.search(r"(?m)^<!--", text):
        out.append("the template's note is still in it")
    return out


def finished_template():
    """The template as somebody would fill it in: the note gone and every example replaced."""
    text = (REPO / "10_DOCS" / "HANDOFF_TEMPLATE.md").read_text(encoding="utf-8")
    text = re.sub(r"(?s)<!--.*?-->\n", "", text)
    for p in PLACEHOLDERS:
        text = text.replace(p, "real")
    return text


class HandoffFormat(unittest.TestCase):
    def test_new_handoffs_keep_the_format(self):
        for path in sorted((REPO / "50_HANDOFF").glob("HANDOFF_*.md")):
            m = NAME.fullmatch(path.name)
            if m and m.group(1) < START:
                continue
            with self.subTest(path.name):
                self.assertTrue(m, "name it HANDOFF_<YYYYMMDD>_<topic>.md")
                dt.datetime.strptime(m.group(1), "%Y%m%d")
                self.assertEqual(problems(path.read_bytes()), [], HOW)

    def test_the_template_itself_passes_and_is_not_a_handoff(self):
        self.assertEqual(problems(finished_template().encode()), [])
        self.assertFalse(list((REPO / "50_HANDOFF").glob("*TEMPLATE*")), "the dashboard would show it as the newest handoff")

    def test_each_rule_is_checked(self):
        good = finished_template()
        for name, bad in {
                "too long": good + "x\n" * MAX_LINES,
                "bytes": good + "y" * MAX_BYTES,
                "Open": good.replace("## Open\n", "## Notes\n"),
                "missing or empty": good.replace("## Needs CJ's decision\nNone.", "## Needs CJ's decision\n"),
                "Proof has no table row": re.sub(r"(?m)^\| Each .*\n", "", good),
                "Proof row 1": good.replace("| CONFIRMED |", "| probably |"),
                "Yes or No": good.replace("## One-way doors\nNo.", "## One-way doors\nMaybe."),
                "names CJ's decision": re.sub(r"## One-way doors\n.*", "## One-way doors\nYes, it sends mail.", good),
                "as a list line": good.replace("## Needs CJ's decision\nNone.", "## Needs CJ's decision\nMay I push it?"),
                "there twice": good + "\n## Proof\nmore\n",
                "Proof row 2": good.replace("\n\n## One-way", "\n | x | maybe | CONFIRMED | y |\n\n## One-way"),
                "example 'abc1234'": good + "abc1234\n",
                "template's note": good + "<!-- note -->\n"}.items():
            with self.subTest(name):
                self.assertNotEqual(bad, good)
                self.assertTrue(any(name in p for p in problems(bad.encode())), problems(bad.encode()))

    def test_plausible_ones_are_not_refused(self):
        good = finished_template()
        for name, text in {"pipe": good.replace("| CONFIRMED |", "| CONFIRMED | `a \\| b`,"),
                           "a longer test name": good + "`test_name_needs_private_context`\n",
                           "no full stop": good.replace("decision\nNone.", "decision\nNone")}.items():
            with self.subTest(name):
                self.assertNotEqual(text, good)
                self.assertEqual(problems(text.encode()), [])

    def test_size_counts_the_same_with_windows_line_ends(self):
        text = finished_template()
        self.assertEqual(problems(text.replace("\n", "\r\n").encode()), problems(text.encode()))

    def test_the_dashboard_finds_the_question(self):
        ask = finished_template().replace("## Needs CJ's decision\nNone.", "## Needs CJ's decision\n- May I push it?")
        self.assertEqual(problems(ask.encode()), [])
        self.assertEqual(plainfields.parse_handoff_needs(ask)["items"], ["May I push it?"])
        self.assertEqual(plainfields.parse_handoff_needs(finished_template())["items"], [])


if __name__ == "__main__":
    unittest.main()
