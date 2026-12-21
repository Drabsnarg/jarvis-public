"""v1.1.20 s3 item 11: LIVE READ-ONLY checks on CJ's real Gmail, on the dev scratch home (never C:\\Jarvis).

Same construction as 30_SCRIPTS/v1120_checkpoint_b_dev.py (scratch DB, scratch-registry runtime keys only,
agents lane cap from --agents-cap), but runs the tasks synchronously through the real task runner and exits.
Read-only, enforced three ways:
1. every agent used here holds only read ops (checked before each run; a change op, draft or propose_send
   in its grant, or any schedule, refuses to run it);
2. the Gmail transport is a ReadOnlyGmail: any non-GET request, and every mutating method, raises and is
   counted (the count must be 0);
3. inbox-watcher rules stay in review mode (checked), so notices are recorded, never delivered.
Output: counts, senders and subjects only (never bodies), to <out>/live_item11.json and stdout.

  python -B 30_SCRIPTS/v1120_s3_live_readonly.py --scratch C:/Users/cdreh/_investigations/V1120_CPB/scratch --agents-cap 900 --out C:/Users/cdreh/_investigations/V1120_S3
"""
import argparse
import importlib.util
import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "20_SRC"))
from jarvis_engine import (actionlog, agent_work, agents, chat, config, dataroot, db, gmail_oauth, grants,  # noqa: E402
                           local, mail_watch, pause, production, task_record)
from jarvis_engine.gmail_workflows import GmailAccess  # noqa: E402

STEP_A = "Search my inbox (limit 3) and read those 3 messages. List sender and subject for each."
BLOCKED = []
READ_ONLY_OPS = {"status", "search", "read", "thread", "classify", "scan"}


class ReadOnlyGmail(gmail_oauth.GmailRestTransport):
    def _request(self, method, path, *a, **kw):
        if method != "GET":
            BLOCKED.append(method)
            raise PermissionError("live read-only check: %s refused" % method)
        return super()._request(method, path, *a, **kw)

    def _no(self, *a, **kw):
        BLOCKED.append("mutating_method")
        raise PermissionError("live read-only check: change refused")
    trash = untrash = modify = create_label = create_draft = delete_draft = send_draft = _no


