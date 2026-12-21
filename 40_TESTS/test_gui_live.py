"""GUI alpha: live smoke test and read-only proof against the real AITOOLS root.

Opt-in: runs only with JARVIS_GUI_LIVE=1 (so a plain `unittest discover` elsewhere, for example a
future deploy check on C:, never reaches into T:). Root: JARVIS_GUI_LIVE_ROOT, default T:\\010_AITOOLS.
Before and after the smoke test it records, for every repo under the root: `git status --porcelain`
(GIT_OPTIONAL_LOCKS=0), the .git/index LastWriteTime and HEAD. They must be identical.
"""
import datetime as dt
import http.client
import json
import os
import subprocess
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_gui import about, collect, guard, plain, plainfields, server  # noqa: E402

LIVE = os.environ.get("JARVIS_GUI_LIVE") == "1"
ROOT = os.environ.get("JARVIS_GUI_LIVE_ROOT", r"T:\010_AITOOLS")
LOG_DIR = Path(__file__).resolve().parents[1] / "70_LOGS"


def repo_dirs(root):
    result=[]
    for e in sorted(os.scandir(root),key=lambda item:item.name.lower()):
        if e.name.casefold()=='999_pcarchive':continue
        try:path=guard.project_dir(root,e.name)
        except guard.Refused:continue
        if os.path.exists(os.path.join(path,'.git')):result.append(str(path))
    return result


def _run_git(repo, *args):
    env = os.environ.copy()
    env["GIT_OPTIONAL_LOCKS"] = "0"
    cp = subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", repo] + list(args), capture_output=True, env=env,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return cp.stdout.decode("utf-8", "replace") if cp.returncode == 0 else "ERROR %d: %s" % (
        cp.returncode, cp.stderr.decode("utf-8", "replace").strip())


def about_problem(pid, view, drafted):
    """D39: why a project's About is wrong, or "". A project in the drafts file (`drafted`, its ids)
    must show a description. A project absent from it is normal (a new project): it shows its own
    RESUME ABOUT, or exactly the plain "No description yet." line, never a draft tag."""
    if pid in drafted or view["source"] == about.SOURCE_RESUME:
        return "no description for %s" % pid if view["empty"] else ""
    if not view["empty"] or view["text"] != about.NO_ABOUT or view["card"] != about.NO_ABOUT or view["draft"]:
        return "%s is not in the drafts file but does not show %r: %r" % (pid, about.NO_ABOUT, view)
    return ""


def capture(root):
    state = {}
    for repo in repo_dirs(root):
        idx = os.path.join(repo, ".git", "index")
        try:
            st = os.stat(idx)
            index = "%d (%s)" % (st.st_mtime_ns, dt.datetime.fromtimestamp(st.st_mtime).isoformat())
        except OSError:
            index = "absent"
        state[os.path.basename(repo)] = {"status_porcelain": _run_git(repo, "status", "--porcelain"),
                                         "index_lastwritetime": index,
                                         "head": _run_git(repo, "rev-parse", "HEAD").strip()}
    return state


