"""Step 3 component 9: the aitools-watcher service (STEP3_DESIGN section 7; D24 Step 3 item 2;
constraint 10).

- MountState: mounted(<letter>) / not_mounted_here / ambiguous from injected volume answers, and one
  read-only question to the real kernel; a "watch" row only when the state changes.
- Summary: run_once over a disposable fixture root (git repos in a jx-* temp folder, a fake
  AITOOLS label answer) writes only <data root>\\watcher\\latest.json, with no file text.
- Process: the REAL watcher module runs as a real process from the fixed launcher, under an audit
  hook that records every write-like event and process start; every write lands under the temp
  data root. With JARVIS_GUI_LIVE=1 the same runs against the real T:\\010_AITOOLS, and the 14-repo
  capture plus a T: file snapshot of this project must be unchanged.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import AITOOLS_VOL, C_VOL, remove_fixture, temp_home  # noqa: E402
from runtime_support import FixtureCode, only_launcher_spawns, wait_dead, wait_for  # noqa: E402
from jarvis_engine import actionlog, core, dataroot, db  # noqa: E402
from jarvis_services import aitools_watcher, base, mount  # noqa: E402

SRC = str(Path(__file__).resolve().parents[1] / "20_SRC")
LIVE = os.environ.get("JARVIS_GUI_LIVE") == "1"
LIVE_ROOT = os.environ.get("JARVIS_GUI_LIVE_ROOT", r"T:\010_AITOOLS")


class Vols:
    def __init__(self, answer):
        self.answer = answer

    def aitools_volumes(self):
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


OTHER = dataroot.Volume(guid="\\\\?\\Volume{000000a2-0000-0000-0000-000000000000}\\", serial=0xA2, label="AITOOLS")
REUSED = dataroot.Volume(guid="\\\\?\\Volume{000000b7-0000-0000-0000-000000000000}\\", serial=0xB7, label="Data")


class MountState(unittest.TestCase):
    def test_states_from_volume_identity(self):
        cases = [
            ([], lambda g: ([], 0), ("not_mounted_here", "")),
            ([AITOOLS_VOL], lambda g: (["T"], 1), ("mounted", "T")),
            ([AITOOLS_VOL], lambda g: (["E"], 1), ("mounted", "E")),  # another letter: still found by identity
            ([AITOOLS_VOL, OTHER], lambda g: (["T"], 1), ("ambiguous", "several")),
            ([AITOOLS_VOL], lambda g: ([], 1), ("ambiguous", "no_letter")),  # mounted in a folder only
            ([AITOOLS_VOL], lambda g: (["T", "E"], 2), ("ambiguous", "several_mounts")),
            (dataroot.VolumeListUnreadable("error 5"), None, ("ambiguous", "unreadable")),
            (None, None, ("ambiguous", "unreadable")),
        ]
        for vols, letters, want in cases:
            with self.subTest(want=want):
                self.assertEqual(mount.state(Vols(vols), letters), want)

        def broken(g):
            raise OSError("x")
        self.assertEqual(mount.state(Vols([AITOOLS_VOL]), broken), ("ambiguous", "unreadable"))

    def test_the_real_answer_is_read_only_and_one_of_the_three(self):
        st = mount.state()
        self.assertIn(st[0], ("mounted", "not_mounted_here", "ambiguous"))
        try:
            from jarvis_gui import collect
            if collect.volume_label("T:\\") == "AITOOLS" and st[0] != "ambiguous":
                self.assertEqual(st, ("mounted", "T"))
        except OSError:
            pass
        print("\n  real mount state on this machine: %s %s" % st)

    def test_rebase_follows_the_drive_by_volume_identity(self):
        """Audit S3-5: the AITOOLS volume's current letter decides; a root that merely exists on the
        old letter is kept only if it is on that same volume."""
        def vol_of(answers):
            def f(path):
                v = answers.get(os.path.splitdrive(path)[0][:1].upper())
                if v is None:
                    raise OSError("no such drive")
                return v
            return f
        same = vol_of({"T": AITOOLS_VOL})
        other = vol_of({"T": REUSED, "C": C_VOL})
        self.assertEqual(aitools_watcher.rebase(r"Q:\010_AITOOLS", "E", AITOOLS_VOL, vol_of({})), r"E:\010_AITOOLS")
        self.assertEqual(aitools_watcher.rebase(r"T:\010_AITOOLS", "T", AITOOLS_VOL, other), r"T:\010_AITOOLS")
        self.assertEqual(aitools_watcher.rebase(r"T:\010_AITOOLS", "E", AITOOLS_VOL, other), r"E:\010_AITOOLS")
        here = tempfile.gettempdir()  # it exists, but on C:, which is not the AITOOLS volume
        self.assertEqual(aitools_watcher.rebase(here, "T", AITOOLS_VOL, other), "T:" + os.path.splitdrive(here)[1])
        mounted_in_folder = r"T:\mnt\aitools\010_AITOOLS"  # a path on the AITOOLS volume itself is kept
        self.assertEqual(aitools_watcher.rebase(mounted_in_folder, "E", AITOOLS_VOL, same), mounted_in_folder)

    def test_old_letter_reused_by_another_volume_watches_the_aitools_drive(self):
        """The audit's probe (70_LOGS/audit_step3_rebase.py): AITOOLS on E:, T: now another volume."""
        asked = []

        def snapshot(root, *a, **k):
            asked.append(root)
            return {"label": {"ok": True}, "projects": []}

        class TwoDrives(Vols):
            def volume_of(self, path):
                return {"T": REUSED, "E": AITOOLS_VOL}[os.path.splitdrive(path)[0][:1].upper()]
        cases = [([AITOOLS_VOL], lambda g: (["E"], 1), ("mounted", "E"), [r"E:\010_AITOOLS"]),
                 ([], lambda g: ([], 0), ("not_mounted_here", ""), []),
                 ([AITOOLS_VOL, OTHER], lambda g: (["E"], 1), ("ambiguous", "several"), [])]
        for found, letters, state, roots in cases:
            with self.subTest(state=state), mock.patch.object(aitools_watcher.collect, "build_snapshot", snapshot):
                asked.clear()
                ctx = StubCtx()
                st = aitools_watcher.run_once(ctx, r"T:\010_AITOOLS", None, 1, volumes=TwoDrives(found), letters=letters,
                                              label_reader=lambda p: "AITOOLS" if p.upper().startswith("E:") else "OTHER")
                self.assertEqual(st, state)
                self.assertEqual(asked, roots)  # nothing is read anywhere unless exactly one AITOOLS volume
                summary = ctx.writes[-1][2]
                self.assertEqual(summary["root"], roots[0] if roots else r"T:\010_AITOOLS")
                if roots:
                    self.assertIsNone(summary["error"])


