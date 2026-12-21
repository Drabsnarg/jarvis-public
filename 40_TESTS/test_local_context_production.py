"""Production route, launcher and explicit folder boundary for Local Context."""
import http.client
import io
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import temp_home
from jarvis_engine import cli, watcher_state
from jarvis_gui import runtime, server


class LocalContextProduction(unittest.TestCase):
    def test_authenticated_settings_and_bounded_folder_results(self):
        with temp_home() as (base, home, volumes), tempfile.TemporaryDirectory(prefix="jarvis-context-api-") as folder:
            Path(folder, "readme.txt").write_text("contents are not read", encoding="utf-8")
            view = runtime.RuntimeView(home, base, volumes)
            srv = server.GuiServer(0, base, runtime_view=view)
            thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
            thread.start()
            def request(method, path, body=None, token=True):
                conn=http.client.HTTPConnection("127.0.0.1",srv.server_port,timeout=10)
                headers={"Host":"127.0.0.1:%d"%srv.server_port,"Content-Type":"application/json"}
                if token:headers["X-Jarvis-Token"]=srv.token
                conn.request(method,path,json.dumps(body) if body is not None else None,headers)
                response=conn.getresponse();result=response.status,json.loads(response.read());conn.close();return result
            try:
                status, initial=request("GET","/api/local-context")
                self.assertEqual(status,200)
                self.assertEqual(request("GET","/api/local-context?unexpected=1")[0],404)
                self.assertEqual(initial["settings"]["allowed_folders"],[])
                self.assertEqual(initial["launcher"]["transport"],"stdio")
                settings={"allowed_folders":[folder],"sources":{"recent_files":True,"health":False},"recency_days":30}
                self.assertEqual(request("POST","/api/local-context",{"action":"settings","settings":settings},False)[0],403)
                self.assertEqual(request("POST","/api/local-context",{"action":"settings","settings":settings})[0],200)
                result=request("GET","/api/local-context/results?source=recent_files")[1]
                self.assertEqual(result["state"],"current")
                self.assertEqual([x["name"] for x in result["data"]],["readme.txt"])
                self.assertEqual(request("GET","/api/local-context/results?source=jarvis_health")[1]["state"],"disabled")
                self.assertEqual(request("GET","/api/local-context/results?source=unknown")[0],400)
            finally:
                srv.shutdown();srv.server_close();thread.join(2);view.close()

    def test_production_stdio_launcher_exits_on_eof_and_announces_read_only_tools(self):
        with temp_home() as (base, home, volumes):
            store=runtime.db.Store(home,base,volumes)
            ctx=SimpleNamespace(home=home,allowed_base=base,resolver=volumes,reg=SimpleNamespace(entries={}),cfg=None,store=lambda:store)
            request={"jsonrpc":"2.0","id":1,"method":"tools/list"}
            incoming=io.StringIO(json.dumps(request)+"\n")
            outgoing=io.StringIO()
            with mock.patch.object(watcher_state,"summary",return_value={}) as summary, \
                 mock.patch("sys.stdin",incoming),mock.patch("sys.stdout",outgoing):
                self.assertEqual(cli.cmd_local_context_mcp(ctx,None,None),cli.EXIT_OK)
            summary.assert_called_once_with(home,base,volumes,enabled=False)
            response=json.loads(outgoing.getvalue().splitlines()[0])
            names=[x["name"] for x in response["result"]["tools"]]
            self.assertIn("recent_files",names)
            self.assertIn("upcoming_tasks",names)
            self.assertNotIn("write_file",names)


if __name__=="__main__":unittest.main()
