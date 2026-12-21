"""The command palette stores only fixed action IDs and bounded local preferences."""
import sqlite3
import http.client
import json
import threading
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_engine import command_palette, db
from engine_support import temp_home
from jarvis_gui import runtime, server


class CommandPalette(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        db.migrate(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_settings_persist_and_shortcut_conflict_status_is_reported(self):
        self.assertEqual(command_palette.load(self.conn)["shortcut"], "Ctrl+Alt+Space")
        saved = command_palette.save(self.conn, {"settings": {"shortcut": "Ctrl+Shift+K", "history_enabled": False,
            "startup": "palette", "favorites": ["today"], "groups": ["tasks", "actions"]}})
        self.assertEqual(saved["favorites"], ["today"])
        self.assertEqual(command_palette.load(self.conn)["startup"], "palette")
        self.assertEqual(command_palette.shortcut_state(self.conn, "conflict")["shortcut_state"], "conflict")
        self.assertEqual(command_palette.load(self.conn)["shortcut_state"], "conflict")

    def test_history_is_bounded_fixed_and_opt_out_respected(self):
        command_palette.record(self.conn, "today")
        self.assertEqual(command_palette.load(self.conn)["recent"], ["today"])
        command_palette.save(self.conn, {"settings": {"history_enabled": False}})
        command_palette.record(self.conn, "backup")
        self.assertEqual(command_palette.load(self.conn)["recent"], ["today"])
        self.assertEqual(command_palette.load(self.conn)["recent"], command_palette.load(self.conn)["recent"][:20])

    def test_invalid_shortcut_or_arbitrary_action_is_refused(self):
        with self.assertRaises(ValueError):
            command_palette.save(self.conn, {"settings": {"shortcut": "Ctrl+Ctrl+Delete"}})
        with self.assertRaises(ValueError):
            command_palette.save(self.conn, {"settings": {"favorites": ["powershell -Command whoami"]}})
        command_palette.record(self.conn, "powershell -Command whoami")
        self.assertEqual(command_palette.load(self.conn)["recent"], [])


class PaletteApi(unittest.TestCase):
    def setUp(self):
        self.temp=temp_home();self.base,home,volumes=self.temp.__enter__()
        self.view=runtime.RuntimeView(home,self.base,volumes)
        self.srv=server.GuiServer(0,self.base,runtime_view=self.view)
        self.thread=threading.Thread(target=self.srv.serve_forever,kwargs={"poll_interval":.01},daemon=True);self.thread.start()

    def tearDown(self):
        self.srv.shutdown();self.srv.server_close();self.thread.join(2);self.view.close();self.temp.__exit__(None,None,None)

    def request(self,method,path,body=None,token=None):
        c=http.client.HTTPConnection("127.0.0.1",self.srv.server_port,timeout=10);headers={};payload=None
        if body is not None:headers["Content-Type"]="application/json";payload=json.dumps(body)
        if token:headers["X-Jarvis-Token"]=token
        c.request(method,path,payload,headers);r=c.getresponse();result=(r.status,json.loads(r.read() or b"{}"));c.close();return result

    def test_settings_route_is_authenticated_and_persists_favorites(self):
        self.assertEqual(self.request("POST","/api/command-palette",{"action":"save","settings":{"favorites":["today"]}})[0],403)
        token=self.srv.token
        status,data=self.request("POST","/api/command-palette",{"action":"save","settings":{"shortcut":"Ctrl+Shift+K","favorites":["today"]}},token)
        self.assertEqual(status,200);self.assertEqual(data["settings"]["favorites"],["today"])
        status,data=self.request("GET","/api/command-palette")
        self.assertEqual(status,200);self.assertEqual(data["settings"]["shortcut"],"Ctrl+Shift+K")


if __name__ == "__main__":
    unittest.main()
