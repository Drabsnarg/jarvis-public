"""D33 part 8: the read-only digest connectors, Calendar and Gmail, OFF (10_DOCS/FULLRUN_DESIGN.md part 8).

Fake transports only; no network, no process start (audit hook). Covers: injection is required; the
calendar gives plain one-line events (at most 20) and the mail gives counts only; CJ-only switches
and key senders, logged; the digest's "Today" section says "Calendar/Email: not connected." as
shipped (switched on but not set up too), shows the facts when connected (fakes), and survives a
connector that fails; the real wiring in production.py only refuses (read as text, never imported).
"""
import ast
import datetime as dt
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import FakeSecretBackend  # noqa: E402
from engine_support import forbid_network_and_spawn, temp_home  # noqa: E402
from jarvis_engine import actionlog, cli, config, connectors as cn, core, db, digest, keystore, registry, tree  # noqa: E402
from jarvis_engine.openai_compat import InjectionRequired  # noqa: E402
from jarvis_gui import plain  # noqa: E402

DAY = dt.date(2026, 10, 22)
EVENTS = [{"start": "2026-10-22T14:00:00-04:00", "summary": "School pickup"},
          {"start": "2026-10-22T09:00:00-04:00", "summary": "Dentist\n\x1b[2Jcheck"}, {"start": "2026-10-22"}]


def cal(rows=EVENTS):
    return cn.CalendarConnector(lambda day: rows)


def mail(total=7, by=None):
    return cn.MailConnector(lambda senders: {"total": total, "by_sender": by if by is not None else
                                             {"boss@work.example": 2, "stranger@x.example": 5}})


class Case(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.conn = db.Store(self.home, self.base, self.vols).open()
        self.addCleanup(self.conn.close)
        self.log = actionlog.ActionLog(self.conn, ["jarvis"])


class Interfaces(unittest.TestCase):
    def test_injection_is_required(self):
        for cls in (cn.CalendarConnector, cn.MailConnector):
            with self.subTest(cls=cls.__name__), self.assertRaises(InjectionRequired):
                cls()

    def test_plain_events_and_counts_only(self):
        self.assertEqual(cal().today(DAY), [{"time": "all day", "title": "(no title)"},
                                            {"time": "09:00", "title": "Dentist [2Jcheck"},
                                            {"time": "14:00", "title": "School pickup"}])
        self.assertEqual(len(cal([{"start": "T10:00", "summary": "x"}] * 50).today(DAY)), cn.MAX_EVENTS)
        self.assertEqual(mail().unread(["boss@work.example", "nobody@x.example"]),
                         {"total": 7, "by_sender": {"boss@work.example": 2}}, "only the key senders asked for")
        with self.assertRaises(ValueError):
            cn.MailConnector(lambda s: {"total": "lots"}).unread([])


class Switches(Case):
    def test_off_by_default_cj_only_logged(self):
        self.assertEqual(cn.status(self.conn), {"calendar": "off", "gmail": "off"})
        for actor in ("service", "core"):
            with self.assertRaises(cn.ConnectorRefused):
                cn.switch(self.conn, self.log, "calendar", True, actor)
        with self.assertRaises(cn.ConnectorRefused):
            cn.switch(self.conn, self.log, "dropbox", True, "cj_cli")
        cn.switch(self.conn, self.log, "calendar", True, "cj_cli")
        self.assertEqual(cn.status(self.conn)["calendar"], "switched on, not set up")
        cn.set_senders(self.conn, self.log, ["boss@work.example"], "cj_gui")
        self.assertEqual(cn.senders(self.conn), ["boss@work.example"])
        with self.assertRaises(cn.ConnectorRefused):
            cn.set_senders(self.conn, self.log, ["not an address"], "cj_cli")
        self.assertEqual([(r["code"], r["detail"]) for r in actionlog.rows(self.conn) if r["kind"] == "setting"],
                         [("connector", "calendar=on"), ("connector_senders", "count=1")])


class Digest(Case):
    def body(self, wired):
        cfg = config.load()
        reg = registry.load(agents=tuple(cfg.agents), job_functions=tuple(core.JOB_FUNCTIONS))
        f = digest.facts(self.conn, reg, tree.Tree(cfg, reg))
        f["today"] = cn.gather(self.conn, wired, DAY)
        return digest.build(f)[1]

    def test_not_connected_as_shipped_and_when_only_switched_on(self):
        self.assertIn("Today\n- Calendar/Email: not connected.\n", self.body(None))
        cn.switch(self.conn, self.log, "calendar", True, "cj_cli")
        cn.switch(self.conn, self.log, "gmail", True, "cj_cli")
        self.assertIn("- Calendar/Email: not connected.", self.body(cn.Connectors()))

    def test_connected_with_fakes_and_a_failing_one(self):
        wired = cn.Connectors(calendar=cal(), gmail=mail())
        self.assertIn("- Calendar/Email: not connected.", self.body(wired), "switches still off")
        cn.switch(self.conn, self.log, "calendar", True, "cj_cli")
        cn.switch(self.conn, self.log, "gmail", True, "cj_cli")
        cn.set_senders(self.conn, self.log, ["boss@work.example"], "cj_cli")
        text = self.body(wired)
        self.assertIn("- Today's calendar: all day (no title); 09:00 Dentist [2Jcheck; 14:00 School pickup.", text)
        self.assertIn("- Unread email: 7 in all; from your key senders: boss@work.example 2.", text)
        broken = cn.Connectors(calendar=cn.CalendarConnector(lambda d: 1 / 0), gmail=mail())
        self.assertIn("- Calendar: could not be read today.", self.body(broken))
        lines = cn.gather(self.conn, wired, DAY)
        self.assertEqual([w for x in lines for w in plain.banned_words(x)], [])


class Production(unittest.TestCase):
    def test_the_real_wiring_only_refuses(self):
        path = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_engine" / "production.py"
        fns = {n.name: n for n in ast.parse(path.read_text(encoding="utf-8")).body if isinstance(n, ast.FunctionDef)}
        for name in ("calendar_connector", "mail_connector"):
            body = [s for s in fns[name].body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
            self.assertEqual((len(body), type(body[0]).__name__, body[0].exc.func.id), (1, "Raise", "NotEnabled"))


class Cli(Case):
    def test_status_on_and_senders(self):
        def run(*argv):
            out = io.StringIO()
            code = cli.main(list(argv), environ={"JARVIS_HOME": self.home}, allowed_base=self.base, resolver=self.vols,
                            out=out, require_release=False, secrets=keystore.AlertSecrets(FakeSecretBackend()),
                            task_query=lambda: "n/a")
            return code, out.getvalue()
        code, text = run("connectors", "status")
        self.assertEqual(code, 0)
        self.assertIn("calendar  off", text)
        self.assertIn("Calendar/Email: not connected.", text)
        self.assertEqual(run("connectors", "on", "gmail")[0], 0)
        self.assertIn("gmail     switched on, not set up", run("connectors", "status")[1])
        self.assertEqual(run("connectors", "senders", "a@b.example,c@d.example")[0], 0)
        self.assertEqual(run("connectors", "on", "dropbox")[0], 2)


if __name__ == "__main__":
    unittest.main()
