"""v1.1.32 (D146) chat timing on CJ's live settings, through the dashboard's own chat path (actor cj_gui, as
70_LOGS/v1124_live/jv.py). Per question: POST answered, first "thinking"/pending state seen, first visible reply
text, final reply, then the call log rows of the calls made in the window (read-only DB, labels and numbers only):
queue wait, model time, provider, fallbacks. No reply text is printed or saved (length only).

Usage: python -B 30_SCRIPTS/v1132_chat_timing.py --out 70_LOGS/x.json "question 1" "question 2" ...
       [--during-agent inbox-watcher]  starts one agent run first (the CJ dashboard path) and asks while it runs.
"""
import argparse
import json
import sqlite3
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "70_LOGS" / "v1124_live"))
import jv  # noqa: E402

DB = "file:C:/Jarvis/home/data/jarvis.db?mode=ro"


def calls_since(ts_iso):
    db = sqlite3.connect(DB, uri=True)
    rows = db.execute("SELECT call_id, attempt_no, provider, model, outcome, lane, caller, latency_ms, queue_wait_ms, ts_start "
                      "FROM call_log WHERE ts_start >= ? ORDER BY id", (ts_iso,)).fetchall()
    db.close()
    out = {}
    for r in rows:
        out.setdefault(r[0], []).append({"attempt": r[1], "provider": r[2], "model": r[3], "outcome": r[4], "lane": r[5],
                                         "caller": r[6], "latency_ms": r[7], "queue_wait_ms": r[8], "ts": r[9]})
    return out


def db_now():
    db = sqlite3.connect(DB, uri=True)
    v = db.execute("SELECT MAX(ts_start) FROM call_log").fetchone()[0]
    db.close()
    return v


def ask(text, wait_s=900):
    st, all0 = jv.get("/api/chat?after=0")
    last = max([m["id"] for m in all0.get("messages", [])] or [0])
    since = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 2))  # call_log ts_start is UTC ISO
    t0 = time.time()
    st, r = jv.post("/api/chat", {"action": "send", "text": text})
    t_post = time.time() - t0
    if st != 200:
        return {"error": st, "post_s": round(t_post, 2)}
    sent = (r.get("state") or {}).get("id")
    rec = {"post_s": round(t_post, 2), "thinking_s": None, "first_text_s": None, "final_s": None, "polls": 0,
           "poll_ms": []}
    while time.time() - t0 < wait_s:
        p0 = time.time()
        st, d = jv.get("/api/chat?after=%d" % last)
        rec["poll_ms"].append(round((time.time() - p0) * 1000))
        rec["polls"] += 1
        now = time.time() - t0
        if rec["thinking_s"] is None and (d.get("waiting") or d.get("thinking") or d.get("streaming")):
            rec["thinking_s"] = round(now, 2)
        for m in d.get("messages", []):
            if m.get("role") == "user" or m.get("reply_to") != sent:
                continue
            if rec["first_text_s"] is None and (m.get("text") or "").strip():
                rec["first_text_s"] = round(now, 2)
            if m.get("state") not in ("streaming", "thinking", "pending"):
                rec["final_s"] = round(now, 2)
                rec["reply_chars"] = len(m.get("text") or "")
                rec["reply_state"] = m.get("state")
                rec["attribution"] = (d.get("attribution") or {}).get(str(m["id"]))
                break
        if rec["final_s"] is not None:
            break
        time.sleep(0.1)
    time.sleep(1.0)
    calls = calls_since(since)
    rec["calls"] = {cid: rows for cid, rows in calls.items() if any(x["caller"] and "chat" in str(x["caller"]) for x in rows)
                    or any(x["lane"] == "chat" for x in rows)}
    rec["all_calls_in_window"] = len(calls)
    rec["poll_ms_median"] = sorted(rec["poll_ms"])[len(rec["poll_ms"]) // 2] if rec["poll_ms"] else None
    del rec["poll_ms"]
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--during-agent", default=None)
    ap.add_argument("questions", nargs="+")
    a = ap.parse_args()
    out = {"started": time.strftime("%Y-%m-%d %H:%M:%S %z"), "healthz_before": jv.health(), "runs": []}
    st, brain = jv.get("/api/brain/status")
    out["brain_jobs"] = {k: brain.get(k) for k in ("mode", "modes", "chains", "jobs") if k in brain}
    if a.during_agent:
        st, r = jv.post("/api/agents", {"action": "task_create", "name": a.during_agent,
                                        "text": "Check the inbox for anything new that needs CJ (read-only check).",
                                        "run_now": True})
        out["agent_task_create"] = [st, (r.get("error") if isinstance(r, dict) else None) or "ok"]
        for _ in range(120):  # wait until the run is actually working
            st, b = jv.get("/api/busy")
            if b.get("tasks") or b.get("model_calls"):
                out["agent_busy_seen"] = True
                break
            time.sleep(1)
    for q in a.questions:
        r = ask(q)
        r["question_chars"] = len(q)
        if a.during_agent:
            st, b = jv.get("/api/busy")
            r["agent_still_busy_after"] = bool(b.get("tasks") or b.get("model_calls"))
        out["runs"].append(r)
        print(json.dumps({k: v for k, v in r.items() if k != "calls"}), flush=True)
        for cid, rows in r["calls"].items():
            print("   call", cid, [(x["attempt"], x["provider"], x["outcome"], x["queue_wait_ms"], x["latency_ms"]) for x in rows],
                  flush=True)
    out["healthz_after"] = jv.health()
    out["finished"] = time.strftime("%Y-%m-%d %H:%M:%S %z")
    Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("WROTE", a.out)


if __name__ == "__main__":
    main()
