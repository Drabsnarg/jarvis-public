"""v1.1.37 (D154): the dashboard's "MCP servers" page: RuntimeView.mcp(), POST/GET /api/mcp and static/mcp.js.

Fakes only: the in-repo fake_mcp_server.py is started over stdio by `refresh` (a local process, no network).
The browser side is checked by reading the JS (textContent only, the page token); no real browser is used here.
"""
import http.client
import json
import os
import re
import sys
import tempfile
import threading
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import remove_fixture, temp_home  # noqa: E402
from jarvis_engine import actionlog, agents, db, mcp_registry, permissions  # noqa: E402
from jarvis_gui import runtime, server  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
STATIC = REPO / "20_SRC" / "jarvis_gui" / "static"
FAKE = str(Path(__file__).resolve().parent / "fake_mcp_server.py")
SPEC = {"name": "fake", "transport": "stdio", "command": sys.executable, "args": ["-B", FAKE, "stdio"], "timeout": 20}


class Base(unittest.TestCase):
    def setUp(self):
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)
        with self.store.connect() as conn:
            log = actionlog.ActionLog(conn, ["jarvis"])
            agents.create(conn, log, agents.Home(self.home, self.base, self.vols),
                          {"name": "helper", "purpose": "Looks things up"}, "cj_gui")
        self.view = runtime.RuntimeView(self.home, self.base, self.vols)

    def post(self, body):
        return self.view.mcp(body)

    def approve(self, names, server="fake"):
        """Review F5: CJ's approve click carries the digests of the text he was shown."""
        shown = {t["name"]: t["digest"] for t in self.view.mcp()["tools"] if t["server"] == server}
        return self.post({"action": "approve", "name": server, "tools": names,
                          "digests": {n: shown.get(n, "") for n in names}})

    def set_up_server(self):
        self.post({"action": "add_server", "spec": dict(SPEC)})
        return self.post({"action": "refresh", "name": "fake"})

    def tool(self, data, name):
        return [t for t in data["tools"] if t["name"] == name][0]


