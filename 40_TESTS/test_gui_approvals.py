"""Step 5, part 6: the dashboard's approvals panel, its routes, the team in the network view and the
Needs-you count (STEP5_DESIGN section 8; D24 Step 5 item 2: approving or rejecting a pitch is logged
and works from the GUI).

A real GuiServer on 127.0.0.1 over a disposable AITOOLS root, a RuntimeView on a temp data root whose
queue items were made by the REAL sample-maker code (fixture source, placeholder renderer), and the
real static files. The browser side is checked by reading the JS (textContent only, a sandboxed
frame, the token header); a visual check in a browser is not part of this test.
"""
import http.client
import json
import os
import re
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import remove_fixture, temp_home  # noqa: E402
from team_support import AREA, CATEGORY, fixture_data, load_team_registry, team_config, team_registry  # noqa: E402
from jarvis_engine import actionlog, approval_queue as aq, config, db, team  # noqa: E402
from jarvis_gui import plain, runtime, server  # noqa: E402
from jarvis_services.prospecting import finder, sample, sources  # noqa: E402

STATIC = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_gui" / "static"
EVIL = '<script>alert(1)</script><img src=x onerror=alert(2)> & "q"'


class Gui(unittest.TestCase):
    def setUp(self):
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.folder = tempfile.mkdtemp(prefix="jx-gui5-")
        self.addCleanup(remove_fixture, self.folder)
        self.root = tempfile.mkdtemp(prefix="jx-aitools-")
        self.addCleanup(remove_fixture, self.root)
        os.makedirs(os.path.join(self.root, "ALPHA", ".git"))
        d = team_config(ai_step=False)
        self.cfg = config.load(d)
        self.reg = load_team_registry(team_registry(self.folder, d)[0], self.cfg)
        self.store = db.Store(self.home, self.base, self.vols)
        with self.store.connect() as conn:
            log = actionlog.ActionLog(conn, team.MEMBERS)
            finder.run_search(conn, AREA, CATEGORY, sources.FixtureSource(data=fixture_data()), self.cfg.prospecting,
                              year=2026)
            files = sample.SampleFiles(self.home, self.base, self.vols)
            self.items = [sample.build(conn, log, team.MAKER, pid, files, sample.PlaceholderRenderer(), self.cfg.prospecting)
                          ["item"] for pid in (1, 2)]
            p = finder.prospect(conn, 3)
            payload = {"business": {"name": EVIL, "website": p["url"], "area": AREA, "category": CATEGORY},
                       "flagged_because": [EVIL], "score": 5,
                       "sample": {"files": [{"name": "sample-3.html", "kind": "page",
                                             "sha256": files.write("sample-3.html", b"<p>fine</p>")}]},
                       "draft": dict(sample.pitch.draft(p), body=sample.pitch.draft(p)["body"] + "\n" + EVIL)}
            self.items.append(aq.submit(conn, log, team.MAKER, 3, p["url"], payload, True)[0])
        self.view = runtime.RuntimeView(self.home, allowed_base=self.base, resolver=self.vols, reg=self.reg, cfg=self.cfg)
        self.srv = server.GuiServer(0, self.root, label_reader=lambda p: "AITOOLS", runtime_view=self.view)
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def req(self, method, path, body=None, token=True, origin=None, host=None, ctype="application/json"):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_port, timeout=10)
        headers = {"Host": host or "127.0.0.1:%d" % self.srv.server_port}
        if token:
            headers["X-Jarvis-Token"] = self.srv.token
        if origin:
            headers["Origin"] = origin
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = ctype
        c.request(method, path, body=data, headers=headers)
        r = c.getresponse()
        out = (r.status, dict(r.getheaders()), r.read())
        c.close()
        return out

    def cards(self):
        status, _h, body = self.req("GET", "/api/approvals")
        self.assertEqual(status, 200)
        return json.loads(body)

    def history(self, item):
        with self.store.connect() as conn:
            return aq.history(conn, item), [(r["kind"], r["actor"], r["code"]) for r in actionlog.rows(conn, limit=1000)
                                            if r["kind"] == "approval"]


