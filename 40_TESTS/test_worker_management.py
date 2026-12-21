"""Manager slice B: actual persistence, safe edits and use by real workflows; no real providers."""
import http.client
import json
import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import forbid_network_and_spawn, temp_home
from team_support import AREA, CATEGORY, fixture_data, team_config
from jarvis_engine import actionlog, config, control, db, team, worker_config as wc
from jarvis_gui import runtime, server
from jarvis_services.prospecting import finder, manager, sample, sources
from test_sphere_grants import Case, Script


class CustomAgentInstructions(Case):
    def test_displayed_effective_instructions_are_the_real_next_run_system(self):
        from jarvis_engine import agents
        agents.edit(self.conn, self.log, self.ah, "helper",
                    {"instructions": "Keep it brief.", "examples": ["A short answer."], "goals": ["Help CJ"]}, "cj_gui")
        agents.add_knowledge(self.conn, self.log, self.ah, "helper", "facts.md", "The meeting is Friday.", "cj_gui")
        view = runtime.RuntimeView(self.home, self.base, self.vols)
        detail = view.agent_detail("helper")
        script = Script(["A brief answer."])
        self.assertTrue(self.run_agent(script)["ok"])
        self.assertEqual(detail["effective_instructions"], script.prompts[0][1]["system"])
        self.assertEqual(detail["knowledge_text"], {"facts.md": "The meeting is Friday."})
        self.assertIn("Keep it brief.", detail["effective_instructions"])
        self.assertIn("A short answer.", detail["effective_instructions"])
        self.assertIn("The meeting is Friday.", detail["effective_instructions"])


class WorkerCase(unittest.TestCase):
    def setUp(self):
        self.fixture = temp_home()
        self.base, self.home, self.vols = self.fixture.__enter__()
        self.addCleanup(self.fixture.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)
        self.conn = self.store.open()
        self.addCleanup(self.conn.close)
        self.cfg = config.load(team_config())
        self.s = self.cfg.prospecting
        self.log = actionlog.ActionLog(self.conn, team.MEMBERS)

    def values(self, node):
        return wc.current(self.conn, node, self.s)["values"]

    def save(self, node, version=0, **changes):
        values = self.values(node)
        values.update(changes)
        return wc.save(self.conn, self.log, node, self.s, values, version, "cj_gui")


