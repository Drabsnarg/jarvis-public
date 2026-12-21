"""v1.1.38 (F2 memory): the dashboard's "Memory facts" page: RuntimeView.memory_facts(), GET/POST /api/memory/facts,
static/memory-facts.js, the Settings fold and the chat reply's `memory_used` ids. Fakes only: a temp data root, no model,
no network (the browser side is checked by reading the JS; the page-speed browser test covers the page open)."""
import http.client
import json
import os
import re
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import remove_fixture, temp_home  # noqa: E402
from jarvis_engine import actionlog, db, memory_facts as mf, permissions  # noqa: E402
from jarvis_gui import private_access, runtime, server  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
STATIC = REPO / "20_SRC" / "jarvis_gui" / "static"
DENTIST = "My dentist is Dr Smith on Cedar Street"


class Base(unittest.TestCase):
    def setUp(self):
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)
        self.view = runtime.RuntimeView(self.home, self.base, self.vols)

    def propose(self, text=DENTIST, **kw):
        with self.store.connect() as conn:
            return mf.propose(conn, actionlog.ActionLog(conn, ["jarvis"]), text, "chat", "cj_gui", **kw)

    def accepted(self, text=DENTIST):
        c = self.propose(text)
        self.view.memory_facts({"action": "approve", "id": c["id"], "digest": c["digest"]})
        return c["id"]

    def card(self, fid):
        with self.store.connect() as conn:
            return mf.card(conn, fid)

    def post(self, body):
        return self.view.memory_facts(body)


