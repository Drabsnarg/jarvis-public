"""A disposable git repo shaped like JARVIS-ENGINE for the deploy tests (not a test module).

FixtureRepo(): jx-repo-* in %TEMP% with 20_SRC (a tiny package), 40_TESTS (a tiny suite of
`tests` passing tests), an audit file and helpers to commit, tag and audit. Nothing here touches
the real repo or C:\\Jarvis; every root is a jx-* folder in %TEMP%.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import remove_fixture  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "30_SCRIPTS"))
import jarvis_release  # noqa: E402

TINY_TEST = '''import unittest


class Tiny(unittest.TestCase):
%s
'''


def git(repo, *args):
    cp = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True, timeout=60)
    if cp.returncode:
        raise AssertionError("git %s: %s" % (args, cp.stderr))
    return cp.stdout.strip()


class FixtureRepo:
    def __init__(self, tests=2, failing=0):
        self.root = tempfile.mkdtemp(prefix="jx-repo-")
        git(self.root, "init", "-q")
        for k, v in (("user.email", "builder@example.invalid"), ("user.name", "Fixture"), ("core.autocrlf", "false"),
                     ("commit.gpgsign", "false"), ("tag.gpgsign", "false")):
            git(self.root, "config", k, v)
        self.write("20_SRC/pkg/__init__.py", "")
        self.write("20_SRC/pkg/mod.py", "VALUE = 1\n")
        self.set_tests(tests, failing)
        self.audited = self.commit("code")

    def write(self, rel, text):
        p = Path(self.root, *rel.split("/"))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))

    def set_tests(self, n, failing=0):
        body = "\n".join("    def test_%d(self):\n        self.assertTrue(%s)\n" % (i, "False" if i < failing else "True")
                         for i in range(n))
        self.write("40_TESTS/test_tiny.py", TINY_TEST % body)

    def commit(self, msg):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", msg)
        return git(self.root, "rev-parse", "HEAD")

    def audit(self, verdict="READY", sha=None, name="AUDIT_20261020_fixture.md"):
        self.write("60_AUDIT/" + name, "# Audit\n\nRange reviewed: `0000000..%s`.\n\n## 1. Verdict\n\n**%s.** Fine.\n\n"
                   "## 2. Findings\n\nNone.\n" % (sha or self.audited, verdict))
        return self.commit("audit")

    def tag(self, tag, tests=2, audit="AUDIT_20261020_fixture.md", lightweight=False, message=None):
        if lightweight:
            git(self.root, "tag", tag)
        else:
            git(self.root, "tag", "-a", tag, "-m", message or "Release %s\n\nAudit: 60_AUDIT/%s\nTests: %d\n" % (tag, audit, tests))

    def snapshot(self):
        """(HEAD, status, every file's size and mtime) for the 'the repo is unchanged' checks."""
        files = {}
        for dirpath, dirs, names in os.walk(self.root):
            dirs[:] = [d for d in dirs if d != ".git"]
            for n in names:
                p = os.path.join(dirpath, n)
                s = os.stat(p)
                files[os.path.relpath(p, self.root)] = (s.st_size, s.st_mtime_ns)
        return git(self.root, "rev-parse", "HEAD"), git(self.root, "status", "--porcelain", "--ignored"), files

    def close(self):
        remove_root(self.root)


def temp_root():
    """A disposable stand-in for C:\\Jarvis."""
    return tempfile.mkdtemp(prefix="jx-deploy-")


def remove_root(path):
    """remove_fixture for a root that holds release clones: git keeps its object files read-only."""
    import stat
    for dirpath, _dirs, names in os.walk(path):
        for n in names:
            try:
                os.chmod(os.path.join(dirpath, n), stat.S_IWRITE | stat.S_IREAD)
            except OSError:
                pass
    return remove_fixture(path)
