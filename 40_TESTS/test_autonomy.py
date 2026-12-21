"""v1.1.40 (D166): Autonomy Control Center areas."""
import json
import os
import re
import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "20_SRC"))
from jarvis_engine import autonomy, permissions  # noqa: E402

SRC = Path(__file__).resolve().parent.parent / "20_SRC"
# Callers that pass conn=None to permissions.check with a non-CJ actor: an area cannot be read there yet.
# gmail_triage: its spam-move check repeats the scope; both its callers (agent_tools, grants) check with a connection first.
# This list may only shrink.
NO_CONN_CALLERS = {"jarvis_engine/gmail_triage.py"}


def db():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE engine_state (key TEXT PRIMARY KEY, value TEXT, ts TEXT)")
    return c


class Log:
    def __init__(self):
        self.rows = []

    def write(self, *a, **k):
        self.rows.append((a, k))


class Areas(unittest.TestCase):
    def test_every_path_and_action_has_an_area(self):
        permissions.check(None, "gui", "route:/api/chat", actor="cj_gui")  # fills the tables
        for path, actions in permissions.PATH_ACTIONS.items():
            if path in autonomy.EXEMPT:
                continue
            for action in actions:
                self.assertIn(autonomy.area_for(path, action), autonomy.AREAS, (path, action))

    def test_no_hard_line_has_an_area_switch_of_its_own(self):
        for name in autonomy.AREAS:
            self.assertNotIn(name, permissions.ALWAYS_GATED)

    def test_default_and_damaged_are_all_on(self):
        c = db()
        self.assertEqual(set(autonomy.levels(c).values()), {"on"})
        for bad in ("not json", "[]", json.dumps({"mail": "loose"})):
            c.execute("INSERT OR REPLACE INTO engine_state VALUES (?,?,?)", (autonomy.KEY, bad, "0"))
            self.assertEqual(set(autonomy.levels(c).values()), {"on"}, bad)

    def test_off_refuses_jarvis_never_cj(self):
        c, log = db(), Log()
        autonomy.set_level(c, log, "mail", "off", "cj_gui")
        self.assertEqual(autonomy.refuses(c, "gmail", "mail_change", "core"), "autonomy_off:mail")
        self.assertIsNone(autonomy.refuses(c, "gmail", "mail_change", "cj_gui"))
        self.assertIsNone(autonomy.refuses(c, "research_desk", "web_search", "core"))
        self.assertIsNone(autonomy.refuses(c, "gui", "route:/api/gmail", "core"))
        self.assertEqual(len(log.rows), 1)

    def test_only_cj_sets_areas(self):
        c = db()
        for actor in ("core", "agent:x", "scheduler", "cj_phone", ""):
            with self.assertRaises(PermissionError):
                autonomy.set_level(c, None, "mail", "on", actor)
        with self.assertRaises(ValueError):
            autonomy.set_level(c, None, "send_anything", "on", "cj_gui")

    def test_areas_follow_what_the_action_does(self):  # audit v1.1.40 r1 MEDIUM 1 and 3
        self.assertEqual(autonomy.area_for("agent_tool", "tool:gmail"), "mail")
        self.assertEqual(autonomy.area_for("agent_tool", "tool:web_fetch"), "research")
        self.assertEqual(autonomy.area_for("agent_tool", "tool:fetch_public_url"), "research")
        self.assertEqual(autonomy.area_for("agent_tool", "tool:create_task"), "agents")
        self.assertIsNone(autonomy.area_for("chat_tool", "chat:gmail_search"))  # CJ's own chat request
        self.assertIsNone(autonomy.area_for("memory", "memory_write"))
        c = db()
        autonomy.set_level(c, None, "mail", "off", "cj_gui")
        self.assertTrue(permissions.check(c, "chat_tool", "chat:gmail_search", actor="core"))
        self.assertFalse(permissions.check(c, "agent_tool", "tool:gmail", actor="agent:x"))

    def test_an_off_area_writes_no_refusal_row(self):  # audit r1 MEDIUM 2: no row per scheduler tick
        c, log = db(), Log()
        autonomy.set_level(c, None, "agents", "off", "cj_gui")
        for _ in range(5):
            self.assertFalse(permissions.check(c, "scheduler", "enqueue_task", actor="scheduler", log=log))
        self.assertEqual(log.rows, [])

    def test_malformed_values_are_refused_cleanly(self):  # audit r1 LOW 3
        for area, level in (([], "on"), ("mail", None), ({}, {}), ("mail", "ON")):
            with self.assertRaises(ValueError):
                autonomy.set_level(db(), None, area, level, "cj_gui")

    def test_unreadable_refuses(self):
        c = sqlite3.connect(":memory:")  # no engine_state table
        self.assertEqual(autonomy.refuses(c, "gmail", "mail_change", "core"), "autonomy_unreadable")

    def test_the_central_check_reads_the_area(self):
        c = db()
        self.assertTrue(permissions.check(c, "gmail", "mail_change", actor="core"))
        autonomy.set_level(c, None, "mail", "off", "cj_gui")
        d = permissions.check(c, "gmail", "mail_change", actor="core")
        self.assertEqual((d.ok, d.why), (False, "autonomy_off:mail"))
        autonomy.set_level(c, None, "research", "off", "cj_gui")
        self.assertFalse(permissions.check(c, "watchlist", "web_search", actor="core"))
        self.assertTrue(permissions.check(c, "chat_tool", "chat:web_search", actor="core"))  # CJ's own chat request (r1 MEDIUM 3)

    def test_callers_without_a_connection_are_known(self):
        found = set()
        for p in SRC.rglob("*.py"):
            text = p.read_text(encoding="utf-8")
            for m in re.finditer(r"permissions\.check\(None,\s*\"([a-z_]+)\"[^\n]*actor=([^,)]+)", text):
                if m.group(1) in autonomy.EXEMPT or "cj_" in m.group(2) or "approver" in m.group(2) or "approval.actor" in m.group(2):
                    continue
                found.add(p.relative_to(SRC).as_posix())
        self.assertLessEqual(found, NO_CONN_CALLERS)


