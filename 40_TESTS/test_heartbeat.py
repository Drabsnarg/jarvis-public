"""Step 4 component 6: the heartbeat sender (D14, D21 cases 3 and 4; STEP4_DESIGN section 4).

A real core on a temp data root with the shipped self-check and heartbeat jobs, fake channels and
fake clocks. The real HeartbeatChannel is tested against a fake HTTP transport."""
import datetime as dt
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import home_epoch  # noqa: E402
from alert_support import MARK_HC, SECRETS, FakeSecretBackend, fake_channels  # noqa: E402
from runtime_support import FakeClock  # noqa: E402
from test_channels_push import FakeHttp  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from jarvis_engine import actionlog, channels, config, control, core, heartbeat, keystore, registry, selfcheck  # noqa: E402

SHIPPED = registry.load(agents=tuple(config.load().agents), job_functions=tuple(core.JOB_FUNCTIONS))


def job_dict(name):
    j = SHIPPED.entries[name]
    d = {"function": j.function, "parent": j.parent, "runs_while_paused": j.runs_while_paused, "effects": j.effects}
    d.update({"daily": j.daily} if j.daily else {"every_s": j.every_s})
    return d


class Heartbeat(CoreCase):
    def services_dict(self):
        return {}

    def setUp(self):
        super().setUp()
        self.reg = self.fx.load(jobs={n: job_dict(n) for n in ("self-check", "heartbeat")},
                                job_functions=tuple(core.JOB_FUNCTIONS))
        self.wall = FakeClock(home_epoch(2026, 10, 19, 12, 0))
        self.ch = fake_channels()

    def beats(self, c):
        return [r["code"] for r in c.recorded if r["kind"] == "heartbeat"]

    def step(self, c, s=300):
        self.wall.advance(s)
        self.clock.advance(1)
        c.tick()

    def test_the_shipped_job(self):
        j = SHIPPED.entries["heartbeat"]
        self.assertEqual((j.every_s, j.runs_while_paused, j.effects, j.function), (300, True, "heartbeat", "heartbeat"))

    def test_ok_then_paused_then_a_failing_check_stops_it(self):
        c = self.new_core(wall=self.wall, channels=self.ch)
        c.tick()
        self.assertEqual(self.ch.heartbeat.pings, ["OK"])
        with self.cj() as conn:
            control.pause(conn, "all", "cj_cli", c.names)
        self.step(c)
        self.assertEqual(self.ch.heartbeat.pings, ["OK", "PAUSED"])  # D21 case 3
        with self.cj() as conn:
            control.resume(conn, "all", "cj_cli", c.names)
        self.step(c)
        with mock.patch.object(selfcheck, "db_ok", lambda conn: False):
            self.step(c)
            self.step(c)
        self.assertEqual(self.ch.heartbeat.pings, ["OK", "PAUSED", "OK"])  # D21 case 4: nothing after the failure
        self.assertEqual(self.beats(c), ["sent_ok", "sent_paused", "sent_ok", "withheld", "withheld"])
        self.step(c)
        self.assertEqual(self.ch.heartbeat.pings[-1], "OK")  # healthy again: pings again

    def test_an_alert_path_that_is_not_ready_stops_it(self):
        self.ch.push.is_ready = False
        c = self.new_core(wall=self.wall, channels=self.ch)
        c.tick()
        self.assertEqual(self.ch.heartbeat.pings, [])
        self.assertEqual(self.beats(c), ["withheld"])

    def test_no_channels_means_no_heartbeat(self):
        c = self.new_core(wall=self.wall)
        c.tick()
        self.assertEqual(self.beats(c), ["withheld"])  # the alert path is "not_built": health is degraded


class Channel(unittest.TestCase):
    def test_posts_the_status_to_the_configured_url_only(self):
        http = FakeHttp()
        ch = channels.HeartbeatChannel(keystore.AlertSecrets(FakeSecretBackend()), transport=http)
        self.assertEqual(ch.ping("OK"), "sent")
        self.assertEqual(ch.ping("PAUSED"), "sent")
        self.assertEqual([(c["method"], c["url"], c["body"]) for c in http.calls],
                         [("POST", MARK_HC, b"OK"), ("POST", MARK_HC, b"PAUSED")])
        self.assertEqual(ch.ping("anything else"), "failed")
        self.assertEqual(len(http.calls), 2)

    def test_bad_or_missing_url_and_failures(self):
        for url in (None, "http://hc-ping.com/x", "https://user:pw@hc-ping.com/x", "ftp://x"):
            with self.subTest(url=url):
                values = dict(SECRETS, **{"Jarvis/alert/healthchecks_url": url}) if url else {}
                http = FakeHttp()
                ch = channels.HeartbeatChannel(keystore.AlertSecrets(FakeSecretBackend(
                    {k: v for k, v in values.items() if v})), transport=http)
                self.assertEqual(ch.ping("OK"), "no_secret")
                self.assertEqual(http.calls, [])
        for http, want in ((FakeHttp(status=404), "http_error"), (FakeHttp(raises=OSError(MARK_HC)), "network_error")):
            ch = channels.HeartbeatChannel(keystore.AlertSecrets(FakeSecretBackend()), transport=http)
            self.assertEqual(ch.ping("OK"), want)


if __name__ == "__main__":
    unittest.main()
