"""Checkpoint B: read-only peek at the DEV scratch DB. Prints task states, steps and Activity codes only;
never job results, mail bodies or the journal's contents.  python -B 30_SCRIPTS/v1120_cpb_peek.py <db>"""
import sqlite3
import sys

c = sqlite3.connect("file:%s?mode=ro" % sys.argv[1], uri=True)
tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
print("tables:", [t for t in tables if t.startswith(("agent", "chat", "action", "event", "log"))])
for r in c.execute("SELECT id, agent, state, why, steps, source, result IS NOT NULL FROM agent_task ORDER BY id DESC LIMIT 8"):
    print("task", r)
for t in ("agent_tool_use", "agent_grant"):
    print(t, "cols:", [r[1] for r in c.execute("PRAGMA table_info(%s)" % t)])
for r in c.execute("SELECT id, code, substr(detail,1,120) FROM action_log WHERE code LIKE 'tool_%' OR code LIKE 'agent_%' ORDER BY id DESC LIMIT 12"):
    print("log", r)
for r in c.execute("SELECT id, role, draft IS NOT NULL, length(text) FROM chat_message ORDER BY id DESC LIMIT 8"):
    print("chat", r)
