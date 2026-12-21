"""D156 (B1, B2, B7): the delegate-and-report loop, code only.

A task CJ starts with his click on a chat card is linked to that card (table chat_task, written in the same
transaction as the task). When the task ends, ONE template reply is written into the chat: outcome first, then where
to look. There is no model call here and no other module's answer path is used; the writer is report_pass(), run on
the core tick. Exactly once: the reply and the link's reported_ts/report_id are one transaction, guarded by
`reported_ts IS NULL`, and the link row cannot change afterwards (migration 52 triggers).

Held tasks (choice documented in the D156 handoff): a task still unfinished that waits on CJ (a pending send card, a
paused agent, a failed Gmail sign-in) is reported ONCE as held, and that is its one report; a wait that ends on its
own (provider, quiet hours) is not reported, so the final result still reaches the chat.

Text rules: never the task's text, goal, step arguments or step evidence. The result is quoted (short, redacted) only for
a task whose record exists, carries no taint, used no memory facts and whose checkpoint holds no mail or web marker;
anything else gets state and counts only. waiting_on_cj() and progress() are read-only.
"""
import json
import re
import time

from . import secretscan

TERMINAL = ("done", "failed", "refused", "cancelled", "dropped")
HOLD_KINDS = ("send", "paused", "gmail")  # waits that need CJ (the rest end by themselves)
RESULT_CHARS = 500
ARROW = "→"
_FILE = re.compile(r"^\d{8}-\d{6}(-\d)?\.md$")


def _now():
    from . import chat
    return chat._now()


def link_task(conn, task_id, m, memory=False):
    """B2: the link between a task and the chat card CJ confirmed (called inside the confirm's one transaction). memory: that
    chat held CJ's memory facts, so the task's text may repeat one (memory_facts.used_in_task reads it: private lanes only)."""
    conn.execute("INSERT INTO chat_task (task_id, qid, question_id, reply_id, memory) VALUES (?, ?, ?, ?, ?)",
                 (task_id, m["qid"], m.get("reply_to"), m["id"], 1 if memory else 0))


def where(agent, task_id):
    return "Open its record: Agents %s %s %s Tasks (task %d)." % (ARROW, agent, ARROW, task_id)


# ---------------------------------------------------------------- B7: Waiting on CJ
def _waiting(conn, task):
    """(kind, text) or None. Read-only; code-written."""
    from . import claims, gmail_auth
    state, why, agent, tid = task["state"], task.get("why") or "", task["agent"], task["id"]
    if state in ("queued", "running", "done"):
        if conn.execute("SELECT 1 FROM send_proposal WHERE task_id = ? AND state = 'pending' AND expires > ?",
                        (tid, time.time())).fetchone():
            return "send", ("Waiting on you: approve or reject its send card in Notifications. After you approve it, the "
                            "message is sent once; until then nothing is sent.")
    if state in ("queued", "running"):
        if why == "waiting_paused":
            return "paused", ("Waiting on you: the agent is paused. Click Resume in Agents %s %s (its console); the task then "
                              "continues from its record." % (ARROW, agent))
        try:
            gmail_down = gmail_auth.agent_paused(conn, agent)
        except Exception:
            gmail_down = False
        if gmail_down:
            return "gmail", ("Waiting on you: Gmail sign-in failed. %s. This agent's Gmail runs stay paused until Gmail works "
                             "again." % gmail_auth.FIX)
        if why.startswith(("retry_wait", "waiting")):
            return "auto", "Not waiting on you: %s." % claims._plain_why(why)
    if state == "refused" and why in ("cap", "ai_budget", "refused_cap"):
        return "limit", ("Waiting on you: %s. Raise the limit in Agents %s %s %s Limits, or ask again tomorrow."
                         % (claims._plain_why(why), ARROW, agent, ARROW))
    return None


def waiting_on_cj(conn, task):
    """One plain line telling CJ where to act and what happens after, or None. Code only, never model or mail text."""
    if not isinstance(task, dict):
        return None
    found = _waiting(conn, task)
    return found[1] if found else None


# ---------------------------------------------------------------- B1: the one reply
def _clean(conn, tid, rec):
    """May the result be quoted? Fails closed: no record, any taint, any memory use, any mail/web marker -> no."""
    from . import job_checkpoint, memory_facts
    if rec is None or rec["taint"] or rec["memory_used"] or memory_facts.used_in_task(conn, tid):
        return False
    r = conn.execute("SELECT tagged FROM agent_job_checkpoint WHERE task_id = ?", (tid,)).fetchone()
    if r:
        try:
            tagged = json.loads(r[0] or "[]")
        except ValueError:
            return False
        if job_checkpoint.MAIL_MARKER in tagged or job_checkpoint.WEB_MARKER in tagged or "public" in tagged:
            return False
    return True


def _text(conn, task, held):
    from . import claims, task_record
    state, agent, tid = task["state"], task["agent"], task["id"]
    rec = task_record.record(conn, tid)
    steps = [s for s in (task_record.steps(conn, tid) if rec is not None else []) if s["tool"] != "answer"]
    plain = claims._plain_why(task.get("why") or "")
    if held:
        head = "Your task for %s is on hold." % agent
    elif state == "done":
        head = "Your task for %s finished." % agent
    elif state == "failed":
        head = "Your task for %s failed: %s." % (agent, plain)
    elif state == "refused":
        head = "Your task for %s did not run: %s." % (agent, plain)
    elif state == "cancelled":
        head = "Your task for %s was cancelled." % agent
    else:
        head = "Your task for %s was stopped before it finished: %s." % (agent, plain)
    parts = [head]
    if steps:
        parts.append("%d of %d tool steps passed." % (sum(1 for s in steps if s["state"] == "pass"), len(steps)))
    if state == "done" and not held and _clean(conn, tid, rec):
        res = task.get("result")
        if isinstance(res, str) and res.strip():
            if _FILE.match(res.strip()):
                parts.append("Its result is in its output folder.")
            else:
                flat = " ".join(secretscan.redact(res).split())
                parts.append("Result: " + flat[:RESULT_CHARS] + ("..." if len(flat) > RESULT_CHARS else ""))
    elif state == "done" and not held:
        parts.append("The checked, cited report is shown under this message and saved in Research Desk."
                     if research_report(conn, tid) else "Its result is in its record (not copied here).")
    waiting = waiting_on_cj(conn, task)
    if waiting and not waiting.startswith("Not waiting"):
        parts.append(waiting)
    parts.append(where(agent, tid))
    return " ".join(parts)


