"""Authenticated Notification Center API and Chromium UI workflows on a disposable home."""
import html
import http.client
import json
import re
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
import browser_support
from engine_support import temp_home
from test_a109_sphere_browser import EDGE
from jarvis_engine import notifications
from jarvis_gui import runtime, server

PROBE = r"""
(async function(){var o={phase:'start'},p=document.createElement('pre');p.id='notification-test';document.body.appendChild(p);
function step(x){o.phase=x;p.textContent=JSON.stringify(o);}
function check(x,m){if(!x)throw Error(m);}
async function wait(fn){for(var i=0;i<240;i++){if(fn())return;await new Promise(function(r){setTimeout(r,25);});}throw Error('timeout '+o.phase);}
try{
step('open center');document.getElementById('rail-notify').click();await wait(function(){return Array.from(document.querySelectorAll('#notification-center article.notification-card')).some(function(x){return x.textContent.indexOf('Browser notification fixture')>=0;});});
var root=document.getElementById('notification-center'),card=Array.from(root.querySelectorAll('article.notification-card')).find(function(x){return x.textContent.indexOf('Browser notification fixture')>=0;});
check(card.textContent.indexOf('Browser notification fixture')>=0,'notification missing');
check(card.textContent.indexOf('personal_tasks')>=0&&card.textContent.indexOf('current')>=0,'source or state missing');o.opened=true;
Array.from(card.querySelectorAll('button')).find(function(b){return b.textContent==='Mark Read';}).click();await wait(function(){var x=Array.from(root.querySelectorAll('article.notification-card')).find(function(y){return y.textContent.indexOf('Browser notification fixture')>=0;});return x&&!Array.from(x.querySelectorAll('button')).some(function(b){return b.textContent==='Mark Read';});});o.read=true;
card=Array.from(root.querySelectorAll('article.notification-card')).find(function(x){return x.textContent.indexOf('Browser notification fixture')>=0;});Array.from(card.querySelectorAll('button')).find(function(b){return b.textContent==='Dismiss';}).click();await wait(function(){return !Array.from(root.querySelectorAll('article.notification-card')).some(function(x){return x.textContent.indexOf('Browser notification fixture')>=0;});});o.dismissed=true;
step('settings');var d=root.querySelector('details.notification-settings');check(d,'notification settings missing');d.open=true;
var fields=d.querySelectorAll('input');fields[0].value='21:30';fields[1].value='07:30';fields[2].value='45';
Array.from(d.querySelectorAll('button')).find(function(b){return b.textContent==='Save notification settings';}).click();
await new Promise(function(r){setTimeout(r,300);});var s=await fetch('/api/notifications').then(function(r){return r.json();});
o.settings=s.settings.quiet_start==='21:30'&&s.settings.quiet_end==='07:30'&&s.settings.retention_days===45;check(o.settings,'settings not persisted');step('complete');
}catch(e){o.error=String(e);step('failed');}})();
"""


class NotificationApiAndBrowser(unittest.TestCase):
    def setUp(self):
        self.temp = temp_home()
        self.base, home, volumes = self.temp.__enter__()
        self.view = runtime.RuntimeView(home, self.base, volumes)
        self.srv = server.GuiServer(0, self.base, runtime_view=self.view)
        self.thread = threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.srv.shutdown(); self.srv.server_close(); self.thread.join(2)
        self.assertFalse(self.thread.is_alive(), "dashboard worker did not stop")
        self.assertIsNone(self.srv._notification_thread, "notification sync worker did not join")
        self.view.close(); self.temp.__exit__(None, None, None)

    def seed(self):
        with self.view._store().connect() as conn:
            return notifications.emit(conn, source="personal_tasks", category="task", source_key="fixture:1",
                                     title="Browser notification fixture", explanation="A local reminder.")['id']

    def request(self, method, path, body=None, token=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_port, timeout=20)
        headers = {}
        payload = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            payload = json.dumps(body)
        if token:
            headers["X-Jarvis-Token"] = token
        c.request(method, path, payload, headers)
        r = c.getresponse(); result = (r.status, r.read()); c.close()
        return result

    def token(self):
        _, page = self.request("GET", "/")
        return re.search(rb'name="jarvis-token" content="([^"]+)', page).group(1).decode()

    def test_authenticated_api_actions_and_static_asset(self):
        ident = self.seed()
        status, _ = self.request("POST", "/api/notifications", {"action": "read", "id": ident})
        self.assertEqual(status, 403)
        token = self.token()
        status, payload = self.request("GET", "/api/notifications")
        self.assertEqual(status, 200)
        feed = json.loads(payload)
        self.assertGreaterEqual(feed["unread"], 1)
        seeded = next(x for x in feed["items"] if x["id"] == ident)
        self.assertEqual(seeded["source"], "personal_tasks")
        self.assertEqual(self.request("GET", "/notifications.js")[0], 200)
        self.assertEqual(self.request("POST", "/api/notifications", {"action": "read", "id": ident}, token)[0], 200)
        read = next(x for x in json.loads(self.request("GET", "/api/notifications")[1])["items"] if x["id"] == ident)
        self.assertFalse(read["unread"])
        self.assertEqual(self.request("POST", "/api/notifications", {"action": "dismiss", "id": ident}, token)[0], 200)
        dismissed = json.loads(self.request("GET", "/api/notifications")[1])["items"]
        self.assertFalse(any(x["id"] == ident for x in dismissed))

    def test_local_context_failure_creates_a_redacted_notification(self):
        with self.assertRaises(runtime.RuntimeRefused):
            self.view.local_context_result("not-a-real-tool")
        feed = self.view.notification_feed([])
        item = next(x for x in feed["items"] if x["source"] == "local_context")
        self.assertEqual(item["state"], "error")
        self.assertEqual(item["source_key"], "request")
        self.assertNotIn("not-a-real-tool", item["explanation"])

    def test_browser_read_dismiss_and_settings(self):
        self.seed()
        class Handler(server.Handler):
            def do_GET(handler_self):
                if handler_self.path == "/notification-test":
                    page = (server.STATIC_DIR / "index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER, self.srv.token.encode())
                    page = browser_support.preload_scripts(page, ("/ui.js", "/shell.js", "/filters.js", "/app.js", "/notifications.js"))
                    return handler_self._send(200, page, "text/html; charset=utf-8")
                if handler_self.path == "/notifications.js":
                    source = (server.STATIC_DIR / "notifications.js").read_bytes() + b"\n" + PROBE.encode("utf-8")
                    return handler_self._send(200, source, "text/javascript; charset=utf-8")
                return super().do_GET()
        self.srv.RequestHandlerClass = Handler
        cp = browser_support.run_edge("notifications", [EDGE, "--headless=new", "--user-data-dir=" + str(Path(self.base) / "edge-profile"),
            "--no-first-run", "--disable-extensions", "--disable-background-networking", "--disable-sync",
            "--disable-component-update", "--no-pings", "--window-size=900,900", "--virtual-time-budget=45000",
            "--dump-dom", "http://127.0.0.1:%d/notification-test" % self.srv.server_port])
        found = re.search(r'<pre id="notification-test">(.*?)</pre>', cp.stdout, re.S)
        self.assertIsNotNone(found, browser_support.settle(cp, found is not None, "notification-ui"))
        result = json.loads(html.unescape(found.group(1)))
        self.assertEqual(result.get("phase"), "complete", result)
        for key in ("opened", "read", "dismissed", "settings"):
            self.assertTrue(result.get(key), result)


if __name__ == "__main__":
    unittest.main()
