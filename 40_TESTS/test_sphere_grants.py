"""D48/D49 (sphere round PART 4): standing grants per agent, the agent tasks, the core's agent work.

- grants: give/revoke are CJ's and logged; every non-grantable kind is refused (give, use, and the DB
  itself); scopes are checked (folders, sites, channels); rate caps per hour and day;
- one enforcement point: a tool runs only through grants.use, which reads the grant fresh each
  time, so a revoke takes effect on the very next use inside a running agent;
- pause and the kill switch stop an agent mid-run (between tool steps and while the model answers),
  and nothing is kept;
- the tools: read_folders inside its folders only (no "..", no link or junction, the AITOOLS drive
  only through jarvis_gui.guard), write_output new files in its own folder only, notify_cj sends a
  fixed sentence (never the agent's text), cards only CJ decides, fetch_public_url https GET to
  allowed sites only through the injected transport (the real one checks every address is public
  and runs in the D31 pool);
- the core: CJ's queued task runs on the agents' worker with a fake local model; schedules; quiet
  hours; a task left running is marked interrupted; no engine = refused; the dashboard API.
"""
import datetime as dt
import http.client
import json
import os
import re
import sqlite3
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import FakeKeyBackend, forbid_network_and_spawn, remove_fixture, temp_home  # noqa: E402
from runtime_support import FakeClock  # noqa: E402
from test_agents import agent_cfg  # noqa: E402
from test_local_lane import FakeLocal  # noqa: E402
from jarvis_engine import (actionlog, agent_tools, agent_work, agents, config, control, core, db, grants, local, pause,  # noqa: E402
                           public_fetch, registry, wrapper)
from jarvis_engine.keystore import KeyStore  # noqa: E402
from jarvis_gui import runtime, server  # noqa: E402

REPO = Path(__file__).resolve().parents[1]


class Reply:
    def __init__(self, text, ok=True, reason="ok"):
        self.ok, self.text, self.reason, self.provider, self.model = ok, text, reason, "ollama", "fake"


class Script:
    """A scripted model: each call returns the next reply; `before[n]` runs before the n-th reply."""

    def __init__(self, replies, before=None):
        self.replies, self.before, self.prompts = list(replies), before or {}, []

    def __call__(self, lane, prompt, **kw):
        self.prompts.append((prompt, kw))
        n = len(self.prompts)
        if n in self.before:
            self.before[n]()
        return Reply(self.replies.pop(0)) if self.replies else Reply("done")


class Case(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)
        self.conn = self.store.open()
        self.addCleanup(self.conn.close)
        self.log = actionlog.ActionLog(self.conn, ["jarvis"])
        self.ah = agents.Home(self.home, self.base, self.vols)
        agents.create(self.conn, self.log, self.ah, {"name": "helper", "purpose": "Helps"}, "cj_gui")
        grants.give(self.conn, self.log, "helper", "use_ai", {}, "cj_gui")
        self.folder = tempfile.mkdtemp(prefix="jx-grant-")
        self.addCleanup(remove_fixture, self.folder)
        Path(self.folder, "notes.md").write_text("Buy milk.", encoding="utf-8")
        self.fetched, self.alerts = [], []
        self.ctx = grants.Context(conn=self.conn, log=self.log, actor="core", home=self.home, allowed_base=self.base,
                                  resolver=self.vols, fetch=self.fake_fetch, label_of=lambda root: "OTHER",
                                  raise_alert=lambda *a: self.alerts.append(a) or 1)

    def fake_fetch(self, url, host):
        self.fetched.append((url, host))
        return 200, {"content-type": "text/html; charset=utf-8"}, b"<p>Open 9-5</p>", False

    def use(self, tool, args):
        return grants.use(self.ctx, "helper", tool, args)

    def engine(self):
        class E:
            cfg = config.load(agent_cfg())
        return E()

    def run_agent(self, script, task="Do it"):
        return agents.run(self.conn, self.log, self.ah, "helper", task, self.engine(), "core", call=script, tools=self.ctx)

    def rows(self, code):
        return [r["detail"] for r in actionlog.rows(self.conn, limit=1000) if r["code"] == code]