class Actions(Base):
    def test_get_views_and_pending_count(self):
        c = self.propose()
        out = self.view.memory_facts()
        self.assertEqual((out["facts"], out["pending_count"]), ([], 1))
        out = self.view.memory_facts(None, "pending")
        self.assertEqual([f["id"] for f in out["facts"]], [c["id"]])
        self.assertEqual(out["facts"][0]["decision"], "add")
        self.assertIn("target_text", out["facts"][0])
        self.accepted("I keep my passport in the blue drawer")
        self.assertEqual(len(self.view.memory_facts(None, "current")["facts"]), 1)
        self.assertEqual(len(self.view.memory_facts(None, "history")["facts"]), 0)

    def test_get_search_and_validation(self):
        fid = self.accepted()
        self.accepted("The garage code is on the fridge note")
        out = self.view.memory_facts(None, "current", "dentist")
        self.assertEqual([f["id"] for f in out["facts"]], [fid])
        for bad in (("nope", ""), ("current", "x" * 201), ("current", 5)):
            with self.subTest(bad=bad):
                with self.assertRaises(runtime.RuntimeRefused) as ex:
                    self.view.memory_facts(None, *bad)
                self.assertEqual(ex.exception.code, 409)

    def test_approve_goes_through_memory_facts_as_cj_gui(self):
        c = self.propose()
        with mock.patch.object(mf, "approve", wraps=mf.approve) as spy:
            out = self.post({"action": "approve", "id": c["id"], "digest": c["digest"]})
        self.assertTrue(out["ok"])
        a = spy.call_args
        self.assertEqual(a.args[2:4], (c["id"], c["digest"]))
        self.assertEqual(a.args[4], permissions.Approval("memory_write", "cj_gui", str(c["id"]), c["digest"]))
        self.assertEqual(self.card(c["id"])["status"], "accepted")
        self.assertEqual(self.card(c["id"])["decided_by"], "cj_gui")

    def test_approve_edit_keeps_what_was_proposed(self):
        c = self.propose()
        self.post({"action": "approve_edit", "id": c["id"], "digest": c["digest"], "text": "My dentist is Dr Smith (Cedar St)"})
        row = self.card(c["id"])
        self.assertEqual((row["status"], row["text"], row["proposed_text"]), ("accepted", "My dentist is Dr Smith (Cedar St)", DENTIST))

    def test_reject_close_edit_add_and_add_anyway(self):
        c = self.propose()
        self.post({"action": "reject", "id": c["id"], "digest": c["digest"]})
        self.assertEqual(self.card(c["id"])["status"], "rejected")
        fid = self.accepted("I prefer tea in the morning")
        row = self.card(fid)
        out = self.post({"action": "edit", "id": fid, "digest": row["digest"], "text": "I prefer green tea in the morning"})
        self.assertTrue(out["ok"])
        self.assertEqual(self.card(fid)["status"], "closed")
        cur = self.view.memory_facts(None, "current")["facts"]
        self.assertEqual([f["text"] for f in cur], ["I prefer green tea in the morning"])
        cur0 = cur[0]
        self.post({"action": "close", "id": cur0["id"], "digest": cur0["digest"]})
        self.assertEqual(self.view.memory_facts(None, "current")["facts"], [])
        self.assertEqual(len(self.view.memory_facts(None, "history")["facts"]), 3)
        self.post({"action": "add", "text": "The boiler is serviced every October"})
        self.assertEqual([f["source"] for f in self.view.memory_facts(None, "current")["facts"]], ["cj"])
        dup = self.propose("The boiler is serviced every October")
        self.assertEqual(dup["decision"], "noop")
        with self.assertRaises(runtime.RuntimeRefused) as ex:
            self.post({"action": "approve", "id": dup["id"], "digest": dup["digest"]})
        self.assertIn("noop_card", ex.exception.message)
        self.post({"action": "add_anyway", "id": dup["id"], "digest": dup["digest"]})
        pend = self.view.memory_facts(None, "pending")["facts"]
        self.assertEqual([(f["decision"], f["status"]) for f in pend], [("add", "proposed")])

    def test_every_write_is_logged_as_cj_gui(self):
        c = self.propose()
        self.post({"action": "approve", "id": c["id"], "digest": c["digest"]})
        with self.store.connect() as conn:
            rows = conn.execute("SELECT actor FROM action_log WHERE code = 'memory_fact_accepted'").fetchall()
        self.assertEqual([r[0] for r in rows], ["cj_gui"])

    def test_wrong_and_extra_keys_are_refused_409(self):
        c = self.propose()
        i, d = c["id"], c["digest"]
        bad = [[], "x", {}, {"action": "nope"}, {"action": "approve"}, {"action": "approve", "id": i},
               {"action": "approve", "id": i, "digest": d, "x": 1}, {"action": "approve", "id": i, "digest": d, "text": "t"},
               {"action": "approve_edit", "id": i, "digest": d}, {"action": "reject", "id": i, "digest": d, "text": "t"},
               {"action": "close", "id": i}, {"action": "edit", "id": i, "digest": d}, {"action": "add_anyway", "id": i},
               {"action": "add"}, {"action": "add", "text": "t", "id": 1}, {"action": "add", "text": 5},
               {"action": "approve", "id": "1", "digest": d}, {"action": "approve", "id": True, "digest": d},
               {"action": "approve", "id": i, "digest": 7}]
        for body in bad:
            with self.subTest(body=body):
                with self.assertRaises(runtime.RuntimeRefused) as ex:
                    self.post(body)
                self.assertEqual(ex.exception.code, 409)
        self.assertEqual(self.card(i)["status"], "proposed")

    def test_refusal_carries_the_code(self):
        c = self.propose()
        with self.assertRaises(runtime.RuntimeRefused) as ex:
            self.post({"action": "approve", "id": c["id"], "digest": "0" * 64})
        self.assertIn("digest_mismatch", ex.exception.message)
        with self.assertRaises(runtime.RuntimeRefused) as ex:
            self.post({"action": "close", "id": c["id"], "digest": c["digest"]})
        self.assertIn("not_current", ex.exception.message)
        with self.assertRaises(runtime.RuntimeRefused) as ex:
            self.post({"action": "approve", "id": 9999, "digest": "x"})
        self.assertIn("unknown", ex.exception.message)

    def test_a_non_cj_approval_cannot_approve(self):
        c = self.propose()
        with self.store.connect() as conn:
            log = actionlog.ActionLog(conn, ["jarvis"])
            for actor in ("core", "agent:helper", "mcp"):
                with self.subTest(actor=actor):
                    with self.assertRaises(mf.MemoryRefused) as ex:
                        mf.approve(conn, log, c["id"], c["digest"], permissions.Approval("memory_write", actor, str(c["id"]), c["digest"]))
                    self.assertEqual(ex.exception.code, "needs_cj_approval")
        self.assertEqual(self.card(c["id"])["status"], "proposed")

    def test_not_connected_is_refused(self):
        with mock.patch.object(runtime.RuntimeView, "connected", new_callable=mock.PropertyMock, return_value=False):
            with self.assertRaises(runtime.RuntimeRefused) as ex:
                self.view.memory_facts()
        self.assertEqual(ex.exception.code, 409)


