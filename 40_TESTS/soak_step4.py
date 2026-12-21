"""Step 4 soak: the real core over a disposable data root for N minutes (default 30), T: unchanged,
and no real network. Not a test module.

python -B 40_TESTS\\soak_step4.py [--minutes 30] [--root T:\\010_AITOOLS] [--out 70_LOGS\\step4_soak.txt]

As soak_step3.py (the COMMITTED registry, so the real aitools-watcher runs through the fixed
launcher with its isolated interpreter, every 5 minutes, checking the drive every 30 s; the
self-check), plus the Step 4 jobs (heartbeat, alert-dispatch, digest) wired to SPY channels that
only count calls and answer "sent": nothing leaves the machine. It also proves "no real network":
- an audit hook in this (the core's) process counts every socket connect / name lookup whose
  address is not loopback;
- every 60 s the TCP table is read (GetExtendedTcpTable, read-only) for connections owned by the
  watcher process; any non-loopback one is counted.
Compares the 14 repositories and every project file before and after (as soak_step3.py), and
writes the report to --out. Exit 0 only if nothing changed, the watcher ran, and both network
counts are 0.
"""
import argparse
import ctypes
import datetime as dt
import os
import socket
import struct
import sys
import time
from ctypes import wintypes
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "20_SRC"))
from engine_support import keep_dashboard_off, remove_fixture  # noqa: E402
from soak_step3 import files, tempfile_dir  # noqa: E402
from test_gui_live import capture  # noqa: E402
from jarvis_engine import actionlog, config, core, db, registry  # noqa: E402
from jarvis_gui import collect  # noqa: E402

LOOPBACK = ("127.", "::1", "localhost")
NET = {"core": [], "watcher": []}


def _is_loopback(host):
    return isinstance(host, str) and (host.startswith(LOOPBACK) or host == "")


def _hook(event, args):
    if event == "socket.connect":
        addr = args[1]
        host = addr[0] if isinstance(addr, tuple) and addr else str(addr)
        if not _is_loopback(host):
            NET["core"].append(("connect", str(host)))
    elif event == "socket.getaddrinfo":
        if not _is_loopback(args[0]):
            NET["core"].append(("lookup", str(args[0])))


def tcp_remote_hosts(pid):
    """Remote IPv4 addresses of TCP connections owned by `pid` (read-only table query)."""
    iphlp = ctypes.WinDLL("iphlpapi")
    size = wintypes.DWORD(0)
    TCP_TABLE_OWNER_PID_ALL, AF_INET = 5, 2
    iphlp.GetExtendedTcpTable(None, ctypes.byref(size), False, AF_INET, TCP_TABLE_OWNER_PID_ALL, 0)
    buf = ctypes.create_string_buffer(size.value + 1024)
    if iphlp.GetExtendedTcpTable(buf, ctypes.byref(size), False, AF_INET, TCP_TABLE_OWNER_PID_ALL, 0) != 0:
        return None
    n = struct.unpack_from("<I", buf, 0)[0]
    out = []
    for i in range(n):
        state, laddr, lport, raddr, rport, owner = struct.unpack_from("<IIIIII", buf, 4 + i * 24)
        if owner == pid and raddr:
            out.append(socket.inet_ntoa(struct.pack("<I", raddr)))
    return out


class Spy:
    """Counts calls; sends nothing anywhere."""

    def __init__(self):
        self.calls = {"email": 0, "push": 0, "heartbeat": 0, "poll": 0}

    def ready(self):
        return True

    def send(self, *a, **k):
        self.calls["push" if len(a) > 2 else "email"] += 1
        return "sent"

    def ping(self, status):
        self.calls["heartbeat"] += 1
        return "sent"

    def poll_acks(self, since):
        self.calls["poll"] += 1
        return [], since