class NotGrantable(Case):
    def test_every_forbidden_kind_is_refused_everywhere(self):
        for kind in grants.NOT_GRANTABLE:
            with self.subTest(kind=kind):
                with self.assertRaises(grants.GrantRefused) as cm:
                    grants.give(self.conn, self.log, "helper", kind, {}, "cj_gui")
                self.assertEqual(cm.exception.code, "not_grantable")
                self.assertEqual(self.use(kind, {})["why"], "not_grantable")
        for other in ("shell", "send_email", "delete", "", None, 3):
            self.assertIn(self.use(other, {})["why"], ("unknown_tool", "not_grantable"))
        with self.assertRaises(sqlite3.IntegrityError):  # the DB itself names the only six tools
            self.conn.execute("INSERT INTO agent_grant (agent, tool, scope, per_hour, per_day, given_by, given_ts) "
                              "VALUES ('helper', 'run_code', '{}', 1, 1, 'cj_gui', 'x')")
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("INSERT INTO agent_grant (agent, tool, scope, per_hour, per_day, given_by, given_ts) "
                              "VALUES ('helper', 'use_ai', '{}', 1, 1, 'core', 'x')")
        self.assertIn("agent=helper,tool=run_code,why=not_grantable", self.rows("tool_refused"))

    def test_only_cj_grants_and_revokes(self):
        for actor in ("core", "service", "scheduler"):
            with self.assertRaises(grants.GrantRefused):
                grants.give(self.conn, self.log, "helper", "write_output", {}, actor)
        with self.assertRaises(grants.GrantRefused):
            grants.revoke(self.conn, self.log, "helper", "use_ai", "core")
        with self.assertRaises(grants.GrantRefused) as cm:
            grants.give(self.conn, self.log, "nobody", "use_ai", {}, "cj_gui")
        self.assertEqual(cm.exception.code, "unknown_agent")