@unittest.skipUnless(LIVE, "set JARVIS_GUI_LIVE=1 to run the live smoke test against the real AITOOLS root")
class LiveSmokeAndReadOnlyProof(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        label = collect.label_check(ROOT)
        if not label["ok"]:
            raise unittest.SkipTest("label check failed for %s: %r" % (ROOT, label["label"]))
        cls.before = capture(ROOT)
        cls.srv = server.GuiServer(0, ROOT)  # port 0: the OS picks a free port
        cls.port = cls.srv.server_port
        cls.thread = threading.Thread(target=cls.srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
        cls.thread.start()
        cls.stopped = False

    @classmethod
    def stop(cls):
        if not cls.stopped:
            cls.srv.shutdown()
            cls.srv.server_close()
            cls.thread.join(10)
            cls.stopped = True

    @classmethod
    def tearDownClass(cls):
        cls.stop()

    def get(self, path):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=120)
        c.request("GET", path)
        r = c.getresponse()
        body = r.read()
        ctype = r.getheader("Content-Type")
        c.close()
        return r.status, ctype, body

    def test_1_workspaces_json(self):
        status, ctype, body = self.get("/api/workspaces")
        self.assertEqual(status, 200)
        self.assertTrue(ctype.startswith("application/json"))
        snap = json.loads(body)
        self.assertTrue(snap["label"]["ok"])
        ids = [p["id"] for p in snap["projects"]]
        self.assertIn("JARVIS-ENGINE", ids)
        self.assertIn("00_SHARED", ids)
        self.assertEqual(ids, [os.path.basename(r) for r in repo_dirs(ROOT)])
        for p in snap["projects"]:
            with self.subTest(project=p["id"]):
                self.assertIsNone(p["error"])
                self.assertTrue(p["git"] and p["git"]["head"])
                self.assertTrue(p["commits"])
        shared = [p for p in snap["projects"] if p["id"] == "00_SHARED"][0]
        self.assertEqual(shared["kind"], "shared")
        print("\n  live: %d workspaces, overall %s" % (len(ids), snap["overall"]))

    def test_2_index_html(self):
        status, ctype, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertTrue(ctype.startswith("text/html"))
        self.assertIn(b"<title>Jarvis</title>", body)  # D45: the one 3D sphere
        self.assertIn(b'<main id="sphere" class="sphere-stage"', body)

    def test_3_allowed_doc(self):
        status, _, body = self.get("/api/file?project=JARVIS-ENGINE&doc=resume")
        self.assertEqual(status, 200)
        self.assertIn("RESUME", json.loads(body)["text"])

    def test_4_disallowed_paths_404(self):
        for path in ["/api/file?project=JARVIS-ENGINE&doc=..%2FCLAUDE.md", "/api/file?project=JARVIS-ENGINE&doc=claude",
                     "/api/file?project=..&doc=resume", "/api/file?project=JARVIS-ENGINE%2F..%2F00_SHARED&doc=resume",
                     "/CLAUDE.md", "/..%2f..%2fCLAUDE.md", "/JARVIS-ENGINE/RESUME.md", "/etc/passwd"]:
            with self.subTest(path=path):
                self.assertEqual(self.get(path)[0], 404)

    def test_5_plain_text_has_no_banned_words(self):
        status, _, body = self.get("/api/workspaces")
        self.assertEqual(status, 200)
        snap = json.loads(body)
        self.assertEqual(plain.banned_words(snap["plain"]["top"] + " " + snap["plain"]["banner"]), [])
        checked = 0
        for p in snap["projects"]:
            d = p["plain"]
            texts = [d["generated_what"], d["generated_move"]] + [a["text"] + " " + a["fix"] for a in d["alerts"]]
            if d["source"] == "generated":
                texts += [d["what"], d["move"], d["card"]]
            for text in texts:
                with self.subTest(project=p["id"], text=text):
                    self.assertEqual(plain.banned_words(text), [])
                    self.assertNotRegex(text, r"\b(None|not found|undefined)\b")
                checked += 1
            self.assertTrue(d["what"] and d["card"] and d["turn_label"])
        print("\n  live: %d plain texts checked across %d repos, no banned words" % (checked, len(snap["projects"])))

    def test_6_inbox_and_d20_text(self):
        status, _, body = self.get("/api/workspaces")
        self.assertEqual(status, 200)
        snap = json.loads(body)
        ib = snap["plain"]["inbox"]
        want = plainfields.parse_list_field(guard.read_text(ROOT, "JARVIS-ENGINE", "", "RESUME.md"),
                                            plainfields.NEEDS_NAMES)
        self.assertTrue(want and want["items"], "JARVIS-ENGINE's RESUME has no NEEDS FROM CJ items")
        groups = {g["project"]: g for g in ib["groups"]}
        self.assertIn("JARVIS-ENGINE", groups)
        self.assertEqual(groups["JARVIS-ENGINE"]["items"], want["items"])
        self.assertEqual(groups["JARVIS-ENGINE"]["source"], plainfields.SOURCE_RESUME)
        texts = [ib["title"], ib["empty_text"], ib["note"], ib["more_text"]]
        texts += [x for g in ib["groups"] for x in (g["source"], g["note"], g["more_text"])]
        for p in snap["projects"]:
            d = p["plain"]
            texts += [d["needs_badge"], d["move_view"]["text"], d["move_why"]]
            for dd in d["dropdowns"].values():
                if dd:
                    texts += [dd["source"], dd["note"], dd["more_text"]]
            if p["id"] == "JARVIS-ENGINE":  # this builder wrote these items, so they are held to the rule too
                texts += [x for dd in d["dropdowns"].values() if dd for x in dd["items"]]
        checked = 0
        for text in filter(None, texts):
            with self.subTest(text=text):
                self.assertEqual(plain.banned_words(text), [])
                self.assertNotRegex(text, r"\b(None|not found|undefined)\b")
            checked += 1
        print("\n  live inbox: %d item(s) in %d project(s), %d shown; unreadable=%d; note=%r; empty=%r"
              % (ib["total"], len(ib["groups"]), ib["shown"], ib["unreadable"], ib["note"], ib["empty_text"]))
        for g in ib["groups"]:
            for item in g["items"]:
                print("    [%s, %s] %s" % (g["project"], g["source"], item[:150]))
        print("  live: %d new D20/move texts checked, no banned words" % checked)

    def test_7_v02_text_has_no_jargon(self):
        """D26 / D25 #11 live: About, stage, timeline, feed and document topics across every repo."""
        status, _, body = self.get("/api/workspaces")
        self.assertEqual(status, 200)
        snap = json.loads(body)
        drafts, note = about.load_drafts()
        self.assertEqual(note, "")
        texts, events, new = [], 0, []
        for p in snap["projects"]:
            d = p["plain"]
            with self.subTest(project=p["id"]):
                self.assertEqual(about_problem(p["id"], d["about"], drafts), "")
                self.assertIn(d["stage"]["label"], plain.STAGES + (plain.STAGE_UNKNOWN,))
            if d["about"]["empty"]:
                new.append(p["id"])
                texts.append(d["about"]["text"])  # D39: the "No description yet." line is held to the rule too
            if d["about"]["source"] in ("drafted", "resume") and (d["about"]["draft"] or p["id"] == "JARVIS-ENGINE"):
                texts.append(d["about"]["text"])  # this builder's own drafts and words
            texts += [d["stage"]["label"], d["stage"]["why"]]
            texts += [t["text"] for t in d["timeline"]]
            texts += [x["topic"] for k in ("handoff", "audit") for x in d["docs"][k]]
            events += len(d["timeline"])
            if p["id"] == "JARVIS-ENGINE":
                texts.append(d["what"])  # this builder's own PLAIN SUMMARY is held to rule 11 too
        texts += [snap["plain"]["feed"]["title"], snap["plain"]["feed"]["empty_text"]]
        texts += [t["text"] for t in snap["plain"]["feed"]["items"]]
        checked = 0
        for text in filter(None, texts):
            with self.subTest(text=text):
                self.assertEqual(plain.banned_words(text), [])
                self.assertNotRegex(text, r"\b(None|not found|undefined)\b")
            checked += 1
        self.assertEqual(len(snap["plain"]["feed"]["items"]), min(20, events))
        print("\n  live v0.2: %d texts checked (About, stage, %d timeline events, feed, topics), no jargon"
              % (checked, events))
        print("  live About: %d drafted, %d with no description yet (D39): %s" % (len(drafts), len(new), new))

    def test_9_read_only_proof(self):
        self.stop()
        after = capture(ROOT)
        lines = ["GUI alpha read-only proof %s" % dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                 "root: %s; repos: %d" % (ROOT, len(after)), ""]
        diffs = []
        for name in sorted(set(self.before) | set(after), key=str.lower):
            b, a = self.before.get(name), after.get(name)
            same = b == a
            if not same:
                diffs.append(name)
            lines.append("%s %s" % ("SAME   " if same else "CHANGED", name))
            for key in ("head", "index_lastwritetime", "status_porcelain"):
                bv = (b or {}).get(key)
                av = (a or {}).get(key)
                shown = (bv or "").strip().replace("\n", " | ") or "(empty)"
                lines.append("    %-20s before=%s" % (key, shown))
                if av != bv:
                    lines.append("    %-20s after =%s" % (key, (av or "").strip().replace("\n", " | ") or "(empty)"))
        lines.append("")
        lines.append("RESULT: %s" % ("IDENTICAL" if not diffs else "DIFFERENT: " + ", ".join(diffs)))
        report = "\n".join(lines) + "\n"
        if LOG_DIR.is_dir():
            out = LOG_DIR / ("gui_alpha_readonly_proof_%s.txt" % dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
            with open(out, "w", encoding="utf-8") as f:
                f.write(report)
            print("\n  read-only proof written to %s: %s" % (out, lines[-1]))
        else:
            print(report)
        self.assertEqual(diffs, [], "repos changed during the smoke test")


if __name__ == "__main__":
    unittest.main()
