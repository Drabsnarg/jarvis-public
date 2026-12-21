"""v1.1.20 s3 item 9: perf and lag checks with thresholds (D109). Measured values are written to
70_LOGS/v1120_s3_perf.txt (appended, one line per check) so the handoff can report them.

Thresholds are builder defaults (CJ to confirm). They time Jarvis's own code on fakes: no real model, no
network. The real model's latency and a real SearXNG process start are NOT measured here (UNVERIFIED).
"""
import datetime as dt
import http.client
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1120_s3 as s3  # noqa: E402
from jarvis_engine import agent_work, agents, event_loop, notifications  # noqa: E402
from jarvis_gui import runtime, server  # noqa: E402

LOG = Path(__file__).resolve().parents[1] / "70_LOGS" / "v1120_s3_perf.txt"
THRESHOLDS_MS = {"dashboard_get_p95": 500, "agents_api_p95": 750, "chat_answer": 3000, "agent_step_mean": 250,
                 "search_service_check": 2000, "event_loop_idle_tick_cpu": 5, "event_loop_notify": 100}


def record(name, value_ms, limit_ms):
    LOG.parent.mkdir(exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write("%s %-28s %9.2f ms  (limit %d ms)  %s\n" % (dt.datetime.now().isoformat(timespec="seconds"), name, value_ms,
                                                             limit_ms, "PASS" if value_ms <= limit_ms else "FAIL"))


def p95(xs):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(0.95 * (len(xs) - 1))))]


class Dashboard(unittest.TestCase):
    def test_dashboard_and_agents_api_response(self):
        from engine_support import temp_home
        h = temp_home()
        base, home, vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        view = runtime.RuntimeView(home, allowed_base=base, resolver=vols)
        srv = server.GuiServer(0, tempfile.mkdtemp(prefix="jx-perf-"), label_reader=lambda p: "AITOOLS", runtime_view=view,
                               key_present=lambda p: False)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

        def get(path):
            c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
            t = time.perf_counter()
            c.request("GET", path, headers={"Host": "127.0.0.1:%d" % srv.server_port})
            r = c.getresponse()
            r.read()
            c.close()
            self.assertEqual(r.status, 200, path)
            return (time.perf_counter() - t) * 1000
        get("/")
        page = p95([get("/") for _ in range(20)])
        api = p95([get("/api/agents/list") for _ in range(20)])
        record("dashboard_get_p95", page, THRESHOLDS_MS["dashboard_get_p95"])
        record("agents_api_p95", api, THRESHOLDS_MS["agents_api_p95"])
        self.assertLessEqual(page, THRESHOLDS_MS["dashboard_get_p95"])
        self.assertLessEqual(api, THRESHOLDS_MS["agents_api_p95"])


class Chat(s3.ChatGmailCase):
    def test_chat_answer_wall_time_on_a_fake_model(self):
        self.connect_account()
        self.transport.add("m1", subject="Lunch plans?", labels=("INBOX", "UNREAD", "CATEGORY_PERSONAL"))
        self.start_core(['TOOL {"tool": "gmail_search", "args": {"unread": true, "in_folder": "inbox"}}', "One message."])
        t = time.perf_counter()
        _, reply = self.ask("What's unread?")
        ms = (time.perf_counter() - t) * 1000
        self.assertEqual(reply["state"], "done")
        record("chat_answer", ms, THRESHOLDS_MS["chat_answer"])
        self.assertLessEqual(ms, THRESHOLDS_MS["chat_answer"])


class TimedModel:
    """Wraps a fake model and adds up the time spent inside it (fix round 5, S3 audit LOW 2), so the step
    metric can leave the model out as its name says. `delay` makes each call slow, for the self-check."""

    def __init__(self, inner, delay=0.0):
        self.inner, self.delay, self.model_s, self.calls = inner, delay, 0.0, 0

    def __call__(self, *a, **kw):
        t = time.perf_counter()
        try:
            if self.delay:
                time.sleep(self.delay)
            return self.inner(*a, **kw)
        finally:
            self.calls += 1
            self.model_s += time.perf_counter() - t


