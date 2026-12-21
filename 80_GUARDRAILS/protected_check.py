"""commit-msg check: a commit that changes a protected safety file must name a decision. See 10_DOCS/PROTECTED_FILES.md.

  python -I -B 80_GUARDRAILS/protected_check.py <commit message file>

Exit 0 = fine, 1 = refused (or the check itself could not run: it fails closed). Reads git only; changes nothing."""
import fnmatch
import json
import re
import subprocess
import sys

LIST, RESUME, REGISTRY = "10_DOCS/PROTECTED_FILES.md", "RESUME.md", "20_SRC/jarvis_engine/registry.json"
# Three digits: "D4" and "D7" are also the names of install steps.
DECISION = re.compile(r"(?<![A-Za-z0-9])D([1-9][0-9]{2,})(?![A-Za-z0-9])")


def git(*a):
    return subprocess.run(["git"] + list(a), capture_output=True)


def blob(spec):
    r = git("show", spec)
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


def patterns(text):
    return re.findall(r"^- `([^`]+)`", text or "", re.M)


def without_pins(text):
    def strip(v):
        if isinstance(v, dict):
            return {k: strip(x) for k, x in v.items() if k != "sha256"}
        return [strip(x) for x in v] if isinstance(v, list) else v
    return strip(json.loads(text))


def only_repinned():
    try:
        return without_pins(blob("HEAD:" + REGISTRY)) == without_pins(blob(":" + REGISTRY))
    except (TypeError, ValueError):
        return False


def main(message_file):
    r = git("diff", "--cached", "--name-only", "--no-renames", "-z")
    if r.returncode != 0:
        return "cannot list the staged files"
    staged = [p for p in r.stdout.decode("utf-8", "replace").split("\0") if p]
    pats = patterns(blob("HEAD:" + LIST)) or patterns(blob(":" + LIST))
    if not pats:
        return "the protected list (%s) is missing or empty" % LIST
    hit = [p for p in staged if any(fnmatch.fnmatchcase(p, x) for x in pats)]
    if REGISTRY in hit and only_repinned():
        hit.remove(REGISTRY)
    if not hit:
        return None
    with open(message_file, encoding="utf-8", errors="replace") as f:
        message = "\n".join(ln for ln in f.read().splitlines() if not ln.startswith("#"))
    named = set(DECISION.findall(message))
    known = set(re.findall(r"^\| D(\d+) \|", blob(":" + RESUME) or "", re.M))
    if named & known:
        return None
    why = "the message names D%s, which has no row in RESUME.md" % ", D".join(sorted(named)) if named else "the message names no decision"
    return "protected safety files changed, and %s:\n  %s" % (why, "\n  ".join(hit))


if __name__ == "__main__":
    try:
        problem = main(sys.argv[1])
    except Exception as e:  # fail closed: a broken check must not wave a safety change through
        problem = "the check itself failed (%s)" % e
    if problem:
        sys.exit("COMMIT REFUSED: %s\nAdd the decision (like D164) to the commit message. Only CJ makes decisions. See %s." % (problem, LIST))