class SpyChannels:
    def __init__(self, spy):
        self.email = self.push = self.heartbeat = spy


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=30.0)
    ap.add_argument("--root", default=r"T:\010_AITOOLS")
    ap.add_argument("--out", default=str(HERE.parent / "70_LOGS" / "step4_soak.txt"))
    args = ap.parse_args(argv)
    if not collect.label_check(args.root)["ok"]:
        print("STOP: %s is not on the AITOOLS drive." % args.root)
        return 2
    sys.addaudithook(_hook)
    lines = ["Step 4 soak %s, %.1f minutes, root %s" % (dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                                                       args.minutes, args.root)]
    repos_before, files_before = capture(args.root), files(args.root)
    base = tempfile_dir()
    home = os.path.join(base, "home")
    cfg = config.load()
    reg = registry.load(agents=tuple(cfg.agents), job_functions=tuple(core.JOB_FUNCTIONS))
    keep_dashboard_off(home, base, reg)  # D37: never on a deployed Jarvis's port
    spy = Spy()
    c = core.Core(home, reg, allowed_base=base, cfg=cfg, channels=SpyChannels(spy))
    thread, stop = core.run_in_thread(c)
    started, samples, watcher_pids = time.monotonic(), 0, set()
    try:
        while time.monotonic() - started < args.minutes * 60 and thread.is_alive():
            time.sleep(5)
            if int(time.monotonic() - started) % 60 < 5:
                pid = (c.sup.status().get("aitools-watcher") or {}).get("pid") if c.sup else None
                if pid:
                    watcher_pids.add(pid)
                    hosts = tcp_remote_hosts(pid)
                    samples += 1
                    NET["watcher"] += [h for h in (hosts or []) if not h.startswith("127.")]
    finally:
        stop.set()
        thread.join(120)
    with db.Store(home, base).connect() as conn:
        rows = actionlog.rows(conn, limit=100000)
    repos_after, files_after = capture(args.root), files(args.root)
    left = remove_fixture(base)
    runs = [r for r in rows if r["node"] == "aitools-watcher" and r["kind"] == "run"]
    count = lambda kind: len([r for r in rows if r["kind"] == kind])
    beats = sorted({r["code"] for r in rows if r["kind"] == "heartbeat"})
    changed_repos = sorted(k for k in set(repos_before) | set(repos_after) if repos_before.get(k) != repos_after.get(k))
    changed_files = sorted(k for k in set(files_before) | set(files_after) if files_before.get(k) != files_after.get(k))
    lines += ["data root (disposable): %s, removed afterwards: %s" % (home, "yes" if not left else "NO %s" % left),
              "core thread stopped: %s" % (not thread.is_alive()),
              "action log rows: %d; watcher runs: %d (%s); self-checks: %d; heartbeats: %d (%s); dispatch runs: %d" % (
                  len(rows), len(runs), ", ".join(sorted({r["code"] for r in runs})) or "none", count("health"),
                  count("heartbeat"), ", ".join(beats) or "none",
                  len([r for r in rows if r["node"] == "alert-dispatch" and r["kind"] == "job_run"])),
              "spy channel calls (nothing sent anywhere): %s" % spy.calls,
              "watcher processes seen: %d; TCP table samples: %d" % (len(watcher_pids), samples),
              "non-loopback network attempts: core process %d %s; watcher %d %s" % (
                  len(NET["core"]), NET["core"][:5], len(NET["watcher"]), NET["watcher"][:5]),
              "repositories compared: %d; changed: %s" % (len(repos_before), changed_repos or "none"),
              "files compared: %d; changed: %s" % (len(files_before), changed_files[:50] or "none")]
    ok = (not changed_repos and not changed_files and runs and not thread.is_alive() and not NET["core"]
          and not NET["watcher"] and samples > 0)
    lines.append("RESULT: %s" % ("IDENTICAL, NO NETWORK" if ok else "DIFFERENT, NETWORK OR INCOMPLETE"))
    text = "\n".join(lines) + "\n"
    Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
