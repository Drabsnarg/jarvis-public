"""Step 5 soak: the real core over a disposable data root for N minutes (default 30) with the
prospecting team switched ON, T: unchanged, and no real network. Not a test module.

python -B 40_TESTS\\soak_step5.py [--minutes 30] [--root T:\\010_AITOOLS] [--out 70_LOGS\\step5_soak.txt]

As soak_step4.py (the committed registry: the real aitools-watcher, the self-check and the Step 4
jobs wired to SPY channels that only count calls), plus the three team services. Their registry
entries are the committed ones (same modules, same pins) with only their test arguments changed: the
fixture search source and the placeholder renderer instead of "none", and a config that is the
shipped one with one area and category set (the model lane stays OFF, so every AI step is refused
and the items wait for AI). The team is switched on in the DB at the start. "No real network":
- an audit hook in this (the core's) process counts every non-loopback connect or name lookup;
- every 60 s the TCP table (read-only) is read for connections owned by the watcher and by each
  team process; any non-loopback one is counted.
Writes the report to --out. Exit 0 only if nothing on T: changed, the watcher ran, the team made
its items, nothing was sent (no delivery row, nothing approved) and both network counts are 0.
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "20_SRC"))
from engine_support import remove_fixture  # noqa: E402
from soak_step3 import files, tempfile_dir  # noqa: E402
from soak_step4 import NET, Spy, SpyChannels, _hook, tcp_remote_hosts  # noqa: E402
from team_support import fixture_data  # noqa: E402
from test_gui_live import capture  # noqa: E402
from jarvis_engine import actionlog, approval_queue as aq, config, core, db, registry, team  # noqa: E402
from jarvis_gui import collect  # noqa: E402


def soak_registry(folder):
    """The committed registry with only the team's test arguments changed (same modules, same pins)."""
    shipped = json.loads(Path(registry.REGISTRY_PATH).read_text(encoding="utf-8"))
    cfg = json.loads(Path(config.DEFAULT_CONFIG).read_text(encoding="utf-8"))
    cfg["prospecting"].update(areas=["Springfield"], categories=["bakery"], tick_s=5)
    cfg_path, fx_path = os.path.join(folder, "config.json"), os.path.join(folder, "fixture.json")
    Path(cfg_path).write_text(json.dumps(cfg), encoding="utf-8")
    Path(fx_path).write_text(json.dumps(fixture_data()), encoding="utf-8")
    s = shipped["services"]
    s[team.MANAGER]["args"] = ["--config", cfg_path]
    s[team.FINDER]["args"] = ["--source", "fixture:" + fx_path, "--poll", "1", "--config", cfg_path]
    s[team.MAKER]["args"] = ["--renderer", "placeholder", "--poll", "1", "--config", cfg_path]
    path = os.path.join(folder, "registry.json")
    Path(path).write_text(json.dumps(shipped, indent=2), encoding="utf-8")
    return path, cfg_path


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=30.0)
    ap.add_argument("--root", default=r"T:\010_AITOOLS")
    ap.add_argument("--out", default=str(HERE.parent / "70_LOGS" / "step5_soak.txt"))
    args = ap.parse_args(argv)
    if not collect.label_check(args.root)["ok"]:
        print("STOP: %s is not on the AITOOLS drive." % args.root)
        return 2
    sys.addaudithook(_hook)
    lines = ["Step 5 soak %s, %.1f minutes, root %s, prospecting team ON (fixture source, placeholder renderer, model "
             "lane off)" % (dt.datetime.now().astimezone().isoformat(timespec="seconds"), args.minutes, args.root)]
    repos_before, files_before = capture(args.root), files(args.root)
    base = tempfile_dir()
    home = os.path.join(base, "home")
    reg_path, cfg_path = soak_registry(base)
    cfg = config.load(cfg_path)
    reg = registry.load(reg_path, agents=tuple(cfg.agents), job_functions=tuple(core.JOB_FUNCTIONS))
    lines.append("registry problems at load: %s" % (reg.load_problems or "none"))
    with db.Store(home, base).connect() as conn:
        team.set_enabled(conn, actionlog.ActionLog(conn, team.MEMBERS), True, "cj_cli")
    spy = Spy()
    c = core.Core(home, reg, allowed_base=base, cfg=cfg, channels=SpyChannels(spy))
    thread, stop = core.run_in_thread(c)
    started, samples, pids = time.monotonic(), 0, {}
    watched = ("aitools-watcher",) + team.MEMBERS
    try:
        while time.monotonic() - started < args.minutes * 60 and thread.is_alive():
            time.sleep(5)
            if int(time.monotonic() - started) % 60 < 5 and c.sup:
                for name in watched:
                    pid = (c.sup.status().get(name) or {}).get("pid")
                    if pid:
                        pids.setdefault(name, set()).add(pid)
                        hosts = tcp_remote_hosts(pid)
                        samples += 1
                        NET["watcher"] += [(name, h) for h in (hosts or []) if not h.startswith("127.")]
    finally:
        stop.set()
        thread.join(120)
    with db.Store(home, base).connect() as conn:
        rows = actionlog.rows(conn, limit=200000)
        counts = aq.counts(conn)
        prospects = dict(conn.execute("SELECT state, COUNT(*) FROM prospect GROUP BY state").fetchall())
        deliveries = conn.execute("SELECT COUNT(*) FROM alert_delivery").fetchone()[0]
        refusals = conn.execute("SELECT COUNT(*) FROM call_log WHERE purpose = 'sample_copy' AND attempt_no = 0").fetchone()[0]
        attempts = conn.execute("SELECT COUNT(*) FROM call_log WHERE attempt_no > 0").fetchone()[0]
    repos_after, files_after = capture(args.root), files(args.root)
    left = remove_fixture(base)
    runs = [r for r in rows if r["node"] == "aitools-watcher" and r["kind"] == "run"]
    team_runs = {n: len([r for r in rows if r["node"] == n and r["kind"] == "run"]) for n in team.MEMBERS}
    exits = [(r["node"], r["exit_code"]) for r in rows if r["kind"] == "exit"]
    ai_cap = len([r for r in rows if r["kind"] == "refuse" and r["code"] == "ai_cap"])
    changed_repos = sorted(k for k in set(repos_before) | set(repos_after) if repos_before.get(k) != repos_after.get(k))
    changed_files = sorted(k for k in set(files_before) | set(files_after) if files_before.get(k) != files_after.get(k))
    lines += ["data root (disposable): %s, removed afterwards: %s" % (home, "yes" if not left else "NO %s" % left),
              "core thread stopped: %s" % (not thread.is_alive()),
              "action log rows: %d; watcher runs: %d; team run rows: %s; unexpected exits: %s" % (
                  len(rows), len(runs), team_runs, exits or "none"),
              "prospects: %s; approval queue: %s" % (prospects, counts),
              "AI steps refused by the node's own budget (cap 0, action log): %d; refused by the wrapper (call log): %d; "
              "attempts that reached a provider: %d" % (ai_cap, refusals, attempts),
              "spy channel calls (nothing sent anywhere): %s; delivery rows: %d" % (spy.calls, deliveries),
              "processes watched: %s; TCP table samples: %d" % ({k: len(v) for k, v in pids.items()}, samples),
              "non-loopback network attempts: core process %d %s; services %d %s" % (
                  len(NET["core"]), NET["core"][:5], len(NET["watcher"]), NET["watcher"][:5]),
              "repositories compared: %d; changed: %s" % (len(repos_before), changed_repos or "none"),
              "files compared: %d; changed: %s" % (len(files_before), changed_files[:50] or "none")]
    ok = (not changed_repos and not changed_files and runs and not thread.is_alive() and not NET["core"]
          and not NET["watcher"] and samples > 0 and counts["waiting_for_ai"] == 3 and counts["approved"] == 0
          and attempts == 0 and ai_cap + refusals > 0 and not reg.load_problems and not exits)
    lines.append("RESULT: %s" % ("IDENTICAL, NO NETWORK" if ok else "DIFFERENT, NETWORK OR INCOMPLETE"))
    text = "\n".join(lines) + "\n"
    Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
