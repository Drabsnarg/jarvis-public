"""Read-only collectors: RESUME/handoff/audit parsing, git state, whose turn, alerts, host facts.

Nothing here opens a file for writing. Every git call goes through _git(), which sets
GIT_OPTIONAL_LOCKS=0 and allows only read subcommands. No fetch, pull or network.
Every project document (RESUME, README, handoff, audit, STATUS.json) is read through guard.py.
"""
import concurrent.futures
import ctypes
import datetime as dt
import hashlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import textwrap
import time
from pathlib import Path

from . import about, guard, plainfields

REQUIRED_LABEL = "AITOOLS"
MAX_FILE_BYTES = 512 * 1024
STALE_DAYS = 7
GIT_TIMEOUT_S = 20
NOT_FOUND = "not found"
EMPTY = "(empty)"
SHARED_ID = "00_SHARED"

_READ_SUBCOMMANDS = {"status", "rev-parse", "log", "for-each-ref", "rev-list", "cat-file"}
_REPARSE = guard.REPARSE


# ---------------------------------------------------------------- drive label

def volume_label(path):
    """Volume label of the drive holding `path`, or None if it cannot be read."""
    drive = os.path.splitdrive(str(path))[0]
    if not drive or not hasattr(ctypes, "windll"):
        return None
    buf = ctypes.create_unicode_buffer(261)
    fs = ctypes.create_unicode_buffer(261)
    k32 = ctypes.windll.kernel32
    old = k32.SetErrorMode(1)  # SEM_FAILCRITICALERRORS: no dialog for an empty drive
    try:
        ok = k32.GetVolumeInformationW(ctypes.c_wchar_p(drive + "\\"), buf, 261,
                                       None, None, None, fs, 261)
    finally:
        k32.SetErrorMode(old)
    return buf.value if ok else None


def label_check(root, label_reader=volume_label):
    drive = os.path.splitdrive(str(root))[0] or str(root)
    label = label_reader(root)
    return {"drive": drive, "label": label, "expected": REQUIRED_LABEL,
            "ok": label == REQUIRED_LABEL}


# ---------------------------------------------------------------- file reading