class StubCtx:
    def __init__(self):
        self.rows, self.writes = [], []

    def log(self, kind, **f):
        self.rows.append(dict(f, kind=kind))

    def write_json(self, sub, name, obj):
        self.writes.append((sub, name, obj))


class Summary(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="jx-aitools-")
        for name in ("ALPHA", "BETA"):
            d = os.path.join(self.root, name)
            os.mkdir(d)
            subprocess.run(["git", "init", "-q", d], capture_output=True, timeout=60)
            Path(d, "RESUME.md").write_text("# RESUME\nPLAIN SUMMARY: Shipped the thing.\n\nNEEDS FROM CJ:\n- Pick a name.\n\n"
                                            "OPEN ISSUES:\n- secret body text that must not be copied\n")
        os.mkdir(os.path.join(self.root, "not-a-repo"))

    def tearDown(self):
        remove_fixture(self.root)

    def test_change_only_watch_rows_and_a_text_free_summary(self):
        ctx = StubCtx()
        letters = lambda g: ([os.path.splitdrive(self.root)[0][0]], 1)
        last = None
        for _ in range(3):
            last = aitools_watcher.run_once(ctx, self.root, last, 1, volumes=Vols([AITOOLS_VOL]),
                                            label_reader=lambda p: "AITOOLS", letters=letters)
        last = aitools_watcher.run_once(ctx, self.root, last, 2, volumes=Vols([]), label_reader=lambda p: "AITOOLS")
        watch = [(r["code"], r["detail"]) for r in ctx.rows if r["kind"] == "watch"]
        self.assertEqual(watch, [("mounted", "letter=C"), ("not_mounted_here", "")])  # changes only
        runs = [(r["code"], r["count"]) for r in ctx.rows if r["kind"] == "run"]
        self.assertEqual(runs, [("ok", 2)] * 3 + [("not_mounted_here", 0)])
        sub, name, summary = ctx.writes[0]
        self.assertEqual((sub, name), ("watcher", "latest.json"))
        self.assertEqual(sorted(p["id"] for p in summary["projects"]), ["ALPHA", "BETA"])
        self.assertEqual(set(summary["projects"][0]), {"id", "color", "turn", "alerts", "last_change", "summary",
                                                       "needs", "needs_total"})
        self.assertNotIn("secret body text", json.dumps(summary))  # only the plain summary and the needs
        alpha = [p for p in summary["projects"] if p["id"] == "ALPHA"][0]
        self.assertEqual((alpha["summary"], alpha["needs"], alpha["needs_total"]), ("Shipped the thing.", ["Pick a name."], 1))
        self.assertTrue(summary["label_ok"])
        self.assertEqual(ctx.writes[-1][2]["projects"], [])  # not mounted: nothing read

    def test_a_wrong_label_reads_nothing(self):
        ctx = StubCtx()
        aitools_watcher.run_once(ctx, self.root, None, 1, volumes=Vols([AITOOLS_VOL]), label_reader=lambda p: "Windows",
                                 letters=lambda g: ([os.path.splitdrive(self.root)[0][0]], 1))
        summary = ctx.writes[0][2]
        self.assertEqual((summary["error"], summary["projects"]), ("label_check_failed", []))


