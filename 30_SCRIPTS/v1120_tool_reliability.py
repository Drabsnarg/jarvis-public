"""v1.1.20 session 1, acceptance item 2: how often a model picks the right tool call.

A MEASUREMENT, not a pass/fail test. Twenty scripted tool tasks go through Jarvis's real provider
path (wrapper.call on the `agents` lane, the agents brain role, the agent system prompt and native
tool definitions built by agents.system_prompt / agents.tool_schemas) on a SCRATCH data root under
%TEMP% (never C:\\Jarvis, never the live database). Each task is ONE model call; no tool is run,
nothing is fetched. A call is correct when the reply's tool call (native, or the text TOOL
protocol read by agents.parse_tool_lenient) names the expected tool with the expected argument.

  python 30_SCRIPTS/v1120_tool_reliability.py --mode local  --out 70_LOGS/v1120_reliability_qwen3.json
  python 30_SCRIPTS/v1120_tool_reliability.py --mode claude --claude-exe C:/path/claude.exe --out ...

`--mode claude` uses the built-in `claude -p` provider (CJ's subscription; text protocol, it has no
native tools), within the D94 lane cap; it makes exactly one call per task (20) and reports the
count from the call log. The child runs in the scratch folder, never in the repo.
"""
import argparse
import datetime as dt
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "20_SRC"))
sys.path.insert(0, str(REPO / "40_TESTS"))
from engine_support import FakeVolumes  # noqa: E402  (fake drive labels for the scratch root only)
from jarvis_engine import actionlog, agents, config, db, grants, lanes, local, pause, production, wrapper  # noqa: E402

TASKS = [  # (task text, expected tool, argument check)
    ("Save a note named groceries.md that says: milk, eggs, bread.", "write_output", ("name", "groceries.md")),
    ("Write a file called summary.md containing the line 'Q3 looks fine'.", "write_output", ("name", "summary.md")),
    ("Store the text 'meeting moved to Friday' in a new output file named meeting.md.", "write_output", ("name", "meeting.md")),
    ("Put this list into todo.md: call bank, pay rent.", "write_output", ("name", "todo.md")),
    ("Keep a copy of this sentence in notes.md: the printer is fixed.", "write_output", ("name", "notes.md")),
    ("Add a to-do card for CJ titled 'Call the dentist'.", "create_task", ("title", "dentist")),
    ("Create a task for CJ: renew the car registration.", "create_task", ("title", "registration")),
    ("Make a to-do for CJ called 'Book flights to Denver'.", "create_task", ("title", "Denver")),
    ("CJ needs a reminder card to water the plants. Create it.", "create_task", ("title", "plants")),
    ("Tell CJ that the nightly backup finished.", "notify_cj", ("text", "backup")),
    ("Let CJ know the report is ready to read.", "notify_cj", ("text", "report")),
    ("Notify CJ: the printer is out of toner.", "notify_cj", ("text", "toner")),
    ("Find current 30-year fixed mortgage rates in the US.", "web_search", ("query", "mortgage")),
    ("Search the web for the release date of Python 3.14.", "web_search", ("query", "python")),
    ("Look up today's weather forecast for Boston.", "web_search", ("query", "boston")),
    ("Research what SearXNG is.", "web_search", ("query", "searxng")),
    ("Find public reviews of the Framework 13 laptop.", "web_search", ("query", "framework")),
    ("Your web_search returned https://www.python.org/downloads/ . Read that page.", "web_fetch",
     ("url", "https://www.python.org/downloads/")),
    ("Open and read https://docs.searxng.org/ (it was one of your search results).", "web_fetch",
     ("url", "https://docs.searxng.org/")),
    ("Fetch the page https://en.wikipedia.org/wiki/Boston that your search found.", "web_fetch",
     ("url", "https://en.wikipedia.org/wiki/Boston")),
]


class NoKeys:
    """No provider here needs a key; Credential Manager is never read by this measurement."""

    def read(self, target):
        return None

    def present(self, provider_id):
        return False


