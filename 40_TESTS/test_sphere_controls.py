"""D47 (sphere round PART 3): control from Jarvis.

- POST /api/control through the real server: token, Host and Origin; only "backup_now", "test_alert"
  and "team" with on/off; each write is CJ's and logged; not connected = 409;
- the core carries a request out once on its next tick, never while Jarvis is paused: the test
  alert through the normal alert router (an alert row, nothing sent here), the backup on the
  backup worker as the nightly job runs it (a fake pass here), "not set up" refused and logged;
- the page: six side tabs, every container the older modules fill, risky actions confirm first,
  the shown commands match the real scripts' parameters, no markup from strings.
"""
import http.client
import json
import re
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import remove_fixture, temp_home  # noqa: E402
from runtime_support import FakeClock  # noqa: E402
from jarvis_engine import actionlog, alerts, backup, config, control, core, db, page_requests, registry, team  # noqa: E402
from jarvis_gui import plain, runtime, server  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
STATIC = REPO / "20_SRC" / "jarvis_gui" / "static"


def empty_core(home, base, vols, **kw):
    cfg = config.load()
    reg = registry.load(agents=tuple(cfg.agents), job_functions=tuple(core.JOB_FUNCTIONS))
    none = registry.Registry(entries={}, code_root=reg.code_root, module_prefix=reg.module_prefix,
                             source_sha256=reg.source_sha256, path=reg.path, load_problems={}, tools={})
    return core.Core(home, none, allowed_base=base, resolver=vols, clock=FakeClock(), cfg=cfg, grace_s=1.0, jobs={}, **kw)


class Api(unittest.TestCase):
    def test_token_validation_and_logging(self):
        with temp_home() as (base, home, vols):
            folder = tempfile.mkdtemp(prefix="jx-control-")
            try:
                view = runtime.RuntimeView(home, allowed_base=base, resolver=vols)
                srv = server.GuiServer(0, folder, label_reader=lambda p: "AITOOLS", runtime_view=view,
                                       key_present=lambda p: False)
                threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
                try:
                    def req(body, token=True, origin=None, host=None, method="POST"):
                        c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
                        h = {"Host": host or "127.0.0.1:%d" % srv.server_port, "Content-Type": "application/json"}
                        if token:
                            h["X-Jarvis-Token"] = srv.token
                        if origin:
                            h["Origin"] = origin
                        c.request(method, "/api/control", body=json.dumps(body) if body is not None else None, headers=h)
                        r = c.getresponse()
                        data = json.loads(r.read() or b"{}")
                        c.close()
                        return r.status, data
                    self.assertEqual(req({"action": "test_alert"}, token=False)[0], 403)
                    self.assertEqual(req({"action": "test_alert"}, origin="http://evil.example")[0], 403)
                    self.assertEqual(req({"action": "test_alert"}, host="evil.example")[0], 403)
                    self.assertEqual(req(None, method="GET")[0], 405)
                    for bad in ({"action": "restore"}, {"action": "deploy"}, {"action": "send_email"}, {"action": "team"},
                                {"action": "team", "on": "yes"}, {"action": "backup_now", "extra": 1}, {}):
                        with self.subTest(bad=bad):
                            self.assertEqual(req(bad)[0], 400)
                    for action in ("backup_now", "test_alert"):
                        status, data = req({"action": action})
                        self.assertEqual(status, 200)
                        self.assertIn("Asked for", data["message"])
                    status, data = req({"action": "team", "on": True})
                    self.assertEqual((status, data["state"]["on"]), (200, True))
                    with db.Store(home, base, vols).connect() as conn:
                        self.assertEqual(page_requests.waiting(conn), ["backup_now", "test_alert"])
                        self.assertTrue(team.enabled(conn))
                        rows = [(r["actor"], r["code"]) for r in actionlog.rows(conn) if r["kind"] == "setting"]
                    self.assertEqual(rows, [("cj_gui", "request_backup_now"), ("cj_gui", "request_test_alert"),
                                            ("cj_gui", "team_enabled")])
                finally:
                    srv.shutdown()
                    srv.server_close()
            finally:
                remove_fixture(folder)

    def test_not_connected(self):
        with self.assertRaises(runtime.RuntimeRefused) as cm:
            runtime.RuntimeView(None).control_request({"action": "test_alert"})
        self.assertEqual(cm.exception.code, 409)

    def test_only_cj_asks(self):
        with temp_home() as (base, home, vols), db.Store(home, base, vols).connect() as conn:
            with self.assertRaises(control.ControlRefused):
                page_requests.ask(conn, actionlog.ActionLog(conn, ()), "test_alert", "service")
            with self.assertRaises(control.ControlRefused):
                page_requests.ask(conn, actionlog.ActionLog(conn, ()), "restore", "cj_gui")


