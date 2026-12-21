"""D24 Step 3 item 8: a T: snapshot over a 30-minute run shows no change made by the engine.

python -B 40_TESTS\\soak_step3.py [--minutes 30] [--root T:\\010_AITOOLS] [--out 70_LOGS\\step3_soak.txt]

Not a test module. Runs the real Jarvis core with the COMMITTED registry (the real aitools-watcher,
every 5 minutes, and the self-check job) on a DISPOSABLE data root in %TEMP% (never C:\\Jarvis) for
the given time, and compares, before and after:
- every repository under the root: HEAD, `git status --porcelain` and the .git/index time (the
  GUI's 14-repo read-only proof);
- every file under every repository except inside .git, node_modules and this project's 70_LOGS
  (where this report itself is written): name, size and modification time.
Writes the report to --out and exits 0 only if nothing changed and the watcher ran.
"""
import argparse
import datetime as dt
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "20_SRC"))
from engine_support import keep_dashboard_off, remove_fixture  # noqa: E402
from test_gui_live import capture  # noqa: E402
from jarvis_engine import actionlog, config, core, db, registry  # noqa: E402
from jarvis_gui import collect  # noqa: E402

SKIP_DIRS = {".git", "node_modules"}


def files(root):
    me = os.path.normcase(str(HERE.parent / "70_LOGS"))
    out = {}
    for repo in sorted(os.listdir(root)):
        top = os.path.join(root, repo)
        if not os.path.isdir(os.path.join(top, ".git")):
            continue
        for dirpath, dirs, names in os.walk(top):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and os.path.normcase(os.path.join(dirpath, d)) != me]
            for n in names:
                p = os.path.join(dirpath, n)
                try:
                    st = os.lstat(p)
                    out[os.path.relpath(p, root)] = (st.st_size, st.st_mtime_ns)
                except OSError as ex:
                    out[os.path.relpath(p, root)] = ("unreadable", ex.errno)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=30.0)
    ap.add_argument("--root", default=r"T:\010_AITOOLS")
    ap.add_argument("--out", default=str(HERE.parent / "70_LOGS" / "step3_soak.txt"))
    args = ap.parse_args(argv)
    if not collect.label_check(args.root)["ok"]:
        print("STOP: %s is not on the AITOOLS drive." % args.root)
        return 2
    lines = ["Step 3 soak %s, %.1f minutes, root %s" % (dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                                                       args.minutes, args.root)]
    repos_before, files_before = capture(args.root), files(args.root)
    base = tempfile_dir()
    home = os.path.join(base, "home")
    cfg = config.load()
    reg = registry.load(agents=tuple(cfg.agents), job_functions=tuple(core.JOB_FUNCTIONS))
    keep_dashboard_off(home, base, reg)  # D37: never on a deployed Jarvis's port
    c = core.Core(home, reg, allowed_base=base, cfg=cfg)
    thread, stop = core.run_in_thread(c)
    started = time.monotonic()
    try:
        while time.monotonic() - started < args.minutes * 60 and thread.is_alive():
            time.sleep(5)
    finally:
        stop.set()
        thread.join(120)
    with db.Store(home, base).connect() as conn:
        rows = actionlog.rows(conn, limit=100000)
    repos_after, files_after = capture(args.root), files(args.root)
    left = remove_fixture(base)
    runs = [r for r in rows if r["node"] == "aitools-watcher" and r["kind"] == "run"]
    health = [r for r in rows if r["kind"] == "health"]
    changed_repos = sorted(k for k in set(repos_before) | set(repos_after) if repos_before.get(k) != repos_after.get(k))
    changed_files = sorted(k for k in set(files_before) | set(files_after) if files_before.get(k) != files_after.get(k))
    lines += ["data root (disposable): %s, removed afterwards: %s" % (home, "yes" if not left else "NO %s" % left),
              "core thread stopped: %s" % (not thread.is_alive()),
              "action log rows: %d; watcher runs: %d (%s); self-check runs: %d" % (
                  len(rows), len(runs), ", ".join(sorted({r["code"] for r in runs})) or "none", len(health)),
              "repositories compared: %d; changed: %s" % (len(repos_before), changed_repos or "none"),
              "files compared: %d; changed: %s" % (len(files_before), changed_files[:50] or "none")]
    ok = not changed_repos and not changed_files and runs and not thread.is_alive()
    lines.append("RESULT: %s" % ("IDENTICAL" if ok else "DIFFERENT OR INCOMPLETE"))
    text = "\n".join(lines) + "\n"
    Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    return 0 if ok else 1


def tempfile_dir():
    import tempfile
    return tempfile.mkdtemp(prefix="jx-soak-")


if __name__ == "__main__":
    sys.exit(main())
