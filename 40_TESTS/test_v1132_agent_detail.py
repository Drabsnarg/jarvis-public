"""v1.1.32 (D146) speed: the agent page's history is paged (newest first, older on demand) and its payload has no
duplicated result text.

Measured (70_LOGS/v1132_speed_cause.md): GET /api/agents/detail?name=inbox-watcher was 137.5 KB; 80.5 KB of it the
40-task list, and 37.6 KB the same result texts sent twice (in `results` and again in each task's `result_text`).
After v1.1.32:
  - `tasks`: the newest AGENT_TASKS_PAGE tasks, plus every queued or running one (the Waiting list stays complete);
    `tasks_more` says whether older ones exist; `?tasks_before=<id>` answers the next older page only.
  - `activity`: the newest AGENT_ACTIVITY_PAGE rows; `activity_more`; `?activity_before=<id>` answers the next page.
  - a task whose result file is in `results` carries `result_in_results: true` and no second copy of the text.
  - the route accepts only name + one of the two paging ids (whole numbers); anything else is not found.
"""
import http.client
import json
import os
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from engine_support import temp_home  # noqa: E402
from jarvis_engine import actionlog, agents, db  # noqa: E402
from jarvis_gui import runtime, server  # noqa: E402

NAME = "watcher"


class Paged(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._h = temp_home()
        cls.base, cls.home, cls.vols = cls._h.__enter__()
        store = db.Store(cls.home, cls.base, cls.vols)
        with store.connect() as conn:
            log = actionlog.ActionLog(conn, ["jarvis"])
            ah = agents.Home(cls.home, cls.base, cls.vols)
            agents.create(conn, log, ah, {"name": NAME, "purpose": "Watches", "instructions": "Report."}, "cj_gui")
            out = ah.folder(NAME, "output")
            os.makedirs(out, exist_ok=True)
            conn.execute("BEGIN")
            # two old queued tasks first (lowest ids), then 60 finished ones
            for i in range(2):
                conn.execute("INSERT INTO agent_task (ts, agent, text, source, state) VALUES "
                             "('2026-11-01T00:00:00', ?, ?, 'cj_gui', 'queued')", (NAME, "old queued %d" % i))
            for i in range(60):
                result = None
                if i >= 50:  # the newest ten runs wrote result files (about inbox-watcher's 38.6 KB of results)
                    result = "20261130-1200%02d.md" % i
                    Path(out, result).write_text("RESULT TEXT %d " % i + "x" * 3500, encoding="utf-8")
                conn.execute("INSERT INTO agent_task (ts, agent, text, source, state, result, why) VALUES "
                             "('2026-11-30T12:00:00', ?, ?, 'schedule', 'done', ?, 'ok')", (NAME, "run %d" % i, result))
            conn.execute("COMMIT")
            for i in range(150):
                log.write("task", "jarvis", "jarvis", code="agent_task_done", detail="name=%s,task=%d" % (NAME, i))
        cls.view = runtime.RuntimeView(cls.home, cls.base, cls.vols)

    @classmethod
    def tearDownClass(cls):
        cls.view.close()
        cls._h.__exit__(None, None, None)

    def test_the_first_page_is_the_newest_tasks_plus_every_waiting_one(self):
        d = self.view.agent_detail(NAME)
        page = runtime.AGENT_TASKS_PAGE
        done = [t for t in d["tasks"] if t["state"] != "queued"]
        queued = [t for t in d["tasks"] if t["state"] == "queued"]
        self.assertEqual(len(done), page)
        self.assertEqual([t["text"] for t in done[:2]], ["run 59", "run 58"], "newest first")
        self.assertEqual(len(queued), 2, "the Waiting list stays complete")
        self.assertTrue(d["tasks_more"])

    def test_older_pages_follow_without_overlap_until_the_end(self):
        d = self.view.agent_detail(NAME)
        seen = [t["id"] for t in d["tasks"]]
        more, before = d["tasks_more"], min(t["id"] for t in d["tasks"] if t["state"] != "queued")
        while more:
            p = self.view.agent_detail(NAME, tasks_before=before)
            self.assertEqual(set(p) - {"connected", "tasks", "tasks_more"}, set(), "a page answers tasks only")
            ids = [t["id"] for t in p["tasks"]]
            self.assertFalse(set(ids) & set(seen))
            self.assertFalse([t for t in p["tasks"] if t["state"] in ("queued", "running")], "waiting work is on page one only")
            self.assertEqual(ids, sorted(ids, reverse=True))
            seen += ids
            more, before = p["tasks_more"], min(ids) if ids else before
        self.assertEqual(len(seen), 62, "every task reachable (60 done + 2 queued)")

    def test_no_result_text_is_sent_twice(self):
        d = self.view.agent_detail(NAME)
        files = {r["file"] for r in d["results"]}
        with_file = [t for t in d["tasks"] if t.get("result_file")]
        self.assertEqual(len(with_file), 10)
        for t in with_file:
            self.assertIn(t["result_file"], files)
            self.assertTrue(t.get("result_in_results"))
            self.assertNotIn("result_text", t)

    def test_activity_is_paged(self):
        d = self.view.agent_detail(NAME)
        page = runtime.AGENT_ACTIVITY_PAGE
        self.assertEqual(len(d["activity"]), page)
        self.assertTrue(d["activity_more"])
        p = self.view.agent_detail(NAME, activity_before=d["activity"][-1]["id"])
        self.assertEqual(set(p) - {"connected", "activity", "activity_more"}, set())
        self.assertTrue(all(a["id"] < d["activity"][-1]["id"] for a in p["activity"]))

    def test_the_payload_is_smaller(self):
        d = self.view.agent_detail(NAME)
        size = len(json.dumps(d))
        print("V1132 AGENT DETAIL %d bytes" % size)
        self.assertLess(size, 60000)

    def test_the_route_takes_only_the_paging_ids(self):
        srv = server.GuiServer(0, self.base, label_reader=lambda p: "AITOOLS", runtime_view=self.view)
        th = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        th.start()
        try:
            def get(q):
                c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=20)
                c.request("GET", "/api/agents/detail?" + q, headers={"Host": "127.0.0.1:%d" % srv.server_port})
                r = c.getresponse()
                body = r.read()
                c.close()
                return r.status, body
            self.assertEqual(get("name=" + NAME)[0], 200)
            st, body = get("name=%s&tasks_before=30" % NAME)
            self.assertEqual(st, 200)
            self.assertIn(b'"tasks_more"', body)
            self.assertEqual(get("name=%s&activity_before=99" % NAME)[0], 200)
            for bad in ("name=%s&tasks_before=x" % NAME, "name=%s&tasks_before=1&activity_before=2" % NAME,
                        "name=%s&other=1" % NAME, "name=%s&tasks_before=-3" % NAME):
                self.assertEqual(get(bad)[0], 404, bad)
        finally:
            srv.shutdown()
            srv.server_close()
            th.join(2)


if __name__ == "__main__":
    unittest.main()
