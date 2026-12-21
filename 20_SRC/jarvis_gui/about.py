"""What each project is for (D26): one or two sentences, from the best source available.

Source priority:
1. An "ABOUT:" field in the project's RESUME.md (upper case, at the start of a line), written by
   the agents. Shown as the project's own words.
2. JARVIS-ENGINE's own 10_DOCS/PROJECT_ABOUT.json: drafts written by Claude Code from each repo's
   README and RESUME. An entry with "confirmed": false is tagged "draft" until CJ confirms it.
3. Nothing: "No description yet."
The drafts file belongs to this repo, not to a watched project. It is read through the same guard
as the documents (audit G2-1: no link at the code root, 10_DOCS or the file, containment, the
after-open handle check) and is size-capped, but 10_DOCS is not added to the viewer's allowlist:
this is a fixed internal read, never served. The guard is rooted at the engine's own resolved code
root, and that folder's name is never treated as an AITOOLS project name (A1-06: a release, staging
or scratch copy such as .staging-v1.0.0 must still show the descriptions). Text is never made up here.

D33 part 7: save() writes CJ's Confirm or Edit into that ONE file, and only when the dashboard runs
from the development checkout (the folder holding 10_DOCS is named JARVIS-ENGINE and has .git): a
deliberate, narrow exception to "never write T:" on CJ's instruction. A deployed release refuses
(Jarvis never writes its own code folder, D23). No link may be on the path; the write is atomic.
"""
import datetime as dt
import os
import stat
import json
import re
from pathlib import Path

from . import guard

NO_ABOUT = "No description yet."
CODE_ROOT = Path(__file__).resolve().parents[2]  # the checkout or release folder, any name
DRAFTS_PATH = CODE_ROOT / "10_DOCS" / "PROJECT_ABOUT.json"
MAX_DRAFTS_BYTES = 64 * 1024
MAX_ABOUT_CHARS = 400
SOURCE_RESUME = "resume"
SOURCE_DRAFT = "drafted"
SOURCE_NONE = "none"

_ABOUT = re.compile(r"^\**\s*ABOUT\s*\**\s*:\s*\**\s*(.*?)\s*\**\s*$")  # case-sensitive on purpose
_LABEL = re.compile(r"^\**\s*[A-Z][A-Z0-9 /&()'-]{2,}\s*\**\s*:")


def _cap(text):
    s = " ".join((text or "").split())
    if len(s) > MAX_ABOUT_CHARS:
        s = s[:MAX_ABOUT_CHARS].rsplit(" ", 1)[0] + " …"
    return s


def parse_about(resume_text):
    """The RESUME "ABOUT:" value (with its wrapped lines), or "" if there is none."""
    lines = (resume_text or "").lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    for i, line in enumerate(lines):
        m = _ABOUT.match(line)
        if not m:
            continue
        parts = [m.group(1)] if m.group(1).strip() else []
        for nxt in lines[i + 1:i + 8]:
            s = nxt.strip()
            if not s or s.startswith("#") or _LABEL.match(s):
                break
            parts.append(s.lstrip("-*+ ").strip())
        return _cap(" ".join(parts))
    return ""


def load_drafts(path=DRAFTS_PATH):
    """({project id: {"text", "source", "confirmed"}}, problem or ""). Never raises."""
    try:
        raw = guard.read_internal_bytes(path, MAX_DRAFTS_BYTES)
        obj = json.loads(raw.decode("utf-8-sig"))
    except guard.Missing:
        return {}, ""
    except guard.TooLarge:
        return {}, "the descriptions file is too big"
    except guard.Refused as ex:
        return {}, "the descriptions file was not read: %s" % ex.reason
    except (OSError, UnicodeDecodeError, ValueError) as ex:
        return {}, "the descriptions file could not be read (%s)" % type(ex).__name__
    projects = obj.get("projects") if isinstance(obj, dict) else None
    if not isinstance(projects, dict):
        return {}, "the descriptions file has no project list"
    out = {}
    for pid, e in projects.items():
        if (isinstance(pid, str) and isinstance(e, dict) and isinstance(e.get("text"), str) and e["text"].strip()
                and isinstance(e.get("source"), str) and isinstance(e.get("confirmed"), bool)):
            out[pid] = {"text": _cap(e["text"]), "source": e["source"][:200], "confirmed": e["confirmed"]}
    return out, ""


class AboutRefused(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def writable(path=DRAFTS_PATH):
    """May the dashboard write the drafts file? Only in the development checkout (see above)."""
    p = Path(path)
    repo = p.parent.parent
    if p.name != "PROJECT_ABOUT.json" or p.parent.name != "10_DOCS" or repo.name != "JARVIS-ENGINE":
        return False
    try:
        if not stat.S_ISDIR(os.lstat(repo / ".git").st_mode):
            return False
        cur = Path(p.anchor)
        for part in p.parts[1:]:
            cur = cur / part
            st = os.lstat(cur)
            if stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & 0x400:
                return False
        return stat.S_ISREG(st.st_mode)
    except OSError:
        return False


def save(pid, action, text=None, path=DRAFTS_PATH, actor="cj_gui"):
    """CJ confirms (action "confirm") or rewrites and confirms ("edit") one project's About line.
    Returns the new entry. Raises AboutRefused."""
    if not writable(path):
        raise AboutRefused("not_writable")
    if action not in ("confirm", "edit"):
        raise AboutRefused("bad_action")
    try:
        raw = guard.read_internal_bytes(path, MAX_DRAFTS_BYTES)
        obj = json.loads(raw.decode("utf-8-sig"))
    except (guard.Refused, guard.Missing, guard.TooLarge, OSError, UnicodeDecodeError, ValueError):
        raise AboutRefused("unreadable")
    projects = obj.get("projects") if isinstance(obj, dict) else None
    if not isinstance(projects, dict) or not isinstance(projects.get(pid), dict):
        raise AboutRefused("unknown_project")
    entry = projects[pid]
    if action == "edit":
        text = " ".join((text or "").split()) if isinstance(text, str) else ""
        if not (0 < len(text) <= MAX_ABOUT_CHARS and text.isprintable()):
            raise AboutRefused("bad_text")
        entry["text"] = text
        entry["source"] = "written by CJ in the dashboard"
    entry["confirmed"] = True
    entry["confirmed_by"] = actor
    entry["confirmed_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    data = (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    tmp = Path(path).with_name("PROJECT_ABOUT.json.tmp")
    if os.path.lexists(tmp):
        st = os.lstat(tmp)
        if stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & 0x400 or not stat.S_ISREG(st.st_mode):
            raise AboutRefused("not_writable")
        os.remove(tmp)
    with open(tmp, "xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    if not writable(path):  # checked again right before the replace
        os.remove(tmp)
        raise AboutRefused("not_writable")
    os.replace(tmp, path)
    return entry


def resolve(pid, resume_text, drafts):
    """{"text", "source", "draft", "origin"} for one project, by the priority above."""
    own = parse_about(resume_text)
    if own:
        return {"text": own, "source": SOURCE_RESUME, "draft": False, "origin": "from RESUME.md"}
    d = (drafts or {}).get(pid)
    if d:
        return {"text": d["text"], "source": SOURCE_DRAFT, "draft": not d["confirmed"], "origin": d["source"]}
    return {"text": NO_ABOUT, "source": SOURCE_NONE, "draft": False, "origin": ""}
