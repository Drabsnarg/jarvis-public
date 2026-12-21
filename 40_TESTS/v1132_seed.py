"""v1.1.32 (D146): a disposable data root seeded to the size of CJ's live data (counts read read-only from the live
database on 2026-12-01; every row and text here is synthetic, nothing is copied from it).

  action_log 153,000 rows (job_run 113,700 / run 18,600 / heartbeat 9,600 / health 9,600 / the rest), with 1,623 rows
  that are inbox-watcher's own activity;
  agents: inbox-watcher 217 tasks (115 with a ~4 KB result file), spam-filter 309 (306 with a ~170 B file),
  research-helper 15 (13 with a ~2.5 KB file), send-card-check 6 (3); 341 / 312 / 13 / 3 plan attempts; 514 retry rows;
  call_log 14,700 rows in 6,400 calls; 104 chat messages; 34 notifications; 2 open cards (send-card-check).
"""
import datetime as dt
import os
import random

from jarvis_engine import actionlog, agents, db

AGENTS = {  # name: (tasks, with result, result bytes, attempts)
    "inbox-watcher": (217, 115, 4000, 341),
    "spam-filter": (309, 306, 170, 312),
    "research-helper": (15, 13, 2500, 13),
    "send-card-check": (6, 3, 370, 3),
}
LOG_KINDS = [("job_run", "scheduler", "alert-dispatch", 113700), ("run", "core", "jarvis", 18600),
             ("heartbeat", "service", "heartbeat", 9600), ("health", "alerts", "self-check", 9600),
             ("task", "core", "jarvis", 556), ("setting", "cj_gui", "jarvis", 420), ("alert", "alerts", "jarvis", 187),
             ("start", "supervisor", "dashboard", 111), ("stop", "supervisor", "dashboard", 73)]


def seed(home, base, vols, rng=None):
    rng = rng or random.Random(1132)
    store = db.Store(home, base, vols)
    now = dt.datetime(2026, 12, 1, 8, 0, tzinfo=dt.timezone.utc)
    with store.connect() as conn:
        log = actionlog.ActionLog(conn, ["jarvis"])
        ah = agents.Home(home, base, vols)
        for name in AGENTS:
            agents.create(conn, log, ah, {"name": name, "purpose": "Synthetic %s for the speed test" % name,
                                          "instructions": "Report plainly."}, "cj_gui")
        conn.execute("BEGIN")
        task_ids = {}
        for name, (n, with_result, size, _) in AGENTS.items():
            out = ah.folder(name, "output")
            os.makedirs(out, exist_ok=True)
            ids = []
            for i in range(n):
                ts = (now - dt.timedelta(minutes=30 * (n - i))).strftime("%Y-%m-%dT%H:%M:%S")
                result = None
                if i >= n - with_result:
                    result = (now - dt.timedelta(minutes=30 * (n - i))).strftime("%Y%m%d-%H%M%S") + ".md"
                    with open(os.path.join(out, result), "w", encoding="utf-8") as f:
                        f.write(("# Result %d\n\n" % i) + ("Synthetic line of a run result. " * (size // 33 + 1))[:size])
                cur = conn.execute("INSERT INTO agent_task (ts, agent, text, source, state, result, why, started_ts, "
                                   "finished_ts, steps) VALUES (?, ?, ?, 'schedule', 'done', ?, 'ok', ?, ?, 3)",
                                   (ts, name, "Scheduled run %d of %s" % (i, name), result, ts, ts))
                ids.append(cur.lastrowid)
            task_ids[name] = ids
        for name, (_, _, _, attempts) in AGENTS.items():
            ids = task_ids[name]
            conn.executemany("INSERT INTO agent_job_attempt (task_id, ts, reason, steps) VALUES (?, ?, 'step_check_failed', 2)",
                             [(ids[i % len(ids)], now.timestamp() - i * 60) for i in range(attempts)])
        all_ids = [t for ids in task_ids.values() for t in ids]
        conn.executemany("INSERT OR IGNORE INTO agent_job_retry (task_id, attempts, not_before) VALUES (?, 1, 0)",
                         [(t,) for t in all_ids[:514]])
        rows = []
        for kind, actor, node, count in LOG_KINDS:
            for i in range(count):
                rows.append((now.strftime("%Y-%m-%dT%H:%M:%S"), kind, node, actor, "seed", "n=%d" % i, 0, rng.randint(1, 900)))
        for i in range(1623):
            rows.append((now.strftime("%Y-%m-%dT%H:%M:%S"), "task", "jarvis", "core", "agent_task_done",
                         "name=inbox-watcher,task=%d,why=ok" % i, 0, 5))
        conn.executemany("INSERT INTO action_log (ts, kind, node, actor, code, detail, exit_code, duration_ms) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)
        calls = []
        day = now.strftime("%Y-%m-%d")
        for c in range(6400):
            cid = "seed%06d" % c
            seq = (("codex", "refused_class"), ("claude", "refused_disabled"), ("ollama", "ok"))
            for a, (prov, outcome) in enumerate(seq if c % 3 else seq[1:]):
                calls.append((cid, a, now.isoformat(), now.isoformat(), day, "agent:inbox-watcher", "[]", "agents", "sensitive",
                              "agent", "jarvis_engine.agent_tools.ask", prov, "local" if prov == "ollama" else "cli",
                              "gpt-oss:20b" if prov == "ollama" else None, outcome, 1 if outcome == "ok" else 0,
                              rng.randint(800, 6000) if outcome == "ok" else None, 20))
        conn.executemany("INSERT INTO call_log (call_id, attempt_no, ts_start, ts_end, day, agent, ancestors, lane, data_class, "
                         "purpose, caller, provider, provider_kind, model, outcome, spawned, latency_ms, queue_wait_ms) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", calls[:14700])
        for i in range(52):
            conn.execute("INSERT INTO chat_message (ts, role, text, state) VALUES (?, 'user', ?, 'done')",
                         (now.isoformat(), "Synthetic question %d?" % i))
            conn.execute("INSERT INTO chat_message (ts, role, text, state, reply_to) VALUES (?, 'jarvis', ?, 'done', ?)",
                         (now.isoformat(), "Synthetic answer %d. " % i * 6, conn.execute("SELECT MAX(id) FROM chat_message").fetchone()[0]))
        conn.execute("COMMIT")
        for i in range(2):  # two open cards, as agent_tools writes them
            conn.execute("INSERT INTO agent_card (ts, agent, kind, title, body) VALUES (?, 'send-card-check', 'approval', ?, ?)",
                         (now.isoformat(), "Synthetic card %d" % i, "A synthetic card for the speed test."))
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    return store
