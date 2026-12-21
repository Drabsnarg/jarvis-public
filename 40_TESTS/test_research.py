"""D33 part 9: the on-demand money-research agent (10_DOCS/FULLRUN_DESIGN.md part 9).

Covers: migration 11 (the queue accepts research ideas; rows and rules kept); CJ-only requests;
the brief's checks; the agent's one job in-process with a fake provider (ready) and as shipped with
no provider (refused, logged, waits for AI); approving an idea does nothing and touches nothing; the
REAL agent process started by a REAL core on request (and not while paused; a stale request
refused); the shipped registry entry; the CLI; the idea card in the dashboard.
"""
import io
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import FakeSecretBackend  # noqa: E402
from engine_support import forbid_network_and_spawn, remove_fixture, temp_home  # noqa: E402
from runtime_support import FakeClock, only_launcher_spawns, wait_dead, wait_for  # noqa: E402
from team_support import fake_engine, set_limits, team_config  # noqa: E402
from jarvis_engine import (actionlog, approval_queue as aq, cli, config, control, core, db, keystore, registry,  # noqa: E402
                           research)
from jarvis_gui import runtime  # noqa: E402
from jarvis_services import research_agent  # noqa: E402

AGENT = research.AGENT


def research_cfg(enabled=True):
    d = team_config()
    d["lanes"]["research"] = {"data_class": "public", "enabled": enabled, "cap_per_day": 5,
                              "chain": ["groq", "cerebras", "openrouter", "claude"]}
    d["purposes"] = d["purposes"] + ["research_brief"]
    return d


class Case(unittest.TestCase):
    def setUp(self):
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)
        self.conn = self.store.open()
        self.addCleanup(self.conn.close)
        self.log = actionlog.ActionLog(self.conn, [AGENT])


class Migration(unittest.TestCase):
    def test_v10_rows_survive_and_ideas_are_accepted(self):
        c = sqlite3.connect(":memory:", isolation_level=None)
        c.execute("PRAGMA recursive_triggers=ON")
        with mock.patch.object(db, "MIGRATIONS", db.MIGRATIONS[:10]), mock.patch.object(db, "SCHEMA_VERSION", 10):
            db.migrate(c)
        c.execute("INSERT INTO approval_item (ts, node, action, destination, payload, payload_sha256, state, updated_ts) "
                  "VALUES ('t', 'n', 'outreach_draft', 'd', '{}', 'x', 'new', 't')")
        before = c.execute("SELECT * FROM approval_item").fetchall()
        self.assertEqual(db.migrate(c), db.SCHEMA_VERSION)
        self.assertEqual(c.execute("SELECT * FROM approval_item").fetchall(), before)
        c.execute("INSERT INTO approval_item (ts, node, action, destination, payload, payload_sha256, state, updated_ts) "
                  "VALUES ('t', 'n', 'research_idea', 'none', '{}', 'y', 'new', 't')")
        for sql in ("DELETE FROM approval_item", "INSERT INTO approval_item (ts, node, action, destination, payload, "
                    "payload_sha256, state, updated_ts) VALUES ('t', 'n', 'buy_stock', 'd', '{}', 'z', 'new', 't')",
                    "UPDATE approval_item SET state = 'approved', decided_by = 'service'"):
            with self.subTest(sql=sql), self.assertRaises(sqlite3.DatabaseError):
                c.execute(sql)


class Request(Case):
    def test_cj_only_and_a_plain_topic(self):
        with self.assertRaises(research.ResearchRefused):
            research.request(self.conn, self.log, "Lawn care in Springfield", "service", 1000)
        for bad in ("", "ab", "x" * 201, None):  # (line breaks are folded into spaces)
            with self.subTest(topic=bad), self.assertRaises(research.ResearchRefused):
                research.request(self.conn, self.log, bad, "cj_cli", 1000)
        self.assertEqual(research.request(self.conn, self.log, "  Lawn  care ", "cj_cli", 1000), "Lawn care")
        self.assertEqual(research.take(self.conn)["topic"], "Lawn care")
        self.assertIsNone(research.take(self.conn), "taken once")

    def test_the_brief_is_checked(self):
        b = research.brief("Lawn care")
        self.assertEqual(aq.research_problems(b), [])
        self.assertEqual(b["brief_from"], "template")
        for k in ("topic", "ideas", "sources_needed", "effort", "risk", "notice"):
            bad = dict(b)
            bad[k] = "" if k != "ideas" and k != "sources_needed" else []
            with self.subTest(missing=k):
                self.assertTrue(aq.research_problems(bad))