class Scopes(Case):
    def test_folders(self):
        for bad in ([], ["notes"], ["C:\\"], ["C:\\Jarvis\\home"], ["c:\\windows\\system32"], ["C:\\JarvisBackup"],
                    ["D:\\a\\..\\b"], ["C:\\Program Files\\x"], [self.folder] * 11, "D:\\x"):
            with self.subTest(bad=bad), self.assertRaises(grants.GrantRefused):
                grants.give(self.conn, self.log, "helper", "read_folders", {"folders": bad}, "cj_gui")
        grants.give(self.conn, self.log, "helper", "read_folders", {"folders": [self.folder]}, "cj_gui")
        got = self.use("read_folders", {"action": "read", "path": os.path.join(self.folder, "notes.md")})
        self.assertEqual((got["ok"], got["result"]["text"]), (True, "Buy milk."))
        self.assertEqual(self.ctx.tagged, ["sensitive"], "what it reads counts as private")
        self.assertTrue(self.use("read_folders", {"action": "list", "path": self.folder})["ok"])
        outside = tempfile.mkdtemp(prefix="jx-outside-")
        self.addCleanup(remove_fixture, outside)
        Path(outside, "secret.md").write_text("no", encoding="utf-8")
        for path in (os.path.join(outside, "secret.md"), self.folder + "\\..\\" + os.path.basename(outside) + "\\secret.md",
                     self.folder + "x\\notes.md", "notes.md"):
            with self.subTest(path=path):
                self.assertFalse(self.use("read_folders", {"action": "read", "path": path})["ok"])
        import _winapi
        link = os.path.join(self.folder, "jump")
        _winapi.CreateJunction(outside, link)  # a junction inside the granted folder pointing out of it
        r = self.use("read_folders", {"action": "read", "path": os.path.join(link, "secret.md")})
        self.assertEqual((r["ok"], r["why"]), (False, "link_refused"))
        names = [e["name"] for e in self.use("read_folders", {"action": "list", "path": self.folder})["result"]["entries"]]
        self.assertNotIn("jump", names, "a link is never shown or followed")
        self.ctx.label_of = None
        self.assertEqual(self.use("read_folders", {"action": "read", "path": os.path.join(self.folder, "notes.md")})["why"],
                         "not_wired", "without the drive check it fails closed")

    def test_the_aitools_drive_goes_only_through_the_guard(self):
        root = tempfile.mkdtemp(prefix="jx-aitools-")
        self.addCleanup(remove_fixture, root)
        proj = Path(root, "ALPHA")
        (proj / "50_HANDOFF").mkdir(parents=True)
        (proj / "RESUME.md").write_text("# RESUME\nall good", encoding="utf-8")
        (proj / "50_HANDOFF" / "HANDOFF_1.md").write_text("handoff", encoding="utf-8")
        (proj / "private.txt").write_text("not for agents", encoding="utf-8")
        grants.give(self.conn, self.log, "helper", "read_folders", {"folders": [str(proj)]}, "cj_gui")
        self.ctx.label_of = lambda r: "AITOOLS"
        from jarvis_gui import guard
        calls = []
        real = guard.read_text
        with mock.patch.object(agent_tools, "_aitools", lambda ctx, path: (root, os.path.relpath(path, root).split("\\"))), \
                mock.patch.object(guard, "read_text", lambda *a, **k: calls.append(a) or real(*a, **k)):
            ok = self.use("read_folders", {"action": "read", "path": str(proj / "RESUME.md")})
            self.assertEqual((ok["ok"], ok["result"]["text"]), (True, "# RESUME\nall good"))
            self.assertEqual(calls[0][:4], (root, "ALPHA", "", "RESUME.md"), "read through the guard")
            self.assertTrue(self.use("read_folders", {"action": "read", "path": str(proj / "50_HANDOFF" / "HANDOFF_1.md")})["ok"])
            no = self.use("read_folders", {"action": "read", "path": str(proj / "private.txt")})
            self.assertEqual((no['ok'],no['result']['text']),(True,'not for agents'),'CJ D54 authorizes ordinary project text inside the grant')
            listing = self.use("read_folders", {"action": "list", "path": str(proj)})["result"]["entries"]
            self.assertEqual(sorted(e["name"] for e in listing), ["50_HANDOFF", "RESUME.md",'private.txt'])
        self.assertEqual((proj / "private.txt").read_text(encoding="utf-8"), "not for agents")

    def test_fetch_is_get_https_and_allowlisted(self):
        for bad in ([], ["localhost"], ["10.0.0.1"], ["printer.local"], ["exa mple.com"], "example.com"):
            with self.subTest(bad=bad), self.assertRaises(grants.GrantRefused):
                grants.give(self.conn, self.log, "helper", "fetch_public_url", {"domains": bad}, "cj_gui")
        grants.give(self.conn, self.log, "helper", "fetch_public_url", {"domains": ["example.com", "*.gov.uk"]}, "cj_gui")
        self.assertTrue(self.use("fetch_public_url", {"url": "https://example.com/hours"})["ok"])
        self.assertTrue(self.use("fetch_public_url", {"url": "https://www.gov.uk/x"})["ok"])
        for url, why in (("http://example.com/", "https_only"), ("https://user:pw@example.com/", "https_only"),
                         ("https://example.com:8443/", "https_only"), ("https://evil.example.org/", "site_not_allowed"),
                         ("https://example.com.evil.org/", "site_not_allowed"), ("https://gov.uk/", "site_not_allowed"),
                         ("https://127.0.0.1/", "site_not_allowed")):
            with self.subTest(url=url):
                self.assertEqual(self.use("fetch_public_url", {"url": url})["why"], why)
        self.assertEqual(self.use("fetch_public_url", {"url": "https://example.com/", "method": "POST"})["why"], "get_only")
        self.assertEqual([h for _, h in self.fetched], ["example.com", "www.gov.uk"], "only the allowed GETs went out")
        self.assertEqual(self.ctx.tagged, ["public", "public"])

    def test_the_real_transport_checks_addresses_and_uses_the_pool(self):
        pub = [(2, 1, 6, "", ("93.184.216.34", 443))]
        self.assertEqual(public_fetch.check_addresses(pub)[0][1], ("93.184.216.34", 443))
        for ip in ("127.0.0.1", "10.1.2.3", "192.168.1.5", "172.16.0.1", "169.254.1.1", "100.64.0.1", "0.0.0.0",
                   "::1", "fe80::1", "fc00::1", "224.0.0.1"):
            with self.subTest(ip=ip), self.assertRaises(public_fetch.NotPublic):
                public_fetch.check_addresses(pub + [(2, 1, 6, "", (ip, 443))])  # one bad address refuses the lot
        seen = []
        with mock.patch.object(public_fetch.outbound, "bounded", lambda fn, *a, **k: seen.append((fn, a, k)) or "ok"):
            self.assertEqual(public_fetch.transport("https://example.com/", "example.com"), "ok")
        self.assertIs(seen[0][0], public_fetch._get)
        self.assertEqual((seen[0][2]["deadline_s"], seen[0][2]["dns_s"]), (20.0, 5.0))
        with self.assertRaises(ValueError):
            public_fetch.transport("http://example.com/", "example.com")
        src = (REPO / "20_SRC" / "jarvis_engine" / "public_fetch.py").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r'conn\.request\("([A-Z]+)"', src), ["GET"])
        self.assertIn("check_addresses(infos)[0]", src, "the checked address is the one connected to")
        self.assertNotIn("getproxies", src)
        prod = (REPO / "20_SRC" / "jarvis_engine" / "production.py").read_text(encoding="utf-8")
        self.assertIn("return pf.transport", prod)


