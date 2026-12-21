"""v1.1.21 Fix 1 step 0: capture planner replies (first + re-prompt) for every live agent, READ-ONLY.

Replays the planning call exactly as planner.run builds it, using the code tree given by --src (default:
the INSTALLED code C:\\Jarvis\\current\\20_SRC) and the live DB opened with mode=ro (nothing is written to
C:\\Jarvis). Each agent's spec, granted tools and its last live task text are read from the live install;
a revoked grant (send-card-check) is restored in memory only. The model is called directly on local Ollama
with the same payload ollama.py sends (system + user, think, num_predict, temperature).

Logged per attempt: agent, trial, attempt, eval_count, verdict, the PLAN reply (redacted with the code
tree's own secretscan). The planning prompt holds no mail text (it is the spec + task text), so the replies
hold none; the reply is still cut at 600 chars.

Usage: python -B -I 30_SCRIPTS/v1121_planner_capture.py --trials 3 --out 70_LOGS/x.txt [--src <20_SRC path>]
"""
import argparse
import datetime as dt
import json
import sqlite3
import sys
import urllib.request

AGENTS = {  # agent -> the live task id whose text is replayed (Part D, 2026-11-16)
    "spam-filter": 5,
    "inbox-watcher": 8,
    "research-helper": 9,
    "send-card-check": 11,
}
OLLAMA = "http://127.0.0.1:11434/api/chat"


NUM_CTX = None


def chat(model, system, prompt, num_predict, temperature, think):
    options = {"num_predict": num_predict}
    if NUM_CTX:
        options["num_ctx"] = NUM_CTX
    if temperature is not None:
        options["temperature"] = temperature
    body = json.dumps({"model": model, "messages": [{"role": "system", "content": system},
                                                    {"role": "user", "content": prompt}],
                       "stream": False, "think": bool(think), "options": options}).encode()
    req = urllib.request.Request(OLLAMA, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        obj = json.loads(r.read())
    return (obj.get("message") or {}).get("content") or "", obj.get("eval_count")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=r"C:\Jarvis\current\20_SRC")
    ap.add_argument("--db", default=r"C:\Jarvis\home\data\jarvis.db")
    ap.add_argument("--home", default=r"C:\Jarvis\home")
    ap.add_argument("--trials", type=int, default=3)
    ap.add_argument("--agents", default=",".join(AGENTS))
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default=None, help="v1.1.23 item 3f: replay every agent on this local model")
    ap.add_argument("--num-ctx", type=int, default=None)
    a = ap.parse_args()
    global NUM_CTX
    NUM_CTX = a.num_ctx
    # CJ rule (2026-11-17): never write bytecode into C:\Jarvis. Run with -B; this is the second guard
    # (the first run of this script without -B wrote 20 .pyc files into the installed tree; removed).
    sys.dont_write_bytecode = True
    sys.path.insert(0, a.src)
    from jarvis_engine import agents, grants, planner, secretscan, task_record as tr, ollama

    conn = sqlite3.connect("file:%s?mode=ro" % a.db.replace("\\", "/"), uri=True)
    ah = agents.Home(a.home)
    lines = ["v1.1.21 planner capture %s  src=%s  db=%s (mode=ro)  trials=%d" % (
        dt.datetime.now().astimezone().isoformat(timespec="seconds"), a.src, a.db, a.trials)]
    summary = {}
    for name in a.agents.split(","):
        spec = agents.get(conn, ah, name)
        granted = grants.live(conn, name)
        have = {g["tool"] for g in granted}
        for g in reversed(grants.history(conn, name)):  # restore a revoked grant in memory only
            if g["tool"] not in have and g["revoked_ts"]:
                granted.append(dict(g, revoked_ts=None, revoked_by=None))
                have.add(g["tool"])
                lines.append("  [%s] revoked grant %s restored IN MEMORY for the replay" % (name, g["tool"]))
        tool_names = {g["tool"] for g in granted if g["tool"] != "use_ai"}
        row = conn.execute("SELECT text FROM agent_task WHERE id = ? AND agent = ?", (AGENTS.get(name), name)).fetchone()
        task = row[0] if row else spec["purpose"]
        if hasattr(planner, "planning_system"):  # the fixed tree: exactly what planner.run sends
            system = planner.planning_system(ah, spec, granted)
        else:  # the installed v1.1.20 tree
            system = agents.system_prompt(ah, spec, granted) + planner.PLAN_SYSTEM
        model = a.model or (spec["model"] if spec["model"] not in ("auto", "local") else "qwen3:8b")
        lines.append("\n== %s  spec v%s  model=%s(%s)  tools=%s  max_tokens=%s temp=%s think=%s" % (
            name, spec["version"], model, spec["model"], sorted(tool_names), spec["caps"]["max_tokens"],
            spec.get("temperature"), bool(spec.get("think"))))
        lines.append("   task: %r" % task[:200])
        first_ok = plan_ok = 0
        for t in range(1, a.trials + 1):
            prompt = "Task from CJ: " + task
            for attempt in (1, 2):
                text, n = chat(model, system, prompt, spec["caps"]["max_tokens"], spec.get("temperature"),
                               spec.get("think"))
                text = ollama.strip_think_tags(text)
                shown = secretscan.redact(text).replace("\n", "\\n")[:600]
                try:
                    steps = tr.parse_plan(text, tool_names, spec["caps"].get("steps", agents.DEFAULT_STEPS))
                    verdict = "PLANNED %d step(s): %s" % (len(steps), [(s["tool"], s["op"], s["args"] is None) for s in steps])
                    ok = True
                except tr.PlanRefused as e:
                    ex = e
                    verdict = "REFUSED %s: %s" % (ex.code, ex.detail)
                    ok = False
                lines.append(" trial %d attempt %d eval_count %s -> %s\n   | %s" % (t, attempt, n, verdict, shown))
                if ok:
                    first_ok += attempt == 1
                    plan_ok += 1
                    break
                if attempt == 1:  # the same re-prompt planner.run sends
                    if hasattr(planner, "reprompt"):  # the fixed tree builds its own re-prompt text
                        prompt += planner.reprompt(ex)
                    else:
                        prompt += ("\n\nYour plan was refused (%s). Reply with exactly one PLAN line." % (ex.detail or ex.code))
        summary[name] = (first_ok, plan_ok, a.trials)
        lines.append("   => %s: planned on FIRST attempt %d/%d; planned within 2 attempts %d/%d" % (
            name, first_ok, a.trials, plan_ok, a.trials))
    lines.append("\nSUMMARY " + json.dumps(summary))
    import re
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "<address>", "\n".join(lines))  # no mail addresses in the log
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
