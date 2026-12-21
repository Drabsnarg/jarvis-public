"""v1.1.21 Fix 3 (WATCH LIST 8): ONE bounded reproduction harness for "the live dashboard hangs under test load".

What it does (nothing is written under C:\\Jarvis; the live DB is opened mode=ro):
- Starts a LIVE-LIKE dashboard in a child process: the same jarvis_gui GuiServer + RuntimeView + the production
  (psutil) telemetry provider, on a scratch home and port 0. The child calls the real
  jarvis_services.dashboard.self_check() every 2 s and records its latency (5 s timeout = a missed beat).
- Phases: baseline (120 s) -> load (24 CPU spinners + 1 disk churner as in the v1.1.8 M1 "load24" runs, while
  test_system_monitor_browser and then test_private_access_browser run; load capped at 900 s) -> recovery (120 s).
- Watches the REAL live dashboard read-only the whole time: GET /healthz latency every 5 s, beat age every 15 s.
  GUARD: live beat age > 60 s, or 3 failed live healthz in a row -> stop all load at once (it must never push the
  live dashboard toward STALE_S = 90 s and max_restarts).
Output: one JSON + text summary in 70_LOGS. Run alone (no other suite), NORMAL priority, python -B.
"""
import http.client
import json
import os
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import threading
import time

sys.dont_write_bytecode = True
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC, TESTS, LOGS = (os.path.join(REPO, d) for d in ("20_SRC", "40_TESTS", "70_LOGS"))
SCRATCH = os.path.join(LOGS, "fix3_scratch")  # audit LOW 2 (v1.1.22): every scratch folder stays under 70_LOGS
LIVE_DB = r"C:\Jarvis\home\data\jarvis.db"

def _scratch():
    os.makedirs(SCRATCH, exist_ok=True)
    return SCRATCH


SPIN = "import time\nend=time.time()+%d\nwhile time.time()<end:\n  sum(i*i for i in range(20000))\n"
CHURN = ("import os,time\nend=time.time()+%d\np=os.path.join(%r,'churn.bin')\nb=os.urandom(1<<22)\n"
         "while time.time()<end:\n  f=open(p,'wb')\n  [f.write(b) for _ in range(16)]\n  f.flush()\n  os.fsync(f.fileno())\n"
         "  f.close()\n  os.remove(p)\n")
BASE_S, LOAD_CAP_S, RECOVER_S = 120, 900, 120


def child(outfile, portfile):
    """The live-like dashboard + its self-check sampler (runs until stdin closes)."""
    sys.path.insert(0, SRC)
    from jarvis_gui import runtime, server as gui_server, telemetry, windows_telemetry
    from jarvis_services import dashboard as svc
    base = tempfile.mkdtemp(prefix="jx-fix3-", dir=_scratch())
    home = os.path.join(base, "home")
    os.makedirs(home)
    view = runtime.RuntimeView(home, allowed_base=base)
    provider = telemetry.TelemetryProvider(windows_telemetry.production_collector())
    view.telemetry_provider = provider
    srv = gui_server.GuiServer(0, REPO, runtime_view=view, telemetry_provider=provider, label_reader=lambda p: "AITOOLS")
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.5}, daemon=True).start()
    with open(portfile, "w") as f:
        f.write(str(srv.server_port))
    stop = threading.Event()
    threading.Thread(target=lambda: (sys.stdin.read(), stop.set()), daemon=True).start()
    with open(outfile, "w", encoding="utf-8") as out:
        while not stop.is_set():
            t0 = time.monotonic()
            ok = svc.self_check(srv.server_port)
            out.write(json.dumps({"t": time.time(), "ok": ok, "s": round(time.monotonic() - t0, 3)}) + "\n")
            out.flush()
            stop.wait(2.0)
    srv.shutdown()


def live_healthz():
    t0 = time.monotonic()
    try:
        c = http.client.HTTPConnection("127.0.0.1", 8765, timeout=5)
        c.request("GET", "/healthz")
        r = c.getresponse()
        r.read(256)
        ok = r.status == 200
    except (OSError, http.client.HTTPException):
        ok = False
    return ok, round(time.monotonic() - t0, 3)


def live_beat_age():
    sys.path.insert(0, SRC)
    from jarvis_engine import dashboard as watch
    try:
        conn = sqlite3.connect("file:%s?mode=ro" % LIVE_DB.replace("\\", "/"), uri=True, timeout=5)
        try:
            return watch.beat_age_s(conn, time.time())
        finally:
            conn.close()
    except Exception as ex:  # a locked/unreadable DB is recorded, never retried in a loop
        return "err:" + type(ex).__name__