class RatesRevokeAndTools(Case):
    def test_rate_caps(self):
        grants.give(self.conn, self.log, "helper", "create_task", {}, "cj_gui", per_hour=2, per_day=3)
        got = [self.use("create_task", {"title": "t%d" % i})["why"] for i in range(3)]
        self.assertEqual(got, ["ok", "ok", "rate_cap_hour"])
        later = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=2)
        self.ctx.now = lambda: later
        self.assertEqual([self.use("create_task", {"title": "x"})["why"] for _ in range(2)], ["ok", "rate_cap_day"])
        with self.assertRaises(grants.GrantRefused):
            grants.give(self.conn, self.log, "helper", "create_task", {}, "cj_gui", per_hour=grants.MAX_PER_HOUR + 1)  # v1.1.22: 600

    def test_a_revoke_takes_effect_inside_a_running_agent(self):
        grants.give(self.conn, self.log, "helper", "create_task", {}, "cj_gui")
        step = 'TOOL {"tool": "create_task", "args": {"title": "Call the bank"}}'
        script = Script([step, step, "All done."],
                        before={2: lambda: grants.revoke(self.conn, self.log, "helper", "create_task", "cj_gui")})
        r = self.run_agent(script)
        self.assertTrue(r["ok"])
        self.assertEqual([d for d in self.rows("tool_ok") if "create_task" in d], ["agent=helper,tool=create_task,why=ok"])
        self.assertIn("agent=helper,tool=create_task,why=no_grant", self.rows("tool_refused"))
        self.assertEqual(len(agents.cards(self.conn, "helper")), 1, "the second use was refused")
        self.assertIn('"why": "no_grant"', script.prompts[2][0], "the agent is told it was refused")

    def test_pause_and_kill_stop_a_run_and_keep_nothing(self):
        grants.give(self.conn, self.log, "helper", "write_output", {}, "cj_gui")
        step = 'TOOL {"tool": "write_output", "args": {"name": "plan.md", "text": "step"}}'
        for name, stopper, clear in (
                ("pause", lambda: control.pause(self.conn, "all", "cj_cli", []),
                 lambda: control.resume(self.conn, "all", "cj_cli", [])),
                ("kill", lambda: agents.set_killed(self.conn, self.log, "helper", True, "cj_gui"),
                 lambda: agents.set_killed(self.conn, self.log, "helper", False, "cj_gui"))):
            with self.subTest(stop=name):
                r = self.run_agent(Script([step, "Final answer."], before={2: stopper}))  # stops while the model answers
                self.assertFalse(r["ok"])
                self.assertIn(r["reason"], ("paused_during_run", "killed_during_run"))
                self.assertEqual(self.use("write_output", {"name": "late.md", "text": "x"})["why"],
                                 "paused" if name == "pause" else "killed", "nothing granted works while stopped")
                clear()
                r = self.run_agent(Script([step, step, "Final"], before={2: stopper}))
                self.assertFalse(r["ok"])
                clear()
        out = Path(self.home, "agents", "helper", "output")
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["file-plan.md"], "only the one step done before the stop")
        r = self.run_agent(Script(["Answer."]), task="Plan")
        self.assertTrue(r["ok"], "cleared: it runs again")

    def test_runs_need_the_use_ai_grant_and_its_budget(self):
        grants.revoke(self.conn, self.log, "helper", "use_ai", "cj_gui")
        self.assertEqual(self.run_agent(Script(["x"]))["reason"], "no_ai_grant")
        grants.give(self.conn, self.log, "helper", "use_ai", {}, "cj_gui")
        agents.edit(self.conn, self.log, self.ah, "helper", {"caps": {"ai_calls_per_day": 1}}, "cj_gui")
        grants.give(self.conn, self.log, "helper", "create_task", {}, "cj_gui")
        r = self.run_agent(Script(['TOOL {"tool": "create_task", "args": {"title": "a"}}', "done"]))
        self.assertEqual(r["reason"], "ai_budget", "the second model call is over its budget")

    def test_tools_in_their_own_scope(self):
        for tool in ("write_output", "notify_cj", "create_approval"):
            grants.give(self.conn, self.log, "helper", tool, {}, "cj_gui")
        self.assertTrue(self.use("write_output", {"name": "a.md", "text": "key sk-ABCDEFGHIJKLMNOPQRSTUVWX12345"})["ok"])
        self.assertEqual(self.use("write_output", {"name": "a.md", "text": "again"})["why"], "exists", "never an overwrite")
        for bad in ("../x.md", "x.exe", "C:\\x.md", ".x.md"):
            self.assertEqual(self.use("write_output", {"name": bad, "text": "x"})["why"], "bad_name")
        written = Path(self.home, "agents", "helper", "output", "file-a.md").read_text(encoding="utf-8")
        self.assertNotIn("sk-ABCDEFGHIJKLMNOPQRSTUVWX12345", written)
        n = self.use("notify_cj", {"text": "The bank called back."})
        self.assertTrue(n["ok"])
        self.assertEqual(self.alerts[0][:3], ("jarvis", "agent_notice", "warn"))
        self.assertNotIn("bank", json.dumps(self.alerts), "the alert carries a fixed sentence, never the agent's text")
        self.assertEqual(self.use("notify_cj", {"text": "password=hunter2hunter2"})["why"], "secret")
        a = self.use("create_approval", {"title": "Book a plumber", "body": "Tuesday"})["result"]["card"]
        with self.assertRaises(sqlite3.IntegrityError):  # only CJ decides a card, even straight in the DB
            self.conn.execute("UPDATE agent_card SET state = 'accepted', decided_by = 'core' WHERE id = ?", (a,))
        with self.assertRaises(agents.AgentRefused):
            agents.card_decide(self.conn, self.log, a, "accepted", "core")
        self.assertEqual(agents.card_decide(self.conn, self.log, a, "accepted", "cj_gui"), "accepted")


