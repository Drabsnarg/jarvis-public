"""The money-research agent, engine side (D23, D25 #10; D33 part 9; 10_DOCS/FULLRUN_DESIGN.md part 9).

On demand only: `jarvis research start "<topic>"` (CJ only) records ONE request in the guarded DB
(engine_state "research:request": the topic and the time; logged). The running core takes it at its
next tick (apply) and starts the registered, pinned "research-agent" through the supervisor and the
fixed launcher (refused while paused; a request older than MAX_AGE_S is refused, never acted on
later). The agent takes the topic from the DB (take), writes ONE structured brief (brief) and puts it
in the approval queue as a "research_idea" item. It never acts, buys, posts or contacts anyone.
"""
import json
import re

from . import approval_queue, control

AGENT = "research-agent"
KEY = "research:request"
MAX_AGE_S = 600
_TOPIC = re.compile(r"^[^\x00-\x1f]{3,200}$")


class ResearchRefused(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def request(conn, log, topic, actor, wall):
    if actor not in control.CJ_ACTORS:
        raise ResearchRefused("not_cj")
    topic = " ".join((topic or "").split()) if isinstance(topic, str) else ""
    if not _TOPIC.match(topic):
        raise ResearchRefused("bad_topic")
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) ON CONFLICT(key) DO UPDATE "
                 "SET value = excluded.value, ts = excluded.ts", (KEY, json.dumps({"topic": topic, "at": int(wall)})))
    log.write("run", AGENT, actor, code="request_research")
    return topic


def pending(conn):
    r = conn.execute("SELECT value FROM engine_state WHERE key = ?", (KEY,)).fetchone()
    try:
        d = json.loads(r[0]) if r else None
        return d if isinstance(d, dict) and isinstance(d.get("topic"), str) and isinstance(d.get("at"), int) else None
    except ValueError:
        return None


def take(conn):
    """The agent takes the request (removed, so it is worked on once). None if there is none."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        d = pending(conn)
        conn.execute("DELETE FROM engine_state WHERE key = ?", (KEY,))
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return d


def apply(core):
    """At each tick: start the agent for a fresh request (the agent itself takes the topic)."""
    node = core.sup.nodes.get(AGENT) if core.sup else None
    d = pending(core.conn)
    if d is None or node is None:
        return
    age = core.wall() - d["at"]
    if age > MAX_AGE_S or age < -MAX_AGE_S:
        core.conn.execute("DELETE FROM engine_state WHERE key = ?", (KEY,))
        core.log("refuse", AGENT, "core", code="research_stale", detail="age_s=%d" % age)
        return
    if node.state in ("running", "backoff"):
        return  # one at a time; the request waits for the running one to finish
    core.sup.start(AGENT, "cj_cli", "research")  # refused and logged while paused, failed or held


def brief(topic, ai_text=None):
    """The structured brief (template-first; the AI text, when there is any, only adds ideas)."""
    ideas = [x for x in (ai_text or []) if isinstance(x, str) and x.strip()][:5]
    return {"topic": topic,
            "ideas": ideas or ["(waiting for an AI service: none is switched on, so no ideas were written yet)"],
            "sources_needed": ["What people already pay for in this area, and how much (public price lists)",
                               "Who already offers it nearby or online (public listings)",
                               "Any licence, tax or legal rule that applies (official sources)"],
            "effort": "Unknown until the ideas are written: to be estimated per idea.",
            "risk": "Unknown until the ideas are written; nothing is spent or committed by this note.",
            "notice": approval_queue.RESEARCH_NOTICE, "brief_from": "ai" if ideas else "template"}