class Served(Base):
    def setUp(self):
        super().setUp()
        self.root = tempfile.mkdtemp(prefix="jx-aitools-")
        self.addCleanup(remove_fixture, self.root)
        os.makedirs(os.path.join(self.root, "ALPHA", ".git"))
        self.srv = server.GuiServer(0, self.root, label_reader=lambda p: "AITOOLS", runtime_view=self.view)
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def req(self, method, path, body=None, token=True, raw=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_port, timeout=10)
        headers = {"Host": "127.0.0.1:%d" % self.srv.server_port}
        if token:
            headers["X-Jarvis-Token"] = self.srv.token
        data = raw
        if body is not None:
            data = json.dumps(body).encode()
        if data is not None:
            headers["Content-Type"] = "application/json"
        c.request(method, path, body=data, headers=headers)
        r = c.getresponse()
        out = (r.status, r.read())
        c.close()
        return out

    def test_post_without_the_page_token_is_403(self):
        c = self.propose()
        body = {"action": "approve", "id": c["id"], "digest": c["digest"]}
        self.assertEqual(self.req("POST", "/api/memory/facts", body, token=False)[0], 403)
        self.assertEqual(self.card(c["id"])["status"], "proposed")

    def test_post_with_the_token_approves_and_bad_keys_409(self):
        c = self.propose()
        code, raw = self.req("POST", "/api/memory/facts", {"action": "approve", "id": c["id"], "digest": c["digest"]})
        self.assertEqual(code, 200, raw)
        self.assertEqual(json.loads(raw)["pending_count"], 0)
        self.assertEqual(self.req("POST", "/api/memory/facts", {"action": "approve", "id": c["id"]})[0], 409)
        code, raw = self.req("POST", "/api/memory/facts", {"action": "close", "id": 999, "digest": "x"})
        self.assertEqual(code, 409)
        self.assertIn("unknown", json.loads(raw)["error"])

    def test_body_cap_is_8_kb(self):
        self.assertEqual(server.ROUTE_MAX_BYTES["/api/memory/facts"], 8 * 1024)
        big = {"action": "add", "text": "x" * 9000}
        self.assertIn(self.req("POST", "/api/memory/facts", big)[0], (400, 413))

    def test_get_validation(self):
        self.accepted()
        code, raw = self.req("GET", "/api/memory/facts")
        self.assertEqual((code, json.loads(raw)["pending_count"]), (200, 0))
        self.assertEqual(len(json.loads(self.req("GET", "/api/memory/facts?view=current&q=dentist")[1])["facts"]), 1)
        for bad in ("?view=bogus", "?view=current&x=1", "?q=" + "a" * 201, "?view=current&view=pending", "?id=1"):
            with self.subTest(bad=bad):
                self.assertEqual(self.req("GET", "/api/memory/facts" + bad)[0], 404)

    def test_card_route(self):
        c = self.propose()
        code, raw = self.req("GET", "/api/memory/facts/card?id=%d" % c["id"])
        self.assertEqual((code, json.loads(raw)["card"]["text"]), (200, DENTIST))
        self.assertEqual(self.req("GET", "/api/memory/facts/card?id=abc")[0], 404)
        self.assertEqual(self.req("GET", "/api/memory/facts/card")[0], 404)

    def test_script_is_served_and_listed(self):
        code, raw = self.req("GET", "/memory-facts.js")
        self.assertEqual(code, 200)
        self.assertIn(b"/api/memory/facts", raw)
        html = (STATIC / "index.html").read_text(encoding="utf-8")
        self.assertIn('<script src="/memory-facts.js"></script>', html)
        self.assertIn("Memory facts", html)
        self.assertIn('id="memory-facts-panel"', html)


class Chat(Base):
    def test_chat_history_carries_memory_used_ids_only(self):
        fid = self.accepted()
        with self.store.connect() as conn:
            q = conn.execute("INSERT INTO chat_message (ts, role, text, state) VALUES ('2026-01-01T00:00:00Z', 'user', 'who is my dentist', 'done')").lastrowid
            a = conn.execute("INSERT INTO chat_message (ts, role, text, state, reply_to) VALUES ('2026-01-01T00:00:01Z', 'jarvis', 'Dr Smith', 'done', ?)", (q,)).lastrowid
            q2 = conn.execute("INSERT INTO chat_message (ts, role, text, state) VALUES ('2026-01-01T00:00:02Z', 'user', 'hello', 'done')").lastrowid
            conn.execute("INSERT INTO chat_message (ts, role, text, state, reply_to) VALUES ('2026-01-01T00:00:03Z', 'jarvis', 'Hi', 'done', ?)", (q2,))
            mf.record_use(conn, [fid], "chat", str(q))
            conn.commit()
        out = self.view.chat(0)
        self.assertEqual(out["memory_used"], {str(a): [fid]})
        self.assertNotIn("Cedar", json.dumps(out["memory_used"]))


class Source(unittest.TestCase):
    def test_route_is_gui_only_never_remote(self):
        self.assertIn("/api/memory/facts", permissions.GUI_ROUTES)
        self.assertIn("/api/memory/facts", server.POST_ROUTES)
        from jarvis_gui import phone_policy as pp  # v1.1.41: memory facts from the phone only with the password
        self.assertNotIn("/api/memory/facts", private_access.REMOTE_POSTS)
        self.assertEqual(pp.classify("/api/memory/facts", {"action": "list"}, server.POST_ROUTES), pp.STEP_UP)
        self.assertNotIn("memory/facts", (REPO / "20_SRC" / "jarvis_gui" / "private_access.py").read_text(encoding="utf-8"))

    def test_script_never_puts_data_in_html_and_loads_nothing_on_open(self):
        js = (STATIC / "memory-facts.js").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write", js))
        self.assertIn("textContent", js)
        self.assertIn("UI.write", js)
        self.assertIn('"Approved"', js)
        for word in ("Approve", "Edit and approve", "Reject", "Add anyway", "Close", "History", "Add a fact"):
            self.assertIn(word, js)
        # the only load() call sites: the fold's toggle (when open), the drawer event (when open), and the page's own actions
        self.assertIn("fold.addEventListener(\"toggle\"", js)
        self.assertNotRegex(js, r"(?m)^  load\(\);")

    def test_chat_js_shows_memory_used(self):
        js = (STATIC / "chat.js").read_text(encoding="utf-8")
        self.assertIn("Memory used: ", js)
        self.assertIn("memory_used", js)


if __name__ == "__main__":
    unittest.main()