def research_report(conn, task_id):
    """D159: the cited report Research Desk saved for this task, or None. Only the page shows it; it is never put in a chat
    message (so its web text never reaches a model through the chat)."""
    r = conn.execute("SELECT payload FROM research_report WHERE json_extract(payload, '$.kind') = 'cited' AND "
                     "json_extract(payload, '$.task_id') = ? ORDER BY generated_at DESC LIMIT 1", (task_id,)).fetchone()
    return json.loads(r[0]) if r else None


def research_for(conn, rows):
    """{message id (str): report} for the report messages among `rows`. A message id can be reused after Clear, so the message
    must still be the report of that very task."""
    out = {}
    for m in rows:
        if m.get("role") != "jarvis":
            continue
        for tid, agent in conn.execute("SELECT c.task_id, t.agent FROM chat_task c JOIN agent_task t ON t.id = c.task_id "
                                       "WHERE c.report_id = ?", (m["id"],)).fetchall():
            report = research_report(conn, tid) if _is_report(m["text"], agent, tid) else None
            if report:
                out[str(m["id"])] = report
                break
    return out


def _is_report(text, agent, task_id):
    return (text or "").startswith("Your task for %s " % agent) and text.endswith(where(agent, task_id))


def _due(conn, link):
    """(task, held) when this unreported link is ready for its one report, else None."""
    from . import agents
    task = agents.get_task(conn, link[0])
    if task is None:
        return None
    if task["state"] in TERMINAL:
        return task, False
    found = _waiting(conn, task)
    if found and found[0] in HOLD_KINDS:
        return task, True
    return None


def report_pass(conn, log=None):
    """Write the one reply for every chat-started task that has ended (or is held on CJ). Returns how many were written."""
    links = conn.execute("SELECT task_id, qid, reply_id FROM chat_task WHERE reported_ts IS NULL ORDER BY task_id").fetchall()
    if not links or not any(_due(conn, link) for link in links):
        return 0
    from . import chat
    wrote = 0
    conn.execute("BEGIN IMMEDIATE")
    try:
        for tid, qid, reply_id in conn.execute("SELECT task_id, qid, reply_id FROM chat_task WHERE reported_ts IS NULL "
                                               "ORDER BY task_id").fetchall():
            due = _due(conn, (tid, qid, reply_id))
            if due is None:
                continue
            task, held = due
            reply_to = None
            if isinstance(reply_id, int) and conn.execute("SELECT 1 FROM chat_message WHERE id = ? AND role = 'jarvis'",
                                                          (reply_id,)).fetchone() \
                    and chat._current_qid(conn, reply_id) == qid:
                reply_to = reply_id
            cur = conn.execute("INSERT INTO chat_message (ts, role, text, state, reply_to) VALUES (?, 'jarvis', ?, 'done', ?)",
                               (_now(), _text(conn, task, held), reply_to))
            if conn.execute("UPDATE chat_task SET reported_ts = ?, report_id = ? WHERE task_id = ? AND reported_ts IS NULL",
                            (_now(), cur.lastrowid, tid)).rowcount != 1:
                conn.execute("DELETE FROM chat_message WHERE id = ?", (cur.lastrowid,))
                continue
            wrote += 1
            if log is not None:
                log.write("run", "jarvis", "core", code="chat_task_held" if held else "chat_task_reported", count=tid)
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return wrote


# ---------------------------------------------------------------- B2: "how is that going", read-only
MAX_LISTED = 4


def progress(conn, core=None):
    """The chat facts tool: where each chat-started task stands, from its task record. Step numbers, tools, states and agent
    names only: no arguments, goal, evidence or result text."""
    from . import agents, task_record
    links = conn.execute("SELECT task_id FROM chat_task ORDER BY task_id DESC LIMIT ?", (MAX_LISTED,)).fetchall()
    if not links:
        return "No tasks started from chat."
    lines = []
    for (tid,) in links:
        task = agents.get_task(conn, tid)
        if task is None:
            continue
        head = "Chat task %d (%s, %s)" % (tid, task["agent"], task["state"])
        rec = task_record.record(conn, tid)
        if rec is None:
            lines.append(head + ": no plan recorded yet.")
            continue
        steps = task_record.steps(conn, tid)
        current = task_record.first_unfinished(steps)
        listing = "; ".join("%d %s%s %s" % (s["step_no"], s["tool"], " (by %s)" % s["agent"] if s["parent_step"] is not None
                                            else "", s["state"]) for s in steps[:12])
        kids = sorted({s["agent"] for s in steps if s["parent_step"] is not None})
        line = head + (": step %d of %d (%s). " % (current["step_no"], len(steps), current["tool"]) if current
                       else ": all %d steps passed. " % len(steps))
        line += "Steps: " + listing + "."
        if kids:
            line += " Sub-agents: %s." % ", ".join(kids)
        lines.append(line)
    return "\n".join(lines) if lines else "No tasks started from chat."