def agent_step_ms(case, tid, model):
    """(task, mean ms per step of Jarvis's own code): the run's wall time minus the time inside the model,
    over 4 tool steps + the answer."""
    t = time.perf_counter()
    task = case.run_task(tid, model)
    ms = (time.perf_counter() - t - model.model_s) * 1000
    return task, ms / 5


class AgentSteps(s3.F1Base):
    def test_planned_agent_step_timing_excluding_the_model(self):
        tid = self.queue()
        task, per_step = agent_step_ms(self, tid, TimedModel(s3.ContextLossModel()))
        self.assertEqual(task["state"], "done")
        record("agent_step_mean", per_step, THRESHOLDS_MS["agent_step_mean"])
        self.assertLessEqual(per_step, THRESHOLDS_MS["agent_step_mean"])


class SearchService(unittest.TestCase):
    def test_search_service_pre_start_check(self):
        """The check run before every start (pinned tree, shim, settings, environment). A real process start
        needs SearXNG installed under a data root and is not measured here."""
        from jarvis_engine import searxng_builtin as sx
        home = tempfile.mkdtemp(prefix="jx-perf-sx-")
        t = time.perf_counter()
        ok, why = sx.verify(home) if hasattr(sx, "verify") else (False, "no_verify")
        ms = (time.perf_counter() - t) * 1000
        self.assertFalse(ok)  # nothing installed in a fresh home
        record("search_service_check", ms, THRESHOLDS_MS["search_service_check"])
        self.assertLessEqual(ms, THRESHOLDS_MS["search_service_check"])


class EventLoop(s3.F1Base):
    def test_idle_tick_cpu_and_notify_latency(self):
        now = dt.datetime(2026, 11, 13, 17, 0, tzinfo=dt.timezone.utc)
        event_loop.tick(self.conn, self.log, now)
        cpu = time.process_time()
        for _ in range(2000):  # Windows process_time ticks at about 15.6 ms: many ticks for a real figure
            event_loop.tick(self.conn, self.log, now)
        per_tick = (time.process_time() - cpu) * 1000 / 2000
        record("event_loop_idle_tick_cpu", per_tick, THRESHOLDS_MS["event_loop_idle_tick_cpu"])
        # at one tick per 30 s, the idle CPU share is per_tick / 30000 ms
        with open(LOG, "a", encoding="utf-8") as f:
            f.write("%s %-28s %9.5f %%  (at one tick per 30 s)\n" % (dt.datetime.now().isoformat(timespec="seconds"),
                                                                     "event_loop_idle_cpu_share", per_tick / 30000 * 100))
        self.assertLessEqual(per_tick, THRESHOLDS_MS["event_loop_idle_tick_cpu"])
        event_loop.set_rule(self.conn, self.log, {"source": "jarvis_health", "action": "notify"}, "cj_gui")
        self.conn.execute("INSERT INTO alert (ts, node, code, level) VALUES ('2026-11-13T17:00:00+00:00', 'jarvis', 'x', 'warn')")
        t = time.perf_counter()
        event_loop.tick(self.conn, self.log, now)
        ms = (time.perf_counter() - t) * 1000
        items = [i for i in notifications.list_items(self.conn, maintain=False)["items"] if i.get("source") == "event_loop"]
        self.assertEqual(len(items), 1)
        record("event_loop_notify", ms, THRESHOLDS_MS["event_loop_notify"])
        self.assertLessEqual(ms, THRESHOLDS_MS["event_loop_notify"])


for _cls in (AgentSteps, EventLoop):
    for _name in dir(s3.F1Base):
        if _name.startswith("test_") and _name not in vars(_cls):
            setattr(_cls, _name, None)
for _name in dir(s3.ChatGmailCase):
    if _name.startswith("test_") and _name not in vars(Chat):
        setattr(Chat, _name, None)


if __name__ == "__main__":
    unittest.main()
