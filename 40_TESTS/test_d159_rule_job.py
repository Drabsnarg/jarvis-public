"""D159: the mail rule runner as its own background core job: zero Gmail calls when off, bounded recent-Inbox listing, gates before
the listing and before every batch, never holds the core tick, restart-safe, CJ-only switch on the local dashboard, plain
status. Fakes only: a fake Gmail transport, no network, no model."""
import json
import re
import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from test_d159_rule_runner import Access, Base, NOW, SWITCH_ON, CONFIRMED, iso, SRC  # noqa: E402,F401
from jarvis_engine import actionlog, agents, control, db, mail_rules, permissions  # noqa: E402

GUI = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_gui"


class JobBase(Base):
    def setUp(self):
        super().setUp()
        self.rule("from @school.edu goes to JARVIS/School")
        self.mail("m1", sender="Zed Secret <office@school.edu>", subject="Quiet Subject Words")

    def job(self, **kw):
        return self.r.job(self.conn, self.log, self.access, now=NOW, **kw)

    def calls(self):
        return list(self.t.calls)


class ZeroWhenOffOrNoRules(JobBase):
    def test_switch_off_makes_zero_gmail_calls(self):
        self.r.save_settings(self.conn, self.log, {"enabled": False, "per_run": 10}, "cj_gui")
        self.assertFalse(self.r.due(self.conn))
        rep = self.job()
        self.assertEqual((rep["state"], self.access.opened, self.calls()), ("off", 0, []))

    def test_no_active_rule_makes_zero_gmail_calls(self):
        mail_rules.remove(self.conn, self.log, "r1", "cj_gui")
        self.assertFalse(self.r.due(self.conn))
        rep = self.job()
        self.assertEqual((rep["state"], self.access.opened, self.calls()), ("no_rules", 0, []))

    def test_due_needs_both(self):
        self.assertTrue(self.r.due(self.conn))
        self.conn.execute("UPDATE engine_state SET value='junk' WHERE key=?", (self.r.KEY,))
        self.assertFalse(self.r.due(self.conn))


class Listing(JobBase):
    def test_lists_one_bounded_recent_inbox_page_and_moves(self):
        for i in range(30):
            self.mail("x%d" % i, sender="a@other.org", subject="n")
        rep = self.job()
        searches = [c for c in self.calls() if c[0] == "search"]
        self.assertEqual(len(searches), 1, "one page, no paging loop")
        self.assertEqual(searches[0][2], 25)
        for part in ("in:inbox", "after:2026/12/06", "-in:trash"):
            self.assertIn(part, searches[0][1])
        self.assertEqual([m["id"] for m in rep["moved"]], ["m1"])
        self.assertEqual(rep["state"], "ok")
        self.assertFalse([c for c in self.calls() if c[0] == "detail"], "ids only, no 25 detail reads for the listing")

    def test_saves_the_last_pass_without_senders_or_subjects(self):
        self.job()
        last = self.r.last_run(self.conn)
        self.assertEqual((last["state"], last["moved"], last["at"]), ("ok", 1, NOW))
        self.assertIn("m1 by rule r1", last["text"])
        blob = json.dumps(self.conn.execute("SELECT key, value FROM engine_state").fetchall()) + json.dumps(
            self.conn.execute("SELECT code, detail FROM action_log").fetchall())
        for secret in ("Zed Secret", "Quiet Subject Words", "office@school.edu"):
            self.assertNotIn(secret, blob)
        self.assertTrue(self.conn.execute("SELECT 1 FROM action_log WHERE code='mail_rule_move'").fetchone())

    def test_a_restart_repeats_no_move(self):
        self.job()
        writes = list(self.writes())
        self.access = Access(self.t, self.dir.name, self.sender_rules)  # a new core, a new service, the same journal
        rep = self.job()
        self.assertEqual((rep["moved"], self.writes()), ([], writes))


