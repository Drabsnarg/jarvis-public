"""aitools-watcher: watches the AITOOLS projects, read-only (STEP3_DESIGN section 7; constraint 10).

A separate process started by the core's launcher. Every --interval seconds it:
1. works out where the AITOOLS drive is (mount.state); a CHANGE of state is logged as a "watch"
   row (mounted(<letter>) / not_mounted_here / ambiguous), the same state again is not;
2. if exactly one AITOOLS volume is mounted, runs the existing read-only collector
   (jarvis_gui.collect) over --root, moved onto that volume's current letter unless the configured
   root is already on that same volume (by GUID and serial; audit S3-5). The collector still checks
   the label itself;
3. writes a short summary ONLY to the guarded data root: <data root>\\watcher\\latest.json (per
   project: colour, whose turn, alert count, last change time, and for the morning digest its
   plain summary and its Needs-you items, short and capped), and logs a "run" row with its
   duration and project count.
Between those full runs (every --interval s, 300 by CJ's decision) it checks the drive every
--mount-poll s (30), so plugging or unplugging AITOOLS is logged within a minute (D24 Step 4 item 1);
a newly mounted drive gets a full run at once.
It never writes to T: or anywhere outside its data-root folder; its only child processes are the
collector's own read-only git queries. It stops when its stdin closes.
"""
import datetime as dt
import os
import sys
import time

from jarvis_engine import dataroot
from jarvis_gui import collect
from jarvis_services import base, mount

FOLDER = "watcher"
SUMMARY = "latest.json"
MAX_NEEDS, MAX_TEXT = 5, 200
_SENTINELS = (collect.NOT_FOUND, collect.EMPTY)


def _text(v, limit=MAX_TEXT):
    if not isinstance(v, str) or v in _SENTINELS:
        return None
    v = " ".join(v.split())
    return v[:limit - 1] + "\u2026" if len(v) > limit else v


def rebase(root, letter, aitools=None, volume_of=None):
    """The folder to watch (audit S3-5): drive identity decides. `letter` is the uniquely detected
    AITOOLS volume's current letter and `aitools` that Volume. A configured root is kept only if it
    already is on that letter, or `volume_of(root)` says it is on that same volume (GUID and serial);
    otherwise it moves onto the AITOOLS letter (T:\\010_AITOOLS -> E:\\010_AITOOLS), even if a folder
    of that name exists on the old letter (another volume may now own the letter)."""
    drive, rest = os.path.splitdrive(root)
    if not drive or not letter:
        return root
    if drive[0].upper() == letter.upper():
        return root
    if volume_of is not None:
        try:
            if mount.same_volume(volume_of(root), aitools):
                return root
        except Exception:  # an absent or unreadable volume is not the AITOOLS volume
            pass
    return letter + ":" + rest


def summarize(snap, state, root, run_no, duration_ms):
    projects = []
    for p in (snap or {}).get("projects", []):
        needs = ((p.get("fields") or {}).get("needs") or {}).get("items") or []
        projects.append({"id": p.get("id"), "color": p.get("color"),
                         "turn": (p.get("turn") or {}).get("owner"),
                         "alerts": len(p.get("alerts") or []),
                         "last_change": (p.get("commits") or [{}])[0].get("time") if p.get("commits") else None,
                         "summary": _text((p.get("resume") or {}).get("plain_summary"), 300),
                         "needs": [t for t in (_text(x) for x in needs[:MAX_NEEDS]) if t],
                         "needs_total": len(needs)})
    label_ok = bool(snap and (snap.get("label") or {}).get("ok"))
    return {"format": 2, "generated_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "mount": {"state": state[0], "detail": state[1]}, "root": root, "label_ok": label_ok,
            "projects": projects, "run": run_no, "duration_ms": duration_ms,
            "error": None if snap is None or label_ok else "label_check_failed"}


def run_once(ctx, root, last_state, run_no, volumes=None, label_reader=collect.volume_label, letters=mount.letters_of):
    """One watch pass. Returns the mount state it saw."""
    started = time.monotonic()
    volumes = volumes or dataroot.WindowsVolumes()
    found = mount.locate(volumes, letters)
    st = found[:2]
    if st != last_state:
        ctx.log("watch", code=st[0], detail=("letter=" + st[1]) if st[0] == mount.MOUNTED else st[1])
    snap, watched = None, root
    if st[0] == mount.MOUNTED:
        watched = rebase(root, st[1], found[2], getattr(volumes, "volume_of", None))
        snap = collect.build_snapshot(watched, "", label_reader=label_reader, workers=4)
    ms = int((time.monotonic() - started) * 1000)
    summary = summarize(snap, st, watched, run_no, ms)
    ctx.write_json(FOLDER, SUMMARY, summary)
    code = "ok" if summary["error"] is None and snap is not None else (summary["error"] or st[0])
    ctx.log("run", code=code, duration_ms=ms, count=len(summary["projects"]))
    return st


def poll_mount(ctx, last_state, volumes=None, letters=mount.letters_of):
    """The light check between full runs: only the drive's state, logged when it changes."""
    st = mount.locate(volumes or dataroot.WindowsVolumes(), letters)[:2]
    if st != last_state:
        ctx.log("watch", code=st[0], detail=("letter=" + st[1]) if st[0] == mount.MOUNTED else st[1])
    return st


def watch_loop(ctx, root, interval, mount_poll, volumes=None, letters=mount.letters_of, clock=time.monotonic,
               run=run_once, poll=poll_mount):
    """Full runs every `interval` s, drive checks every `mount_poll` s in between; a drive that has just
    become mounted gets a full run at once. Ends when ctx.stop is set."""
    last, n, next_full = None, 0, clock()
    while not ctx.stop.is_set():
        try:
            if clock() >= next_full:
                n += 1
                last = run(ctx, root, last, n, volumes=volumes, letters=letters)
                next_full = clock() + max(1.0, interval)
            else:
                before = last
                last = poll(ctx, last, volumes, letters)
                if last != before and last[0] == mount.MOUNTED:
                    next_full = clock()
        except Exception as ex:  # one bad pass is logged and the next one tries again
            try:
                ctx.log("run", code="error", detail=type(ex).__name__)
            except Exception:
                pass
            next_full = clock() + max(1.0, interval)
        ctx.stop.wait(max(0.0, min(max(1.0, mount_poll), next_full - clock())))
    return 0


def main(argv=None):
    ap = base.parser("Jarvis aitools-watcher (read-only)")
    ap.add_argument("--root", default=r"T:\010_AITOOLS")
    ap.add_argument("--interval", type=float, default=300.0)
    ap.add_argument("--mount-poll", type=float, default=30.0)
    ns = ap.parse_args(argv)
    try:
        ctx = base.Context(ns)
    except Exception as ex:  # the data root is refused: nothing can be written, so say why and stop
        print("aitools-watcher: cannot start: %s" % type(ex).__name__, file=sys.stderr)
        return 2
    return watch_loop(ctx, ns.root, ns.interval, ns.mount_poll)


if __name__ == "__main__":
    base.exit(main())
