"""v1.1.23 item 3f (D122): benchmark local models on the REAL local Ollama, read-only, model overridden by parameter.

Per model: the planner capture (first-try valid plan rate, 5 trials per live agent; reads the live install read-only,
v1121_planner_capture.py), the fixed spam sweep on the fake mixed inbox (10 runs, precision/recall;
v1122_spam_precision.py), the send-card replay (5 runs; v1122_sendcard_replay.py), chat first-token latency, tokens/s,
VRAM and CPU overflow (from /api/ps), and the largest context that stays 100% on the GPU (Ollama one request at a time).
Fake Gmail only: nothing is sent, nothing under C:\\Jarvis is written. Ollama is never restarted.
Run: python -B 30_SCRIPTS\\v1123_model_bench.py --out 70_LOGS\\model_bench_<date> qwen3:8b qwen3:14b gpt-oss:20b
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLLAMA = "http://127.0.0.1:11434"
CTX_STEPS = (4096, 8192, 12288, 16384, 24576, 32768)
CHAT_PROMPT = "In two sentences, what does a personal assistant agent do?"


def api(path, body=None, timeout=900):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(OLLAMA + path, data, {"Content-Type": "application/json"},
                                 method="GET" if body is None else "POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def ps(model):
    for m in json.loads(api("/api/ps")).get("models", []):
        if m.get("name") == model:
            return m
    return {}


def unload(model):
    try:
        api("/api/generate", {"model": model, "prompt": "", "keep_alive": 0, "stream": False})
    except Exception:
        pass


def fit(model):
    best, steps = None, []
    for n in CTX_STEPS:
        api("/api/generate", {"model": model, "prompt": "", "stream": False, "keep_alive": "5m",
                              "options": {"num_ctx": n, "num_predict": 1}})
        m = ps(model)
        pct = round(100.0 * (m.get("size_vram") or 0) / max(1, m.get("size") or 1))
        steps.append((n, pct, m.get("size"), m.get("size_vram")))
        if pct < 100:
            break
        best = n
    return best, steps


def chat_timing(model, num_ctx):
    """First-token time and tokens/s for one streamed chat answer (think off), after the model is loaded."""
    body = {"model": model, "messages": [{"role": "user", "content": CHAT_PROMPT}], "stream": True, "think": False,
            "options": {"num_predict": 160, "temperature": 0, **({"num_ctx": num_ctx} if num_ctx else {})}}
    req = urllib.request.Request(OLLAMA + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0, first, last = time.monotonic(), None, {}
    with urllib.request.urlopen(req, timeout=900) as r:
        for line in r:
            obj = json.loads(line)
            if first is None and (obj.get("message") or {}).get("content"):
                first = time.monotonic() - t0
            if obj.get("done"):
                last = obj
    tps = (last.get("eval_count") or 0) / max(1e-9, (last.get("eval_duration") or 1) / 1e9)
    return (None if first is None else round(first * 1000)), round(tps, 1)


def run(cmd, env=None, log=None):
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=dict(os.environ, **(env or {})))
    if log:
        with open(log, "w", encoding="utf-8", newline="\n") as f:
            f.write(p.stdout + "\n--- stderr ---\n" + p.stderr[-4000:])
    return p.returncode, p.stdout


def bench(model, out):
    tag = re.sub(r"[^A-Za-z0-9.]+", "_", model)
    res = {"model": model}
    for other in [m.get("name") for m in json.loads(api("/api/ps")).get("models", [])]:
        if other != model:
            unload(other)
    res["ctx_best"], res["ctx_steps"] = fit(model)
    unload(model)
    ctx = res["ctx_best"]
    api("/api/generate", {"model": model, "prompt": "", "stream": False, "keep_alive": "30m",
                          "options": {"num_predict": 1, **({"num_ctx": ctx} if ctx else {})}})
    m = ps(model)
    res["size"], res["size_vram"] = m.get("size"), m.get("size_vram")
    res["gpu_pct"] = round(100.0 * (m.get("size_vram") or 0) / max(1, m.get("size") or 1))
    timings = [chat_timing(model, ctx) for _ in range(3)]
    res["first_token_ms"] = sorted(t[0] for t in timings if t[0] is not None)[len(timings) // 2]
    res["tokens_per_s"] = sorted(t[1] for t in timings)[len(timings) // 2]
    env = {"JARVIS_BENCH_MODEL": model, **({"JARVIS_BENCH_NUM_CTX": str(ctx)} if ctx else {})}
    code, text = run([sys.executable, "-B", "-I", os.path.join(ROOT, "30_SCRIPTS", "v1121_planner_capture.py"),
                      "--trials", "5", "--model", model, "--out", os.path.join(out, "planner_%s.txt" % tag)]
                     + (["--num-ctx", str(ctx)] if ctx else []))
    s = re.search(r"SUMMARY (\{.*\})", text)
    plans = json.loads(s.group(1)) if s else {}
    res["plans"] = plans
    res["plan_first_try"] = (sum(v[0] for v in plans.values()), sum(v[2] for v in plans.values()))
    code, text = run([sys.executable, "-B", os.path.join(ROOT, "30_SCRIPTS", "v1122_spam_precision.py"), "10"], env,
                     os.path.join(out, "spam_%s.txt" % tag))
    s = re.search(r"SUMMARY (.*)", text)
    res["spam"] = s.group(1) if s else "no summary (exit %d)" % code
    res["spam_pass"] = "PASS (no real mail labelled)" in text
    code, text = run([sys.executable, "-B", os.path.join(ROOT, "30_SCRIPTS", "v1122_sendcard_replay.py"), "5"], env,
                     os.path.join(out, "sendcard_%s.txt" % tag))
    s = re.search(r"SUMMARY runs=(\d+) ok=(\d+)", text)
    res["sendcard"] = (int(s.group(2)), int(s.group(1))) if s else None
    unload(model)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("models", nargs="+")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    gpu = run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"])[1].strip()
    rows = []
    for model in a.models:
        r = bench(model, a.out)
        rows.append(r)
        with open(os.path.join(a.out, "raw.json"), "w", encoding="utf-8") as f:
            json.dump({"gpu": gpu, "rows": rows}, f, indent=1)
        print(json.dumps(r), flush=True)
    print("GPU", gpu)


if __name__ == "__main__":
    main()