class Gates(JobBase):
    def test_pause_before_the_listing_means_no_gmail_call(self):
        self.conn.execute("INSERT INTO engine_state(key,value,ts) VALUES ('pause','paused','x') ON CONFLICT(key) DO UPDATE SET value='paused'")
        rep = self.job()
        self.assertEqual((rep["state"], self.access.opened, self.calls()), ("paused", 0, []))
        self.assertTrue(self.r.last_run(self.conn))

    def test_watcher_killed_agents_group_paused_and_permission_all_stop_before_the_listing(self):
        ah = agents.Home(self.home, self.base, self.vols)
        agents.create(self.conn, self.log, ah, {"name": "inbox-watcher", "purpose": "Watch CJ's new mail"}, "cj_gui")
        agents.set_killed(self.conn, self.log, "inbox-watcher", True, "cj_gui")
        self.assertEqual(self.job()["state"], "watcher_killed")
        agents.set_killed(self.conn, self.log, "inbox-watcher", False, "cj_gui")
        self.conn.execute("INSERT INTO engine_state(key,value,ts) VALUES (?,?,'x')", (agents.GROUP_PAUSE, "paused"))
        self.assertEqual(self.job()["state"], "watcher_paused")
        self.conn.execute("DELETE FROM engine_state WHERE key=?", (agents.GROUP_PAUSE,))
        real = permissions.check
        permissions.check = lambda *a, **k: permissions.Decision(False, "permission_unknown_action")
        self.addCleanup(setattr, permissions, "check", real)
        self.assertEqual(self.job()["state"], "permission_refused")
        self.assertEqual((self.access.opened, self.calls()), (0, []))

    def test_switch_off_after_the_listing_stops_the_next_batch(self):
        self.mail("m2")
        real = self.t.modify

        def modify(ident, add=(), remove=()):
            out = real(ident, add=add, remove=remove)
            self.r.save_settings(self.conn, self.log, {"enabled": False, "per_run": 10}, "cj_gui")
            return out
        self.t.modify = modify
        rep = self.job()
        self.assertEqual([m["id"] for m in rep["moved"]], ["m1"])
        self.assertEqual(rep["state"], "off")
        self.assertIn("INBOX", self.labels("m2"))

    def test_pause_after_the_listing_stops_the_next_batch(self):
        self.mail("m2")
        real = self.t.modify

        def modify(ident, add=(), remove=()):
            out = real(ident, add=add, remove=remove)
            self.conn.execute("INSERT INTO engine_state(key,value,ts) VALUES ('pause','paused','x') ON CONFLICT(key) DO UPDATE SET value='paused'")
            return out
        self.t.modify = modify
        rep = self.job()
        self.assertEqual(([m["id"] for m in rep["moved"]], rep["state"]), (["m1"], "paused"))
        self.assertIn("INBOX", self.labels("m2"))

    def test_shutdown_request_stops_before_moving(self):
        rep = self.job(cancelled=lambda: True)
        self.assertEqual((rep["state"], rep["moved"], self.writes()), ("stopping", [], []))


class GmailTrouble(JobBase):
    def test_disconnected_is_reported_and_is_a_backoff_state(self):
        self.access.down = "consent_required"
        rep = self.job()
        self.assertEqual((rep["state"], rep["moved"]), ("gmail_unavailable", []))
        self.assertIn("gmail_unavailable", self.r.FAIL_STATES)
        self.assertEqual(self.r.last_run(self.conn)["state"], "gmail_unavailable")

    def test_a_failing_listing_is_reported_never_done(self):
        def boom(q, limit):
            raise TimeoutError("slow")
        self.t.search_ids = boom
        rep = self.job()
        self.assertEqual((rep["state"], rep["moved"], self.writes()), ("gmail_error", [], []))
        self.assertIn("moved nothing", self.r.last_run(self.conn)["text"])


class Status(JobBase):
    def test_plain_reasons(self):
        s = self.r.status(self.conn, "connected")
        self.assertEqual((s["moving"], s["why_not"], s["rules"], s["last"]), (True, [], 1, None))
        self.r.save_settings(self.conn, self.log, {"enabled": False, "per_run": 10}, "cj_gui")
        self.assertIn("The switch is off.", self.r.status(self.conn, "connected")["why_not"])
        self.r.save_settings(self.conn, self.log, {"enabled": True, "per_run": 10}, "cj_gui", now=SWITCH_ON)
        self.assertTrue(any("not connected" in w for w in self.r.status(self.conn, "consent_required")["why_not"]))
        mail_rules.remove(self.conn, self.log, "r1", "cj_gui")
        self.assertIn("You have no confirmed mail rules.", self.r.status(self.conn, "connected")["why_not"])

    def test_pause_agents_and_watcher_are_named(self):
        self.conn.execute("INSERT INTO engine_state(key,value,ts) VALUES (?,?,'x')", (agents.GROUP_PAUSE, "paused"))
        self.assertTrue(any("Agents are paused" in w for w in self.r.status(self.conn, "connected")["why_not"]))
        self.conn.execute("DELETE FROM engine_state WHERE key=?", (agents.GROUP_PAUSE,))
        self.conn.execute("INSERT INTO engine_state(key,value,ts) VALUES ('pause','paused','x') ON CONFLICT(key) DO UPDATE SET value='paused'")
        self.assertTrue(any("Jarvis is paused" in w for w in self.r.status(self.conn, "connected")["why_not"]))

    def test_permission_refusal_is_named(self):
        real = permissions.check
        permissions.check = lambda *a, **k: permissions.Decision(False, "x")
        self.addCleanup(setattr, permissions, "check", real)
        self.assertTrue(any("permission layer" in w for w in self.r.status(self.conn, "connected")["why_not"]))


