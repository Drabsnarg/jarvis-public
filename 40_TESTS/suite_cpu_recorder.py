"""v1.1.24 (D124): record what loads the machine while a full suite runs.

Every INTERVAL_S one CSV row: total CPU %, the top 5 processes by CPU % (name:pid:pct, as a percent of
the whole machine, so 100 = every logical CPU busy), GPU util % and VRAM (nvidia-smi), the live Jarvis
healthz result (5 s timeout) and the core heartbeat age (read-only SQLite on the live database,
--live-db, default C:/Jarvis/home/data/jarvis.db; always opened mode=ro).
Only process names and numbers are written: no command lines, window titles or mail text.

Not a test module (no test_ prefix). Run with python -B (it reads C:\\Jarvis):
  python -B suite_cpu_recorder.py record --out <csv> --src <repo 20_SRC> [--stop-file <path>] [--live-db <path>]
  python -B suite_cpu_recorder.py summarize <csv>
It records until killed or until the stop file exists. It changes nothing.
"""
import argparse
import csv
import os
import re
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request

COLUMNS = ["time", "cpu_total_pct", "top1", "top2", "top3", "top4", "top5",
           "gpu_util_pct", "vram_used_mib", "vram_total_mib", "healthz", "beat_age_s"]
INTERVAL_S = 10
HEALTHZ = "http://127.0.0.1:8765/healthz"
LIVE_DB = "C:/Jarvis/home/data/jarvis.db"
IDLE = {"System Idle Process"}
V1123_D4 = "v1.1.23 D4: 5 missed of 75, heartbeat 135 s"


def top_processes(procs, cpu_count, n=5):
    """procs: (name, pid, psutil cpu_percent, which is per-CPU and can pass 100). Top n as name:pid:pct."""
    busy = sorted((p for p in procs if p[0] not in IDLE and p[2] > 0), key=lambda p: -p[2])[:n]
    return ["%s:%d:%.1f" % (re.sub(r"[:,\s]", "_", name), pid, pct / cpu_count) for name, pid, pct in busy]


def parse_gpu(text):
    m = re.match(r"\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", text or "")
    return m.groups() if m else ("", "", "")


def write_rows(f, rows, header=False):
    w = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
    if header:
        w.writeheader()
    for r in rows:
        w.writerow(r)


def _num(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def summarize(rows):
    s = {"samples": len(rows), "peak_cpu": None, "peak_time": None, "peak_top": [], "worst_beat": None,
         "worst_beat_time": None, "beat_unreadable": 0, "healthz_missed": 0, "healthz_total": len(rows), "leaders": []}
    seen = {}
    for r in rows:
        cpu = _num(r.get("cpu_total_pct"))
        if cpu is not None and (s["peak_cpu"] is None or cpu > s["peak_cpu"]):
            s["peak_cpu"], s["peak_time"] = cpu, r["time"]
            s["peak_top"] = [r["top%d" % i] for i in range(1, 6) if r.get("top%d" % i)]
        beat = _num(r.get("beat_age_s"))
        if beat is None:
            s["beat_unreadable"] += 1
        elif s["worst_beat"] is None or beat > s["worst_beat"]:
            s["worst_beat"], s["worst_beat_time"] = beat, r["time"]
        if r.get("healthz") != "200":
            s["healthz_missed"] += 1
        for i in range(1, 6):
            cell = r.get("top%d" % i) or ""
            parts = cell.rsplit(":", 2)
            if len(parts) == 3:
                n, peak = seen.get(parts[0], (0, 0.0))
                seen[parts[0]] = (n + 1, max(peak, float(parts[2])))
    s["leaders"] = sorted(((name, n, peak) for name, (n, peak) in seen.items()), key=lambda x: (-x[1], -x[2]))
    return s


def format_summary(s):
    if not s["samples"]:
        return "no samples recorded"
    lines = ["samples %d (every %d s)" % (s["samples"], INTERVAL_S),
             "peak CPU %.1f%% at %s; top then: %s" % (s["peak_cpu"], s["peak_time"], ", ".join(s["peak_top"]) or "-"),
             "worst heartbeat age %s s at %s (unreadable %d)" % (
                 "%.1f" % s["worst_beat"] if s["worst_beat"] is not None else "-", s["worst_beat_time"] or "-",
                 s["beat_unreadable"]),
             "missed healthz %d of %d" % (s["healthz_missed"], s["healthz_total"]),
             "compare: " + V1123_D4,
             "processes most often in the top 5 (name: samples, peak % of machine):"]
    lines += ["  %s: %d, %.1f" % lead for lead in s["leaders"][:10]]
    return "\n".join(lines)


def _healthz():
    try:
        with urllib.request.urlopen(HEALTHZ, timeout=5) as r:
            return str(r.status)
    except urllib.error.HTTPError as e:
        return str(e.code)
    except Exception:
        return "no answer"


def _beat(dashboard, live_db=LIVE_DB):
    try:
        uri = "file:%s?mode=ro" % urllib.request.pathname2url(os.path.abspath(live_db))
        c = sqlite3.connect(uri, uri=True, timeout=5)
        try:
            return "%.1f" % dashboard.beat_age_s(c, time.time())
        finally:
            c.close()
    except Exception as e:
        return "error " + type(e).__name__


def _gpu():
    try:
        cp = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total",
                             "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
        return parse_gpu(cp.stdout)
    except Exception:
        return ("", "", "")


def record(out, src, stop_file=None, live_db=LIVE_DB):
    sys.path.insert(0, src)
    import psutil
    from jarvis_engine import dashboard
    cpus = psutil.cpu_count() or 1
    cache = {}
    psutil.cpu_percent(None)
    new = not os.path.exists(out)
    while not (stop_file and os.path.exists(stop_file)):
        for p in psutil.process_iter(["name"]):
            if p.pid not in cache:
                cache[p.pid] = p
                try:
                    p.cpu_percent(None)  # primes; the next call measures since now
                except psutil.Error:
                    pass
        time.sleep(INTERVAL_S)
        procs = []
        for pid, p in list(cache.items()):
            try:
                procs.append((p.info.get("name") or "?", pid, p.cpu_percent(None)))
            except psutil.Error:
                cache.pop(pid, None)
        gpu = _gpu()
        r = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "cpu_total_pct": "%.1f" % psutil.cpu_percent(None),
             "gpu_util_pct": gpu[0], "vram_used_mib": gpu[1], "vram_total_mib": gpu[2],
             "healthz": _healthz(), "beat_age_s": _beat(dashboard, live_db)}
        top = top_processes(procs, cpus)
        for i in range(5):
            r["top%d" % (i + 1)] = top[i] if i < len(top) else ""
        with open(out, "a", newline="", encoding="utf-8") as f:
            write_rows(f, [r], header=new)
        new = False


def build_parser():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record")
    r.add_argument("--out", required=True)
    r.add_argument("--src", required=True)
    r.add_argument("--stop-file")
    r.add_argument("--live-db", default=LIVE_DB, help="the live jarvis.db, opened read-only (default %(default)s)")
    s = sub.add_parser("summarize")
    s.add_argument("csv")
    return ap


def main(argv=None):
    a = build_parser().parse_args(argv)
    if a.cmd == "record":
        record(a.out, a.src, a.stop_file, a.live_db)
    else:
        with open(a.csv, newline="", encoding="utf-8") as f:
            print(format_summary(summarize(list(csv.DictReader(f)))))


if __name__ == "__main__":
    main()
