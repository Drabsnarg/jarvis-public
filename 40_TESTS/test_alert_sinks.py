"""Step 4: the four alert secrets and the phone acknowledgement tokens never land in any sink
(STEP4_DESIGN section 11; D21 case 5 extended to Step 4).

A real core on a temp data root runs a real crashing fixture service, with the REAL channel
classes (EmailChannel, PushChannel, HeartbeatChannel) on fake transports and a fake Credential
Manager holding marker secrets. The transports fail first with exceptions whose text carries the
markers, then succeed; the fake ntfy server answers the ack poll with the pushed tokens. Then the
markers and every issued token are searched for in: the DB file, its -wal and -shm (raw bytes,
read while the connection is still open), every action-log, alert, delivery and task row, the
overview and digest data, console output (stdout and stderr), a file log at DEBUG, the CLI's
test-alert output and the channels' repr."""
import contextlib
import datetime as dt
import io
import json
import logging
import os
import smtplib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import MARK_EMAIL, MARK_HC, MARK_PASSWORD, MARK_TOPIC, FakeSecretBackend  # noqa: E402
from engine_support import config_dict, remove_fixture  # noqa: E402
from runtime_support import FakeClock, wait_for  # noqa: E402
from test_heartbeat import job_dict  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from jarvis_engine import actionlog, alerts, channels, cli, config, control, core, digest, keystore, tasks  # noqa: E402


class Transports:
    def __init__(self):
        self.smtp_calls, self.http_calls, self.tokens, self.fail = 0, [], [], True

    def smtp(self, host, port, user, password, to, msg, timeout):
        self.smtp_calls += 1
        if self.fail:
            raise smtplib.SMTPAuthenticationError(535, ("bad login %s %s" % (user, password)).encode())

    def http(self, method, url, headers, body, timeout):
        self.http_calls.append((method, url))
        if method == "POST" and body and b'"actions"' in body:
            doc = json.loads(body)
            self.tokens.append(doc["actions"][0]["body"].split()[-1])
        if self.fail:
            raise OSError("cannot reach %s" % url)
        if method == "GET":
            lines = [json.dumps({"id": "m%d" % i, "event": "message", "message": "ack 999 " + t})
                     for i, t in enumerate(self.tokens)]
            return 200, "\n".join(lines).encode()
        return 200, b"{}"


class Sinks(CoreCase):
    def services_dict(self):
        return {"crash": self.fx.service("crasher", args=["--after", "0.05"], max_restarts=0)}

    def setUp(self):
        super().setUp()
        self.reg = self.fx.load(self.services_dict(),
                                jobs={n: job_dict(n) for n in ("self-check", "heartbeat", "alert-dispatch", "digest")},
                                job_functions=tuple(core.JOB_FUNCTIONS))
        self.wall = FakeClock(dt.datetime(2026, 10, 19, 5, 28).timestamp())
        self.t = Transports()
        secrets = keystore.AlertSecrets(FakeSecretBackend())
        cfg = config.load(config_dict()).alerts
        self.ch = channels.Channels(email=channels.EmailChannel(secrets, cfg, transport=self.t.smtp),
                                    push=channels.PushChannel(secrets, cfg, transport=self.t.http),
                                    heartbeat=channels.HeartbeatChannel(secrets, transport=self.t.http))
        self.logdir = tempfile.mkdtemp(prefix="jx-log-")
        self.addCleanup(remove_fixture, self.logdir)

    def test_no_secret_or_token_reaches_any_sink(self):
        log_file = os.path.join(self.logdir, "jarvis.log")
        handler = logging.FileHandler(log_file, encoding="utf-8")
        root = logging.getLogger()
        old_level = root.level
        root.addHandler(handler)
        root.setLevel(logging.DEBUG)
        out, err = io.StringIO(), io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                c = self.new_core(wall=self.wall, channels=self.ch)
                self.running(c)
                self.assertTrue(wait_for(lambda: (c.tick(), self.clock.advance(2), self.running(c),
                                                  c.sup.status()["crash"]["state"] == "failed")[3], 30))
                for i in range(12):  # 06:58 -> 07:10: failing sends, then working ones, escalation, acks, the digest
                    if i == 4:
                        self.t.fail = False
                    self.wall.advance(60)
                    self.clock.advance(1)
                    c.tick()
                self.wall.advance(16 * 60)
                c.tick()
                self.t.tokens.append(self.t.tokens[0] if self.t.tokens else "x" * 32)
                self.wall.advance(60)
                c.tick()
                cli_out = io.StringIO()
                cli.main(["test-alert"], environ={}, cfg=config.load(config_dict()), channels=self.ch, out=cli_out)
                data_dir = os.path.join(self.home, "data")
                raw = b"".join(Path(data_dir, n).read_bytes() for n in os.listdir(data_dir))  # while c.conn is open
                rows = actionlog.rows(c.conn, limit=5000)
                tables = {t: c.conn.execute("SELECT * FROM %s" % t).fetchall()
                          for t in ("alert", "alert_delivery", "task", "engine_state", "held_approval", "schedule_state")}
                facts = digest.facts(c.conn, c.reg, c.tree, None)
                text_dumps = [json.dumps(rows), json.dumps(tables, default=str), json.dumps(facts, default=str),
                              json.dumps(control.overview(c.conn, c.reg, c.tree)), json.dumps(tasks.open_tasks(c.conn)),
                              cli_out.getvalue(), repr(self.ch), repr(self.ch.email), repr(self.ch.push),
                              repr(self.ch.heartbeat), digest.build(facts)[1]]
                c.shutdown()
        finally:
            root.removeHandler(handler)
            handler.close()
            root.setLevel(old_level)
        # the run really exercised every path
        kinds = {(r["kind"], r["code"]) for r in rows}
        for want in (("deliver", "auth_error"), ("deliver", "network_error"), ("deliver", "sent"), ("escalate", "push_again"),
                     ("heartbeat", "sent_ok"), ("digest", "auth_error"), ("task", "proposed_fix"),
                     ("ack", "refused_unknown")):
            self.assertIn(want, kinds)  # the digest ran at 07:00, while the transport still failed
        self.assertGreaterEqual(len(self.t.tokens), 2)
        markers = [MARK_PASSWORD, MARK_TOPIC, MARK_EMAIL, MARK_HC, "MARKER"] + self.t.tokens
        sinks = {"db files": raw.decode("latin-1"), "console": out.getvalue() + err.getvalue(),
                 "file log": Path(log_file).read_text(encoding="utf-8")}
        sinks.update({"dump %d" % i: t for i, t in enumerate(text_dumps)})
        for name, text in sinks.items():
            for m in markers:
                with self.subTest(sink=name, marker=m[:12]):
                    self.assertNotIn(m, text)
                    if m.isascii():
                        self.assertNotIn(m.encode("utf-16-le").decode("latin-1"), text)


if __name__ == "__main__":
    unittest.main()