class Wording(JobBase):
    def test_rule_texts_follow_the_switch(self):
        card = mail_rules.propose(self.conn, "from @b.org goes to JARVIS/B", "cj_gui")
        self.assertIn("switch is ON", " ".join(card["lines"]))
        self.assertNotIn("do not move mail by themselves yet", " ".join(card["lines"]))
        self.assertIn("switch is ON", mail_rules.list_text(self.conn))
        self.r.save_settings(self.conn, self.log, {"enabled": False, "per_run": 10}, "cj_gui")
        self.assertIn("switch is OFF", mail_rules.list_text(self.conn))
        self.assertIn("do not move any mail", mail_rules.list_text(self.conn))
        card = mail_rules.propose(self.conn, "from @c.org goes to JARVIS/C", "cj_gui")
        self.assertIn("switch is OFF", " ".join(card["lines"]))


class Dashboard(Base):
    def setUp(self):
        super().setUp()
        from jarvis_gui import runtime
        self.runtime = runtime
        self.view = runtime.RuntimeView(self.home, self.base, self.vols)
        self.conn.commit()

    def body(self, enabled, per_run=10):
        return {"action": "mail_rules_switch", "enabled": enabled, "per_run": per_run}

    def test_cj_clicks_the_switch_and_it_is_recorded_as_cj_gui(self):
        out = self.view.mail_rules_switch(self.body(False, 4))
        self.assertEqual((out["mail_rules"]["enabled"], out["mail_rules"]["per_run"]), (False, 4))
        self.assertIn("off", out["message"])
        with self.view._store().connect() as conn:
            row = conn.execute("SELECT actor FROM action_log WHERE code='mail_rules_runner' ORDER BY id DESC").fetchone()
            self.assertEqual(row[0], "cj_gui")
            self.assertEqual(self.r.settings(conn)["per_run"], 4)

    def test_bad_requests_change_nothing(self):
        for bad in ({"action": "mail_rules_switch", "enabled": "yes", "per_run": 5}, {"action": "mail_rules_switch", "enabled": True},
                    dict(self.body(True), x=1), self.body(True, 99), self.body(True, 0), [], None):
            with self.assertRaises(self.runtime.RuntimeRefused, msg=str(bad)):
                self.view.mail_rules_switch(bad)
        with self.view._store().connect() as conn:
            self.assertTrue(self.r.settings(conn)["enabled"], "still as setUp left it")

    def test_non_cj_actors_are_refused_by_the_store(self):
        for actor in ("agent", "core", "inbox-watcher", "chat", "cj", "cj_gui "):
            with self.assertRaises(PermissionError, msg=actor):
                self.r.save_settings(self.conn, self.log, {"enabled": False, "per_run": 5}, actor)

    def test_route_is_local_only_and_dispatched_from_the_existing_gmail_action(self):
        from jarvis_gui import private_access, server
        from jarvis_gui import phone_policy as pp  # v1.1.41: the switch works from the phone only with the password
        # v1.1.42 (D170, r1 L5): /api/gmail now has free actions (Undo, cancel scan), but never the rule switch
        self.assertFalse(pp.FREE_ACTIONS["/api/gmail"]({"action": "mail_rules_switch"}))
        self.assertFalse(pp.window_admits("/api/gmail", {"action": "mail_rules_switch"}))
        self.assertEqual(pp.classify("/api/gmail", {"action": "mail_rules_switch"}, server.POST_ROUTES), pp.STEP_UP)
        self.assertEqual(pp.classify("/api/gmail", {"action": "connect"}, server.POST_ROUTES), pp.PC_ONLY)
        code = (GUI / "runtime.py").read_text(encoding="utf-8")
        self.assertIn("if action == 'mail_rules_switch'", code)
        self.assertNotIn("mail_rules_switch", (GUI / "server.py").read_text(encoding="utf-8"), "no new route")
        self.assertIn("/api/gmail", server.__dict__.get("__doc__", "") + (GUI / "server.py").read_text(encoding="utf-8"))

    def test_status_is_in_the_gmail_listing_payload_source(self):
        code = (GUI / "runtime.py").read_text(encoding="utf-8")
        self.assertIn("'mail_rules': self.mail_rules_status(rows)", code)

    def test_settings_page_has_the_switch_confirm_and_plain_reasons(self):
        js = (GUI / "static" / "settings.js").read_text(encoding="utf-8")
        for needle in ("Mail rules move mail", "mail_rules_switch", "UI.confirm", "Right now nothing is moving", "Gmail Review",
                       "never deletes, trashes, marks spam, forwards, replies or sends", "inbox-watcher agent is paused or stopped"):
            self.assertIn(needle, js)

    def test_chat_agents_and_models_cannot_reach_the_switch(self):
        for name in ("agent_tools.py", "grants.py", "chat.py", "chat_gmail.py", "brain.py", "wrapper.py", "agents.py",
                     "subagents.py", "mcp_client.py", "channels.py"):
            text = (SRC / name).read_text(encoding="utf-8")
            self.assertNotIn("save_settings", text.replace("self_send.save_settings", "").replace("mail_watch.save_rules", ""), name)
            self.assertNotIn("mailrules:runner", text, name)
            self.assertNotIn("mail_rules_switch", text, name)
        from jarvis_engine import db as dbm, permissions as perm
        self.assertFalse([t for t in dbm.GRANT_TOOLS if "rule" in t])
        self.assertFalse([t for t in perm.CHAT_TOOLS if "rule" in t and t != "gmail_rules"])