def tiny_registry():
    cfg = config.load()
    reg = registry.load(agents=tuple(cfg.agents), job_functions=tuple(core.JOB_FUNCTIONS))
    return registry.Registry(entries={}, code_root=reg.code_root, module_prefix=reg.module_prefix,
                             source_sha256=reg.source_sha256, path=reg.path, load_problems={}, tools={})


class CoreWork(unittest.TestCase):
    def test_the_core_runs_queued_and_scheduled_tasks(self):
        with temp_home() as (base, home, vols), forbid_network_and_spawn():
            store = db.Store(home, base, vols)
            fake = FakeLocal("Here is the plan.")
            eng = wrapper.Engine(config.load(agent_cfg()), store, pause.PauseSwitch(store), KeyStore(FakeKeyBackend({})),
                                 transport=lambda *a: (500, b""), runner=lambda *a: (1, ""), local_transport=fake)
            wall = FakeClock(dt.datetime(2026, 10, 29, 9, 0).timestamp())
            c = core.Core(home, tiny_registry(), allowed_base=base, resolver=vols, clock=FakeClock(), wall=wall,
                          cfg=config.load(), grace_s=1.0, jobs={}, models_engine=eng)
            with store.connect() as conn:  # a task left running by an earlier core
                log = actionlog.ActionLog(conn, ())
                local.switch(conn, log, True, "cj_cli")
                ah = agents.Home(home, base, vols)
                agents.create(conn, log, ah, {"name": "planner", "schedule": {"kind": "interval", "minutes": 60,
                                                                               "task": "Plan the next hour"}}, "cj_gui")
                grants.give(conn, log, "planner", "use_ai", {}, "cj_gui")
                stale = agents.task_create(conn, log, "planner", "Old", "cj_gui", "cj_gui")
                agents.task_state(conn, stale, "running")
                first = agents.task_create(conn, log, "planner", "Plan Tuesday", "cj_gui", "cj_gui")
            c.start()
            try:
                self.assertEqual(agents.get_task(c.conn, stale)["why"], "interrupted")
                c.tick()  # the schedule queues one; CJ's task (older) starts first
                self.assertTrue(c.settle(10))
                c.tick()
                self.assertTrue(c.settle(10))
                c.tick()
                rows = {t["text"]: t for t in agents.tasks(c.conn, "planner")}
                self.assertEqual((rows["Plan Tuesday"]["state"], rows["Plan Tuesday"]["source"]), ("done", "cj_gui"))
                self.assertEqual((rows["Plan the next hour"]["state"], rows["Plan the next hour"]["source"]), ("done", "schedule"))
                self.assertEqual(len(fake.calls), 2)
                self.assertTrue(rows["Plan Tuesday"]["result"].endswith(".md"))
                c.tick()
                self.assertEqual(len(agents.tasks(c.conn, "planner")), 3, "not due again within the hour")
                wall.advance(3600)
                c.tick()
                self.assertTrue(c.settle(10))
                self.assertEqual(len(agents.tasks(c.conn, "planner")), 4, "due again after an hour")
                agents.set_killed(c.conn, actionlog.ActionLog(c.conn, ()), "planner", True, "cj_gui")
                wall.advance(3600)
                c.tick()
                self.assertTrue(c.settle(10))
                self.assertEqual(len(agents.tasks(c.conn, "planner")), 4, "a killed agent's schedule is skipped")
                agents.set_killed(c.conn, actionlog.ActionLog(c.conn, ()), "planner", False, "cj_gui")
                agents.edit(c.conn, actionlog.ActionLog(c.conn, ()), agents.Home(home, base, vols), "planner",
                            {"quiet": {"from": "00:00", "to": "23:59"}}, "cj_gui")
                queued = agents.task_create(c.conn, actionlog.ActionLog(c.conn, ()), "planner", "Quiet one", "cj_gui", "cj_gui")
                c.tick()
                self.assertTrue(c.settle(10))
                self.assertEqual(agents.get_task(c.conn, queued)["state"], "queued", "quiet hours hold it")
                agents.task_run_now(c.conn, actionlog.ActionLog(c.conn, ()), queued, "cj_gui")
                c.tick()
                self.assertTrue(c.settle(10))
                self.assertEqual(agents.get_task(c.conn, queued)["state"], "done", "CJ's run now still runs")
            finally:
                c.shutdown()

    def test_without_an_engine_a_task_is_refused_plainly(self):
        from team_support import daytime_availability
        with temp_home() as (base, home, vols):
            c = core.Core(home, tiny_registry(), allowed_base=base, resolver=vols, clock=FakeClock(), cfg=config.load(),
                          grace_s=1.0, jobs={})
            c.start()
            try:
                log = actionlog.ActionLog(c.conn, ())
                agents.create(c.conn, log, agents.Home(home, base, vols), {"name": "x1"}, "cj_gui")
                daytime_availability(c.conn)
                t = agents.task_create(c.conn, log, "x1", "Hi", "cj_gui", "cj_gui")
                c.tick()
                self.assertTrue(c.settle(10))
                self.assertEqual((agents.get_task(c.conn, t)["state"], agents.get_task(c.conn, t)["why"]),
                                 ("refused", "no_ai_engine"))
            finally:
                c.shutdown()


