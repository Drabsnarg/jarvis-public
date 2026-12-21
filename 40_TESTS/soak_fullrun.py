"""Full-run soak (D33 part 10): the real core over a disposable data root for N minutes (default 30)
with the prospecting team ON (test data only), plus skills, memory, the research agent and the FAKE
local lane exercised; T: unchanged and no real network. Not a test module.

python -B 40_TESTS\\soak_fullrun.py [--minutes 30] [--root T:\\010_AITOOLS] [--out 70_LOGS\\fullrun_soak.txt]

As soak_step5.py (the committed registry with only the team's test arguments changed: fixture source,
placeholder renderer, one area and category; model lanes off), plus at the start: a memory file
imported into staging, a skill imported into quarantine, a research request (the REAL research agent
process runs once and leaves an idea waiting for AI); and every minute one call through the local
lane answered by a FAKE local transport (nothing listens on 127.0.0.1:11434). Network proof: the
core process's audit hook and the TCP table of every service process (watcher, team, research agent).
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
from engine_support import remove_fixture  # noqa: E402
from fullrun_fixtures import local_calls  # noqa: E402
from soak_step3 import files, tempfile_dir  # noqa: E402
from soak_step4 import NET, Spy, SpyChannels, _hook, tcp_remote_hosts  # noqa: E402
from soak_step5 import soak_registry  # noqa: E402
from test_gui_live import capture  # noqa: E402
from jarvis_engine import (actionlog, approval_queue as aq, config, core, db, local, memory, registry, research,  # noqa: E402
                           skills, team)
from jarvis_gui import collect  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=30.0)
    ap.add_argument("--root", default=r"T:\010_AITOOLS")
    ap.add_argument("--out", default=str(HERE.parent / "70_LOGS" / "fullrun_soak.txt"))
    args = ap.parse_args(argv)
    if not collect.label_check(args.root)["ok"]:
        print("STOP: %s is not the AITOOLS drive." % args.root)
        return 2
    sys.addaudithook(_hook)
    lines = ["Full-run soak %s, %.1f minutes, root %s: team ON (test data), memory, skills, research agent and the fake "
             "local lane exercised" % (dt.datetime.now().astimezone().isoformat(timespec="seconds"), args.minutes,
                                       args.root)]
    repos_before, files_before = capture(args.root), files(args.root)
    base = tempfile_dir()
    home = os.path.join(base, "home")
    reg_path, cfg_path = soak_registry(base)
    cfg = config.load(cfg_path)
    reg = registry.load(reg_path, agents=tuple(cfg.agents), job_functions=tuple(core.JOB_FUNCTIONS))
    lines.append("registry problems at load: %s" % (reg.load_problems or "none"))
    store = db.Store(home, base)
    src = os.path.join(base, "src")
    os.makedirs(os.path.join(src, "skill"))
    Path(src, "notes.md").write_text("# Shop\nRosa opens at 7.\n\n# Car\nOil change in March.\n", encoding="utf-8")
    Path(src, "skill", "SKILL.md").write_text("---\nname: soak-skill\ndescription: A made-up soak skill.\n---\nText.\n",
                                              encoding="utf-8")
    with store.connect() as conn:
        log = actionlog.ActionLog(conn, list(team.MEMBERS) + ["jarvis", research.AGENT])
        team.set_enabled(conn, log, True, "cj_cli")
        local.switch(conn, log, True, "cj_cli")
        staged = memory.import_file(conn, log, os.path.join(src, "notes.md"), source="soak", actor="cj_cli")
        skills.import_source(conn, log, os.path.join(src, "skill"))
        research.request(conn, log, "Weekend lawn care in Springfield", "cj_cli", time.time())
    spy = Spy()
    c = core.Core(home, reg, allowed_base=base, cfg=cfg, channels=SpyChannels(spy))
    thread, stop = core.run_in_thread(c)
    started, samples, pids, local_ok = time.monotonic(), 0, {}, 0
    watched = ("aitools-watcher", research.AGENT) + team.MEMBERS
    try:
        while time.monotonic() - started < args.minutes * 60 and thread.is_alive():
            time.sleep(5)
            if c.sup:
                for name in watched:
                    pid = (c.sup.status().get(name) or {}).get("pid")
                    if pid and (name == research.AGENT or int(time.monotonic() - started) % 60 < 5):
                        pids.setdefault(name, set()).add(pid)
                        hosts = tcp_remote_hosts(pid)
                        samples += 1
                        NET["watcher"] += [(name, h) for h in (hosts or []) if not h.startswith("127.")]
            if int(time.monotonic() - started) % 60 < 5:
                local_ok += sum(local_calls(store, 1))
    finally:
        stop.set()
        thread.join(120)
    with store.connect() as conn:
        rows = actionlog.rows(conn, limit=200000)
        drafts, ideas = aq.counts(conn, "outreach_draft"), aq.counts(conn, "research_idea")
        deliveries = conn.execute("SELECT COUNT(*) FROM alert_delivery").fetchone()[0]
        provider_attempts = conn.execute("SELECT provider, COUNT(*) FROM call_log WHERE attempt_no > 0 GROUP BY provider"
                                         ).fetchall()
        mem, sk = memory.counts(conn), skills.listing(conn)
    repos_after, files_after = capture(args.root), files(args.root)
    left = remove_fixture(base)
    exits = [(r["node"], r["exit_code"]) for r in rows if r["kind"] == "exit" and r["node"] != research.AGENT]
    changed_repos = sorted(k for k in set(repos_before) | set(repos_after) if repos_before.get(k) != repos_after.get(k))
    changed_files = sorted(k for k in set(files_before) | set(files_after) if files_before.get(k) != files_after.get(k))
    lines += ["data root (disposable): %s, removed afterwards: %s" % (home, "yes" if not left else "NO %s" % left),
              "core thread stopped: %s" % (not thread.is_alive()),
              "action log rows: %d; unexpected exits: %s" % (len(rows), exits or "none"),
              "website samples: %s; research ideas: %s" % (drafts, ideas),
              "memory: %s (staged at start: %d); skills: %s" % (mem, staged[0], [(s["name"], s["state"]) for s in sk]),
              "model attempts by provider: %s (the local ones answered by a FAKE local transport: %d)" % (
                  dict(provider_attempts), local_ok),
              "spy channel calls (nothing sent anywhere): %s; delivery rows: %d" % (spy.calls, deliveries),
              "processes watched: %s; TCP table samples: %d" % ({k: len(v) for k, v in pids.items()}, samples),
              "non-loopback network attempts: core process %d %s; services %d %s" % (
                  len(NET["core"]), NET["core"][:5], len(NET["watcher"]), NET["watcher"][:5]),
              "repositories compared: %d; changed: %s" % (len(repos_before), changed_repos or "none"),
              "files compared: %d; changed: %s" % (len(files_before), changed_files[:50] or "none")]
    ok = (not changed_repos and not changed_files and not thread.is_alive() and not NET["core"] and not NET["watcher"]
          and samples > 0 and drafts["waiting_for_ai"] == 3 and ideas["waiting_for_ai"] == 1 and drafts["approved"] == 0
          and set(p for p, _n in provider_attempts) <= {"ollama"} and local_ok > 0 and not reg.load_problems
          and not exits and mem["staged"] == staged[0] and sk and sk[0]["state"] == "quarantined")
    lines.append("RESULT: %s" % ("IDENTICAL, NO NETWORK" if ok else "DIFFERENT, NETWORK OR INCOMPLETE"))
    text = "\n".join(lines) + "\n"
    Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