class Agent(Case):
    def test_with_a_fake_provider_the_idea_is_ready_and_approving_it_does_nothing(self):
        cfg = config.load(research_cfg())
        set_limits(self.conn, AGENT, [[AGENT, 5], ["jarvis", 5]])
        research.request(self.conn, self.log, "Lawn care in Springfield", "cj_cli", 1000)
        eng = fake_engine(self.store, cfg, ["Mow lawns on weekends\nVisit http://spam.example\nSell compost"])
        with forbid_network_and_spawn() as v:
            item, state = research_agent.run_once(self.conn, self.log, AGENT, cfg, eng)
            self.assertEqual(state, "ready_for_review")
            it = aq.get(self.conn, item)
            self.assertEqual((it["action"], it["destination"], it["payload"]["ideas"]),
                             ("research_idea", "none", ["Mow lawns on weekends", "Sell compost"]))
            self.assertEqual(aq.decide(self.conn, self.log, item, "approve", aq.review_code(it["payload_sha256"]),
                                       "cj_cli"), "approved", "an idea has no files to check")
        self.assertEqual(v, [])

    def test_as_shipped_the_model_step_is_refused_logged_and_the_idea_waits(self):
        cfg = config.load()
        research.request(self.conn, self.log, "Lawn care", "cj_cli", 1000)
        eng = research_agent.wrapper.Engine(cfg, self.store, research_agent.pause.PauseSwitch(self.store),
                                            research_agent.NoKeys(), adapters={})
        item, state = research_agent.run_once(self.conn, self.log, AGENT, cfg, eng)
        self.assertEqual(state, "waiting_for_ai")
        self.assertIn(("refuse", "ai_cap"), [(r["kind"], r["code"]) for r in actionlog.rows(self.conn)],
                      "the agent's AI budget is 0 as shipped, so even the wrapper is not asked")
        self.assertIsNone(research_agent.run_once(self.conn, self.log, AGENT, cfg, eng), "no request: nothing done")


class Process(unittest.TestCase):
    def test_the_real_agent_runs_once_on_request_and_never_while_paused(self):
        cfg = config.load()
        reg = registry.load(agents=tuple(cfg.agents), job_functions=tuple(core.JOB_FUNCTIONS))
        self.assertNotIn(AGENT, reg.load_problems or {})
        e = reg.entries[AGENT]
        self.assertEqual((e.autostart, e.restart, e.parent, e.fs_write), (False, "never", "jarvis", ()))
        with temp_home() as (base, home, vols), only_launcher_spawns():
            only = registry.Registry(entries={AGENT: e}, code_root=reg.code_root, module_prefix=reg.module_prefix,
                                     source_sha256=reg.source_sha256, path=reg.path, load_problems={}, tools={})
            clock, wall = FakeClock(), FakeClock(2_000_000_000.0)
            c = core.Core(home, only, allowed_base=base, resolver=vols, clock=clock, cfg=cfg, grace_s=2.0, jobs={},
                          wall=wall)
            c.start()
            pids = set()
            try:
                c.tick()
                self.assertEqual(c.sup.status()[AGENT]["state"], "stopped", "never by itself")
                with db.Store(home, base, vols).connect() as conn:
                    control.pause(conn, "all", "cj_cli", [AGENT])
                    research.request(conn, actionlog.ActionLog(conn, [AGENT]), "Lawn care", "cj_cli", wall())
                c.tick()
                self.assertIn(("refuse", "paused"), [(r["kind"], r.get("code")) for r in c.recorded if r["node"] == AGENT])
                with db.Store(home, base, vols).connect() as conn:
                    control.resume(conn, "all", "cj_cli", [AGENT])

                def done():
                    clock.advance(0.5)
                    c.tick()
                    pids.update(v["pid"] for v in c.sup.status().values() if v["pid"])
                    return aq.counts(c.conn, "research_idea")["waiting_for_ai"] == 1 and \
                        c.sup.status()[AGENT]["state"] == "stopped"
                self.assertTrue(wait_for(done, 60, step=0.25))
                self.assertIsNone(research.pending(c.conn))
                with db.Store(home, base, vols).connect() as conn:
                    research.request(conn, actionlog.ActionLog(conn, [AGENT]), "Old idea", "cj_cli", wall() - 3600)
                c.tick()
                self.assertIn(("refuse", "research_stale"), [(r["kind"], r.get("code")) for r in c.recorded])
            finally:
                c.shutdown()
                for p in pids:
                    self.assertTrue(wait_dead(p))


class CliGui(Case):
    def test_cli_and_the_idea_card(self):
        def run(*argv):
            out = io.StringIO()
            code = cli.main(list(argv), environ={"JARVIS_HOME": self.home}, allowed_base=self.base, resolver=self.vols,
                            out=out, require_release=False, secrets=keystore.AlertSecrets(FakeSecretBackend()),
                            task_query=lambda: "n/a")
            return code, out.getvalue()
        code, text = run("research", "start", "Lawn care in Springfield")
        self.assertEqual(code, 0, text)
        self.assertIn("never acts, buys, posts or contacts anyone", text)
        self.assertIn("A request is waiting", run("research", "status")[1])
        self.assertEqual(run("research", "start", "x")[0], 2)
        research.take(self.conn)
        aq.submit(self.conn, self.log, AGENT, None, "none", research.brief("Lawn care"), True, action="research_idea")
        cards = runtime.RuntimeView(self.home, allowed_base=self.base, resolver=self.vols).approvals()["items"]
        idea = [c for c in cards if c.get("kind") == "idea"][0]
        self.assertEqual((idea["name"], idea["page"], idea["shots"]), ("Research idea: Lawn care", False, 0))
        self.assertIn(aq.RESEARCH_NOTICE, idea["draft_body"])


if __name__ == "__main__":
    unittest.main()