class Api(unittest.TestCase):
    def test_console_actions_through_the_server(self):
        with temp_home() as (base, home, vols):
            folder = tempfile.mkdtemp(prefix="jx-console-")
            try:
                view = runtime.RuntimeView(home, allowed_base=base, resolver=vols)
                srv = server.GuiServer(0, folder, label_reader=lambda p: "AITOOLS", runtime_view=view,
                                       key_present=lambda p: False)
                threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
                try:
                    def post(body, token=True):
                        c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
                        h = {"Host": "127.0.0.1:%d" % srv.server_port, "Content-Type": "application/json"}
                        if token:
                            h["X-Jarvis-Token"] = srv.token
                        c.request("POST", "/api/agents", body=json.dumps(body), headers=h)
                        r = c.getresponse()
                        d = json.loads(r.read() or b"{}")
                        c.close()
                        return r.status, d

                    def get(path):
                        c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
                        c.request("GET", path, headers={"Host": "127.0.0.1:%d" % srv.server_port})
                        r = c.getresponse()
                        d = json.loads(r.read() or b"{}")
                        c.close()
                        return r.status, d
                    self.assertEqual(post({"action": "create", "spec": {"name": "writer"}})[0], 200)
                    self.assertEqual(post({"action": "grant", "name": "writer", "tool": "use_ai"}, token=False)[0], 403)
                    self.assertEqual(post({"action": "grant", "name": "writer", "tool": "use_ai"})[0], 200)
                    s, d = post({"action": "grant", "name": "writer", "tool": "run_code"})
                    self.assertEqual(s, 400)
                    self.assertIn("can never be granted", d["error"])
                    self.assertEqual(post({"action": "grant", "name": "writer", "tool": "fetch_public_url",
                                           "scope": {"domains": ["example.com"]}, "per_hour": 5, "per_day": 10})[0], 200)
                    self.assertEqual(post({"action": "task_create", "name": "writer", "text": "Draft", "run_now": True})[0], 200)
                    self.assertEqual(post({"action": "kill", "name": "writer", "on": True})[0], 200)
                    self.assertEqual(post({"action": "edit", "name": "writer", "spec": {
                        "goals": ["Short notes"], "temperature": 0.4, "schedule": {"kind": "daily", "at": "07:30", "task": "Morning"},
                        "quiet": {"from": "22:00", "to": "07:00"}, "caps": {"ai_calls_per_day": 9}}})[0], 200)
                    self.assertEqual(post({"action": "knowledge", "name": "writer", "file": "style.md", "text": "Be brief."})[0], 200)
                    self.assertEqual(post({"action": "revoke", "name": "writer", "tool": "fetch_public_url"})[0], 200)
                    self.assertEqual(post({"action": "nuke", "name": "writer"})[0], 400)
                    s, d = get("/api/agents/detail?name=writer")
                    self.assertEqual(s, 200)
                    self.assertTrue(d["killed"])
                    self.assertEqual([g["tool"] for g in d["grants"]], ["use_ai"])
                    self.assertEqual([t["priority"] for t in d["tasks"]], [1])
                    self.assertEqual((d["spec"]["goals"], d["spec"]["temperature"], d["spec"]["knowledge"]),
                                     (["Short notes"], 0.4, ["style.md"]))
                    self.assertIn("grant_revoked", [a["code"] for a in d["activity"]])
                    self.assertEqual(set(d["not_grantable"]), set(grants.NOT_GRANTABLE))
                    self.assertEqual(get("/api/agents/detail?name=../x")[0], 404)
                    self.assertEqual(get("/api/agents/detail?name=writer&x=1")[0], 404)
                finally:
                    srv.shutdown()
                    srv.server_close()
            finally:
                remove_fixture(folder)