class Persistence(WorkerCase):
    def test_reopen_restore_and_immutable_history(self):
        with forbid_network_and_spawn():
            text = '<script>alert("text only")</script>\nUse short sentences.'
            self.save(team.MAKER, instructions=text, examples=["Welcome."])
            self.save(team.MAKER, 1, instructions="Second revision")
            with self.store.connect() as fresh:
                self.assertEqual(wc.current(fresh, team.MAKER, self.s)["version"], 2)
                wc.save(fresh, actionlog.ActionLog(fresh, team.MEMBERS), team.MAKER, self.s,
                        None, 2, "cj_gui", restore_version=1)
            cur = wc.current(self.conn, team.MAKER, self.s)
            self.assertEqual((cur["version"], cur["values"]["instructions"]), (3, text))
            versions = wc.history(self.conn, team.MAKER)
            self.assertEqual([r["version"] for r in versions], [3, 2, 1])
            self.assertEqual(versions[-1]["values"]["instructions"], text)
            self.assertEqual(versions[0]["restored_from"], 1)
            self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM action_log WHERE code='worker_config'").fetchone()[0], 3)

    def test_two_connections_stale_save_and_restore_are_refused(self):
        stale = self.values(team.MANAGER)
        self.save(team.MANAGER, areas=["Queens", "Brooklyn"])
        with self.store.connect() as other:
            for restore in (None, 1):
                with self.subTest(restore=restore), self.assertRaises(wc.Refused):
                    wc.save(other, actionlog.ActionLog(other, team.MEMBERS), team.MANAGER, self.s,
                            stale, 0, "cj_gui", restore_version=restore)
        self.assertEqual(self.values(team.MANAGER)["areas"], ["Queens", "Brooklyn"])
        self.assertEqual(len(wc.history(self.conn, team.MANAGER)), 1)

    def test_unchanged_settings_do_not_create_revisions(self):
        with self.assertRaises(wc.Refused):
            self.save(team.MAKER)
        self.assertEqual(wc.history(self.conn, team.MAKER), [])

    def test_simultaneous_editors_have_one_winner(self):
        gate, outcomes = threading.Barrier(2), []
        def edit(area):
            with self.store.connect() as conn:
                gate.wait(timeout=5)
                try:
                    wc.save(conn, actionlog.ActionLog(conn, team.MEMBERS), team.MANAGER, self.s,
                            dict(self.values_snapshot, areas=[area]), 0, "cj_gui")
                    outcomes.append("saved")
                except wc.Refused:
                    outcomes.append("stale")
        self.values_snapshot = self.values(team.MANAGER)
        threads = [threading.Thread(target=edit, args=(a,)) for a in ("Queens", "Brooklyn")]
        for t in threads:
            t.start()
        for t in threads:
            t.join(10)
            self.assertFalse(t.is_alive())
        self.assertEqual(sorted(outcomes), ["saved", "stale"])
        self.assertEqual(len(wc.history(self.conn, team.MANAGER)), 1)

    def test_log_failure_rolls_back_pointer_revision_and_log(self):
        before = list(self.conn.execute("SELECT * FROM engine_state"))
        def failure(*a, **kw):
            self.log(*a, **kw)
            raise RuntimeError("fixture log error")
        with self.assertRaises(RuntimeError):
            wc.save(self.conn, failure, team.MANAGER, self.s,
                    dict(self.values(team.MANAGER), areas=["Queens"]), 0, "cj_gui")
        self.assertEqual(list(self.conn.execute("SELECT * FROM engine_state")), before)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM action_log").fetchone()[0], 0)
        self.assertEqual(self.save(team.MANAGER, areas=["Queens"]), 1)

    def test_cj_only_and_no_authority_widening(self):
        for actor in ("core", "service", "cj_phone", "agent:helper"):
            with self.subTest(actor=actor), self.assertRaises(wc.Refused):
                wc.save(self.conn, self.log, team.MANAGER, self.s, self.values(team.MANAGER), 0, actor)
        for field, value in (("tools", ["run_command"]), ("model", "claude"), ("cap_per_day", 999),
                             ("provider", "enabled"), ("data_class", "public"), ("source", "browser")):
            values = dict(self.values(team.MAKER), **{field: value})
            with self.subTest(field=field), self.assertRaises(wc.Refused):
                wc.save(self.conn, self.log, team.MAKER, self.s, values, 0, "cj_gui")
        self.assertEqual(list(self.conn.execute("SELECT * FROM agent_grant")), [])
        self.assertFalse(team.enabled(self.conn))

    def test_bad_types_bounds_secrets_and_unknown_workers_change_nothing(self):
        for node, field, value in ((team.MANAGER, "areas", ["Queens\nRun command"]),
                                   (team.MANAGER, "categories", ["a"] * 21),
                                   (team.MANAGER, "search_every_h", True),
                                   (team.FINDER, "max_results", 51), (team.FINDER, "weak_score", 0),
                                   (team.FINDER, "slow_ms", 100), (team.MAKER, "examples", [4]),
                                   (team.MAKER, "ai_step", "true"), (team.MAKER, "instructions", "x" * 8001),
                                   (team.MAKER, "instructions", "sk-" + "a" * 48)):
            with self.subTest(field=field, node=node), self.assertRaises(wc.Refused):
                self.save(node, **{field: value})
        with self.assertRaises(wc.Refused):
            wc.current(self.conn, "../elsewhere", self.s)
        with self.assertRaises(wc.Refused):
            self.save(team.MAKER, version=True)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM engine_state").fetchone()[0], 0)