class Cards(Gui):
    def test_each_card_says_who_why_and_what_with_its_check_code(self):
        d = self.cards()
        self.assertEqual(d["counts"]["ready_for_review"], 3)
        c = {x["id"]: x for x in d["items"]}[self.items[0]]
        self.assertEqual((c["name"], c["website"], c["state"], c["shots"], c["page"]),
                         ("Rosa's Bakery", "http://rosas-bakery.example/", "ready_for_review", 2, True))
        self.assertIn("The page took 4.2 seconds to load in Jarvis's check.", c["why"])
        self.assertTrue(c["draft_subject"].startswith("A free website concept for"))
        self.assertIn(aq.ADDRESS_PLACEHOLDER, c["draft_body"])
        self.assertEqual((len(c["sha256"]), c["review_code"]), (64, c["sha256"][:12]))
        self.assertIn("never sends", d["note"])
        texts = [x["state_text"] for x in d["items"]] + [d["note"]]
        texts += [n["tabs"]["use"]["team"]["text"] for n in self.view.graph()["nodes"] if n["id"] in team.MEMBERS]
        self.assertEqual([w for t in texts for w in plain.banned_words(t)], [], "plain English (D25 #11)")
        evil = {x["id"]: x for x in d["items"]}[self.items[2]]
        self.assertEqual((evil["name"], evil["why"]), (EVIL, [EVIL]), "kept as plain data; the page inserts it as text")

    def test_the_sample_is_served_only_sandboxed_and_only_if_unchanged(self):
        status, h, body = self.req("GET", "/api/approvals/sample?id=%d" % self.items[0])
        self.assertEqual(status, 200)
        self.assertTrue(h["Content-Type"].startswith("text/html"))
        csp = h["Content-Security-Policy"]
        self.assertTrue(csp.startswith("sandbox;"), csp)
        self.assertIn("default-src 'none'", csp)
        self.assertNotIn("script-src", csp)
        self.assertNotIn(b"<script", body)
        status, h, png = self.req("GET", "/api/approvals/shot?id=%d&n=1" % self.items[0])
        self.assertEqual((status, h["Content-Type"], png[:4]), (200, "image/png", b"\x89PNG"))
        for bad in ("/api/approvals/shot?id=%d&n=2" % self.items[0], "/api/approvals/sample?id=999",
                    "/api/approvals/sample?id=1&n=0", "/api/approvals/sample?id=..%5Cx", "/api/approvals/sample",
                    "/api/approvals/shot?id=1&n=-1", "/api/approvals/sample?id=1&id=2"):
            with self.subTest(path=bad):
                self.assertEqual(self.req("GET", bad)[0], 404)
        with open(os.path.join(self.home, "prospecting", "sample-1.html"), "ab") as f:
            f.write(b"<script>steal()</script>")
        self.assertEqual(self.req("GET", "/api/approvals/sample?id=%d" % self.items[0])[0], 404,
                         "a changed sample is never shown")

    def test_the_main_page_may_frame_only_itself(self):
        _s, h, body = self.req("GET", "/")
        self.assertIn("frame-src 'self'", h["Content-Security-Policy"])
        self.assertIn(b'<section id="approvals"', body)
        self.assertIn(b'<script src="/approvals.js"></script>', body)
        self.assertEqual(self.req("GET", "/approvals.js")[0], 200)