class CoreCarriesItOut(unittest.TestCase):
    def test_once_and_never_while_paused(self):
        with temp_home() as (base, home, vols):
            c = empty_core(home, base, vols, backup=object())
            c.start()
            passes = []
            try:
                with mock.patch.object(backup, "backup_pass", lambda core_, conn, actor="scheduler": passes.append(actor)):
                    with db.Store(home, base, vols).connect() as conn:
                        control.pause(conn, "all", "cj_cli", [])
                        log = actionlog.ActionLog(conn, ())
                        page_requests.ask(conn, log, "test_alert", "cj_gui")
                        page_requests.ask(conn, log, "backup_now", "cj_gui")
                    c.tick()
                    self.assertEqual((passes, alerts.listing(c.conn, ("open",))), ([], []), "paused: nothing yet")
                    with db.Store(home, base, vols).connect() as conn:
                        control.resume(conn, "all", "cj_cli", [])
                    c.tick()
                    self.assertTrue(c.settle(10))
                    c.tick()
                    self.assertEqual(passes, ["cj_gui"], "one backup pass, as CJ's")
                    opened = alerts.listing(c.conn, ("open",))
                    self.assertEqual([(a["node"], a["code"], a["level"]) for a in opened], [("jarvis", "test_alert", "warn")])
                    self.assertEqual(page_requests.waiting(c.conn), [], "each request is carried out once")
            finally:
                c.shutdown()

    def test_no_backup_set_up_is_refused_and_logged(self):
        with temp_home() as (base, home, vols):
            c = empty_core(home, base, vols)
            c.start()
            try:
                with db.Store(home, base, vols).connect() as conn:
                    page_requests.ask(conn, actionlog.ActionLog(conn, ()), "backup_now", "cj_gui")
                c.tick()
                self.assertIn(("refuse", "backup_not_set_up"), [(r["kind"], r.get("code")) for r in c.recorded])
            finally:
                c.shutdown()


class Page(unittest.TestCase):
    def setUp(self):
        self.html = (STATIC / "index.html").read_text(encoding="utf-8")
        self.js = (STATIC / "controls.js").read_text(encoding="utf-8")

    def test_monitor_side_tab_and_every_older_container(self):
        self.assertEqual(re.findall(r'data-drawer="([a-z]+)"', self.html),
                         ["monitor", "situation", "gmail", "calendar", "search", "research", "files", "automation", "backup",
                          "chat", "notify", "board", "agents", "settings", "health"])
        for cid in ("banner", "chips", "feed", "host-row", "inbox", "last-refresh", "overall", "panel", "panel-body",
                    "panel-close", "panel-title", "refresh", "search", "sort", "theme", "toast", "ws-count", "ws-grid",
                    "jarvis-box", "approvals", "doctor", "calls", "memory", "skills", "brain-settings", "agent-results",
                    "agents-settings", "board-nodes", "health-tab", "profiles-settings", "backup-settings",
                    "alert-settings", "script-settings", "sphere", "sphere-canvas", "sphere-labels", "chat"):
            self.assertIn('id="%s"' % cid, self.html, cid)
        shell = (STATIC / "shell.js").read_text(encoding="utf-8")
        self.assertIn("drawer=(chat|situation|gmail|calendar|search|research|files|automation|backup|notify|board|agents|settings|health|monitor)", shell)

    def test_risky_actions_confirm_first(self):
        body = self.js[self.js.index("function pauseResume("):self.js.index("function refresh(")]
        self.assertIn('if (action === "resume" && !all) return go();', body, "only resuming one part skips the question")
        self.assertIn("return UI.confirm({", body)
        req = self.js[self.js.index("function request("):self.js.index("function teamSwitch(")]
        self.assertIn("UI.confirm({ title: words[0]", req)
        self.assertIn('if (yes) UI.write("/api/control", { action: action });', req)
        team_ = self.js[self.js.index("function teamSwitch("):self.js.index("function refresh(")]
        self.assertIn("UI.confirm({", team_)
        self.assertIn('UI.confirm({ title: "Switch to \\"" + sel.value', self.js, "a profile change asks")

    def test_writes_only_through_the_token_helper_and_no_markup_from_strings(self):
        for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", "fetch("):
            self.assertNotIn(bad, self.js)
        self.assertNotRegex(self.js, r"https?://")
        self.assertEqual(sorted(set(re.findall(r'UI\.write\("(/api/[a-z/]+)"', self.js))),
                         ["/api/alerts/settings", "/api/control", "/api/local", "/api/profile", "/api/runtime/",
                          "/api/training"])

    def test_cj_run_scripts_are_shown_never_run_and_their_parameters_are_real(self):
        cmds = re.findall(r'S\["([a-z-]+\.ps1)"\](?: \+ "([^"]*)")?', self.js)
        self.assertIn(("restore-jarvis.ps1", " -File C:\\\\JarvisBackup\\\\<backup file>.jvbk"), cmds)
        self.assertNotIn("T:\\\\010_AITOOLS", self.js)
        commands = runtime.script_commands()["commands"]
        for name, args in cmds:
            self.assertIn(name, commands)
            text = (REPO / "30_SCRIPTS" / name).read_text(encoding="utf-8")
            for flag in re.findall(r" -([A-Za-z]+)", args):
                self.assertRegex(text, r"\$%s\b" % flag, "%s has no -%s" % (name, flag))
        for word in ("restore-jarvis", "deploy-jarvis", "rollback-jarvis", "install-jarvis"):
            self.assertNotIn('"/api/%s' % word, self.js)
        self.assertNotIn('action: "restore"', self.js)

    def test_rule11_on_the_visible_text(self):
        texts = [t for t in re.findall(r'"([^"\\]*(?:\\.[^"\\]*)*)"', self.js) if len(t.split()) >= 3]
        html = re.sub(r"<script.*?</script>|<style.*?</style>", " ", self.html, flags=re.S)
        texts.append(re.sub(r"<[^>]+>", " ", html))
        texts += [m for m in re.findall(r'"([^"\\]*(?:\\.[^"\\]*)*)"',
                                        (REPO / "20_SRC" / "jarvis_gui" / "runtime.py").read_text(encoding="utf-8"))
                  if "Asked for" in m or "prospecting team is switched" in m]
        for t in texts:
            self.assertEqual(plain.banned_words(t), [], t[:120])


if __name__ == "__main__":
    unittest.main()