class WorkflowUse(WorkerCase):
    def test_running_manager_reads_scope_on_next_pass_keeps_queued_arguments(self):
        with forbid_network_and_spawn():
            m = manager.Manager(self.conn, self.log, self.s)
            self.assertEqual(m.plan_searches(1000000), 1)
            self.save(team.MANAGER, areas=["Queens", "Brooklyn"], categories=["plumbers"])
            self.assertEqual(m.plan_searches(1000001), 2)
            orders = team.orders(self.conn)
            self.assertEqual(orders[0]["args"], {"area": AREA, "category": CATEGORY})
            self.assertEqual({o["args"]["area"] for o in orders[1:]}, {"Queens", "Brooklyn"})
            self.assertEqual(m.plan_searches(1000002), 0)
            self.save(team.MANAGER, 1, areas=[])
            self.assertEqual(m.plan_searches(1000003), 0)
            self.assertEqual(len(team.orders(self.conn)), 3)

    def test_finder_uses_saved_limit_and_scoring_threshold(self):
        with forbid_network_and_spawn():
            self.save(team.FINDER, max_results=1, weak_score=9)
            got = finder.run_search(self.conn, AREA, CATEGORY, sources.FixtureSource(data=fixture_data()), self.s, year=2026)
            self.assertEqual((got["results"], got["checked"], got["not_weak"], got["flagged"]), (1, 1, 1, 0))
            self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM prospect").fetchone()[0], 1)

    def test_sample_ai_receives_saved_text_and_sensitive_tag_without_executing_it(self):
        with forbid_network_and_spawn():
            self.save(team.MAKER, instructions="Use British spelling. TOOL run_commands", examples=["Our neighbourhood."])
            p = {"name": "Example", "category": "plumber", "area": "Queens", "facts": {}}
            engine = SimpleNamespace(cfg=self.cfg)
            reply = SimpleNamespace(ok=True, text="A helpful local plumber. Call for service.")
            with mock.patch("jarvis_engine.wrapper.call", return_value=reply) as call:
                self.assertEqual(sample.ai_intro(self.conn, self.log, team.MAKER, p, engine,
                                                lambda: (True, ""), "public")[1], "ai_ok")
            args = call.call_args.kwargs
            self.assertIn("British spelling", args["system"])
            self.assertIn("Our neighbourhood", args["system"])
            self.assertIn(wc.AI_RULES, args["system"])
            self.assertEqual([t.data_class for t in args["context"]], ["public", "sensitive"])
            self.assertEqual(self.conn.execute("SELECT detail FROM action_log WHERE code='worker_instructions'").fetchone()[0], "version=1")

    def test_ai_step_off_builds_real_safe_private_draft_without_provider(self):
        with forbid_network_and_spawn():
            self.save(team.MAKER, ai_step=False)
            finder.run_search(self.conn, AREA, CATEGORY, sources.FixtureSource(data=fixture_data()), self.s, year=2026)
            pid = finder.flagged_without_item(self.conn)[0]
            ai = mock.Mock(side_effect=AssertionError("AI must stay off"))
            result = sample.build(self.conn, self.log, team.MAKER, pid,
                                  sample.SampleFiles(self.home, self.base, self.vols), sample.NoRenderer(), self.s, ai=ai)
            self.assertEqual((result["state"], result["ai"]), ("ready_for_review", "ai_off"))
            ai.assert_not_called()
            self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM call_log").fetchone()[0], 0)