def read_text(path, limit=MAX_FILE_BYTES):
    """Read a small text file read-only: utf-8-sig, CRLF -> LF. Raises ValueError if over `limit`."""
    with open(path, "rb") as f:
        raw = f.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("file is larger than %d KB" % (limit // 1024))
    return raw.decode("utf-8-sig", errors="replace").replace("\r\n", "\n").replace("\r", "\n")


# ---------------------------------------------------------------- RESUME.md

RESUME_FIELDS = (
    ("updated", ("Updated",)),
    ("stage", ("STAGE",)),
    ("last_completed_step", ("LAST COMPLETED STEP",)),
    ("next_action", ("NEXT SINGLE ACTION AND OWNER", "NEXT SINGLE ACTION")),
    ("plain_summary", ("PLAIN SUMMARY",)),  # written by the agents in human words; shown first (D19)
)
_LABEL_LINE = re.compile(r"^[A-Z][A-Z0-9 /&()'-]{2,}:")
_MAX_FIELD_CHARS = 800


def _field_rx(name):
    return re.compile(r"^[\s#>*_-]*\**\s*" + re.escape(name) + r"\s*\**\s*:\s*\**\s*(.*?)\s*\**\s*$",
                      re.IGNORECASE)


def _continuation(lines, start):
    """Lines after an empty label, with their RELATIVE indentation kept (audit S2): the owner
    parser and the owner-history comparison need to tell top-level bullets from nested ones."""
    out = []
    for line in lines[start:start + 12]:
        s = line.strip()
        if not s or s.startswith("#") or _LABEL_LINE.match(s):
            break
        out.append(line.expandtabs(4).rstrip())
    return textwrap.dedent("\n".join(out))


def parse_resume(text):
    """Return {field: value}; a missing field is NOT_FOUND, a label with no value is EMPTY."""
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    result = {}
    for key, names in RESUME_FIELDS:
        value = NOT_FOUND
        for name in names:
            rx = _field_rx(name)
            for i, line in enumerate(lines):
                m = rx.match(line)
                if m:
                    value = m.group(1).strip() or _continuation(lines, i + 1) or EMPTY
                    break
            if value != NOT_FOUND:
                break
        if len(value) > _MAX_FIELD_CHARS:
            value = value[:_MAX_FIELD_CHARS] + " ..."
        result[key] = value
    return result


def updated_date(value):
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", value or "")
    if not m:
        return None
    try:
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


# ---------------------------------------------------------------- audit verdict

VERDICTS = ("NOT READY", "NEEDS CORRECTIONS", "READY WITH MINOR FIXES", "READY")
UNPARSED = "unparsed"
_VERDICT_HEAD = re.compile(r"^[\s#>*_-]*(?:\d+\.\s*)?\**\s*verdict\b\s*\**\s*[:\-\u2013\u2014]?\s*(.*)$",
                           re.IGNORECASE)
_VERDICT_WORD = re.compile(r"\b(NOT READY|NEEDS CORRECTIONS|READY WITH MINOR FIXES|READY)\b")


def parse_verdict(text):
    """Return (verdict, candidate_text) from the first "Verdict" line (or the line after it)."""
    lines = text.replace("\r\n", "\n").split("\n")
    for i, line in enumerate(lines):
        m = _VERDICT_HEAD.match(line)
        if not m:
            continue
        cand = m.group(1).strip()
        if not cand:
            for nxt in lines[i + 1:i + 6]:
                if nxt.strip():
                    cand = nxt.strip()
                    break
        cand = cand[:300]
        vm = _VERDICT_WORD.search(cand)
        return (vm.group(1) if vm else UNPARSED), (cand or None)
    return UNPARSED, None


# ---------------------------------------------------------------- whose turn

def derive_turn(handoff, audit):
    """handoff/audit: None or {"name", "time", "verdict"}. Returns (owner, reason)."""
    if not handoff and not audit:
        return "unknown", "No handoff and no audit yet."
    if handoff and (not audit or handoff["time"] > audit["time"]):
        return "Codex", "Handoff %s is newer than the newest audit; it waits for a Codex audit." % handoff["name"]
    if handoff and audit and handoff["time"] == audit["time"]:
        return "unknown", "Newest handoff and newest audit have the same time; order unknown."
    v = audit.get("verdict")
    if v == "READY":
        return "CJ", "Newest audit %s is READY; CJ decides the next step." % audit["name"]
    if v in ("NEEDS CORRECTIONS", "NOT READY", "READY WITH MINOR FIXES"):
        return "Claude Code", "Newest audit %s says %s; Claude Code fixes the findings." % (audit["name"], v)
    return "CJ", "Newest audit %s has no parseable verdict; CJ decides." % audit["name"]


_NAME_RX = r"(Claude Code|Claude|Codex|CJ)\b"
_OWNER_MARK = re.compile(r"\bowner\s*(?:is\s+|[:=\-–—]\s*)" + _NAME_RX, re.IGNORECASE)
_OWNER_MARK_ANY = re.compile(r"\bowner\s*(?:is\s+|[:=\-–—])", re.IGNORECASE)
_LEAD_NAME = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)?\**\s*" + _NAME_RX, re.IGNORECASE)
_CANON = {"claude code": "Claude Code", "claude": "Claude Code", "codex": "Codex", "cj": "CJ"}


_ITEM_START = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")


def _indent(line):
    return len(line) - len(line.lstrip(" "))


def _items(text):
    """[(indent, text)] for each item of a next-action value: a bullet line or an unindented line.

    An indented line that is not a bullet is a wrapped line of the item above and is joined to it.
    """
    items = []
    for line in text.expandtabs(4).split("\n"):
        if not line.strip():
            continue
        if items and _indent(line) > 0 and not _ITEM_START.match(line):
            items[-1] = (items[-1][0], items[-1][1] + " " + line.strip())
        else:
            items.append((_indent(line), line.strip()))
    return items


def top_level_items(text):
    """Item texts at the outermost level only (audit S2); nested sub-bullets are left out."""
    return [t for indent, t in _items(text or "") if indent == 0]


def owner_and_reason(next_action):
    """(owner, why). owner is None when RESUME's next action can't be read; why says why.

    Only TOP-LEVEL items count; a name in a nested sub-bullet is a subordinate task.
    1. An explicit "Owner: X" on a top-level item wins ("Codex audits it. Owner: CJ to dispatch." -> CJ).
    2. Otherwise the name that starts the value or its top-level bullets, if exactly one name
       does ("- CJ: answer the questions" -> CJ; "- CJ: ...", "- Codex: ..." -> None).
    """
    text = next_action or ""
    if text in (NOT_FOUND, EMPTY) or not text.strip():
        return None, "it has no next action"
    top = top_level_items(text)
    marked = {_CANON[m.group(1).lower()] for t in top for m in _OWNER_MARK.finditer(t)}
    if len(marked) == 1:
        return marked.pop(), ""
    if len(marked) > 1:
        return None, "its next action marks several owners (%s)" % ", ".join(sorted(marked))
    if any(_OWNER_MARK_ANY.search(t) for t in top):
        return None, "its next action marks an owner Jarvis does not know"
    names = set()
    for t in top:
        lm = _LEAD_NAME.match(t)
        if lm:
            names.add(_CANON[lm.group(1).lower()])
    if len(names) == 1:
        return names.pop(), ""
    if names:
        return None, "its next action names several top-level owners (%s)" % ", ".join(sorted(names))
    return None, "its next action names no owner Jarvis knows"


def parse_owner(next_action):
    """Owner named by RESUME's next action, or None if it can't be read (see owner_and_reason)."""
    return owner_and_reason(next_action)[0]


def decide_turn(handoff, audit, resume=None, status=None):
    """Whose turn (D20 #1 as revised for audit M4). Pure: every time is a commit epoch.

    handoff/audit: None or {"name", "time" (last content change), "sha" (that commit), "verdict"}.
    resume: None or {"owner": str or None, "time": int or None, "sha": str or None, "why": str},
    from committed text; time/sha are the commit that last changed the next-action field.
    status: None, or {"owner", "reason", "method"} when STATUS.json is fresh.
    Order:
    1. a fresh STATUS.json;
    2. RESUME's owner if its next action changed STRICTLY after the newest handoff and audit;
    3. equal time, same commit (CJ, 2026-10-18): RESUME's owner wins ONLY when its owner-change
       commit IS the newest handoff's last-change commit (one session snapshot). An audit tied at
       that time must be in that same commit too; an audit in another commit is a real tie;
    4. any other equal time (different commits, same %ct): the shared owner if they agree,
       otherwise "unknown" (Turn unclear). Equal %ct never implies the same commit;
    5. otherwise handoff/audit order.
    """
    if status:
        return dict(status, source="status")
    owner, reason = derive_turn(handoff, audit)
    turn = {"owner": owner, "reason": reason, "method": "from handoff/audit order", "source": "files"}
    if not resume:
        return turn
    if not resume.get("owner") or resume.get("time") is None:
        turn["method"] += "; RESUME.md's owner not used (%s)" % (resume.get("why") or "not readable")
        return turn
    times = [f["time"] for f in (handoff, audit) if f and f.get("time")]
    newest = max(times) if times else None
    r_owner, r_time = resume["owner"], resume["time"]
    if newest is None or r_time > newest:
        return {"owner": r_owner, "source": "resume",
                "reason": "RESUME.md's next action names %s and changed after the newest handoff and audit." % r_owner,
                "method": "from RESUME.md's next action (committed change at %d)" % r_time}
    if r_time == newest:
        r_sha = resume.get("sha")
        same_handoff = bool(r_sha and handoff and handoff.get("time") == r_time and handoff.get("sha") == r_sha)
        audit_tied = bool(audit and audit.get("time") == r_time)
        if same_handoff and (not audit_tied or audit.get("sha") == r_sha):
            return {"owner": r_owner, "source": "resume",
                    "reason": "RESUME.md's next action names %s and was changed in the same commit as the "
                              "newest handoff (one session snapshot)." % r_owner,
                    "method": "from RESUME.md's next action (same commit %s as the newest handoff%s)"
                              % (r_sha[:7], " and audit" if audit_tied else "")}
        if r_owner == owner:
            turn["method"] += "; RESUME.md's next action changed at the same second and agrees"
            return turn
        return {"owner": "unknown", "source": "tie",
                "reason": "RESUME.md's next action (%s) and the newest handoff/audit (%s) changed at the same "
                          "second and disagree." % (r_owner, owner),
                "method": "tie between RESUME.md and handoff/audit at %d" % r_time}
    turn["method"] += "; RESUME.md's next action is older"
    return turn


_OWNER_NAMES = {"CLAUDE_CODE": "Claude Code", "CODEX": "Codex", "CJ": "CJ", "NONE": "none", "UNKNOWN": "unknown"}
_STATUS_REQUIRED = ("schema", "project", "generated_at", "inputs", "turn")


def read_status_json(root, pid):
    """(obj, error). Missing file -> (None, None). Read through the containment guard."""
    last = None
    for _ in range(3):
        try:
            obj = json.loads(guard.read_text(root, pid, "70_LOGS", "STATUS.json"))
            if not isinstance(obj, dict):
                return None, "not a JSON object"
            missing = [k for k in _STATUS_REQUIRED if k not in obj]
            if missing:
                return None, "missing fields: " + ", ".join(missing)
            if not str(obj.get("schema", "")).startswith("aitools-status/1"):
                return None, "status format unknown (%s)" % obj.get("schema")
            return obj, None
        except guard.Missing:
            return None, None
        except guard.Refused as ex:
            return None, "refused: %s" % ex.reason
        except (FileNotFoundError, PermissionError) as ex:
            last = "%s: %s" % (type(ex).__name__, ex)
            time.sleep(0.1)
        except ValueError as ex:
            return None, "%s: %s" % (type(ex).__name__, ex)
    return None, last


def loop_card_fingerprint(project_dir):
    """aitools-fp/1 loop_card: RESUME.md + 50_HANDOFF/HANDOFF_*.md + 60_AUDIT/AUDIT_*.md (stat only)."""
    project_dir = Path(project_dir)
    rels = ["RESUME.md"]
    for folder, rx in (("50_HANDOFF", r"HANDOFF_.+\.md"), ("60_AUDIT", r"AUDIT_.+\.md")):
        d = project_dir / folder
        if d.is_dir():
            for e in os.scandir(d):
                if not e.is_dir(follow_symlinks=False) and re.fullmatch(rx, e.name):
                    rels.append(folder + "/" + e.name)
    lines = []
    for rel in rels:
        p = project_dir / rel
        if p.is_file():
            st = os.stat(p, follow_symlinks=False)
            lines.append((rel.encode("utf-8"), "%s\t%s\t%s" % (rel, st.st_size, st.st_mtime_ns)))
    lines.sort(key=lambda t: t[0])
    data = "".join(line + "\n" for _, line in lines).encode("utf-8")
    return {"files": len(lines), "digest": hashlib.sha256(data).hexdigest()}


def index_fingerprint(project_dir):
    try:
        st = os.stat(Path(project_dir) / ".git" / "index")
    except OSError:
        return None
    return "%d:%d" % (st.st_size, st.st_mtime_ns)


def status_freshness(obj, project_dir, head, head_ref):
    """Compare STATUS.json inputs with cheap fresh values. The worktree digest is not checked."""
    inputs = obj.get("inputs") or {}
    reasons = []
    if inputs.get("head") != head:
        reasons.append("new commit(s)")
    if inputs.get("head_ref") != head_ref:
        reasons.append("branch changed or HEAD detached")
    if inputs.get("index") != index_fingerprint(project_dir):
        reasons.append("staging area changed")
    if inputs.get("loop_card") != loop_card_fingerprint(project_dir):
        reasons.append("RESUME/handoff/audit changed")
    return reasons


# ---------------------------------------------------------------- git (read-only)

class GitError(Exception):
    pass


def git_env():
    env = os.environ.copy()
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


def _git(project_dir, *args, input_bytes=None, binary=False):
    if not args or args[0] not in _READ_SUBCOMMANDS:
        raise GitError("refused non-read git command: %r" % (args[:1],))
    cmd = ["git", "-c", "core.fsmonitor=false", "-c", "core.quotepath=false",
           "-c", "i18n.logOutputEncoding=utf-8", "-C", str(project_dir)] + list(args)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        cp = subprocess.run(cmd, capture_output=True, timeout=GIT_TIMEOUT_S, env=git_env(),
                            input=input_bytes, stdin=subprocess.DEVNULL if input_bytes is None else None,
                            creationflags=flags)
    except FileNotFoundError:
        raise GitError("git is not installed or not on PATH")
    except subprocess.TimeoutExpired:
        raise GitError("git %s timed out after %d s" % (args[0], GIT_TIMEOUT_S))
    if cp.returncode != 0:
        err = cp.stderr.decode("utf-8", errors="replace").strip().splitlines()
        raise GitError("git %s failed: %s" % (args[0], err[-1] if err else "exit %d" % cp.returncode))
    return cp.stdout if binary else cp.stdout.decode("utf-8", errors="replace")


def git_state(project_dir):
    """Branch, head, uncommitted count, upstream, ahead/behind (as of the last fetch)."""
    out = _git(project_dir, "status", "--porcelain=v2", "--branch")
    info = {"branch": None, "head": None, "head_ref": None, "upstream": None, "dirty_count": 0,
            "ahead": None, "behind": None}
    for line in out.splitlines():
        if line.startswith("# branch.oid "):
            oid = line[len("# branch.oid "):].strip()
            info["head"] = None if oid == "(initial)" else oid
        elif line.startswith("# branch.head "):
            b = line[len("# branch.head "):].strip()
            info["branch"] = None if b == "(detached)" else b
            info["head_ref"] = None if b == "(detached)" else "refs/heads/" + b
        elif line.startswith("# branch.upstream "):
            info["upstream"] = line[len("# branch.upstream "):].strip()
        elif line and not line.startswith("#"):
            info["dirty_count"] += 1
    if info["upstream"] and info["head"]:
        try:
            left, right = _git(project_dir, "rev-list", "--left-right", "--count",
                               "HEAD...%s" % info["upstream"]).split()
            info["ahead"], info["behind"] = int(left), int(right)
        except (GitError, ValueError):
            pass  # upstream ref missing locally: counts stay unknown
    return info


def has_remote(project_dir):
    """True/False from .git/config (a plain read), None if it cannot be read."""
    cfg = Path(project_dir) / ".git" / "config"
    try:
        return re.search(r'^\s*\[remote\s+"', read_text(cfg, 256 * 1024), re.M) is not None
    except (OSError, ValueError):
        return None


def github_remote(project_dir):
    """True if a remote URL in .git/config points at github.com, None if it cannot be read."""
    cfg = Path(project_dir) / ".git" / "config"
    try:
        text = read_text(cfg, 256 * 1024)
    except (OSError, ValueError):
        return None
    return re.search(r"^\s*url\s*=.*github\.com[:/]", text, re.M | re.I) is not None


def git_commits(project_dir, n=10):
    out = _git(project_dir, "log", "-%d" % n, "--format=%H%x1f%h%x1f%ct%x1f%an%x1f%s")
    commits = []
    for line in out.splitlines():
        parts = line.split("\x1f")
        if len(parts) == 5:
            commits.append({"sha": parts[0], "short": parts[1], "time": int(parts[2]),
                            "author": parts[3], "subject": parts[4]})
    return commits


def git_add_info(project_dir, folders=("50_HANDOFF", "60_AUDIT")):
    """{relpath: (committer epoch, sha) of the newest commit that added it}."""
    out = _git(project_dir, "log", "--diff-filter=A", "--format=%x1e%H%x1f%ct", "--name-only", "--", *folders)
    info = {}
    for block in out.split("\x1e")[1:]:
        lines = [l.strip() for l in block.strip().splitlines() if l.strip()]
        if not lines or "\x1f" not in lines[0]:
            continue
        sha, ct = lines[0].split("\x1f", 1)
        for rel in lines[1:]:
            info.setdefault(rel, (int(ct), sha))
    return info


def git_add_times(project_dir, folders=("50_HANDOFF", "60_AUDIT")):
    """{relpath: committer epoch of the newest commit that added it}."""
    return {rel: t for rel, (t, _) in git_add_info(project_dir, folders).items()}


HISTORY_MAX = 30


def git_history(project_dir, n=HISTORY_MAX):
    """The last n commits with the files each one touched: [{"sha", "time", "subject", "files"}]."""
    out = _git(project_dir, "log", "-%d" % n, "--format=%x1e%H%x1f%ct%x1f%s", "--name-only")
    commits = []
    for block in out.split("\x1e")[1:]:
        lines = block.strip("\n").split("\n")
        head = lines[0].split("\x1f")
        if len(head) != 3:
            continue
        commits.append({"sha": head[0], "time": int(head[1]), "subject": head[2],
                        "files": [l.strip() for l in lines[1:] if l.strip()]})
    return commits


def git_last_change(project_dir, rel):
    """(sha, committer epoch) of the last commit that changed `rel`, or (None, None) if never committed."""
    out = _git(project_dir, "log", "-1", "--format=%H%x1f%ct", "--", rel).strip()
    if "\x1f" not in out:
        return None, None
    sha, ct = out.split("\x1f", 1)
    return sha, int(ct)


def git_change_time(project_dir, rel):
    """Committer epoch of the last commit that changed `rel`, or None if it was never committed."""
    return git_last_change(project_dir, rel)[1]


def _normal_text(text):
    return text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")


def committed_text(project_dir, rev, rel):
    """Text of `rel` as committed in `rev` (git cat-file, read-only): utf-8, CRLF -> LF.

    Raises GitError if it is not in that commit, ValueError if it is over MAX_FILE_BYTES.
    """
    text = _git(project_dir, "cat-file", "blob", "%s:%s" % (rev, rel))
    if len(text) > MAX_FILE_BYTES:
        raise ValueError("%s at %s is larger than %d KB" % (rel, rev[:7], MAX_FILE_BYTES // 1024))
    return _normal_text(text)


def copy_state(project_dir, rel, text):
    """How the working file `text` compares with HEAD: "same", "differs", "uncommitted" or "unknown"."""
    try:
        committed = committed_text(project_dir, "HEAD", rel)
    except GitError:
        try:
            _git(project_dir, "rev-parse", "--git-dir")
        except GitError:
            return "unknown"  # not a readable repository
        return "uncommitted"  # no commit yet, or this path is not in HEAD
    except ValueError:
        return "unknown"
    return "same" if committed == _normal_text(text) else "differs"


RESUME_HISTORY_MAX = 50


def _committed_next_action(project_dir, sha):
    return parse_resume(committed_text(project_dir, sha, "RESUME.md"))["next_action"]


def _resume_history_actions(project_dir, commits):
    """Read bounded immutable blobs in two Git processes, preserving per-revision errors.

    Check object sizes before requesting bodies. No working-tree values are cached,
    and an unreadable older revision matters only if the owner comparison reaches it.
    """
    shas = [sha for sha, _ in commits]
    if not shas or len(shas) > RESUME_HISTORY_MAX or any(not re.fullmatch(r'[0-9a-f]{40,64}', sha) for sha in shas):
        raise GitError('Invalid bounded RESUME history')
    queries = ''.join(sha + ':RESUME.md\n' for sha in shas).encode('ascii')
    metadata = _git(project_dir, 'cat-file', '--batch-check', input_bytes=queries).splitlines()
    if len(metadata) != len(shas):raise GitError('Incomplete RESUME object metadata')
    actions, objects = {}, []
    for sha, line in zip(shas, metadata):
        fields = line.split()
        if len(fields) != 3 or fields[1] != 'blob' or not re.fullmatch(r'[0-9a-f]{40,64}', fields[0]) or not fields[2].isdigit():
            actions[sha] = GitError('RESUME.md history object is missing or not a blob')
        elif int(fields[2]) > MAX_FILE_BYTES * 4:
            actions[sha] = ValueError('RESUME.md history object exceeds the file limit')
        else:
            objects.append((sha, fields[0], int(fields[2])))
    # At most 16 MiB of bounded UTF-8 bodies per read; retain the
    # existing decoded-character limit used by committed_text, including Unicode.
    chunks, chunk, chunk_bytes = [], [], 0
    for item in objects:
        if chunk and chunk_bytes + item[2] > 16 * 1024 * 1024:
            chunks.append(chunk)
            chunk, chunk_bytes = [], 0
        chunk.append(item)
        chunk_bytes += item[2]
    if chunk:chunks.append(chunk)
    for chunk in chunks:
        raw = _git(project_dir, 'cat-file', '--batch',
                   input_bytes=''.join(oid + '\n' for _, oid, _ in chunk).encode('ascii'), binary=True)
        offset = 0
        for sha, oid, size in chunk:
            end = raw.find(b'\n', offset, offset + 160)
            expected = ('%s blob %d' % (oid, size)).encode('ascii')
            if end < 0 or raw[offset:end] != expected or raw[end + 1 + size:end + 2 + size] != b'\n':
                raise GitError('Invalid RESUME blob framing')
            text = raw[end + 1:end + 1 + size].decode('utf-8', errors='replace')
            actions[sha] = (ValueError('RESUME.md history object exceeds the file limit')
                            if len(text) > MAX_FILE_BYTES else parse_resume(_normal_text(text))['next_action'])
            offset = end + 2 + size
        if offset != len(raw):raise GitError('Unexpected RESUME blob data')
    return actions


def _shape(value):
    """The next-action value as [(nesting level, words)] (audit S2).

    Re-wrapping or re-spacing an item is not a change; moving an item to another nesting level
    (top-level <-> nested) is. The level is the rank of the item's indent among the indents used,
    so 2-space and 4-space sub-bullets are the same level.
    """
    items = _items(value)
    levels = sorted({indent for indent, _ in items})
    return [(levels.index(indent), t.split()) for indent, t in items]


def _same_value(a, b):
    return _shape(a) == _shape(b)


def resume_owner_claim(project_dir, max_commits=RESUME_HISTORY_MAX):
    """{"owner", "time", "sha", "why"} from COMMITTED RESUME.md only (uncommitted edits never count).

    time/sha = committer epoch and SHA of the last commit that changed the parsed next-action/owner
    field. Found by comparing that field commit by commit, newest first, so an edit elsewhere in
    RESUME.md does not count (and never moves time/sha forward), and bullet-form owners under an
    empty label are seen too.
    """
    def none(why):
        return {"owner": None, "time": None, "sha": None, "why": why}

    out = _git(project_dir, "log", "-%d" % (max_commits + 1), "--format=%H%x1f%ct", "--", "RESUME.md")
    commits = [(sha, int(ct)) for sha, ct in (l.split("\x1f") for l in out.splitlines() if "\x1f" in l)]
    if not commits:
        return none("RESUME.md is not committed")
    try:
        try:
            actions = _resume_history_actions(project_dir, commits[:max_commits])
        except GitError:
            # Corruption/unsupported batch output must retain the original lazy
            # decision: an unreadable older blob cannot invalidate a newer known boundary.
            actions = None
        def action(sha):
            if actions is None:return _committed_next_action(project_dir, sha)
            value = actions[sha]
            if isinstance(value, Exception):raise value
            return value
        current = action(commits[0][0])
        owner, why = owner_and_reason(current)
        if not owner:
            return none(why)
        changed_sha, changed = commits[0]
        for sha, ct in commits[1:max_commits]:
            if not _same_value(action(sha), current):
                return {"owner": owner, "time": changed, "sha": changed_sha, "why": ""}
            changed_sha, changed = sha, ct
    except (GitError, ValueError) as ex:
        return none("history not readable: %s" % ex)
    if len(commits) > max_commits:
        return none("next action unchanged in the last %d commits; when it changed is not known" % max_commits)
    return {"owner": owner, "time": changed, "sha": changed_sha, "why": ""}


# ---------------------------------------------------------------- loop files

def newest_loop_file(root, pid, folder, add_times):
    """Newest .md in a permitted folder, by add-commit time (file time if uncommitted).

    Raises guard.Refused if the project or the folder is a link.
    """
    files = guard.list_md(root, pid, folder)
    best = None
    for name, mtime, size in files:
        rel = folder + "/" + name
        committed = rel in add_times
        t = add_times[rel] if committed else mtime
        cand = {"name": name, "folder": folder, "time": t, "committed": committed, "bytes": size}
        if best is None or (cand["time"], name) > (best["time"], best["name"]):
            best = cand
    if best:
        best["count"] = len(files)
        best["date"] = dt.datetime.fromtimestamp(best["time"]).isoformat(timespec="seconds")
    return best


def loop_docs(root, pid, folder, add_info):
    """Every handoff or audit the containment guard lists, newest first:
    [{"name", "time", "sha", "committed", "bytes"}]. Raises guard.Refused for a linked folder."""
    docs = []
    for name, mtime, size in guard.list_md(root, pid, folder):
        t, sha = add_info.get(folder + "/" + name, (None, None))
        docs.append({"name": name, "time": t if t is not None else mtime, "sha": sha,
                     "committed": t is not None, "bytes": size})
    docs.sort(key=lambda d: (d["time"], d["name"]), reverse=True)
    return docs


# ---------------------------------------------------------------- alerts

def compute_alerts(p, today=None):
    """p: a collected project dict. Returns [{level, kind, text, fix}], red first."""
    today = today or dt.date.today()
    alerts = []
    name = p["id"]
    if p.get("error"):
        alerts.append({"level": "red", "kind": "error", "text": "Could not read %s: %s." % (name, p["error"]),
                       "fix": "Check that the folder and its .git are readable, then refresh."})
    if p.get("refused"):
        alerts.append({"level": "amber", "kind": "doc_refused", "count": len(p["refused"]),
                       "text": "Skipped in %s: %s." % (name, "; ".join(p["refused"])),
                       "fix": "Make RESUME.md, README.md, 50_HANDOFF and 60_AUDIT real files and folders "
                              "(not links), each file under %d KB." % (guard.MAX_FILE_BYTES // 1024)})
    audit = p.get("audit")
    bad = bool(audit and audit.get("verdict") in ("NEEDS CORRECTIONS", "NOT READY"))
    masked = (audit or {}).get("batch_worst") if audit and not bad else None
    if bad or (masked and masked.get("verdict") in ("NEEDS CORRECTIONS", "NOT READY")):
        extra = ""
        h = p.get("handoff")
        if h and h["time"] > audit["time"]:
            extra = " A newer handoff (%s) may address it; it still needs a re-audit." % h["name"]
        if bad:
            text, which = "Newest audit %s says %s.%s" % (audit["name"], audit["verdict"], extra), audit["name"]
        else:  # 4(b), v1.1.20 s4: a READY audit committed minutes later must not mask a same-day bad one
            text = "Audit %s, from the same day as the newest (%s), says %s.%s" % (
                masked["name"], audit["name"], masked["verdict"], extra)
            which = masked["name"]
        alerts.append({"level": "red", "kind": "audit_problems", "audit_name": which, "text": text,
                       "fix": "Claude Code fixes the findings and writes a handoff; then Codex re-audits."})
    git = p.get("git") or {}
    if git.get("dirty_count"):
        alerts.append({"level": "amber", "kind": "dirty", "count": git["dirty_count"],
                       "text": "%d uncommitted file(s) in %s." % (git["dirty_count"], name),
                       "fix": "Commit (or deliberately discard) the changes in that project."})
    if git.get("ahead"):
        alerts.append({"level": "amber", "kind": "unpushed", "count": git["ahead"],
                       "text": "%d commit(s) not pushed to %s (as of the last fetch)." % (git["ahead"], git.get("upstream")),
                       "fix": "Run git push in that project."})
    if p.get("has_remote") is False:
        alerts.append({"level": "amber", "kind": "no_remote", "text": "%s has no git remote, so it has no offsite copy." % name,
                       "fix": "Add a GitHub remote and push."})
    upd = updated_date((p.get("resume") or {}).get("updated"))
    if upd and (today - upd).days > STALE_DAYS:
        alerts.append({"level": "amber", "kind": "notes_old", "days": (today - upd).days,
                       "text": "RESUME.md was last updated %s (%d days ago)." % (upd.isoformat(), (today - upd).days),
                       "fix": "Update RESUME.md at the end of the next session in that project."})
    alerts.sort(key=lambda a: 0 if a["level"] == "red" else 1)
    return alerts


def status_color(alerts):
    levels = {a["level"] for a in alerts}
    return "red" if "red" in levels else "amber" if "amber" in levels else "green"


# ---------------------------------------------------------------- projects

def discover_projects(root):
    """Direct real subfolders of root that contain .git, sorted by name. Built server-side only.

    A symlink or junction is never a project. is_dir(follow_symlinks=False) is True for a
    junction, so the reparse attribute is checked explicitly.
    """
    root = Path(root)
    out = []
    for e in sorted(os.scandir(root), key=lambda e: e.name.lower()):
        if e.name.casefold()=='999_pcarchive':continue
        try:
            st = e.stat(follow_symlinks=False)
        except OSError:
            continue
        if stat.S_ISDIR(st.st_mode) and not guard.is_link(st) and os.path.exists(os.path.join(e.path, ".git")):
            out.append(e.name)
    return out


def _refuse(p, what, ex):
    p["refused"].append("%s (%s)" % (what, ex.reason))
    p["errors"].append("%s refused: %s" % (what, ex.reason))


_STAMP = re.compile(r"^AUDIT[_-](\d{8})", re.IGNORECASE)
_BAD_VERDICTS = ("NOT READY", "NEEDS CORRECTIONS")  # worst first


def audit_batch(newest_name, names):
    """The OTHER audit filenames sharing the newest audit's date stamp (one day's audit batch,
    several scopes, e.g. AUDIT_20261115_s3 / _d106 / _r4)."""
    m = _STAMP.match(newest_name or "")
    if not m:
        return []
    return [n for n in names if n != newest_name
            and (x := _STAMP.match(n)) is not None and x.group(1) == m.group(1)]


def _batch_worst(root, pid, pdir, p):
    """4(b), v1.1.20 s4: the worst bad verdict among the newest audit's same-day siblings, or None.
    Three audits of different scopes can land the same day; whichever is committed last must not
    mask the others, or the header's "N need fixing" count silently drops."""
    docs = {d["name"]: d for d in (p.get("docs") or {}).get("audit") or []}
    worst = None
    # r6 (s4 LOW / P9-F1): every same-day sibling is scanned; a cap of 8 masked a ninth sibling's
    # bad verdict behind a newer READY audit.
    for name in audit_batch(p["audit"]["name"], sorted(docs)):
        d = docs[name]
        try:
            if d.get("committed") and d.get("sha"):
                text = committed_text(pdir, d["sha"], "60_AUDIT/" + name)
            else:
                text = guard.read_text(root, pid, "60_AUDIT", name)
        except (guard.Refused, GitError, ValueError, OSError):
            continue  # an unreadable sibling never breaks the project row
        v = parse_verdict(text)[0]
        if v in _BAD_VERDICTS and (worst is None or _BAD_VERDICTS.index(v) < _BAD_VERDICTS.index(worst["verdict"])):
            worst = {"name": name, "verdict": v}
    return worst


def _audit_verdict(root, pid, pdir, p):
    """Verdict fields of the newest audit (audit S1).

    A committed audit's verdict comes from its committed blob (the commit that last changed it),
    the same snapshot policy as RESUME, so an uncommitted verdict edit never changes whose turn it
    is; it only raises the uncommitted-changes alert. A never-committed audit keeps the labelled
    file-time policy and is read from the file. The working file is still read through the guard
    first, so a linked or oversized file is refused exactly as before.
    """
    a = p["audit"]
    rel = "60_AUDIT/" + a["name"]
    out = {"verdict": UNPARSED, "verdict_text": None, "verdict_from": None, "working_differs": None}
    try:
        working = guard.read_text(root, pid, "60_AUDIT", a["name"])
    except guard.Refused as ex:
        _refuse(p, rel, ex)
        return out
    except OSError as ex:
        p["errors"].append("audit unreadable: %s" % ex)
        return out
    if not (a.get("committed") and a.get("sha")):
        out["verdict"], out["verdict_text"] = parse_verdict(working)
        out["verdict_from"] = "file (not committed)"
        return out
    try:
        committed = committed_text(pdir, a["sha"], rel)
    except (GitError, ValueError) as ex:
        p["errors"].append("committed audit unreadable: %s" % ex)
        return out
    out["verdict"], out["verdict_text"] = parse_verdict(committed)
    out["verdict_from"] = "committed (%s)" % a["sha"][:7]
    out["working_differs"] = committed != working
    return out


def collect_project(root, pid, today=None, drafts=None):
    pdir = Path(root) / pid
    p = {"id": pid, "kind": "shared" if pid == SHARED_ID else "workspace", "error": None, "path": str(pdir),
         "errors": [], "refused": [], "resume": None, "resume_present": False, "handoff": None,
         "audit": None, "turn": None, "git": None, "has_remote": None, "github_remote": None,
         "commits": [], "fields": {"decisions": None, "needs": None}, "fields_ok": False,
         "docs": {"handoff": [], "audit": []}, "history": []}
    try:
        guard.project_dir(root, pid)  # discovery already skipped links; re-checked here
        p["resume"] = {k: NOT_FOUND for k, _ in RESUME_FIELDS}
        resume_text, fields_ok = None, True
        try:
            resume_text = guard.read_text(root, pid, "", "RESUME.md")
            p["resume"] = parse_resume(resume_text)
            p["resume_present"] = True
        except guard.Missing:
            pass
        except guard.Refused as ex:
            fields_ok = False
            _refuse(p, "RESUME.md", ex)
        except OSError as ex:
            fields_ok = False
            p["errors"].append("RESUME.md unreadable: %s" % ex)
        try:
            guard.doc_path(root, pid, "", "README.md")
            p["readme_present"] = True
        except guard.Missing:
            p["readme_present"] = False
        except guard.Refused as ex:
            p["readme_present"] = False
            _refuse(p, "README.md", ex)

        try:
            add_info = git_add_info(pdir)
        except GitError as ex:
            add_info = {}
            p["errors"].append(str(ex))
        add_times = {rel: t for rel, (t, _) in add_info.items()}
        for key, folder in (("handoff", "50_HANDOFF"), ("audit", "60_AUDIT")):
            try:
                p[key] = newest_loop_file(root, pid, folder, add_times)
                p["docs"][key] = loop_docs(root, pid, folder, add_info)
            except guard.Refused as ex:
                _refuse(p, folder, ex)
            f = p[key]
            if f:
                f["sha"] = None
            if f and f["committed"]:  # compare by the last commit that changed it (audit M4)
                f["added"] = f["time"]
                try:
                    sha, ct = git_last_change(pdir, folder + "/" + f["name"])
                    f["sha"], f["time"] = sha, ct or f["time"]
                except GitError as ex:
                    p["errors"].append(str(ex))
                f["date"] = dt.datetime.fromtimestamp(f["time"]).isoformat(timespec="seconds")
        if p["audit"]:
            p["audit"].update(_audit_verdict(root, pid, pdir, p))
            p["audit"]["batch_worst"] = _batch_worst(root, pid, pdir, p)

        def read_newest_handoff():  # D20 fallback source; only read when RESUME has no needs field
            nonlocal fields_ok
            if not p["handoff"]:
                return None
            try:
                return guard.read_text(root, pid, "50_HANDOFF", p["handoff"]["name"])
            except guard.Refused as ex:
                _refuse(p, "50_HANDOFF/" + p["handoff"]["name"], ex)
            except OSError as ex:
                p["errors"].append("handoff unreadable: %s" % ex)
            fields_ok = False
            return None

        p["about"] = about.resolve(pid, resume_text, drafts)
        p["fields"] = plainfields.project_fields(resume_text, read_newest_handoff)
        if any(r.startswith("50_HANDOFF") for r in p["refused"]):
            fields_ok = False  # a linked handoff folder may hide items
        p["fields_ok"] = fields_ok

        try:
            p["git"] = git_state(pdir)
        except GitError as ex:
            p["errors"].append(str(ex))
        try:
            p["commits"] = git_commits(pdir)
        except GitError as ex:
            p["errors"].append(str(ex))
        try:
            p["history"] = git_history(pdir)
        except GitError as ex:
            p["errors"].append(str(ex))
        p["has_remote"] = has_remote(pdir)
        p["github_remote"] = github_remote(pdir)

        status, status_note = None, ""
        status_obj, status_err = read_status_json(root, pid)
        if status_obj is not None:
            g = p["git"] or {}
            stale = status_freshness(status_obj, pdir, g.get("head"), g.get("head_ref"))
            turn = status_obj.get("turn") or {}
            if not stale:
                status = {"owner": _OWNER_NAMES.get(turn.get("owner"), str(turn.get("owner"))),
                          "reason": turn.get("reason") or "(no reason given)",
                          "method": "STATUS.json (generated %s; fresh for HEAD, index and loop files; worktree not checked)"
                                    % status_obj.get("generated_at")}
            else:
                status_note = "STATUS.json is stale (%s)" % ", ".join(stale)
        elif status_err:
            status_note = "STATUS.json unreadable (%s)" % status_err
        resume_claim = None
        if p["resume_present"]:
            try:
                resume_claim = resume_owner_claim(pdir)
            except GitError as ex:
                resume_claim = {"owner": None, "time": None, "why": str(ex)}
        elif any(r.startswith("RESUME.md") for r in p["refused"]):
            resume_claim = {"owner": None, "time": None, "why": "RESUME.md was refused"}
        p["resume_owner"] = resume_claim
        p["turn"] = decide_turn(p["handoff"], p["audit"], resume_claim, status)
        if status_note:
            p["turn"]["method"] += "; " + status_note
        if not p["git"] and not p["commits"]:
            p["error"] = "; ".join(p["errors"]) or "git state unavailable"
    except Exception as ex:  # one project must never break the others
        p["error"] = "%s: %s" % (type(ex).__name__, ex)
    if not p.get("about"):
        p["about"] = about.resolve(pid, None, drafts)
    p["alerts"] = compute_alerts(p, today)
    p["color"] = status_color(p["alerts"])
    return p


# ---------------------------------------------------------------- host

def _disk(path):
    try:
        u = shutil.disk_usage(path)
        return {"path": path, "free": u.free, "total": u.total}
    except OSError as ex:
        return {"path": path, "error": str(ex)}


def host_info(root, label, started_at):
    drive = os.path.splitdrive(str(root))[0]
    disks = [_disk("C:\\")]
    if drive and drive.upper() != "C:" and label["ok"]:
        disks.append(_disk(drive + "\\"))
    elif drive and drive.upper() != "C:":
        disks.append({"path": drive + "\\", "error": "not read (label check failed)"})
    return {"computer": os.environ.get("COMPUTERNAME") or platform.node(),
            "python": platform.python_version(), "python_exe": sys.executable,
            "disks": disks, "label": label, "started_at": started_at,
            "root": str(root)}


EMPTY_STATES = [
    {"id": "services", "title": "Supervised services", "text": "see the Network view (top right)"},
    {"id": "model_calls", "title": "Model calls", "text": "none yet (built, and switched off until you turn them on)"},
]


def build_snapshot(root, started_at, label_reader=volume_label, today=None, workers=8,
                   about_path=about.DRAFTS_PATH):
    label = label_check(root, label_reader)
    snap = {"generated_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "generated_epoch": time.time(), "root": str(root), "label": label,
            "host": host_info(root, label, started_at), "empty_states": EMPTY_STATES,
            "projects": [], "error": None, "about_note": ""}
    if not label["ok"]:
        snap["error"] = ("Drive %s has label %r, expected exactly %r. Nothing under %s was read."
                         % (label["drive"], label["label"], REQUIRED_LABEL, root))
        snap["overall"] = "red"
        return snap
    try:
        ids = discover_projects(root)
    except OSError as ex:
        snap["error"] = "Cannot list %s: %s" % (root, ex)
        snap["overall"] = "red"
        return snap
    drafts, snap["about_note"] = about.load_drafts(about_path)
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        snap["projects"] = list(ex.map(lambda pid: collect_project(root, pid, today, drafts), ids))
    colors = {p["color"] for p in snap["projects"]}
    snap["overall"] = "red" if "red" in colors else "amber" if "amber" in colors else "green"
    return snap