class CoreJob(unittest.TestCase):
    """The real core with a fake Gmail: the job runs on its own worker, never on the tick."""

    def setUp(self):
        from engine_support import temp_home
        from runtime_support import FakeClock, FixtureCode, only_launcher_spawns
        from test_gmail_workflows import FakeTransport
        self.fx = FixtureCode()
        self.addCleanup(self.fx.__exit__)
        self._home = temp_home()
        self.base, self.home, self.vols = self._home.__enter__()
        self.addCleanup(self._home.__exit__, None, None, None)
        self.clock = FakeClock()
        self._iso = only_launcher_spawns()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        self.cores = []
        self.addCleanup(self._stop)
        self.reg = self.fx.load({"plain": self.fx.service("sleeper")})
        import tempfile
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.t = FakeTransport()
        self.t.labels.append({"id": "Label_S", "name": "JARVIS/School", "type": "user"})
        self.access = Access(self.t, self.dir.name, {"allowlist": [], "blocklist": [], "never_spam": []})
        self.r = __import__("jarvis_engine.mail_rule_runner", fromlist=["x"])
        self.t.add("m1", sender="Office <office@school.edu>", subject="Hello", labels=("INBOX", "UNREAD"), received=iso(8, 10))

    def _stop(self):
        for c in self.cores:
            c.shutdown()

    def new_core(self):
        from jarvis_engine import core
        c = core.Core(self.home, self.reg, allowed_base=self.base, resolver=self.vols, clock=self.clock, grace_s=1.0,
                      gmail=self.access, wall=lambda: NOW)
        self.cores.append(c)
        return c.start()

    def cj(self):
        return db.Store(self.home, self.base, self.vols).connect()

    def setup_rule(self, switch=True):
        with self.cj() as conn:
            log = actionlog.ActionLog(conn, ["jarvis"])
            card = mail_rules.propose(conn, "from @school.edu goes to JARVIS/School", "cj_gui", now=CONFIRMED)
            mail_rules.confirm(conn, log, card["proposal_id"], card["digest"], "cj_gui", now=CONFIRMED)
            if switch:
                self.r.save_settings(conn, log, {"enabled": True, "per_run": 10}, "cj_gui", now=SWITCH_ON)

    def pump(self, c, seconds=0):
        """Tick, move the clock, wait for the worker to finish what the tick started."""
        self.clock.advance(seconds)
        c.tick()
        c.mail_rules_worker.wait(10)

    def moved(self):
        return [x for x in self.t.calls if x[0] == "modify"]

    def test_switch_off_or_no_rule_never_starts_a_job_or_touches_gmail(self):
        c = self.new_core()
        for _ in range(4):
            self.pump(c, 400)
        self.assertEqual((self.access.opened, self.t.calls, c.mail_rules_worker.runs), (0, [], 0))
        self.setup_rule(switch=False)
        for _ in range(3):
            self.pump(c, 400)
        self.assertEqual((self.access.opened, self.t.calls, c.mail_rules_worker.runs), (0, [], 0), "rule but switch off")

    def test_on_runs_after_the_start_delay_on_the_worker_and_moves_once(self):
        self.setup_rule()
        c = self.new_core()
        self.pump(c)
        self.assertEqual(self.moved(), [], "the first pass waits START_DELAY_S")
        self.pump(c, 61)
        self.assertEqual(len(self.moved()), 1)
        self.assertEqual(c.mail_rules_worker.runs, 1)
        self.pump(c, 100)
        self.assertEqual(c.mail_rules_worker.runs, 1, "not again before the interval")
        self.pump(c, 400)
        self.assertEqual(c.mail_rules_worker.runs, 2)
        self.assertEqual(len(self.moved()), 1, "the second pass found nothing new to move")

    def test_core_restart_does_not_repeat_a_move(self):
        self.setup_rule()
        c = self.new_core()
        self.pump(c)
        self.pump(c, 61)
        self.assertEqual(len(self.moved()), 1)
        c.shutdown()
        c2 = self.new_core()
        self.pump(c2)
        self.pump(c2, 61)
        self.assertEqual(c2.mail_rules_worker.runs, 1)
        self.assertEqual(len(self.moved()), 1)

    def test_pause_stops_the_job(self):
        self.setup_rule()
        c = self.new_core()
        with self.cj() as conn:
            control.pause(conn, "all", "cj_cli", c.names)
        self.pump(c)
        self.pump(c, 500)
        self.assertEqual((self.access.opened, self.t.calls, c.mail_rules_worker.runs), (0, [], 0))

    def test_a_slow_gmail_does_not_hold_the_tick_and_only_one_pass_runs(self):
        self.setup_rule()
        gate, entered = threading.Event(), threading.Event()
        real = self.access.service

        def slow(account_id=None, **kw):
            entered.set()
            gate.wait(20)
            return real(account_id, **kw)
        self.access.service = slow
        c = self.new_core()
        self.pump(c)
        self.clock.advance(61)
        started = time.monotonic()
        c.tick()
        self.assertLess(time.monotonic() - started, 2.0, "the tick returned while Gmail was stuck")
        self.assertTrue(entered.wait(5))
        self.assertTrue(c.mail_rules_worker.busy())
        for _ in range(3):
            self.clock.advance(400)
            c.tick()
        gate.set()
        c.mail_rules_worker.wait(10)
        self.assertEqual(c.mail_rules_worker.runs, 1, "no second pass was started while the first was in flight")

    def test_gmail_failure_backs_off_and_a_clean_pass_resets(self):
        self.setup_rule()
        self.access.down = "consent_required"
        c = self.new_core()
        self.pump(c)
        self.pump(c, 61)
        self.assertEqual(c.mail_rules_worker.runs, 1)
        self.pump(c, 1)   # judge the failed pass: the gap doubles
        self.assertEqual(c._mail_rules_gap, 2 * self.r.INTERVAL_S)
        self.pump(c, self.r.INTERVAL_S + 5)
        self.assertEqual(c.mail_rules_worker.runs, 1, "still inside the doubled gap")
        self.pump(c, self.r.INTERVAL_S)
        self.assertEqual(c.mail_rules_worker.runs, 2)
        self.access.down = None
        self.pump(c, 1)
        self.assertEqual(c._mail_rules_gap, 4 * self.r.INTERVAL_S)
        self.pump(c, 4 * self.r.INTERVAL_S + 1)
        self.assertEqual(len(self.moved()), 1)
        self.pump(c, 1)
        self.assertEqual(c._mail_rules_gap, self.r.INTERVAL_S, "a clean pass resets the gap")

    def test_no_gmail_wired_means_no_job(self):
        from jarvis_engine import core
        c = core.Core(self.home, self.reg, allowed_base=self.base, resolver=self.vols, clock=self.clock, grace_s=1.0)
        self.cores.append(c)
        c.start()
        self.setup_rule()
        self.pump(c, 500)
        self.assertEqual(c.mail_rules_worker.runs, 0)


if __name__ == "__main__":
    unittest.main()