class Decide(Gui):
    def post(self, item, decision, sha=None, **kw):
        sha = sha if sha is not None else {x["id"]: x for x in self.cards()["items"]}[item]["sha256"]
        status, _h, body = self.req("POST", "/api/approvals/decide", {"id": item, "decision": decision, "sha256": sha}, **kw)
        return status, json.loads(body)

    def test_approve_and_reject_work_from_the_page_and_are_logged_as_cj(self):
        status, j = self.post(self.items[0], "approve")
        self.assertEqual(status, 200, j)
        self.assertIn("Nothing was sent", j["message"])
        status, j = self.post(self.items[1], "reject")
        self.assertEqual((status, j["state"]["state"]), (200, "rejected"))
        hist, rows = self.history(self.items[0])
        self.assertEqual((hist[-1]["to_state"], hist[-1]["actor"]), ("approved", "cj_gui"))
        self.assertIn(("approval", "cj_gui", "approved"), rows)
        self.assertIn(("approval", "cj_gui", "rejected"), rows)
        d = self.cards()
        self.assertEqual((d["counts"]["approved"], d["counts"]["rejected"], d["counts"]["ready_for_review"]), (1, 1, 1))
        c = {x["id"]: x for x in d["items"]}[self.items[0]]
        self.assertEqual((c["can_decide"], c["decided_by"]), (False, "cj_gui"))

    def test_a_replay_a_changed_item_and_bad_requests_are_refused(self):
        sha = {x["id"]: x for x in self.cards()["items"]}[self.items[0]]["sha256"]
        self.assertEqual(self.post(self.items[0], "approve", sha)[0], 200)
        status, j = self.post(self.items[0], "approve", sha)
        self.assertEqual((status, j["error"]), (409, "That item was already decided."))
        status, j = self.post(self.items[1], "approve", "0" * 64)
        self.assertEqual(status, 409)
        self.assertIn("changed since this page showed it", j["error"])
        for body in ({"id": "1", "decision": "approve", "sha256": sha}, {"id": self.items[1], "decision": "send",
                                                                         "sha256": sha},
                     {"id": self.items[1], "decision": "approve", "sha256": sha[:12]}, [1, 2]):
            with self.subTest(body=body):
                status, _h, _b = self.req("POST", "/api/approvals/decide", body)
                self.assertEqual(status, 400)
        self.assertEqual(self.post(999, "reject", "a" * 64)[0], 404)

    def test_the_page_token_host_and_origin_are_required(self):
        item = self.items[1]
        self.assertEqual(self.post(item, "approve", token=False)[0], 403)
        self.assertEqual(self.post(item, "approve", origin="http://evil.example")[0], 403)
        self.assertEqual(self.req("POST", "/api/approvals/decide", {"id": item}, host="evil.example:80")[0], 403)
        self.assertEqual(self.req("GET", "/api/approvals/decide")[0], 405)
        _hist, rows = self.history(item)
        self.assertNotIn(("approval", "cj_gui", "approved"), rows)
        self.assertEqual(self.post(item, "approve", origin="http://127.0.0.1:%d" % self.srv.server_port)[0], 200)

    def test_a_changed_sample_file_is_not_approved(self):
        with open(os.path.join(self.home, "prospecting", "sample-2.html"), "ab") as f:
            f.write(b" ")
        status, j = self.post(self.items[1], "approve")
        self.assertEqual(status, 409)
        with self.store.connect() as conn:
            self.assertEqual(aq.get(conn, self.items[1])["state"], "held")


class NetworkAndInbox(Gui):
    def test_the_team_hangs_under_jarvis_with_real_numbers_and_the_inbox_count(self):
        g = self.view.graph()
        edges = {(e["from"], e["to"]) for e in g["edges"]}
        self.assertLessEqual({("jarvis", team.MANAGER), (team.MANAGER, team.FINDER), (team.MANAGER, team.MAKER)}, edges)
        nodes = {n["id"]: n for n in g["nodes"]}
        for n in team.MEMBERS:
            self.assertEqual(set(nodes[n]["tabs"]), {"use", "supervise", "stats"})
        self.assertEqual(nodes[team.FINDER]["tabs"]["use"]["team"]["text"],
                         "Checked 4 business websites so far; 3 looked weak. Nothing is ever sent to anyone.")
        self.assertIn("3 samples are waiting for your review", nodes[team.MAKER]["tabs"]["use"]["team"]["text"])
        self.assertEqual(g["approvals"], {"ready": 3, "team_enabled": False})
        with self.store.connect() as conn:
            rows = actionlog.rows(conn, limit=1000)
        edge = self.view.edge_for([r for r in rows if r["kind"] == "approval"][-1])
        self.assertEqual(edge, [team.MANAGER, team.MAKER], "a queue event pulses the sample-maker's own edge")

    def test_not_connected_says_so(self):
        v = runtime.RuntimeView(None, allowed_base=self.base, resolver=self.vols, reg=self.reg, cfg=self.cfg)
        self.assertEqual(v.approvals()["connected"], False)
        with self.assertRaises(runtime.RuntimeRefused):
            v.decide(1, "approve", "a" * 64)
        self.assertEqual(v.graph()["approvals"]["ready"], 0)


class Static(unittest.TestCase):
    def test_the_panel_inserts_text_only_and_frames_the_sample_in_a_sandbox(self):
        js = (STATIC / "approvals.js").read_text(encoding="utf-8")
        self.assertNotRegex(js, r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(|new Function")
        self.assertIn('frame.setAttribute("sandbox", "")', js)
        self.assertNotRegex(js, r"allow-scripts|allow-same-origin|srcdoc")
        self.assertIn('"X-Jarvis-Token": TOKEN', js)
        self.assertIn("sha256: item.sha256", js)
        self.assertNotRegex(js, r"https?://", "nothing outside this page")
        ctl = (STATIC / "controls.js").read_text(encoding="utf-8")
        self.assertIn('if (use.team && use.team.text) panel.appendChild(el("p", "g-muted", use.team.text));', ctl,
                      "the team's numbers in the node overlay (D47)")
        alerts_js = (STATIC / "alerts.js").read_text(encoding="utf-8")
        self.assertIn("waiting for your review in Approvals below", alerts_js)


if __name__ == "__main__":
    unittest.main()