class Actions(Base):
    def test_get_lists_servers_tools_grants_calls(self):
        data = self.view.mcp()
        self.assertEqual(data, {"connected": True, "servers": [], "tools": [], "grants": [], "calls": []})
        out = self.set_up_server()
        data = self.view.mcp()
        self.assertEqual([s["name"] for s in data["servers"]], ["fake"])
        self.assertEqual(data["servers"][0]["state"], "active")
        self.assertIn("echo", [t["name"] for t in data["tools"]])
        self.assertTrue(out["ok"])
        self.assertTrue(out["message"])
        self.assertIn("servers", out)
        self.assertEqual(self.tool(data, "echo")["status"], "new")

    def test_every_action_writes_through_the_registry_as_cj_gui(self):
        out = self.set_up_server()
        self.assertEqual(self.tool(out, "echo")["status"], "new")
        out = self.approve(["echo", "get_time"])
        self.assertEqual(self.tool(out, "echo")["status"], "allowed")
        out = self.post({"action": "private_ok", "name": "fake", "value": True})
        self.assertTrue(out["servers"][0]["private_ok"])
        out = self.post({"action": "timeout", "name": "fake", "seconds": 33})
        self.assertEqual(out["servers"][0]["timeout"], 33)
        out = self.post({"action": "grant", "agent": "helper", "server": "fake", "tool": "echo",
                         "per_hour": 5, "per_day": 20})
        self.assertEqual([(g["agent"], g["server"], g["tool"], g["per_hour"], g["per_day"]) for g in out["grants"]],
                         [("helper", "fake", "echo", 5, 20)])
        out = self.post({"action": "revoke", "agent": "helper", "server": "fake", "tool": "echo"})
        self.assertEqual(out["grants"], [])
        out = self.post({"action": "remove_server", "name": "fake"})
        self.assertTrue(out["ok"])
        with self.store.connect() as conn:
            rows = conn.execute("SELECT actor FROM action_log WHERE code LIKE 'mcp_%' OR code LIKE 'grant%'").fetchall()
        self.assertTrue(rows)
        self.assertEqual({r[0] for r in rows}, {"cj_gui"})

    def test_grant_defaults_when_caps_are_null(self):
        self.set_up_server()
        self.approve(["echo"])
        out = self.post({"action": "grant", "agent": "helper", "server": "fake", "tool": "echo",
                         "per_hour": None, "per_day": None})
        self.assertEqual(len(out["grants"]), 1)

    def test_removed_server_stays_listed(self):
        self.set_up_server()
        out = self.post({"action": "remove_server", "name": "fake"})
        self.assertEqual([(s["name"], s["state"]) for s in out["servers"]], [("fake", "removed")])
        self.assertEqual([(s["name"], s["state"]) for s in self.view.mcp()["servers"]], [("fake", "removed")])

    def test_wrong_key_sets_are_refused_409(self):
        bad = [[], "x", {}, {"action": "nope"},
               {"action": "add_server"}, {"action": "add_server", "spec": {}, "x": 1}, {"action": "add_server", "spec": "s"},
               {"action": "remove_server"}, {"action": "remove_server", "name": "a", "x": 1},
               {"action": "private_ok", "name": "a"}, {"action": "timeout", "name": "a"},
               {"action": "refresh", "name": "a", "x": 1}, {"action": "approve", "name": "a"}, {"action": "approve", "name": "a", "tools": ["x"]},
               {"action": "grant", "agent": "a", "server": "b", "tool": "c"},
               {"action": "revoke", "agent": "a", "server": "b"}]
        for body in bad:
            with self.subTest(body=body):
                with self.assertRaises(runtime.RuntimeRefused) as ex:
                    self.post(body)
                self.assertEqual(ex.exception.code, 409)

    def test_registry_refusals_map_to_409_with_the_code(self):
        with self.assertRaises(runtime.RuntimeRefused) as ex:
            self.post({"action": "refresh", "name": "ghost"})
        self.assertEqual(ex.exception.code, 409)
        self.assertIn("unknown_server", ex.exception.message)
        self.set_up_server()
        with self.assertRaises(runtime.RuntimeRefused) as ex:  # a never-approved tool cannot be granted
            self.post({"action": "grant", "agent": "helper", "server": "fake", "tool": "echo", "per_hour": None,
                       "per_day": None})
        self.assertIn("bad_scope", ex.exception.message)
        with self.assertRaises(runtime.RuntimeRefused) as ex:
            self.post({"action": "revoke", "agent": "helper", "server": "fake", "tool": "echo"})
        self.assertIn("no_grant", ex.exception.message)
        with self.assertRaises(runtime.RuntimeRefused) as ex:  # write/code tools never approvable
            self.approve(["run_shell"])
        self.assertIn("not_approvable", ex.exception.message)

    def test_not_connected_is_refused(self):
        with mock.patch.object(runtime.RuntimeView, "connected", new_callable=mock.PropertyMock, return_value=False):
            with self.assertRaises(runtime.RuntimeRefused) as ex:
                self.view.mcp()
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

    def req(self, method, path, body=None, token=True):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_port, timeout=10)
        headers = {"Host": "127.0.0.1:%d" % self.srv.server_port}
        if token:
            headers["X-Jarvis-Token"] = self.srv.token
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        c.request(method, path, body=data, headers=headers)
        r = c.getresponse()
        out = (r.status, r.read())
        c.close()
        return out

    def test_routes(self):
        code, raw = self.req("GET", "/api/mcp")
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(raw)["servers"], [])
        code, raw = self.req("POST", "/api/mcp", {"action": "add_server", "spec": {"name": "x", "transport": "stdio",
                                                                                       "command": sys.executable}})
        self.assertEqual(code, 200, raw)
        self.assertEqual(json.loads(raw)["servers"][0]["name"], "x")
        self.assertEqual(self.req("POST", "/api/mcp", {"action": "bogus"})[0], 409)

    def test_post_without_the_page_token_is_refused(self):
        self.assertEqual(self.req("POST", "/api/mcp", {"action": "remove_server", "name": "x"}, token=False)[0], 403)

    def test_page_is_served_and_registered(self):
        self.assertEqual(self.req("GET", "/mcp.js")[0], 200)
        html = (STATIC / "index.html").read_text(encoding="utf-8")
        self.assertIn('<script src="/mcp.js"></script>', html)
        self.assertIn("MCP servers", html)


class Source(unittest.TestCase):
    def test_server_source_has_the_route_and_private_access_does_not(self):
        src = (REPO / "20_SRC" / "jarvis_gui" / "server.py").read_text(encoding="utf-8")
        self.assertIn('"/api/mcp"', src)
        self.assertIn("/api/mcp", permissions.GUI_ROUTES)
        self.assertNotIn("/api/mcp", (REPO / "20_SRC" / "jarvis_gui" / "private_access.py").read_text(encoding="utf-8"))

    def test_page_script_never_puts_api_data_in_html(self):
        js = (STATIC / "mcp.js").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write", js))
        self.assertIn("textContent", js)
        self.assertIn("/api/mcp", js)
        self.assertIn("Text from the server (untrusted)", js)
        self.assertIn("Changed since you approved it: blocked until you approve again", js)
        self.assertIn("Never allowed", js)
        self.assertIn("MCP servers", js)
        self.assertIn("UI.write", js)  # the token-carrying writer used by every other page


if __name__ == "__main__":
    unittest.main()
