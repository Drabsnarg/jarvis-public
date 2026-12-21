"""D20 parser: the plain fields an agent writes in RESUME.md, and the handoff fallback.

Sources, in priority order, per project:
1. RESUME.md "DECISIONS (plain):" and "NEEDS FROM CJ:" (PLAIN SUMMARY is parsed by collect.py).
   Each list is the bullet lines after the label, until the next field or heading. A value on the
   label line itself is the first item. A present field with no items (or only "none") means the
   agent says there is nothing, so the handoff is not consulted.
2. For needs only, if RESUME has no such field: the CJ-questions section (one of the exact
   HANDOFF_HEADINGS) of the NEWEST handoff (D20 #3), labelled "from the handoff".
3. Nothing found: no items. Items are only ever copied from file text, never made up.
"""
import re

MAX_ITEMS = 20       # per project and list; the rest are counted in "more"
MAX_ITEM_CHARS = 400

DECISIONS_NAMES = ("DECISIONS (plain)",)
NEEDS_NAMES = ("NEEDS FROM CJ",)
FIELD_NAMES = ("PLAIN SUMMARY",) + DECISIONS_NAMES + NEEDS_NAMES
SOURCE_RESUME = "from RESUME.md"
SOURCE_HANDOFF = "from the handoff"

_UPPER_LABEL = re.compile(r"^\**\s*[A-Z][A-Z0-9 /&()'-]{2,}\s*\**\s*:")
_HEADING = re.compile(r"^\s{0,3}(#{1,6})\s")
_FENCE = re.compile(r"^\s*(```|~~~)")
_BULLET = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+(.*)$")
_NOTHING = re.compile(r"^(none|nothing|n/?a|-+|—)\.?$", re.IGNORECASE)
# The handoff headings that hold questions for CJ (CJ, 2026-10-18). Whole headings only: case,
# emphasis and a trailing colon are ignored, and a curly apostrophe (U+2019) counts as "'" (CJ,
# 2026-10-19); nothing else. Generic headings ("Known issues", "Questions", "Decisions made",
# "Recommendations") and suffix variants are never accepted.
HANDOFF_HEADINGS = (
    "Needs CJ decision", "Needs CJ decisions", "Needs CJ's decision", "Needs CJ's decisions",
    "Decisions for CJ", "Known issues / decisions for CJ",
    "Questions waiting for CJ", "Questions waiting for CJ (not blocking)",
)
_ATX = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")


def _heading_key(text):
    text = text.replace("\u2019", "'")  # "CJ\u2019s" reads as "CJ's" (O4)
    s = re.sub(r"\*\*|__|(?<!\w)[*_]|[*_](?!\w)", "", text).strip()
    s = re.sub(r"\s*:\s*$", "", s)
    return " ".join(s.split()).casefold()


_HANDOFF_KEYS = {_heading_key(h) for h in HANDOFF_HEADINGS}


def is_cj_heading(line):
    """True if `line` is a markdown heading whose whole text is one of HANDOFF_HEADINGS."""
    m = _ATX.match(line)
    return bool(m) and _heading_key(m.group(1)) in _HANDOFF_KEYS


def _label_rx(name):
    return re.compile(r"^[\s#>*_-]*\**\s*" + re.escape(name) + r"\s*\**\s*:\s*\**\s*(.*?)\s*\**\s*$",
                      re.IGNORECASE)


_LABELS = {n: _label_rx(n) for n in FIELD_NAMES}


def normalize(text):
    return (text or "").lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")


def clean(text):
    """Item text for display: markdown emphasis and code ticks removed, whitespace collapsed, capped."""
    s = re.sub(r"\*\*|__|`", "", text)
    s = " ".join(s.split())
    if len(s) > MAX_ITEM_CHARS:
        s = s[:MAX_ITEM_CHARS].rsplit(" ", 1)[0] + " …"
    return s


def _is_field_line(line):
    s = line.strip()
    return bool(_UPPER_LABEL.match(s)) or any(rx.match(line) for rx in _LABELS.values())


def _items(lines, start, stop_at_fields=True):
    """Bullet items from lines[start:] until a heading, a field label or unindented plain text."""
    items, base, fence = [], None, False
    for line in lines[start:]:
        if _FENCE.match(line):
            fence = not fence
            continue
        if fence:
            continue  # code blocks are not item text
        if not line.strip():
            continue
        if _HEADING.match(line) or (stop_at_fields and _is_field_line(line)):
            break
        m = _BULLET.match(line)
        if m:
            indent = len(m.group(1).expandtabs(4))
            if base is None or indent <= base:
                base = indent if base is None else base
                items.append(m.group(2))
            else:  # a sub-bullet belongs to the item above
                prev = items[-1].rstrip().rstrip("*_").rstrip()
                items[-1] += (" " if prev.endswith((":", ";", ",")) else "; ") + m.group(2)
            continue
        if line[:1].isspace() and items:
            items[-1] += " " + line.strip()  # wrapped line of the item above
            continue
        break  # unindented plain text ends the list
    return items


def _finish(raw_items):
    out = [clean(x) for x in raw_items]
    out = [x for x in out if x and not _NOTHING.match(x)]
    return {"items": out[:MAX_ITEMS], "total": len(out), "more": max(0, len(out) - MAX_ITEMS)}


def parse_list_field(text, names):
    """{"items", "total", "more"} for the first matching label, or None if no such field exists."""
    lines = normalize(text).split("\n")
    for name in names:
        rx = _label_rx(name)
        for i, line in enumerate(lines):
            m = rx.match(line)
            if m:
                raw = ([m.group(1)] if m.group(1).strip() else []) + _items(lines, i + 1)
                return _finish(raw)
    return None


def parse_handoff_needs(text):
    """Items of the handoff's first CJ-questions section (HANDOFF_HEADINGS), or None if it has none."""
    lines = normalize(text).split("\n")
    for i, line in enumerate(lines):
        if is_cj_heading(line):
            return _finish(_items(lines, i + 1, stop_at_fields=False))
    return None


def _tag(lst, source, doc):
    if lst is None:
        return None
    lst["source"], lst["doc"] = source, doc
    return lst


def project_fields(resume_text, read_handoff):
    """{"decisions": list or None, "needs": list or None}.

    resume_text: RESUME.md text or None. read_handoff: callable returning the newest handoff's text,
    or None when there is no handoff; only called when RESUME has no NEEDS FROM CJ field.
    """
    decisions = needs = None
    if resume_text is not None:
        decisions = _tag(parse_list_field(resume_text, DECISIONS_NAMES), SOURCE_RESUME, "resume")
        needs = _tag(parse_list_field(resume_text, NEEDS_NAMES), SOURCE_RESUME, "resume")
    if needs is None:
        text = read_handoff()
        if text is not None:
            needs = _tag(parse_handoff_needs(text), SOURCE_HANDOFF, "handoff")
    return {"decisions": decisions, "needs": needs}