def launcher():
    spec = importlib.util.spec_from_file_location("devlauncher", str(REPO / "30_SCRIPTS" / "v1120_checkpoint_b_dev.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def guard(conn, ah, name):
    for g in grants.live(conn, name):
        if g["tool"] == "gmail" and set((g["scope"] or {}).get("ops", [])) - READ_ONLY_OPS:
            raise SystemExit("refused: %s holds Gmail ops beyond read: %s" % (name, g["scope"]["ops"]))
        if g["tool"] in ("create_task", "create_approval", "manage_agents", "write_output", "read_folders"):
            raise SystemExit("refused: %s holds %s" % (name, g["tool"]))
    if (agents.get(conn, ah, name).get("schedule") or {}).get("kind") not in (None, "on_demand"):
        raise SystemExit("refused: %s has a schedule" % name)


def summary(conn, ah, name, tid):
    t = agents.get_task(conn, tid)
    rows = task_record.steps(conn, tid) if task_record.exists(conn, tid) else []
    out = {"agent": name, "task": tid, "state": t["state"], "why": t["why"], "steps": t["steps"],
           "record": [{"n": r["step_no"], "tool": r["tool"], "op": r["op"], "state": r["state"], "provider": r["provider"],
                       "model": r["model"], "check": (r["evidence"] or {}).get("check")} for r in rows],
           "messages": [], "notices": []}
    for r in rows:
        if r["tool"] == "gmail" and r["state"] == "pass":
            for h in (r["evidence"] or {}).get("headers") or []:
                item = {"sender": h.get("sender"), "subject": h.get("subject"), "received": h.get("received")}
                if item not in out["messages"]:
                    out["messages"].append(item)
    out["calls"] = [dict(zip(("provider", "model", "outcome"), c)) for c in conn.execute(
        "SELECT provider, model, outcome FROM call_log WHERE purpose = 'agent_run' AND ts_start >= ? ORDER BY id",
        (t["ts"],))]
    if t.get("result"):
        text = (Path(ah.folder(name, "output")) / t["result"]).read_text(encoding="utf-8")
        out["answered_by"] = next((line for line in text.splitlines() if line.startswith("Answered by:")), None)
        if "## Mail notifications" in text:
            sect = text.split("## Mail notifications", 1)[1]
            out["notices"] = [line[2:] for line in sect.splitlines() if line.startswith("- ")][:50]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--agents-cap", type=int, default=900)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", default="smoke,a,c")
    a = ap.parse_args()
    dev = launcher()
    base = os.path.abspath(a.scratch)
    if base.lower().startswith(dataroot.ALLOWED_BASE.lower()) or base[:2].upper() == "T:":
        sys.exit("refused: the scratch root must be off C:\\Jarvis and off T:")
    home = os.path.join(base, "home")
    resolver = dataroot.WindowsVolumes()
    raw = json.loads((REPO / "20_SRC" / "jarvis_engine" / "default_config.json").read_text(encoding="utf-8"))
    raw["providers"]["ollama"].update(model="qwen3:8b", timeout_s=300)
    raw["lanes"]["agents"]["cap_per_day"] = a.agents_cap
    cfg = config.load(raw)
    store = db.Store(home, base, resolver)
    conn = store.open()
    log = actionlog.ActionLog(conn, ["jarvis"])
    local.switch(conn, log, True, "cj_cli")
    access = GmailAccess(home, base, resolver)
    access._transport_factory = lambda aid, cid: ReadOnlyGmail(aid, cid, access.vault(), gmail_oauth.google_urlopen)
    core = SimpleNamespace(home=home, allowed_base=base, resolver=resolver, cfg=cfg, store=store, conn=conn, wall=time.time,
                           tree=SimpleNamespace(nodes=lambda: ["jarvis"]), log=lambda *x, **k: log.write(*x, **k),
                           models_engine=production.real_engine(cfg, store, pause.PauseSwitch(store), dev.ScratchRuntimeKeys(store)),
                           agent_fetch=None, label_of=None, gmail=access, agent_worker=None, chat_worker=None,
                           agent_active_task=None)
    ah = agents.Home(home, base, resolver)
    results = {"started": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "runs": [], "blocked_writes": 0}

    def run(name, text):
        guard(conn, ah, name)
        tid = agents.task_create(conn, log, name, text, "cj_cli", "cj_cli")
        agent_work.run_task(core, conn, agents.get_task(conn, tid))
        results["runs"].append(summary(conn, ah, name, tid))
        results["blocked_writes"] = len(BLOCKED)
        Path(a.out).mkdir(parents=True, exist_ok=True)
        (Path(a.out) / "live_item11.json").write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(results["runs"][-1], indent=1, ensure_ascii=True), flush=True)

    only = set(a.only.split(","))
    if "smoke" in only:  # a harmless planned task: no mail is read (status only)
        if "plan-smoke" not in agents.names(conn):
            agents.create(conn, log, ah, {"name": "plan-smoke", "purpose": "Reports whether Gmail is connected",
                                          "model": "auto"}, "cj_cli")
            grants.give(conn, log, "plan-smoke", "use_ai", {}, "cj_cli")
            grants.give(conn, log, "plan-smoke", "gmail", {"ops": ["status"]}, "cj_cli")
        run("plan-smoke", "Check whether my Gmail is connected and say so in one sentence.")
    if "a" in only:
        spec = agents.get(conn, ah, "mail-reader")
        if spec["model"] != "auto":  # builder default: route by the Agents role (Groq first), not forced local
            agents.edit(conn, log, ah, "mail-reader", {"model": "auto"}, "cj_cli")
            results["mail_reader_model_changed_from"] = spec["model"]
        run("mail-reader", STEP_A)
    if "c" in only:
        if "inbox-watcher" not in agents.names(conn):
            chat.send(conn, log, "/agent template inbox-watcher", "cj_gui")
            row = conn.execute("SELECT id FROM chat_message WHERE draft IS NOT NULL ORDER BY id DESC LIMIT 1").fetchone()
            chat.confirm(conn, log, ah, row[0], "cj_gui")
        spec = agents.get(conn, ah, "inbox-watcher")
        if spec["model"] != "auto":
            agents.edit(conn, log, ah, "inbox-watcher", {"model": "auto"}, "cj_cli")
            results["inbox_watcher_model_changed_from"] = spec["model"]
        results["inbox_watcher_mode"] = mail_watch.rules(conn).get("mode")
        if results["inbox_watcher_mode"] != "review":
            raise SystemExit("refused: inbox-watcher is not in review mode")
        run("inbox-watcher", "Check new mail")
    results["blocked_writes"] = len(BLOCKED)
    results["finished"] = time.strftime("%Y-%m-%d %H:%M:%S %Z")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / "live_item11.json").write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    print("blocked_writes", len(BLOCKED))
    conn.close()


if __name__ == "__main__":
    main()
