"""Step 5, part 7: the command line for the team and the approval queue (STEP5_DESIGN section 9).

`team status | enable | disable` and `approvals list | approve | reject` through cli.main, on a temp
data root with queue items made by the real sample-maker code (fixture source, placeholder
renderer). enable/disable only write the setting and its action-log row (no process is started by
the command: an audit hook refuses every process start and all network during these tests);
approve/reject need the item's check code and are logged as CJ.
"""
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import FakeSecretBackend  # noqa: E402
from engine_support import forbid_network_and_spawn, remove_fixture, temp_home  # noqa: E402
from team_support import AREA, CATEGORY, fixture_data, load_team_registry, team_config, team_registry  # noqa: E402
from jarvis_engine import actionlog, approval_queue as aq, cli, config, db, keystore, team  # noqa: E402
from jarvis_services.prospecting import finder, sample, sources  # noqa: E402


class Cli(unittest.TestCase):
    def setUp(self):
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.folder = tempfile.mkdtemp(prefix="jx-cli5-")
        self.addCleanup(remove_fixture, self.folder)
        d = team_config(ai_step=False)
        self.cfg = config.load(d)
        self.reg = load_team_registry(team_registry(self.folder, d)[0], self.cfg)
        self.store = db.Store(self.home, self.base, self.vols)
        with self.store.connect() as conn:
            log = actionlog.ActionLog(conn, team.MEMBERS)
            finder.run_search(conn, AREA, CATEGORY, sources.FixtureSource(data=fixture_data()), self.cfg.prospecting,
                              year=2026)
            files = sample.SampleFiles(self.home, self.base, self.vols)
            self.items = [sample.build(conn, log, team.MAKER, pid, files, sample.PlaceholderRenderer(),
                                       self.cfg.prospecting)["item"] for pid in (1, 2, 3)]
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)

    def cli(self, *argv, reg=None):
        out = io.StringIO()
        code = cli.main(list(argv), environ={"JARVIS_HOME": self.home}, allowed_base=self.base, resolver=self.vols,
                        reg=reg or self.reg, cfg=self.cfg, out=out, require_release=False,
                        secrets=keystore.AlertSecrets(FakeSecretBackend()), task_query=lambda: "not installed")
        return code, out.getvalue()

    def code_of(self, item):
        with self.store.connect() as conn:
            return aq.review_code(aq.get(conn, item)["payload_sha256"])

    def rows(self):
        with self.store.connect() as conn:
            return [(r["kind"], r["node"], r["actor"], r["code"]) for r in actionlog.rows(conn, limit=1000)]


class Team(Cli):
    def test_status_then_enable_and_disable_only_write_the_setting(self):
        code, text = self.cli("team", "status")
        self.assertEqual(code, 0, text)
        self.assertIn("Website prospecting team: off (switch it on with: team enable).", text)
        self.assertIn("Sites checked: 4, weak: 3, not answering: 1.", text)
        self.assertIn("Approval queue: 3 waiting for your review", text)
        code, text = self.cli("team", "enable")
        self.assertEqual(code, 0, text)
        self.assertIn("Nothing is ever sent to anyone", text)
        with self.store.connect() as conn:
            self.assertTrue(team.enabled(conn))
        self.assertIn("Website prospecting team: on.", self.cli("team", "status")[1])
        self.assertEqual(self.cli("team", "disable")[0], 0)
        with self.store.connect() as conn:
            self.assertFalse(team.enabled(conn))
        settings = [r for r in self.rows() if r[0] == "setting"]
        self.assertEqual(settings, [("setting", team.MANAGER, "cj_cli", "team_enabled"),
                                    ("setting", team.MANAGER, "cj_cli", "team_disabled")])
        self.assertEqual([r for r in self.rows() if r[0] in ("start", "stop")], [], "the command starts nothing")

    def test_refused_without_the_team_in_the_registry(self):
        from jarvis_engine import core, registry
        shipped_like = registry.load(agents=tuple(self.cfg.agents), job_functions=tuple(core.JOB_FUNCTIONS))
        self.assertIn(team.MANAGER, shipped_like.entries, "the shipped registry has the team")
        empty = self.reg.__class__(**dict(self.reg.__dict__, entries={}))
        code, text = self.cli("team", "enable", reg=empty)
        self.assertEqual(code, 2)
        self.assertIn("not in this release's registry", text)
        with self.assertRaises(SystemExit):
            self.cli("team", "send-all")


class Approvals(Cli):
    def test_list_shows_why_the_draft_and_the_check_code(self):
        code, text = self.cli("approvals", "list")
        self.assertEqual(code, 0, text)
        self.assertIn("Approval queue: 3 waiting for your review (3 in all).", text)
        self.assertIn("#%d  waiting for you  Rosa's Bakery  (http://rosas-bakery.example/)" % self.items[0], text)
        self.assertIn("check code %s, decide by" % self.code_of(self.items[0]), text)
        self.assertIn("    - The page took 4.2 seconds to load in Jarvis's check.", text)
        self.assertIn("    draft: A free website concept for Rosa's Bakery", text)
        self.assertNotIn(aq.ADDRESS_PLACEHOLDER, text)
        self.assertIn(aq.ADDRESS_PLACEHOLDER, self.cli("approvals", "list", "--full")[1])

    def test_approve_and_reject_with_the_check_code_are_logged_as_cj_and_final(self):
        a, b = self.items[:2]
        code, text = self.cli("approvals", "approve", "--id", str(a), "--code", self.code_of(a))
        self.assertEqual(code, 0, text)
        self.assertIn("Nothing was sent", text)
        self.assertEqual(self.cli("approvals", "reject", "--id", str(b), "--code", self.code_of(b))[0], 0)
        self.assertIn(("approval", team.MAKER, "cj_cli", "approved"), self.rows())
        self.assertIn(("approval", team.MAKER, "cj_cli", "rejected"), self.rows())
        code, text = self.cli("approvals", "approve", "--id", str(a), "--code", self.code_of(a))
        self.assertEqual((code, text.strip()), (2, "Refused: that item was already decided."))
        code, text = self.cli("approvals", "list", "--all")
        self.assertIn("#%d  approved" % a, text)
        self.assertIn("#%d  rejected" % b, text)

    def test_a_wrong_or_missing_code_is_refused(self):
        c = self.items[2]
        for args, want in ((["--id", str(c), "--code", "000000000000"], "that check code is not this item's"),
                           (["--id", str(c)], "give the item with --id"),
                           (["--id", "999", "--code", "000000000000"], "there is no item with that number")):
            with self.subTest(args=args):
                code, text = self.cli("approvals", "approve", *args)
                self.assertEqual(code, 2, text)
                self.assertIn(want, text)
        with self.store.connect() as conn:
            self.assertEqual(aq.get(conn, c)["state"], "ready_for_review")


if __name__ == "__main__":
    unittest.main()
