"""v1.1.25 item 2 (D126): planner capture + bench on local Ollama, READ-ONLY against the live install.

Ten standard planner prompts (fixed public task texts, no mail text, no real addresses) over the four live agents.
Each prompt is the planning call exactly as planner.run builds it (planner.planning_system from the given 20_SRC,
the agent's live spec and grants read from the live DB with mode=ro; a revoked grant restored in memory only).

--mode capture: one raw /api/chat call per prompt (the payload ollama.py sends: system + user, think off, num_predict
  = the agent's max_tokens, its temperature, num_ctx = the model's measured context); saves the whole reply message
  (content, thinking length, tool_calls) to --out (JSON). For test fixtures.
--mode bench: the production adapter (ollama.OllamaProvider.attempt with AttemptRequest, native_plan=True when the
  code has it) then task_record.parse_plan unchanged; per model: first-try valid-plan rate, tokens/s (Ollama's
  counters), VRAM and % GPU (/api/ps, nvidia-smi). Models are unloaded between models; NUM_PARALLEL / KEEP_ALIVE are
  read, never changed. Writes --out (JSON) and prints a table.

Usage: python -B -I 30_SCRIPTS/v1125_planner_bench.py --mode capture|bench --src <20_SRC> --out <file>
       [--models gpt-oss:20b,qwen3:14b,qwen3:8b]
Never writes under C:\\Jarvis (sys.dont_write_bytecode, DB mode=ro)."""
import argparse
import datetime as dt
import json
import re
import subprocess
import sys
import time
import urllib.request

sys.dont_write_bytecode = True
OLLAMA = "http://127.0.0.1:11434"
PROMPTS = [  # (agent, task text): public questions and generic mail tasks only
    ("research-helper", "What is the latest stable release of the Rust programming language? Cite the page you read."),
    ("research-helper", "What is the latest stable Python 3 release? Search the web, read the page, and cite it."),
    ("research-helper", "What is the current LTS version of Node.js? Cite the page you read."),
    ("research-helper", "Which version of SQLite is the newest release? Search the web, read the page, and cite it."),
    ("research-helper", "What does the OLLAMA_KEEP_ALIVE setting do? Read the documentation page and cite it."),
    ("inbox-watcher", "Check my new mail and notify me about anything that matches my rules"),
    ("inbox-watcher", "Check my new mail"),
    ("inbox-watcher", "Read my 3 newest unread messages and notify me about any that need a reply"),
    ("spam-filter", "Filter spam from my inbox"),
    ("send-card-check", 'Draft a new email to cj@example.invalid with the subject "Planner bench (do not send)" '
                        'and the body "Test card." and propose sending it.'),
]


def api(path, body=None, timeout=900):
    req = urllib.request.Request(OLLAMA + path, None if body is None else json.dumps(body).encode(),
                                 {"Content-Type": "application/json"}, method="GET" if body is None else "POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def ps():
    return {m["name"]: m for m in api("/api/ps").get("models", [])}


def unload_all():
    for n in list(ps()):
        api("/api/generate", {"model": n, "prompt": "", "keep_alive": 0, "stream": False})
    for _ in range(30):
        if not ps():
            return True
        time.sleep(1)
    return False


def smi():
    q = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu", "--format=csv,noheader,nounits"],
                       capture_output=True, text=True).stdout.strip()
    used, total, util = [int(x) for x in q.split(",")]
    return {"used_mib": used, "total_mib": total, "util_pct": util}


def scrub(s):
    return re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "<address>", s)