class Context(unittest.TestCase):
    def test_writes_only_its_own_folder_through_the_guard(self):
        with temp_home() as (b, home, vols):
            ns = base.parser("t").parse_args(["--name", "aitools-watcher", "--home", home, "--allowed-base", b,
                                              "--fs-write", "watcher"])
            ctx = base.Context(ns, resolver=vols, watch_stdin=False)
            path = ctx.write_json("watcher", "latest.json", {"a": 1})
            self.assertEqual(os.path.dirname(path), os.path.join(home, "watcher"))
            self.assertEqual(json.loads(Path(path).read_text()), {"a": 1})
            ctx.write_json("watcher", "latest.json", {"a": 2})  # replaced, no .tmp left
            self.assertEqual(sorted(os.listdir(os.path.join(home, "watcher"))), ["latest.json"])
            for sub in ("data", "logs", "..", "elsewhere"):
                with self.subTest(sub=sub), self.assertRaises(base.Refused):
                    ctx.write_json(sub, "x.json", {})
            with db.Store(home, b, vols).connect() as conn:
                rows = [(r["kind"], r["node"], r["actor"], r["detail"]) for r in actionlog.rows(conn)]
            self.assertEqual(rows[0], ("policy_denial", "aitools-watcher", "service", "folder=data"))
            self.assertEqual(rows[2][3], "folder=invalid")
            self.assertFalse(os.path.exists(os.path.join(home, "elsewhere")))
        with temp_home() as (b, home, vols):
            ns = base.parser("t").parse_args(["--name", "w", "--home", "T:\\010_AITOOLS\\x", "--allowed-base", b,
                                              "--fs-write", "watcher"])
            with self.assertRaises(dataroot.DataRootRefused):
                base.Context(ns, resolver=vols, watch_stdin=False)


def project_files(root):
    """{relative path: (size, mtime_ns)} for this project's files, leaving out .git and 70_LOGS."""
    out = {}
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", "70_LOGS")]
        for f in files:
            p = os.path.join(dirpath, f)
            st = os.lstat(p)
            out[os.path.relpath(p, root)] = (st.st_size, st.st_mtime_ns)
    return out