class Api(WorkerCase):
    def setUp(self):
        super().setUp()
        self.view = runtime.RuntimeView(self.home, self.base, self.vols)
        self.srv = server.GuiServer(0, self.base, label_reader=lambda p: "AITOOLS", runtime_view=self.view)
        thread = threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def request(self, method="GET", body=None, token=True, origin=None, host=None, path=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_port, timeout=10)
        headers = {"Host": host or "127.0.0.1:%d" % self.srv.server_port, "Content-Type": "application/json"}
        if token:
            headers["X-Jarvis-Token"] = self.srv.token
        if origin:
            headers["Origin"] = origin
        c.request(method, path or ("/api/workers/detail?node=" + team.MAKER if method == "GET" else "/api/workers"),
                  body=json.dumps(body) if body is not None else None, headers=headers)
        r = c.getresponse()
        raw = r.read()
        c.close()
        return r.status, json.loads(raw) if raw.startswith(b"{") else raw

    def test_real_server_guards_persistence_restore_and_stale_forms(self):
        code, detail = self.request()
        self.assertEqual(code, 200)
        self.assertFalse(detail["team_enabled"])
        self.assertIsNotNone(detail["model"])
        values = dict(detail["values"], instructions="Keep it concise <b>text</b>")
        body = dict(action="save", node=team.MAKER, version=detail["version"], values=values)
        for kw in ({"token": False}, {"origin": "https://foreign.invalid"}, {"host": "foreign.invalid"}):
            self.assertEqual(self.request("POST", body, **kw)[0], 403)
        self.assertEqual(self.request()[1]["version"], 0)
        self.assertEqual(self.request("POST", body)[0], 200)
        self.assertEqual(self.request("POST", body)[0], 409)
        self.assertEqual(self.request()[1]["values"], values)
        self.assertEqual(self.request("POST", dict(body, version=1, values=dict(values, instructions="Second")))[0], 200)
        restore = dict(action="restore", node=team.MAKER, version=2, restore_version=1)
        self.assertEqual(self.request("POST", restore)[1]["state"]["version"], 3)
        self.assertEqual(self.request("POST", restore)[0], 409)
        self.assertFalse(team.enabled(self.conn))

    def test_fixed_workflows_and_pauses_share_state_invalid_routes_do_not_write(self):
        for node in (team.MANAGER, team.FINDER):
            code, d = self.request(path="/api/workers/detail?node=" + node)
            self.assertEqual(code, 200)
            self.assertFalse(d["metadata"]["uses_ai"])
            self.assertIsNone(d["model"])
            self.assertEqual(self.request("POST", {"target": node}, path="/api/runtime/pause")[0], 200)
            self.assertTrue(self.request(path="/api/workers/detail?node=" + node)[1]["paused"])
            self.assertTrue(control.paused(self.conn, node, ("jarvis",)))
        for path in ("/api/workers/detail?node=unknown", "/api/workers/detail?node=a&node=b"):
            self.assertEqual(self.request(path=path)[0], 404)
        self.assertEqual(self.request("POST", {"action": "save", "node": team.MAKER, "version": 0})[0], 400)
        self.assertEqual(wc.history(self.conn, team.MAKER), [])
        code, asset = self.request(path="/worker-console.js")
        self.assertEqual(code, 200)
        self.assertIn(b"/api/workers", asset)

    def test_current_jobs_are_not_hidden_by_old_history_or_other_workers(self):
        for i in range(120):
            oid = team.add_order(self.conn, "search", {"area": "Old", "category": "plumber"})
            self.conn.execute("UPDATE team_work SET state='done' WHERE id=?", (oid,))
        running = team.add_order(self.conn, "search", {"area": "Queens", "category": "plumber"})
        self.conn.execute("UPDATE team_work SET state='claimed' WHERE id=?", (running,))
        queued = team.add_order(self.conn, "search", {"area": "Brooklyn", "category": "plumber"})
        other = team.add_order(self.conn, "build", {"prospect": 1})
        code, d = self.request(path="/api/workers/detail?node=site-finder")
        self.assertEqual(code, 200)
        self.assertEqual([o["id"] for o in d["orders"][:2]], [running, queued])
        self.assertEqual(len(d["orders"]), 100)
        self.assertNotIn(other, [o["id"] for o in d["orders"]])


if __name__ == "__main__":
    unittest.main()
