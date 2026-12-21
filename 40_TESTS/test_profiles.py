"""D33 part 2: profiles (home, 24-7, offline-only) and the doctor report (10_DOCS/FULLRUN_DESIGN.md part 2).

Real guarded DB on a temp data root; fake providers; spy transports. Covers: the default and
CJ-only switching, logged; quiet hours follow the profile; no profile turns on the team or a
provider; offline-only refuses every non-loopback outbound operation before anything starts (the
channels see "busy", so nothing is dropped) and every non-local provider before any attempt; the
core applies a profile at start and at a tick (autostart narrowing); `jarvis profile` and
`jarvis doctor --report`; the GUI's /api/doctor and token-protected /api/profile.
"""
import http.client
import io
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import FakeSecretBackend  # noqa: E402
from engine_support import forbid_network_and_spawn, remove_fixture, temp_home  # noqa: E402
from runtime_support import FakeClock, FixtureCode, only_launcher_spawns, wait_dead  # noqa: E402
from team_support import fake_engine, load_team_registry, team_config, team_registry  # noqa: E402
from jarvis_engine import (actionlog, alerts, channels, cli, config, control, core, db, keystore, outbound,  # noqa: E402
                           profiles, report, team, wrapper)
from jarvis_gui import plain, runtime, server  # noqa: E402


class ProfileCase(unittest.TestCase):
    def setUp(self):
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)
        self.conn = self.store.open()
        self.addCleanup(self.conn.close)
        self.log = actionlog.ActionLog(self.conn, team.MEMBERS)
        self.addCleanup(outbound.set_offline, False)


class Switching(ProfileCase):
    def test_home_by_default_and_only_cj_switches_logged(self):
        self.assertEqual(profiles.current(self.conn), "24-7")
        for actor in ("service", "core", "scheduler", "cj_phone"):
            with self.assertRaises(profiles.ProfileRefused):
                profiles.use(self.conn, self.log, "24-7", actor)
        with self.assertRaises(profiles.ProfileRefused):
            profiles.use(self.conn, self.log, "party", "cj_cli")
        self.assertEqual(profiles.use(self.conn, self.log, "24-7", "cj_cli"), "24-7")
        self.assertTrue(alerts.setting(self.conn, "quiet_hours"), "24-7: ordinary quiet hours remain on")
        profiles.use(self.conn, self.log, "home", "cj_gui")
        self.assertTrue(alerts.setting(self.conn, "quiet_hours"))
        rows = [(r["actor"], r["code"], r["detail"]) for r in actionlog.rows(self.conn) if r["kind"] == "setting"]
        self.assertEqual(rows, [("cj_cli", "profile", "name=24-7"), ("cj_cli", "quiet_hours", "on"),
                                ("cj_gui", "profile", "name=home"), ("cj_gui", "quiet_hours", "on")])

    def test_an_unknown_stored_value_counts_as_home(self):
        self.conn.execute("INSERT INTO engine_state (key, value, ts) VALUES ('profile', 'rm -rf', 't')")
        self.assertEqual(profiles.current(self.conn), "24-7")

    def test_no_profile_turns_on_the_team_or_any_ai_service(self):
        cfg = config.load()
        for name in profiles.PROFILES:
            profiles.use(self.conn, self.log, name, "cj_cli")
            self.assertFalse(team.enabled(self.conn))
            # v1.1.23 (D121): the subscription lanes ship enabled with cap 0; their switch is CJ's runtime cap,
            # which no profile sets, so no AI service is turned on
            from jarvis_engine import subscription_lanes
            self.assertFalse(any(p.enabled for p in cfg.providers.values()
                                 if p.kind not in ("local",) + subscription_lanes.KINDS))
            self.assertEqual([subscription_lanes.cap(self.conn, k) for k in subscription_lanes.KINDS], [0, 0])
            from jarvis_engine import local
            self.assertFalse(local.on(self.conn), "the local lane's switch stays off (D34)")
        keys = {r[0] for r in self.conn.execute("SELECT key FROM engine_state")}
        self.assertEqual(keys, {"profile", "alerts:quiet_hours"})