def summary(rows):
    if not rows:
        return {}
    lat = [r["s"] for r in rows]
    fails = [r for r in rows if not r["ok"]]
    streak = best = 0.0
    prev = None
    for r in rows:  # longest wall-clock run with no passing self-check (what STALE_S measures)
        if not r["ok"]:
            prev = prev if prev is not None else r["t"]
            best = max(best, r["t"] + r["s"] - prev)
        else:
            prev = None
    return {"n": len(rows), "fail": len(fails), "p50_s": statistics.median(lat),
            "p95_s": sorted(lat)[int(0.95 * (len(lat) - 1))], "max_s": max(lat), "longest_no_pass_s": round(best, 1)}


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--child":
        return child(sys.argv[2], sys.argv[3])
    stamp = time.strftime("%Y%m%d-%H%M%S")
    work = tempfile.mkdtemp(prefix="jx-fix3-run-", dir=_scratch())
    selfcheck, portfile = os.path.join(work, "selfcheck.jsonl"), os.path.join(work, "port")
    env = dict(os.environ, ProgramFiles=r"C:\Program Files", ProgramW6432=r"C:\Program Files")
    env["ProgramFiles(x86)"] = r"C:\Program Files (x86)"
    kid = subprocess.Popen([sys.executable, "-B", os.path.abspath(__file__), "--child", selfcheck, portfile],
                           stdin=subprocess.PIPE, cwd=work)
    while not os.path.exists(portfile):
        time.sleep(0.2)
    marks, live, guard = {}, [], {"tripped": None}
    stop_live = threading.Event()
    hogs, tests = [], []

    def stop_load(why):
        if guard["tripped"] is None:
            guard["tripped"] = why
        for p in hogs + tests:
            if p.poll() is None:
                p.kill()

    def watch_live():
        bad, n = 0, 0
        while not stop_live.is_set():
            ok, s = live_healthz()
            row = {"t": time.time(), "ok": ok, "s": s}
            if n % 3 == 0:
                row["beat_age_s"] = live_beat_age()
            n += 1
            live.append(row)
            bad = 0 if ok else bad + 1
            age = row.get("beat_age_s")
            if bad >= 3 or (isinstance(age, (int, float)) and age > 60):
                stop_load("live guard: %s" % ("3 failed healthz" if bad >= 3 else "beat age %s s" % age))
            stop_live.wait(5)
    threading.Thread(target=watch_live, daemon=True).start()

    marks["baseline_start"] = time.time()
    time.sleep(BASE_S)
    marks["load_start"] = time.time()
    hogs.extend(subprocess.Popen([sys.executable, "-I", "-B", "-c", SPIN % LOAD_CAP_S], cwd=work,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for _ in range(24))
    hogs.append(subprocess.Popen([sys.executable, "-I", "-B", "-c", CHURN % (LOAD_CAP_S, work)], cwd=work,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    results = {}
    for mod in ("test_system_monitor_browser", "test_private_access_browser"):
        if guard["tripped"] or time.time() - marks["load_start"] > LOAD_CAP_S:
            results[mod] = "not run (%s)" % (guard["tripped"] or "load cap")
            continue
        log = os.path.join(work, mod + ".txt")
        with open(log, "w") as f:
            p = subprocess.Popen([sys.executable, "-B", "-m", "unittest", mod], cwd=TESTS, env=env, stdout=f,
                                 stderr=subprocess.STDOUT)
            tests.append(p)
            left = LOAD_CAP_S - (time.time() - marks["load_start"])
            try:
                p.wait(timeout=max(1, left))
            except subprocess.TimeoutExpired:
                p.kill()
        tail = [l.strip() for l in open(log, encoding="utf-8", errors="replace") if l.startswith(("Ran ", "OK", "FAILED"))]
        results[mod] = "exit %s; %s" % (p.returncode, " | ".join(tail))
    stop_load(guard["tripped"])  # the load ends with the tests (or the cap, or the guard)
    marks["load_end"] = time.time()
    time.sleep(RECOVER_S)
    marks["end"] = time.time()
    stop_live.set()
    kid.stdin.close()
    kid.wait(timeout=30)
    rows = [json.loads(l) for l in open(selfcheck, encoding="utf-8")]

    def phase(rs, a, b):
        return summary([r for r in rs if marks[a] <= r["t"] < marks[b]])
    out = {"stamp": stamp, "marks": marks, "guard": guard["tripped"], "tests_under_load": results,
           "logical_cpus": os.cpu_count(), "load": "24 spinners + 1 disk churner",
           "live_like_selfcheck": {p: phase(rows, a, b) for p, a, b in (("baseline", "baseline_start", "load_start"),
                                                                        ("load", "load_start", "load_end"),
                                                                        ("recovery", "load_end", "end"))},
           "live_healthz": {p: phase(live, a, b) for p, a, b in (("baseline", "baseline_start", "load_start"),
                                                                  ("load", "load_start", "load_end"),
                                                                  ("recovery", "load_end", "end"))},
           "live_beat_age_max_s": max([r["beat_age_s"] for r in live if isinstance(r.get("beat_age_s"), (int, float))] or [None]),
           "live_beat_age_errors": [r["beat_age_s"] for r in live if isinstance(r.get("beat_age_s"), str)]}
    path = os.path.join(LOGS, "v1121_fix3_harness.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    with open(os.path.join(LOGS, "v1121_fix3_harness_selfcheck.jsonl"), "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r) + "\n" for r in rows)
    with open(os.path.join(LOGS, "v1121_fix3_harness_live.jsonl"), "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r) + "\n" for r in live)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