if __name__ == "__main__":
    unittest.main()


class ConsolePage(unittest.TestCase):
    """The agent console's page code, read as text, and every new script parsed by node.js."""

    def setUp(self):
        self.js = (REPO / "20_SRC" / "jarvis_gui" / "static" / "agent-console.js").read_text(encoding="utf-8")

    def test_every_tab_and_the_risky_ones_ask_first(self):
        for tab in ("Overview", "Chat", "Tasks", "Goals", "Instructions", "Knowledge", "Tools & grants", "Model", "Training",
                    "Schedule", "Limits", "Activity"):
            self.assertIn('label: "%s" }' % tab, self.js)
        for what in ('title: "Revoke \\"', 'title: "Grant \\"', 'title: d.killed ?', 'title: "Go back to version "'):
            self.assertIn("UI.confirm({ " + what, self.js)
        self.assertIn('"Never allowed: sending to anyone but you, deleting files, spending money, posting publicly, '
                      'running code or commands, reading passwords."', self.js)

    def test_writes_only_through_the_token_helper(self):
        for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", "fetch("):
            self.assertNotIn(bad, self.js)
        self.assertNotRegex(self.js, r"https?://")
        self.assertEqual(sorted(set(re.findall(r'UI\.write\("(/api/[a-z/]+)"', self.js))),
                         ["/api/agents"])  # fixed workers moved to worker-console.js, tested through its real API
        self.assertNotIn('"run"', self.js, "the page queues tasks; it never runs a model")

    def test_rule11(self):
        from jarvis_gui import plain
        for t in re.findall(r'"([^"\\]*(?:\\.[^"\\]*)*)"', self.js):
            if len(t.split()) >= 3:
                self.assertEqual(plain.banned_words(t), [], t)
        for t in runtime.RuntimeView.AGENT_REFUSED.values():
            self.assertEqual(plain.banned_words(t), [], t)
        for t in agents.RUN_WHY.values():
            self.assertEqual(plain.banned_words(t), [], t)


class ScriptsParse(unittest.TestCase):
    def setUp(self):
        import shutil
        self.node = shutil.which("node")
        if not self.node:
            self.skipTest("node.js is not installed here")

    def test_every_new_script_parses(self):
        import subprocess
        static = REPO / "20_SRC" / "jarvis_gui" / "static"
        for name in ("ui.js", "shell.js", "controls.js", "agent-console.js", "worker-console.js", "sphere-core.js", "sphere.js", "chat.js"):
            if not (static / name).exists():
                continue
            with self.subTest(name=name):
                r = subprocess.run([self.node, "--check", str(static / name)], capture_output=True, text=True, timeout=60)
                self.assertEqual(r.returncode, 0, r.stderr)