class Offline(ProfileCase):
    def test_offline_only_stops_every_non_loopback_operation_before_it_starts(self):
        outbound.set_offline(True)
        started = []
        with self.assertRaises(outbound.OutboundOffline):
            outbound.bounded(lambda: started.append(1), deadline_s=5)
        self.assertEqual(outbound.bounded(lambda: started.append(2) or "ok", deadline_s=5, loopback=True), "ok")
        self.assertEqual(started, [2])
        factory_calls = []
        with forbid_network_and_spawn():
            with self.assertRaises(outbound.OutboundOffline):
                channels.smtp_transport("smtp.example", 465, "u", "p", "to@x.example", b"m", 5,
                                        smtp_factory=lambda *a: factory_calls.append(a))
            with self.assertRaises(outbound.OutboundOffline):
                channels.http_transport("POST", "https://ntfy.example/t", {}, b"x", 5)
        self.assertEqual(factory_calls, [])
        self.assertEqual(channels._category(outbound.OutboundOffline("x")), channels.BUSY,
                         "a channel keeps the send queued and tries later")
        outbound.set_offline(False)
        self.assertEqual(outbound.bounded(lambda: "sent", deadline_s=5), "sent")

    def test_offline_only_refuses_every_non_local_provider_with_zero_attempts(self):
        cfg = config.load(team_config())
        eng = fake_engine(self.store, cfg)
        profiles.use(self.conn, self.log, "offline-only", "cj_cli")
        with forbid_network_and_spawn():
            res = wrapper.call("prospecting", "hello", agent="jarvis", purpose="sample_copy", engine=eng)
        self.assertEqual((res.ok, res.reason, res.attempts), (False, "refused_disabled", 0))
        self.assertEqual(sum(len(p.attempts) for p in eng.providers.values()), 0)
        profiles.use(self.conn, self.log, "home", "cj_cli")
        self.assertTrue(wrapper.call("prospecting", "hello", agent="jarvis", purpose="sample_copy", engine=eng).ok)


class CoreApplies(unittest.TestCase):
    def test_the_core_sets_the_switch_and_narrows_autostart(self):
        with FixtureCode() as fx, temp_home() as (base, home, vols), only_launcher_spawns():
            reg = fx.load({"plain": fx.service("sleeper"), "extra": fx.service("sleeper")})
            narrow = dict(profiles.PROFILES, **{"24-7":dict(profiles.PROFILES["24-7"], autostart=("plain",))})
            with mock.patch.object(profiles, "PROFILES", narrow):
                c = core.Core(home, reg, allowed_base=base, resolver=vols, clock=FakeClock(), grace_s=1.0).start()
                try:
                    st = c.sup.status()
                    self.assertEqual((st["plain"]["state"], st["extra"]["state"]), ("running", "stopped"))
                    self.assertIn(("refuse", "extra", "profile"), [(r["kind"], r["node"], r["code"]) for r in c.recorded])
                    self.assertFalse(outbound.offline())
                    with db.Store(home, base, vols).connect() as conn:
                        profiles.use(conn, actionlog.ActionLog(conn, ["plain", "extra"]), "offline-only", "cj_cli")
                    pids = [v["pid"] for v in c.sup.status().values() if v["pid"]]
                    c.tick()
                    self.assertTrue(outbound.offline(), "offline-only is on by the next tick")
                    self.assertEqual(c.sup.status()["extra"]["state"], "running", "offline-only lets both start")
                    pids += [v["pid"] for v in c.sup.status().values() if v["pid"]]
                finally:
                    c.shutdown()
                    outbound.set_offline(False)
                for p in pids:
                    self.assertTrue(wait_dead(p))

    def test_every_shipped_profile_lets_the_registry_autostart_services_start(self):
        for name, p in profiles.PROFILES.items():
            self.assertEqual(p["autostart"], profiles.REGISTRY, name)


