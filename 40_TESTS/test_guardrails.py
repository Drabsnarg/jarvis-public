"""The builder guardrails in 80_GUARDRAILS: the commit check, the push check and the Claude Code hook. Throwaway git repos
in TEMP only; this repo's own git settings are never touched."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
G = REPO / "80_GUARDRAILS"
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def load(name):
    spec = importlib.util.spec_from_file_location("jx_" + name, G / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    old, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = old
    return mod


class Repo(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix="jx-guard-", ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.root = Path(t.name, "r")
        self.root.mkdir()
        self.git("init", "-q", "-b", "main")
        for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("commit.gpgsign", "false"), ("core.hooksPath", "nohooks")):
            self.git("config", k, v)

    def git(self, *a):
        return subprocess.run(["git", "-C", str(self.root)] + list(a), check=True, capture_output=True, env=ENV).stdout.decode().strip()

    def put(self, path, text):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        self.git("add", path)

    def commit(self, msg="x"):
        self.git("commit", "-q", "--allow-empty", "-m", msg)
        return self.git("rev-parse", "HEAD")

    def run_script(self, name, *args, stdin=""):
        return subprocess.run([sys.executable, "-I", "-B", str(G / name)] + list(args), cwd=self.root, env=ENV,
                              input=stdin.encode(), capture_output=True)


class CommitCheck(Repo):
    REG = "20_SRC/jarvis_engine/registry.json"

    def setUp(self):
        super().setUp()
        self.put("10_DOCS/PROTECTED_FILES.md", "- `safe/*.py`\n- `%s`\n" % self.REG)
        self.put("RESUME.md", "| D4 | x |\n| D164 | CJ | yes |\n")
        self.put("safe/a.py", "1\n")
        self.put(self.REG, json.dumps({"tools": [{"name": "a", "sha256": "1"}]}))
        self.commit()

    def check(self, msg):
        f = self.root / "msg.txt"
        f.write_text(msg, encoding="utf-8")
        return self.run_script("protected_check.py", str(f))

    def test_an_ordinary_file_needs_no_decision(self):
        self.put("other.py", "x")
        self.assertEqual(self.check("fix").returncode, 0)

    def test_a_protected_file_needs_a_decision_that_exists(self):
        self.put("safe/a.py", "2\n")
        for msg in ("fix", "fix D4", "fix D999", "fix\n# D164"):
            r = self.check(msg)
            self.assertEqual(r.returncode, 1, msg)
            self.assertIn(b"safe/a.py", r.stderr)
        self.assertEqual(self.check("fix (D164)").returncode, 0)

    def test_deleting_or_renaming_a_protected_file_counts(self):
        self.git("mv", "safe/a.py", "b.py")
        self.assertEqual(self.check("move").returncode, 1)

    def test_taking_a_file_off_the_list_in_the_same_commit_does_not_help(self):
        self.put("10_DOCS/PROTECTED_FILES.md", "- `nothing`\n")
        self.put("safe/a.py", "2\n")
        self.assertEqual(self.check("fix").returncode, 1)

    def test_a_pin_only_registry_change_passes_and_any_other_does_not(self):
        self.put(self.REG, json.dumps({"tools": [{"name": "a", "sha256": "2"}]}))
        self.assertEqual(self.check("re-pin").returncode, 0)
        self.put(self.REG, json.dumps({"tools": [{"name": "b", "sha256": "2"}]}))
        self.assertEqual(self.check("re-pin").returncode, 1)

    def test_it_fails_closed(self):
        self.git("rm", "-q", "10_DOCS/PROTECTED_FILES.md")
        self.commit()
        self.put("other.py", "x")
        self.assertEqual(self.check("fix").returncode, 1)

    def test_the_real_hook_refuses_a_real_commit(self):
        self.put("80_GUARDRAILS/protected_check.py", (G / "protected_check.py").read_text(encoding="utf-8"))
        hooks = self.root / "hooks"
        hooks.mkdir()
        (hooks / "commit-msg").write_bytes((G / "githooks" / "commit-msg").read_bytes())
        os.chmod(hooks / "commit-msg", 0o755)
        self.commit("guard")
        self.git("config", "core.hooksPath", "hooks")
        self.put("safe/a.py", "2\n")
        with self.assertRaises(subprocess.CalledProcessError) as e:
            self.git("commit", "-q", "-m", "fix")
        self.assertIn(b"COMMIT REFUSED", e.exception.stderr)
        self.git("commit", "-q", "-m", "fix D164")


class PushCheck(Repo):
    Z = "0" * 40

    def push(self, *line):
        return self.run_script("push_check.py", stdin=" ".join(line) + "\n").returncode

    def test_forward_is_fine_and_backward_is_refused(self):
        a = self.commit("a")
        b = self.commit("b")
        m = "refs/heads/main"
        self.assertEqual(self.push(m, b, m, a), 0)
        self.assertEqual(self.push(m, a, m, self.Z), 0)
        self.assertEqual(self.push(m, a, m, b), 1)
        self.assertEqual(self.push(m, a, m, "1" * 40), 1)
        self.assertEqual(self.push("(delete)", self.Z, m, a), 1)

    def test_tags_may_be_added_but_not_moved_or_deleted(self):
        a = self.commit("a")
        b = self.commit("b")
        t = "refs/tags/v1"
        self.assertEqual(self.push(t, a, t, self.Z), 0)
        self.assertEqual(self.push(t, b, t, a), 1)
        self.assertEqual(self.push("(delete)", self.Z, t, a), 1)


class ClaudeHook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = load("claude_guard")

    def shell(self, c, tool="Bash"):
        return self.g.decide({"tool_name": tool, "tool_input": {"command": c}, "cwd": str(REPO)})

    def test_refused(self):
        for c in ("git reset --hard", "git reset --hard HEAD~1", "cd /t/x && git reset --hard", "git -C T:/x reset -q --hard",
                  'git -C "T:\\a b" reset --hard', "git push --force", "git push -f origin main", "git push -uf origin x",
                  "git push --force-with-lease", "git push origin +main", "git push origin :refs/tags/v1.1.39",
                  "git push origin --delete v1.1.39", "git tag -d v1.1.39", "git tag -f v1 HEAD", "git.exe reset --hard",
                  'bash -c "git reset --hard"', "powershell -NoProfile -Command git reset --hard", "x=1 git reset --hard",
                  "echo a\ngit reset --hard", "echo $(git reset --hard)", "if ($x) { git reset --hard }", "true|git push -f",
                  "cat <<'EOF' > a.md\nhello\nEOF\ngit reset --hard"):
            self.assertTrue(self.shell(c), c)
        self.assertTrue(self.shell("git reset --hard", "PowerShell"))

    def test_allowed(self):
        for c in ("git push -q origin main", "git push -u origin feat/x", "git push origin refs/tags/v1.1.40", "git reset HEAD a.txt",
                  "git reset --soft HEAD~1", 'git commit -m "docs: never git reset --hard"', "grep -rn 'git push --force' .",
                  "git tag -a v1.1.40 -m x", "git tag -l", "git branch -d old", "echo hi", "", "git fetch -f origin",
                  "cat <<'EOF' > a.md\ngit reset --hard\nEOF\ngit status",
                  "git commit -m \"$(cat <<'EOF'\nnever\ngit push --force\nEOF\n)\" && git status",
                  "git commit -m @'\ngit reset --hard\n'@"):
            self.assertIsNone(self.shell(c), c)

    def test_writes(self):
        def w(p, tool="Write"):
            return self.g.decide({"tool_name": tool, "tool_input": {"file_path": str(p)}, "cwd": str(REPO)})
        for p in (REPO / "20_SRC/a.py", "70_LOGS/x.txt", REPO / "RESUME.md", Path(tempfile.gettempdir(), "x", "y.txt"),
                  Path.home() / ".claude/projects/p/memory/a.md", REPO.parent / "other/10_DOCS/a.md"):
            self.assertIsNone(w(p), p)
        blocked = [REPO / "src/a.py", REPO / "notes.md", REPO / ".git/config", REPO / ".claude/settings.json", REPO / "20_SRC/../x.py",
                   Path.home() / ".claude/settings.json", r"C:\Jarvis\current\a.py"]
        if not str(REPO).lower().startswith(tempfile.gettempdir().lower()):  # a suite clone in Temp: Temp is allowed by design
            blocked += [REPO.parent / ".claude/settings.json", REPO.parent / "other/.git/config"]
        for p in blocked:
            self.assertTrue(w(p), p)
        self.assertTrue(w(REPO / "src/a.py", "Edit"))

    def test_as_claude_code_runs_it(self):
        def run(raw):
            return subprocess.run([sys.executable, "-I", "-B", str(G / "claude_guard.py")], input=raw, capture_output=True)
        r = run(json.dumps({"tool_name": "Bash", "tool_input": {"command": "git reset --hard"}}).encode())
        self.assertEqual(r.returncode, 2)
        self.assertIn(b"BLOCKED", r.stderr)
        self.assertEqual(run(b'{"tool_name": "Bash", "tool_input": {"command": "ls"}}').returncode, 0)
        self.assertEqual(run(b"not json").returncode, 0)


if __name__ == "__main__":
    unittest.main()