def setup(src, db, home):
    sys.path.insert(0, src)
    import sqlite3
    from jarvis_engine import agents, grants, planner, local_models
    conn = sqlite3.connect("file:%s?mode=ro" % db.replace("\\", "/"), uri=True)
    ah = agents.Home(home)
    cache = {}

    def agent(name):
        if name not in cache:
            spec = agents.get(conn, ah, name)
            granted = grants.live(conn, name)
            have = {g["tool"] for g in granted}
            for g in reversed(grants.history(conn, name)):
                if g["tool"] not in have and g["revoked_ts"]:
                    granted.append(dict(g, revoked_ts=None, revoked_by=None))
                    have.add(g["tool"])
            cache[name] = (spec, granted, planner.planning_system(ah, spec, granted))
        return cache[name]

    return conn, agent, local_models


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("capture", "bench"), required=True)
    ap.add_argument("--src", required=True)
    ap.add_argument("--db", default=r"C:\Jarvis\home\data\jarvis.db")
    ap.add_argument("--home", default=r"C:\Jarvis\home")
    ap.add_argument("--models", default="gpt-oss:20b")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    conn, agent, lm = setup(a.src, a.db, a.home)
    from jarvis_engine import agents, ollama, task_record as tr
    from jarvis_engine.openai_compat import AttemptRequest, ProviderError
    out = {"at": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "src": a.src, "mode": a.mode,
           "ollama_env": {k: v for k, v in __import__("os").environ.items() if k.startswith("OLLAMA_")}, "models": {}}
    for model in a.models.split(","):
        ctx = lm.context(conn, model)
        unload_all()
        time.sleep(2)
        rows = []
        for i, (name, task) in enumerate(PROMPTS, 1):
            spec, granted, system = agent(name)
            tool_names = {g["tool"] for g in granted if g["tool"] != "use_ai"}
            ops = {op for g in granted if g["tool"] == "gmail" for op in ((g["scope"] or {}).get("ops") or [])}
            prompt = "Task from CJ: " + task
            row = {"n": i, "agent": name, "task": task, "tools": sorted(tool_names)}
            t0 = time.time()
            if a.mode == "capture":
                opts = {"num_predict": spec["caps"]["max_tokens"]}
                if ctx:
                    opts["num_ctx"] = ctx
                if spec.get("temperature") is not None:
                    opts["temperature"] = spec["temperature"]
                obj = api("/api/chat", {"model": model, "stream": False, "think": bool(spec.get("think")),
                                        "messages": [{"role": "system", "content": system},
                                                     {"role": "user", "content": prompt}], "options": opts})
                msg = obj.get("message") or {}
                row.update({"content": scrub(msg.get("content") or ""), "thinking_chars": len(msg.get("thinking") or ""),
                            "tool_calls": json.loads(scrub(json.dumps(msg.get("tool_calls")))) if msg.get("tool_calls") else None,
                            "done_reason": obj.get("done_reason"), "eval_count": obj.get("eval_count")})
            else:
                kw = {"native_plan": True} if "native_plan" in AttemptRequest.__dataclass_fields__ else {}
                cfg = type("Cfg", (), {"base_url": OLLAMA, "model": model})()
                prov = ollama.OllamaProvider(cfg, transport=ollama.loopback_transport)
                req = AttemptRequest(prompt, system, spec["caps"]["max_tokens"], 600.0, model,
                                     temperature=spec.get("temperature"), think=bool(spec.get("think")),
                                     num_ctx=ctx, **kw)
                try:
                    reply = prov.attempt(req, None)
                    text, st = reply.text, reply.stats or {}
                    try:
                        steps = tr.parse_plan(text, tool_names, spec["caps"].get("steps", agents.DEFAULT_STEPS),
                                              gmail_ops=ops if "gmail" in tool_names else None)
                        row.update(valid=True, why="", steps=[(s["tool"], s["op"]) for s in steps])
                    except tr.PlanRefused as ex:
                        row.update(valid=False, why=ex.code)
                    row.update(tokens_per_s=st.get("tokens_per_s"), tokens=st.get("tokens"), text=scrub(text)[:400])
                except ProviderError as ex:
                    row.update(valid=False, why="provider:" + ex.category)
                m = ps().get(model, {})
                row.update(gpu_pct=round(100.0 * (m.get("size_vram") or 0) / max(1, m.get("size") or 1)),
                           vram_bytes=m.get("size_vram"), smi=smi())
            row["seconds"] = round(time.time() - t0, 2)
            rows.append(row)
            print(model, i, name, {k: row.get(k) for k in ("valid", "why", "tokens_per_s", "gpu_pct", "seconds")}
                  if a.mode == "bench" else {"content": row["content"][:80], "tool_calls": bool(row["tool_calls"])},
                  flush=True)
        summ = {"num_ctx": ctx}
        if a.mode == "bench":
            tps = [r["tokens_per_s"] for r in rows if r.get("tokens_per_s")]
            summ.update(valid_first_try=sum(1 for r in rows if r.get("valid")), of=len(rows),
                        tokens_per_s_median=sorted(tps)[len(tps) // 2] if tps else None,
                        gpu_pct_min=min(r["gpu_pct"] for r in rows), vram_bytes_max=max(r["vram_bytes"] or 0 for r in rows),
                        smi_used_mib_max=max(r["smi"]["used_mib"] for r in rows),
                        gpu_util_pct_max=max(r["smi"]["util_pct"] for r in rows))
            print("SUMMARY", model, json.dumps(summ), flush=True)
        out["models"][model] = {"summary": summ, "rows": rows}
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1)
    print("written", a.out)


if __name__ == "__main__":
    main()