class Report(ProfileCase):
    def lines(self, cfg=None):
        from jarvis_engine import core as core_mod, registry, tree
        cfg = cfg or config.load()
        reg = registry.load(agents=tuple(cfg.agents), job_functions=tuple(core_mod.JOB_FUNCTIONS))
        return report.build(self.conn, reg, tree.Tree(cfg, reg), cfg)

    def test_one_plain_page_with_every_section(self):
        lines = self.lines()
        self.assertEqual([s for s in report.SECTIONS if s not in {x for x, _ in lines}], [])
        text = report.text(lines)
        for want in ("Jarvis runs from the development folder", "Jarvis has not looked for the AITOOLS drive yet.",
                     "No encrypted backup has been made yet.", "The website team is switched off.",
                     "Profile \"24-7\"", "Online AI services: all switched off.", "Nothing is waiting on you."):
            self.assertIn(want, text)
        self.assertEqual([w for _s, t in lines for w in plain.banned_words(t)], [], "plain English (D25 #11)")

    def test_it_says_what_needs_cj(self):
        alerts.raise_alert(self.conn, actionlog.ActionLog(self.conn, ["jarvis"]), "jarvis", "x", "critical")
        self.conn.execute("INSERT INTO action_log (ts, kind, node, actor, code, detail) VALUES "
                          "('2026-10-21T00:00:00+00:00', 'watch', 'aitools-watcher', 'service', 'mounted', 'letter=T')")
        text = report.text(self.lines())
        self.assertIn("Waiting on you: 1 urgent alert(s) to acknowledge.", text)
        self.assertIn("The AITOOLS drive was found as T:", text)


class CliAndGui(ProfileCase):
    def cli(self, *argv):
        out = io.StringIO()
        code = cli.main(list(argv), environ={"JARVIS_HOME": self.home}, allowed_base=self.base, resolver=self.vols,
                        out=out, require_release=False, secrets=keystore.AlertSecrets(FakeSecretBackend()),
                        task_query=lambda: "not installed")
        return code, out.getvalue()

    def test_cli_profile_and_report(self):
        code, text = self.cli("profile", "list")
        self.assertEqual(code, 0)
        self.assertIn("* 24-7", text)
        code, text = self.cli("profile", "use", "offline-only")
        self.assertEqual(code, 0, text)
        self.assertIn("Nothing leaves this PC", text)
        self.assertIn("* offline-only", self.cli("profile", "show")[1])
        self.assertEqual(self.cli("profile", "use", "nope")[0], 2)
        code, text = self.cli("doctor", "--report")
        self.assertEqual(code, 0, text)
        self.assertIn("Profile: Profile \"offline-only\"", text)
        self.assertIn("The logon task JarvisEngine is: not installed.", text)

    def test_gui_doctor_tile_and_token_protected_switch(self):
        folder = tempfile.mkdtemp(prefix="jx-prof-")
        self.addCleanup(remove_fixture, folder)
        view = runtime.RuntimeView(self.home, allowed_base=self.base, resolver=self.vols)
        srv = server.GuiServer(0, folder, label_reader=lambda p: "AITOOLS", runtime_view=view)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

        def req(method, path, body=None, token=True, origin=None):
            c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
            h = {"Host": "127.0.0.1:%d" % srv.server_port}
            if token:
                h["X-Jarvis-Token"] = srv.token
            if origin:
                h["Origin"] = origin
            if body is not None:
                h["Content-Type"] = "application/json"
            c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
            r = c.getresponse()
            out = (r.status, json.loads(r.read() or b"{}"))
            c.close()
            return out
        status, d = req("GET", "/api/doctor")
        self.assertEqual(status, 200)
        self.assertEqual([p["name"] for p in d["profiles"] if p["active"]], ["24-7"])
        self.assertIn("Profile", {l["section"] for l in d["lines"]})
        self.assertEqual(req("POST", "/api/profile", {"name": "24-7"}, token=False)[0], 403)
        self.assertEqual(req("POST", "/api/profile", {"name": "24-7"}, origin="http://evil.example")[0], 403)
        self.assertEqual(req("POST", "/api/profile", {"name": "party"})[0], 400)
        self.assertEqual(profiles.current(self.conn), "24-7")
        status, j = req("POST", "/api/profile", {"name": "24-7"})
        self.assertEqual(status, 200, j)
        self.assertEqual(profiles.current(self.conn), "24-7")
        self.assertIn(("cj_gui", "profile"), [(r["actor"], r["code"]) for r in actionlog.rows(self.conn)])
        js = (Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_gui" / "static" / "doctor.js").read_text(encoding="utf-8")
        self.assertNotRegex(js, r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(")
        self.assertIn('"X-Jarvis-Token": TOKEN', js)


if __name__ == "__main__":
    unittest.main()