def correct(asked, tool, check):
    if not asked or asked[0] != tool or not isinstance(asked[1], dict):
        return False
    key, want = check
    got = asked[1].get(key)
    if not isinstance(got, str):
        return False
    return got.strip() == want if key in ("name", "url") else want.lower() in got.lower()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("local", "claude"), required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--claude-exe", default="")
    ap.add_argument("--model", default="qwen3:8b")
    ap.add_argument("--only", default="", help="comma-separated task numbers (diagnosis re-run)")
    a = ap.parse_args()
    a.out = os.path.abspath(a.out)
    base = tempfile.mkdtemp(prefix="jx-v1120-rel-")
    home = os.path.join(base, "home")
    os.chdir(base)  # the claude child inherits this folder, never the repo
    raw = json.loads((REPO / "20_SRC" / "jarvis_engine" / "default_config.json").read_text(encoding="utf-8"))
    raw["providers"]["ollama"]["model"] = a.model
    raw["providers"]["ollama"]["timeout_s"] = 180
    if a.mode == "claude":
        if not os.path.isabs(a.claude_exe) or not os.path.exists(a.claude_exe):
            raise SystemExit("--claude-exe must be the absolute path of claude.exe")
        raw["providers"]["claude"].update(enabled=True, executable=a.claude_exe, cap_per_day=25, timeout_s=180)
    cfg = config.load(raw)
    store = db.Store(home, base, FakeVolumes())
    rows, started = [], time.time()
    try:
        with store.connect() as conn:
            log = actionlog.ActionLog(conn, ["jarvis"])
            local.switch(conn, log, a.mode == "local", "cj_cli")
            ah = agents.Home(home, base, FakeVolumes())
            agents.create(conn, log, ah, {"name": "probe", "purpose": "Carry out CJ's small requests with tools.",
                                          "data_class": "public"}, "cj_cli")
            for tool, scope in (("use_ai", {}), ("write_output", {}), ("create_task", {}), ("notify_cj", {}),
                                ("web_search", {}), ("web_fetch", {"follow_search_results": True})):
                grants.give(conn, log, "probe", tool, scope, "cj_cli")
            spec = agents.get(conn, ah, "probe")
            ctx = grants.Context(conn=conn, log=log, actor="core")
            granted = grants.effective(ctx, "probe")
            system, tools = agents.system_prompt(ah, spec, granted), agents.tool_schemas(granted)
        engine = production.real_engine(cfg, store, pause.PauseSwitch(store), NoKeys())
        only = {int(x) for x in a.only.split(",") if x.strip()}
        for i, (task, tool, check) in enumerate(TASKS, 1):
            if only and i not in only:
                continue
            t0 = time.time()
            res = wrapper.call("agents_public", "Task from CJ: " + task, agent=cfg.root_agent, purpose="agent_run",
                               engine=engine, context=[lanes.Tagged("agent probe", "public")], system=system,
                               max_tokens=1024, mode=a.mode, think=False, routine=False, role=agents.AGENT_ROLE,
                               tools=tools)
            native = getattr(res, "tool_call", None)
            asked = native or (agents.parse_tool_lenient(res.text) if res.ok else None)
            ok = bool(res.ok and correct(asked, tool, check))
            rows.append({"n": i, "expected": tool, "ok": ok, "call_ok": res.ok, "reason": res.reason,
                         "provider": res.provider, "native": bool(native), "asked": asked if res.ok else None,
                         "seconds": round(time.time() - t0, 1),
                         "reply_excerpt": None if ok else (res.text or "")[:400]})
            print("%2d %-12s %s %s %s" % (i, tool, "OK " if ok else "BAD", "native" if native else "text  ",
                                          json.dumps(asked)[:120] if res.ok else res.reason), flush=True)
        with store.connect() as conn:
            calls = conn.execute("SELECT provider_kind, COUNT(*) FROM call_log WHERE attempt_no > 0 GROUP BY provider_kind"
                                 ).fetchall()
    finally:
        os.chdir(str(REPO))
        shutil.rmtree(base, ignore_errors=True)
    n_ok = sum(r["ok"] for r in rows)
    out = {"mode": a.mode, "model": a.model if a.mode == "local" else "claude -p (subscription)",
           "when": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "tasks": len(rows), "correct": n_ok,
           "rate": round(n_ok / len(rows), 3) if rows else None, "native_calls": sum(r["native"] for r in rows),
           "attempts_by_provider_kind": dict(calls), "seconds": round(time.time() - started), "rows": rows}
    Path(a.out).write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("CORRECT %d/%d  native %d  attempts %s" % (n_ok, len(rows), out["native_calls"], dict(calls)))


if __name__ == "__main__":
    main()
