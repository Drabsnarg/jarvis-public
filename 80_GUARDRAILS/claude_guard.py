"""Claude Code PreToolUse hook (NOT enabled until CJ says so; see 80_GUARDRAILS/README.md).

Refuses (exit 2, reason on stderr): git reset --hard; a forced push; moving or deleting a tag; and a Write / Edit outside
this project's numbered folders, or outside T:\\010_AITOOLS. Everything else passes. It catches slips, not someone trying to get around it: a shell
command that writes a file is not checked. Unreadable hook input passes, so a Claude Code change cannot brick a session."""
import json
import os
import re
import shlex
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT_FILES = {"resume.md", "readme.md", "claude.md", "agents.md", "requirements.txt", ".gitignore", ".gitattributes", ".env.example"}
GIT_VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
SHELLS = {"bash", "sh", "powershell", "pwsh", "cmd"}


def commands(text):
    """The command's simple commands as word lists. Text inside quotes stays one word, so a commit message that merely
    mentions a command is not mistaken for one; here-document bodies and PowerShell here-strings are left out."""
    text = re.sub(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?\n[ \t]*\2[ \t]*(?=\n|\)|$)", r"\3\n", text, flags=re.S)
    text = re.sub(r"@(['\"])\r?\n.*?\r?\n\1@", "x", text, flags=re.S)
    out = []
    for line in (re.sub(r"[`\\]\r?\n", " ", text)).split("\n") if text.count('"') % 2 or text.count("'") % 2 else [text.replace("\r", "")]:
        lex = shlex.shlex(line, posix=True, punctuation_chars=";&|(){}\n")
        lex.whitespace, lex.whitespace_split, lex.escape, lex.commenters = " \t\r", True, "", ""
        words = []
        try:
            for w in lex:
                if w and not w.strip(";&|(){}\n"):
                    out.append(words)
                    words = []
                else:
                    words.append(w)
        except ValueError:  # an unclosed quote: judge the plain words
            words = re.split(r"[\s\"']+", line)
        out.append(words)
    return [w for w in out if w]


def git_problem(words):
    while words and re.fullmatch(r"\w+=.*|sudo|command|exec|env|&", words[0], re.S):
        words = words[1:]
    if not words:
        return None
    prog = re.sub(r"\.exe$", "", re.split(r"[\\/]", words[0])[-1].lower())
    if prog in SHELLS:
        for i, w in enumerate(words[:-1]):
            if w.lower() in ("-c", "-command", "-lc", "/c"):
                return shell_problem(" ".join(words[i + 1:]))
        return None
    if prog != "git":
        return None
    rest = words[1:]
    while rest and rest[0].startswith("-"):
        rest = rest[2:] if rest[0] in GIT_VALUE_OPTS else rest[1:]
    if not rest:
        return None
    sub, args = rest[0], rest[1:]
    short = "".join(a[1:] for a in args if re.fullmatch(r"-[A-Za-z]+", a))
    if sub == "reset" and "--hard" in args:
        return "git reset --hard throws away work. Commit first, or make a new branch."
    if sub == "push":
        refs = [a for a in args if not a.startswith("-")][1:]
        if "f" in short or any(a.startswith("--force") or a == "--mirror" for a in args) or any(a.startswith("+") for a in refs):
            return "a forced push can throw away commits on GitHub."
        deleting = "d" in short or "--delete" in args
        if any("refs/tags/" in a and (deleting or a.startswith(":")) for a in refs) or (deleting and any(re.fullmatch(r"v\d[\w.]*", a) for a in refs)):
            return "tags are never moved or deleted."
    if sub == "tag" and (set(short) & set("df") or {"--delete", "--force"} & set(args)):
        return "tags are never moved or deleted."
    return None


def shell_problem(text):
    for words in commands(text):
        p = git_problem(words)
        if p:
            return p
    return None


def inside(path, folder):
    try:
        return os.path.commonpath([os.path.normcase(path), os.path.normcase(folder)]) == os.path.normcase(folder)
    except ValueError:  # another drive
        return False


def write_problem(path, cwd, root=ROOT):
    full = os.path.abspath(os.path.join(cwd or root, path))
    if inside(full, root):
        parts = os.path.relpath(full, root).split(os.sep)
        if re.fullmatch(r"\d0_[A-Z]+", parts[0]) and len(parts) > 1:
            return None
        if len(parts) == 1 and parts[0].lower() in ROOT_FILES:
            return None
        return "%s is not in one of the project's numbered folders." % full
    parts = [x.lower() for x in os.path.normcase(full).split(os.sep)]
    if inside(full, os.path.dirname(root)) and ".git" not in parts and ".claude" not in parts:
        return None  # CJ's other projects on the AITOOLS drive; their settings and git folders are not for editing
    home = os.path.expanduser("~")
    if inside(full, os.path.abspath(tempfile.gettempdir())) or inside(full, os.path.join(home, ".claude", "plans")):
        return None
    if inside(full, os.path.join(home, ".claude", "projects")) and (os.sep + "memory" + os.sep) in full:
        return None
    return "%s is outside this project." % full


def decide(event):
    tool, given = event.get("tool_name"), event.get("tool_input") or {}
    if tool in ("Bash", "PowerShell"):
        return shell_problem(str(given.get("command") or ""))
    if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        path = given.get("file_path") or given.get("notebook_path")
        return write_problem(path, event.get("cwd")) if path else None
    return None


if __name__ == "__main__":
    try:
        problem = decide(json.loads(sys.stdin.buffer.read().decode("utf-8")))
    except Exception:
        problem = None
    if problem:
        print("BLOCKED by the project guardrails: " + problem + " If CJ asked for exactly this, ask CJ to run it.", file=sys.stderr)
        sys.exit(2)