class WatcherProcess(unittest.TestCase):
    """The real watcher, started by a real core through the fixed launcher, under the audit shim."""

    def run_watcher(self, root, runs, timeout):
        fx = FixtureCode()
        self.addCleanup(fx.__exit__)
        h = temp_home()
        b, home, vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        audit = os.path.join(fx.out, "audit.jsonl")
        reg = fx.load({"aitools-watcher": fx.service(
            "audited", args=["--src", SRC, "--run", "jarvis_services.aitools_watcher", "--audit", audit,
                             "--root", root, "--interval", "1"], fs_write=["watcher"])})
        with only_launcher_spawns():
            c = core.Core(home, reg, allowed_base=b, resolver=vols, grace_s=5.0).start()
        pid = c.sup.status()["aitools-watcher"]["pid"]
        try:
            def enough():
                c.tick()
                with db.Store(home, b, vols).connect() as conn:
                    return len([r for r in actionlog.rows(conn, limit=1000) if r["kind"] == "run"]) >= runs
            self.assertTrue(wait_for(enough, timeout, step=0.5), "the watcher did not finish %d runs" % runs)
        finally:
            c.shutdown()
        self.assertTrue(wait_dead(pid))
        with db.Store(home, b, vols).connect() as conn:
            rows = actionlog.rows(conn, limit=1000)
        summary = json.loads(Path(home, "watcher", "latest.json").read_text(encoding="utf-8"))
        events = [json.loads(l) for l in Path(audit).read_text(encoding="utf-8").splitlines() if l.strip()]
        return home, rows, summary, events

    def assert_writes_only_under(self, home, events):
        home_n = os.path.normcase(os.path.realpath(home))
        writes, starts = [], []
        for e in events:
            if e["event"] == "subprocess.Popen":
                starts.append(e["args"])
                continue
            paths = [e["path"]] if "path" in e else [a for a in e["args"] if isinstance(a, str)]
            for p in paths:
                if os.path.normcase(p) == os.path.normcase(os.devnull):
                    continue  # subprocess.DEVNULL for the git queries: the null device, not a file
                writes.append(p)
                self.assertTrue(os.path.normcase(os.path.realpath(p)).startswith(home_n + os.sep),
                                "a write outside the data root: %s %s" % (e["event"], p))
                self.assertFalse(p.upper().startswith("T:"), p)
        for argv in starts:  # the only programs: the collector's read-only git queries
            cmd = argv[0]  # the command line; argv[1] is the working folder
            text = cmd if isinstance(cmd, str) else " ".join(cmd)
            import re
            self.assertRegex(text, r"^\"?git(\.exe)?\"?\s", text)
            sub = re.search(r"\s-C\s+(\"[^\"]+\"|\S+)\s+(\S+)", text)
            self.assertTrue(sub, text)
            self.assertIn(sub.group(2), ("status", "rev-parse", "log", "for-each-ref", "rev-list", "cat-file"), text)
        self.assertTrue(writes, "the audit recorded no writes at all (the shim is not wired)")
        return writes, starts

    def test_real_process_writes_only_to_the_temp_data_root(self):
        root = tempfile.mkdtemp(prefix="jx-aitools-")  # on C:, so its label check fails and nothing is read
        self.addCleanup(remove_fixture, root)
        home, rows, summary, events = self.run_watcher(root, runs=2, timeout=60)
        self.assert_writes_only_under(home, events)
        kinds = [(r["kind"], r["actor"]) for r in rows if r["node"] == "aitools-watcher"]
        self.assertIn(("watch", "service"), kinds)
        self.assertGreaterEqual(kinds.count(("run", "service")), 2)
        st = summary["mount"]
        # S3-5: with AITOOLS mounted, a root on another volume (C:) moves onto the AITOOLS letter; this
        # temp folder does not exist there, so nothing is read either way
        want = ("%s:%s" % (st["detail"], os.path.splitdrive(root)[1])) if st["state"] == "mounted" else root
        self.assertEqual(summary["root"], want)
        self.assertEqual(summary["projects"], [])
        print("\n  watcher process: %d audited write events, mount %s" % (len(events), summary["mount"]))

    @unittest.skipUnless(LIVE, "set JARVIS_GUI_LIVE=1 to run the watcher against the real AITOOLS root")
    def test_live_watcher_never_writes_to_t(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from test_gui_live import capture
        me = str(Path(__file__).resolve().parents[1])
        before_repos, before_files = capture(LIVE_ROOT), project_files(me)
        home, rows, summary, events = self.run_watcher(LIVE_ROOT, runs=2, timeout=300)
        after_repos, after_files = capture(LIVE_ROOT), project_files(me)
        writes, starts = self.assert_writes_only_under(home, events)
        self.assertEqual(after_repos, before_repos, "a repository changed while the watcher ran")
        self.assertEqual(after_files, before_files, "a JARVIS-ENGINE file changed while the watcher ran")
        self.assertEqual(summary["mount"], {"state": "mounted", "detail": "T"})
        self.assertEqual(len(summary["projects"]), len(before_repos))
        self.assertTrue(summary["label_ok"])
        print("\n  live watcher: %d repos, %d project files unchanged; %d writes all under the temp data root; "
              "%d read-only git queries" % (len(before_repos), len(before_files), len(writes), len(starts)))


if __name__ == "__main__":
    unittest.main()