class RealLog(unittest.TestCase):
    def test_history_row_passes_the_action_log(self):
        from jarvis_engine import actionlog
        self.assertTrue(actionlog.LABEL.match("area=calendar,from=off,to=on"))


class Lanes(unittest.TestCase):  # audit v1.1.40 r5 MEDIUM 1
    def test_ai_off_stops_unattended_lanes_only(self):
        from jarvis_engine import subscription_lanes
        c = db()
        c.execute("CREATE TABLE contact (name TEXT)")
        before = {o: subscription_lanes.admit_detail(c, "claude", "what is 2+2", None, o, False) for o in ("cj_typed", "ai_chat", "agent")}
        self.assertEqual(before["agent"], (None, None))
        autonomy.set_level(c, None, "ai", "off", "cj_gui")
        for origin in ("agent", "watchlist", "pilot"):
            why, code = subscription_lanes.admit_detail(c, "claude", "what is 2+2", None, origin, False)
            self.assertEqual((why, code), ("refused_permission", "permission"), origin)
        for origin in ("cj_typed", "ai_chat"):
            self.assertEqual(subscription_lanes.admit_detail(c, "claude", "what is 2+2", None, origin, False), before[origin], origin)
        autonomy.set_level(c, None, "ai", "on", "cj_gui")
        self.assertNotEqual(subscription_lanes.admit_detail(c, "claude", "what is 2+2", None, "agent", False)[1], "permission")


class ChildRun(unittest.TestCase):  # audit v1.1.40 r2 MEDIUM 1
    def ctx(self, conn, **kw):
        import types
        c = types.SimpleNamespace(conn=conn, log=Log(), actor="agent:parent", clock=lambda: __import__("datetime").datetime.now(__import__("datetime").timezone.utc), parent_ctx=None,
                                  delegation_task=None, grant_view=None, should_stop=None)
        c.__dict__.update(kw)
        return c

    def test_a_child_or_delegated_tool_is_stopped_by_its_own_area(self):
        from jarvis_engine import grants
        c = db()
        c.execute("CREATE TABLE agent_tool_use (ts TEXT, agent TEXT, tool TEXT, ok INTEGER, why TEXT)")
        autonomy.set_level(c, None, "mail", "off", "cj_gui")
        autonomy.set_level(c, None, "research", "off", "cj_gui")
        for kw in ({"parent_ctx": object()}, {"delegation_task": 7}):
            for tool, area in (("gmail", "mail"), ("web_fetch", "research"), ("fetch_public_url", "research")):
                out = grants.use(self.ctx(c, **kw), "child", tool, {"op": "archive"})
                self.assertEqual((out["ok"], out["why"]), (False, "autonomy_off:" + area), (kw, tool))


class Phone(unittest.TestCase):
    def test_phone_turns_off_never_on(self):
        c = db()
        c.execute("CREATE TABLE action_log (id INTEGER PRIMARY KEY, ts TEXT, actor TEXT, code TEXT, detail TEXT)")
        autonomy.set_level(c, None, "agents", "off", "cj_phone")
        self.assertEqual(autonomy.levels(c)["agents"], "off")
        with self.assertRaises(PermissionError):
            autonomy.set_level(c, None, "agents", "on", "cj_phone")
        self.assertEqual(autonomy.levels(c)["agents"], "off")
        autonomy.set_level(c, None, "agents", "on", "cj_gui")
        self.assertEqual(autonomy.view(c)["areas"][3]["level"], "on")

    def test_phone_handler_identifies_itself(self):
        from jarvis_gui import private_access, server
        self.assertEqual(server.Handler.ACTOR, "cj_gui")
        self.assertEqual(private_access.PrivateHandler.ACTOR, "cj_phone")
        from jarvis_gui import phone_policy as pp  # v1.1.41: off is free from the phone, on and resume ask the password
        self.assertEqual(pp.classify("/api/autonomy", {"area": "mail", "level": "off"}, server.POST_ROUTES), pp.FREE)
        self.assertEqual(pp.classify("/api/autonomy", {"area": "mail", "level": "on"}, server.POST_ROUTES), pp.STEP_UP)
        self.assertEqual(pp.classify("/api/runtime/resume", {"target": "all"}, server.POST_ROUTES), pp.STEP_UP)
        self.assertIn("/api/autonomy", server.POST_ROUTES)


if __name__ == "__main__":
    unittest.main()
