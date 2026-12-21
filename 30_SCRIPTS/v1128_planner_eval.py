"""v1.1.28 (D137) Part B: the planning eval at the OLD and NEW planner settings, on the live gpt-oss model.

  python -B -I 30_SCRIPTS/v1128_planner_eval.py --src 20_SRC --out 70_LOGS/v1128_planner_eval.json [--rounds 2]

Reuses v1125_planner_bench.py (its ten fixed public task texts, the live agents' own planning prompt built read-only
from C:\\Jarvis\\home\\data\\jarvis.db, the production Ollama adapter and task_record.parse_plan, unchanged). No mail
is read: the prompts are task texts and the agents' own instructions. Settings compared, everything else equal
(num_predict = the agent's own cap, think = the agent's own setting, its temperature and measured num_ctx):
  old = no reasoning level (v1.1.27 planner: gpt-oss reasons at its default level)
  new = reasoning "low" (v1.1.28 planner.PLAN_REASONING)
Per setting: first-try valid plans, blank answers (provider:empty_thinking / thinking_no_answer / empty_reply), tokens
and seconds. A blank answer is NOT retried here: the eval measures the first answer, as the bench always did.
Reads Ollama's model list and unloads models between settings (as the bench does); changes no Jarvis setting.
"""
import argparse
import datetime as dt
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v1125_planner_bench as bench  # noqa: E402

BLANK = ("provider:empty_thinking", "provider:thinking_no_answer", "provider:empty_reply")


def run_setting(conn, agent, lm, model, level, rounds):
    from jarvis_engine import agents, ollama, task_record as tr
    from jarvis_engine.openai_compat import AttemptRequest, ProviderError
    ctx = lm.context(conn, model)
    bench.unload_all()
    time.sleep(2)
    rows = []
    for rnd in range(1, rounds + 1):
        for i, (name, task) in enumerate(bench.PROMPTS, 1):
            spec, granted, system = agent(name)
            tool_names = {g["tool"] for g in granted if g["tool"] != "use_ai"}
            ops = {op for g in granted if g["tool"] == "gmail" for op in ((g["scope"] or {}).get("ops") or [])}
            cfg = type("Cfg", (), {"base_url": bench.OLLAMA, "model": model})()
            prov = ollama.OllamaProvider(cfg, transport=ollama.loopback_transport)
            req = AttemptRequest("Task from CJ: " + task, system, spec["caps"]["max_tokens"], 600.0, model,
                                 temperature=spec.get("temperature"), think=bool(spec.get("think")), num_ctx=ctx,
                                 native_plan=True, reasoning=level)
            row = {"round": rnd, "n": i, "agent": name, "max_tokens": spec["caps"]["max_tokens"]}
            t0 = time.time()
            try:
                reply = prov.attempt(req, None)
                st = reply.stats or {}
                row.update(tokens=st.get("tokens"), tokens_per_s=st.get("tokens_per_s"),
                           thinking_chars=len(getattr(reply, "thinking", None) or ""))
                try:
                    steps = tr.parse_plan(reply.text, tool_names, spec["caps"].get("steps", agents.DEFAULT_STEPS),
                                          gmail_ops=ops if "gmail" in tool_names else None)
                    row.update(valid=True, why="", steps=len(steps))
                except tr.PlanRefused as ex:
                    row.update(valid=False, why=ex.code)
            except ProviderError as ex:
                row.update(valid=False, why="provider:" + ex.category)
            row["seconds"] = round(time.time() - t0, 2)
            rows.append(row)
            print(level or "default", rnd, i, name, {k: row.get(k) for k in ("valid", "why", "tokens", "seconds")}, flush=True)
    secs = [r["seconds"] for r in rows]
    toks = [r["tokens"] for r in rows if r.get("tokens")]
    summ = {"reasoning": level or "default", "calls": len(rows), "valid_first_try": sum(1 for r in rows if r.get("valid")),
            "blank": sum(1 for r in rows if r.get("why") in BLANK),
            "other_refusals": sorted({r["why"] for r in rows if not r.get("valid") and r.get("why") not in BLANK}),
            "tokens_median": statistics.median(toks) if toks else None, "tokens_max": max(toks) if toks else None,
            "seconds_median": statistics.median(secs), "seconds_max": max(secs), "num_ctx": ctx}
    print("SUMMARY", json.dumps(summ), flush=True)
    return {"summary": summ, "rows": rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--db", default=r"C:\Jarvis\home\data\jarvis.db")
    ap.add_argument("--home", default=r"C:\Jarvis\home")
    ap.add_argument("--model", default="gpt-oss:20b")
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    conn, agent, lm = bench.setup(str(Path(a.src).resolve()), a.db, a.home)
    out = {"at": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "model": a.model, "rounds": a.rounds,
           "prompts": len(bench.PROMPTS), "settings": {}}
    for level in (None, "low"):
        out["settings"][level or "default"] = run_setting(conn, agent, lm, a.model, level, a.rounds)
    out["finished"] = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1)
    print("written", a.out)


if __name__ == "__main__":
    main()
