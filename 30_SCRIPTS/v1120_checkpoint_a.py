"""v1.1.20 session 1, Checkpoint A: research-helper live, on a SCRATCH data root (dev instance).

Never C:\\Jarvis, never the live database, never port 8765/8766: no server is started at all. The
real production pieces run: chat's `/agent template research-helper` and CJ's confirm (actor
cj_cli on the scratch DB), a queued task, agent_work.run_task (the core's own task runner) with
production.real_engine, production.public_fetch (public HTTPS pages through public_fetch) and CJ's
loopback SearXNG (searxng_local, D95). Real web traffic: the local SearXNG and the public pages the
agent chooses. The model is the local qwen3:8b unless --mode claude (the built-in `claude -p`).

Pass: steps > 0, real web_search and web_fetch tool_ok rows in the Activity log, and the report's
"Sources actually retrieved" list equals the task's agent_job_source rows exactly.

  python 30_SCRIPTS/v1120_checkpoint_a.py --question "..." --outdir C:/Users/cdreh/_investigations/V1120_S1
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "20_SRC"))
sys.path.insert(0, str(REPO / "40_TESTS"))
from engine_support import FakeVolumes  # noqa: E402  (fake drive labels for the scratch root only)
from jarvis_engine import (actionlog, agent_work, agents, chat, config, db, local, pause, production,  # noqa: E402
                           research_desk)


class NoKeys:
    def read(self, target):
        return None

    def present(self, provider_id):
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--question", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--endpoint", default="http://127.0.0.1:8888/search")
    ap.add_argument("--mode", choices=("local", "claude"), default="local")
    ap.add_argument("--claude-exe", default="")
    a = ap.parse_args()
    outdir = Path(a.outdir).resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    base = tempfile.mkdtemp(prefix="jx-v1120-cpA-")
    home = os.path.join(base, "home")
    os.chdir(base)
    raw = json.loads((REPO / "20_SRC" / "jarvis_engine" / "default_config.json").read_text(encoding="utf-8"))
    raw["providers"]["ollama"].update(model="qwen3:8b", timeout_s=300)
    if a.mode == "claude":
        raw["providers"]["claude"].update(enabled=True, executable=a.claude_exe, cap_per_day=25, timeout_s=300)
    cfg = config.load(raw)
    vols = FakeVolumes()
    store = db.Store(home, base, vols)
    evidence = {"question": a.question, "mode": a.mode, "scratch": base, "endpoint": a.endpoint}
    try:
        with store.connect() as conn:
            log = actionlog.ActionLog(conn, ["jarvis"])
            local.switch(conn, log, a.mode == "local", "cj_cli")
            research_desk.configure(conn, a.endpoint)
            ah = agents.Home(home, base, vols)
            chat.send(conn, log, "/agent template research-helper", "cj_cli")
            mid = conn.execute("SELECT id FROM chat_message WHERE draft IS NOT NULL ORDER BY id DESC LIMIT 1").fetchone()[0]
            chat.confirm(conn, log, ah, mid, "cj_cli")
            if a.mode == "claude":
                agents.edit(conn, log, ah, "research-helper", {"model": "claude"}, "cj_cli")
            task_id = agents.task_create(conn, log, "research-helper", a.question, "chat", "cj_cli")
            core = SimpleNamespace(home=home, allowed_base=base, resolver=vols, agent_fetch=production.public_fetch(),
                                   label_of=None, gmail=None, wall=time.time, agent_worker=None,
                                   tree=SimpleNamespace(nodes=lambda: ["jarvis"]),
                                   models_engine=production.real_engine(cfg, store, pause.PauseSwitch(store), NoKeys()))
            t0 = time.time()
            agent_work.run_task(core, conn, agents.get_task(conn, task_id))
            evidence["seconds"] = round(time.time() - t0)
            task = agents.get_task(conn, task_id)
            evidence["task"] = {k: task.get(k) for k in ("state", "why", "steps", "result")}
            evidence["activity"] = [{"code": r["code"], "detail": r["detail"]} for r in actionlog.rows(conn, limit=500)
                                    if r["code"] in ("tool_ok", "tool_refused", "agent_done", "agent_no_tool_use",
                                                     "agent_refused", "agent_failed")]
            rows = sorted(u for (u,) in conn.execute("SELECT url FROM agent_job_source WHERE task_id=?", (task_id,)))
            evidence["agent_job_source"] = rows
            calls = conn.execute("SELECT provider_kind, outcome, COUNT(*) FROM call_log WHERE attempt_no > 0 "
                                 "GROUP BY provider_kind, outcome").fetchall()
            evidence["model_calls"] = [list(c) for c in calls]
            report = None
            if task.get("result"):
                report = Path(ah.folder("research-helper", "output"), task["result"]).read_text(encoding="utf-8")
                (outdir / "checkpointA_research_helper_report.md").write_text(report, encoding="utf-8")
            listed = []
            if report and "## Sources actually retrieved by this job" in report:
                listed = sorted(l[2:].strip() for l in report.split("## Sources actually retrieved by this job")[1].splitlines()
                                if l.startswith("- "))
            evidence["report_sources"] = listed
            searched = any(x["code"] == "tool_ok" and "tool=web_search" in x["detail"] for x in evidence["activity"])
            fetched = any(x["code"] == "tool_ok" and "tool=web_fetch" in x["detail"] for x in evidence["activity"])
            evidence["checks"] = {"steps_gt_0": bool(task.get("steps")), "real_web_search": searched,
                                  "real_web_fetch": fetched, "citations_equal_job_sources": bool(rows) and listed == rows}
            evidence["pass"] = all(evidence["checks"].values())
    finally:
        os.chdir(str(REPO))
        shutil.rmtree(base, ignore_errors=True)
    (outdir / "checkpointA_evidence.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(json.dumps({k: evidence.get(k) for k in ("task", "checks", "pass", "seconds", "model_calls")}, indent=2))


if __name__ == "__main__":
    main()
