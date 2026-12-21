"""Step 5, part 2: the approval queue (STEP5_DESIGN section 4; D24 Step 5 items 3 and 4).

Real guarded DB on a disposable data root. Covers: the migration (old rows kept, the new history
append-only, the DB's own final-state and CJ-only triggers), the states and moves, the CAN-SPAM
check, the binding of an approval to the exact payload and files, expiry, replay, "no phone link
fails closed", every change in the history and the action log, and that approving starts nothing:
no network, no process, no sending code in the queue.
"""
import ast
import datetime as dt
import os
import sqlite3
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import forbid_network_and_spawn, temp_home  # noqa: E402
from team_support import good_draft, sample_payload  # noqa: E402
from jarvis_engine import actionlog, approval_queue as aq, db  # noqa: E402

SRC = Path(__file__).resolve().parents[1] / "20_SRC"
NODE = "sample-maker"
T0 = dt.datetime(2026, 10, 21, 12, 0, tzinfo=dt.timezone.utc).timestamp()
DAY = 86400
REAL = object()  # "the review code CJ was shown"


class QueueCase(unittest.TestCase):
    def setUp(self):
        self._h = temp_home()
        self.base, self.home, self.vols = self._h.__enter__()
        self.addCleanup(self._h.__exit__, None, None, None)
        self.conn = db.Store(self.home, self.base, self.vols).open()
        self.addCleanup(self.conn.close)
        self.log = actionlog.ActionLog(self.conn, [NODE])

    def files_check(self, payload):
        return aq.files_ok(self.home, self.base, self.vols, payload)

    def submit(self, n=1, ready=True, payload=None, now=T0):
        payload = payload or sample_payload(self.home, self.base, self.vols, n)
        return aq.submit(self.conn, self.log, NODE, n, payload["business"]["website"], payload, ready, now=now)

    def rows(self, kind="approval"):
        return [(r["actor"], r["code"]) for r in actionlog.rows(self.conn, limit=1000) if r["kind"] == kind]

    def decide(self, item_id, decision, code=REAL, actor="cj_cli", now=T0 + 60):
        code = code if code is not REAL else aq.review_code(aq.get(self.conn, item_id)["payload_sha256"])
        return aq.decide(self.conn, self.log, item_id, decision, code, actor, now=now, files_check=self.files_check)


class Migration(unittest.TestCase):
    def test_v5_rows_survive_and_the_new_tables_keep_their_rules(self):
        c = sqlite3.connect(":memory:", isolation_level=None)
        c.execute("PRAGMA recursive_triggers=ON")
        with mock.patch.object(db, "MIGRATIONS", db.MIGRATIONS[:5]), mock.patch.object(db, "SCHEMA_VERSION", 5):
            db.migrate(c)
        c.execute("INSERT INTO action_log (id, ts, kind, node, actor, code) VALUES (3, 't1', 'deliver', 'svc', 'alerts', 'a')")
        before = c.execute("SELECT * FROM action_log ORDER BY id").fetchall()
        with mock.patch.object(db, "MIGRATIONS", db.MIGRATIONS[:6]), mock.patch.object(db, "SCHEMA_VERSION", 6):
            self.assertEqual(db.migrate(c), 6)
        self.assertEqual(c.execute("SELECT * FROM action_log ORDER BY id").fetchall(), before)
        c.execute("INSERT INTO action_log (ts, kind, node, actor, code) VALUES ('t', 'approval', 'svc', 'cj_cli', 'approved')")
        c.execute("INSERT INTO approval_history (ts, item_id, from_state, to_state, actor) VALUES ('t', 1, 'new', 'held', 'core')")
        for sql in ("UPDATE action_log SET code = 'x'", "DELETE FROM action_log",
                    "INSERT OR REPLACE INTO action_log (id, ts, kind, node, actor) VALUES (3, 't', 'start', 'svc', 'core')",
                    "UPDATE approval_history SET actor = 'cj_cli'", "DELETE FROM approval_history",
                    "INSERT OR REPLACE INTO approval_history (id, ts, item_id, from_state, to_state, actor) "
                    "VALUES (1, 't', 1, 'x', 'approved', 'cj_cli')",
                    "INSERT INTO approval_item (ts, node, action, destination, payload, payload_sha256, state, updated_ts) "
                    "VALUES ('t', 'n', 'outreach_draft', 'd', '{}', 'x', 'approved', 't')",
                    "INSERT INTO approval_item (ts, node, action, destination, payload, payload_sha256, state, updated_ts) "
                    "VALUES ('t', 'n', 'send_email', 'd', '{}', 'x', 'new', 't')"):
            with self.subTest(sql=sql), self.assertRaises(sqlite3.DatabaseError):
                c.execute(sql)
        c.execute("INSERT INTO approval_item (ts, node, action, destination, payload, payload_sha256, state, updated_ts) "
                  "VALUES ('t', 'n', 'outreach_draft', 'd', '{}', 'x', 'new', 't')")
        c.execute("UPDATE approval_item SET state = 'ready_for_review'")
        with self.assertRaisesRegex(sqlite3.DatabaseError, "only CJ"):
            c.execute("UPDATE approval_item SET state = 'approved', decided_by = 'service'")
        with self.assertRaisesRegex(sqlite3.DatabaseError, "only CJ"):
            c.execute("UPDATE approval_item SET state = 'approved'")
        c.execute("UPDATE approval_item SET state = 'approved', decided_by = 'cj_gui'")
        with self.assertRaisesRegex(sqlite3.DatabaseError, "final"):
            c.execute("UPDATE approval_item SET state = 'ready_for_review'")
        c.close()


class States(QueueCase):
    def test_a_complete_item_goes_to_review_with_an_expiry_and_every_move_is_recorded(self):
        item, state = self.submit()
        self.assertEqual(state, "ready_for_review")
        it = aq.get(self.conn, item)
        self.assertEqual((it["ready_ts"], it["expires_ts"]), (aq._iso(T0), aq._iso(T0 + 7 * DAY)))
        self.assertEqual(it["payload_sha256"], aq.payload_hash("outreach_draft", it["destination"], it["payload"]))
        self.assertEqual([(h["from_state"], h["to_state"], h["actor"]) for h in aq.history(self.conn, item)],
                         [("", "new", "service"), ("new", "ready_for_review", "service")])
        self.assertEqual(self.rows(), [("service", "new"), ("service", "ready_for_review")])
        self.assertEqual(aq.counts(self.conn)["ready_for_review"], 1)

    def test_waiting_for_ai_then_ready_after_another_try(self):
        item, state = self.submit(ready=False)
        self.assertEqual(state, "waiting_for_ai")
        self.assertIsNone(aq.get(self.conn, item)["expires_ts"], "nothing to review yet, so nothing expires")
        p2 = sample_payload(self.home, self.base, self.vols, 1)
        p2["draft"]["body"] += "\nP.S. with the AI's intro."
        self.assertEqual(aq.resubmit(self.conn, self.log, item, p2, ready=False, now=T0 + 10), "waiting_for_ai")
        self.assertEqual(aq.resubmit(self.conn, self.log, item, p2, ready=True, now=T0 + 20), "ready_for_review")
        it = aq.get(self.conn, item)
        self.assertEqual((it["ai_tries"], it["payload"]), (2, p2))
        self.assertEqual(it["payload_sha256"], aq.payload_hash("outreach_draft", it["destination"], p2))
        with self.assertRaises(aq.QueueRefused) as cm:
            aq.resubmit(self.conn, self.log, item, p2, ready=True)
        self.assertEqual(cm.exception.code, "not_waiting")
        self.assertIn(("service", "refused_not_waiting"), self.rows())

    def test_a_draft_without_the_can_spam_parts_is_held_never_reviewed(self):
        cases = {"no_concept_notice": aq.CONCEPT_MARK, "no_address_placeholder": aq.ADDRESS_PLACEHOLDER,
                 "no_opt_out_placeholder": aq.OPT_OUT_PLACEHOLDER, "no_sender_placeholder": aq.SENDER_PLACEHOLDER}
        for n, (code, part) in enumerate(cases.items(), start=1):
            with self.subTest(code=code):
                p = sample_payload(self.home, self.base, self.vols, n)
                p["draft"]["body"] = p["draft"]["body"].replace(part, "")
                item, state = self.submit(n, payload=p)
                self.assertEqual((state, aq.get(self.conn, item)["hold_reason"]), ("held", code))
        p = sample_payload(self.home, self.base, self.vols, 9)
        p["draft"]["subject"] = "Urgent: your account"
        self.assertEqual(self.submit(9, payload=p)[1], "held")
        self.assertEqual(aq.pitch_problems(good_draft()), [])
        self.assertEqual(aq.pitch_problems(None), ["no_draft"])

    def test_one_item_per_business(self):
        self.submit(1)
        with self.assertRaises(aq.QueueRefused) as cm:
            self.submit(1)
        self.assertEqual(cm.exception.code, "duplicate")
        self.assertIn(("service", "refused_duplicate"), self.rows())
        self.assertEqual(sum(aq.counts(self.conn).values()), 1)

    def test_the_team_cannot_make_cj_moves_and_cj_cannot_make_team_moves(self):
        p = sample_payload(self.home, self.base, self.vols, 1)
        for fn in (lambda: aq.submit(self.conn, self.log, NODE, 1, "d", p, True, actor="cj_cli"),):
            with self.assertRaises(aq.QueueRefused):
                fn()
        item, _ = self.submit(2)
        for actor in ("service", "core", "supervisor", "scheduler", "alerts", "cj_phone"):
            with self.subTest(actor=actor), self.assertRaises(aq.QueueRefused) as cm:
                self.decide(item, "approve", actor=actor)
            self.assertEqual(cm.exception.code, "not_cj")
        self.assertEqual(aq.get(self.conn, item)["state"], "ready_for_review")


class Binding(QueueCase):
    """D24 Step 5 item 3: bound to the exact action, payload and destination; expires; no replay;
    a lost phone link fails closed."""

    def test_approve_once_then_every_replay_is_refused_and_logged(self):
        item, _ = self.submit()
        self.assertEqual(self.decide(item, "approve"), "approved")
        it = aq.get(self.conn, item)
        self.assertEqual((it["state"], it["decided_by"], it["decided_ts"]), ("approved", "cj_cli", aq._iso(T0 + 60)))
        for decision in ("approve", "reject"):
            with self.subTest(decision=decision), self.assertRaises(aq.QueueRefused) as cm:
                self.decide(item, decision, actor="cj_gui")
            self.assertEqual(cm.exception.code, "already_decided")
        self.assertEqual(aq.get(self.conn, item)["state"], "approved")
        self.assertEqual([h["to_state"] for h in aq.history(self.conn, item)], ["new", "ready_for_review", "approved"])
        self.assertEqual(self.rows()[-3:], [("cj_cli", "approved"), ("cj_gui", "refused_already_decided"),
                                            ("cj_gui", "refused_already_decided")])

    def test_a_different_code_or_hash_is_refused_and_nothing_changes(self):
        item, _ = self.submit()
        sha = aq.get(self.conn, item)["payload_sha256"]
        for wrong in ("0" * 12, sha[:11], sha[:20], "z" * 64, "", None, sha.upper()[:12] + "0"):
            with self.subTest(code=wrong), self.assertRaises(aq.QueueRefused) as cm:
                self.decide(item, "approve", code=wrong)
            self.assertEqual(cm.exception.code, "changed")
        self.assertEqual(aq.get(self.conn, item)["state"], "ready_for_review")
        self.assertEqual(self.decide(item, "approve", code=sha), "approved", "the whole hash works too (the GUI)")

    def test_the_hash_covers_action_destination_and_payload(self):
        p = {"a": 1}
        h = aq.payload_hash("outreach_draft", "http://x.example", p)
        self.assertNotEqual(h, aq.payload_hash("outreach_draft", "http://y.example", p))
        self.assertNotEqual(h, aq.payload_hash("other", "http://x.example", p))
        self.assertNotEqual(h, aq.payload_hash("outreach_draft", "http://x.example", {"a": 2}))

    def test_a_changed_sample_file_is_not_approved_and_the_item_is_held(self):
        item, _ = self.submit()
        path = os.path.join(self.home, aq.FOLDER, "sample-1.html")
        with open(path, "ab") as f:
            f.write(b"<script>alert(1)</script>")
        with self.assertRaises(aq.QueueRefused) as cm:
            self.decide(item, "approve")
        self.assertEqual(cm.exception.code, "changed")
        it = aq.get(self.conn, item)
        self.assertEqual((it["state"], it["hold_reason"]), ("held", "files_changed"))
        self.assertEqual(self.decide(item, "reject"), "rejected", "CJ may still reject a held item")

    def test_without_a_file_check_nothing_is_approved(self):
        item, _ = self.submit()
        code = aq.review_code(aq.get(self.conn, item)["payload_sha256"])
        with self.assertRaises(aq.QueueRefused) as cm:
            aq.decide(self.conn, self.log, item, "approve", code, "cj_cli", now=T0 + 60)
        self.assertEqual(cm.exception.code, "no_file_check")
        self.assertEqual(aq.get(self.conn, item)["state"], "ready_for_review")

    def test_expired_items_are_held_and_cannot_be_approved(self):
        a, _ = self.submit(1)
        b, _ = self.submit(2, now=T0 + DAY)
        with self.assertRaises(aq.QueueRefused) as cm:
            self.decide(a, "approve", now=T0 + 7 * DAY)  # exactly at expiry
        self.assertEqual(cm.exception.code, "expired")
        self.assertEqual(aq.get(self.conn, a)["state"], "held")
        self.assertEqual(aq.expire(self.conn, self.log, now=T0 + 7 * DAY + 10), 0, "b is a day younger")
        self.assertEqual(aq.expire(self.conn, self.log, now=T0 + 8 * DAY), 1)
        self.assertEqual(aq.get(self.conn, b)["hold_reason"], "expired")
        self.assertEqual(self.decide(b, "reject", now=T0 + 9 * DAY), "rejected")

    def test_with_no_answer_from_cj_nothing_ever_moves_forward(self):
        """A lost phone link (or no answer at all) fails closed: the item never becomes approved by
        itself; it expires to held."""
        item, _ = self.submit()
        for days in (1, 3, 6):
            aq.expire(self.conn, self.log, now=T0 + days * DAY)
            self.assertEqual(aq.get(self.conn, item)["state"], "ready_for_review")
        aq.expire(self.conn, self.log, now=T0 + 30 * DAY)
        self.assertEqual(aq.get(self.conn, item)["state"], "held")
        self.assertNotIn("approved", [h["to_state"] for h in aq.history(self.conn, item)])

    def test_reject_works_and_is_final(self):
        item, _ = self.submit()
        self.assertEqual(self.decide(item, "reject", actor="cj_gui"), "rejected")
        with self.assertRaises(aq.QueueRefused):
            self.decide(item, "approve")
        self.assertEqual(aq.get(self.conn, item)["decided_by"], "cj_gui")


class NothingOutbound(QueueCase):
    """D24 Step 5 item 4: approving reaches no one. There is no sending code, and an approval runs
    under an audit hook that refuses every socket, URL request and process start."""

    def test_approving_starts_nothing_and_sends_nothing(self):
        item, _ = self.submit()
        with forbid_network_and_spawn() as violations:
            self.assertEqual(self.decide(item, "approve"), "approved")
        self.assertEqual(violations, [])

    def test_the_queue_module_has_no_way_to_send(self):
        tree = ast.parse((SRC / "jarvis_engine" / "approval_queue.py").read_text(encoding="utf-8"))
        imported = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                imported |= {a.name.split(".")[0] for a in n.names}
            elif isinstance(n, ast.ImportFrom):
                imported |= {(n.module or "").split(".")[0]} | {a.name for a in n.names}
        self.assertFalse(imported & {"socket", "smtplib", "urllib", "http", "ssl", "subprocess", "channels", "outbound",
                                     "launcher", "email", "webbrowser"}, imported)

    def test_no_service_can_decide_or_speak_as_cj(self):
        """The team's code never calls decide() and never names a CJ actor (only CJ decides)."""
        for path in sorted((SRC / "jarvis_services").rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            tree = ast.parse(text)
            names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | {
                n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
            with self.subTest(path=path.name):
                self.assertNotIn("decide", names)
                self.assertFalse([s.value for s in ast.walk(tree) if isinstance(s, ast.Constant)
                                  and isinstance(s.value, str) and s.value.startswith("cj_")])


class Files(QueueCase):
    def test_only_listed_unchanged_files_are_read(self):
        p = sample_payload(self.home, self.base, self.vols, 4)
        self.assertTrue(aq.files_ok(self.home, self.base, self.vols, p))
        self.assertIsNotNone(aq.read_file(self.home, self.base, self.vols, p, "sample-4.html"))
        for name in ("sample-5.html", "..\\data\\jarvis.db", "sample-4.html\\..\\x", "", None):
            with self.subTest(name=name):
                self.assertIsNone(aq.read_file(self.home, self.base, self.vols, p, name))
        bad = dict(p, sample={"files": [{"name": "../evil.html", "sha256": "0" * 64}]})
        self.assertIn("bad_sample_file", aq.payload_problems(bad))
        self.assertFalse(aq.files_ok(self.home, self.base, self.vols, {"sample": {"files": []}}))


class Hardening(QueueCase):
    """D33 part 1 (70_LOGS/hardening/probe_queue.py): H1 an item whose stored payload or destination no
    longer matches its own hash is never approved; H2 a queue item can never be deleted."""

    def test_h1_a_payload_or_destination_changed_under_the_same_hash_is_held_not_approved(self):
        for n, column, value in ((1, "payload", None), (2, "destination", "http://evil.example/")):
            with self.subTest(column=column):
                item, _ = self.submit(n)
                if value is None:
                    pl = aq.get(self.conn, item)["payload"]
                    pl["draft"]["body"] += " Wire money now."
                    value = aq.canonical(pl).decode()
                self.conn.execute("UPDATE approval_item SET %s = ? WHERE id = ?" % column, (value, item))
                with self.assertRaises(aq.QueueRefused) as cm:
                    self.decide(item, "approve")
                self.assertEqual(cm.exception.code, "changed")
                it = aq.get(self.conn, item)
                self.assertEqual((it["state"], it["hold_reason"]), ("held", "payload_changed"))
                self.assertEqual(self.decide(item, "reject"), "rejected", "rejecting stays possible")

    def test_h2_no_queue_item_can_be_deleted(self):
        a, _ = self.submit(1)
        b, _ = self.submit(2)
        self.decide(a, "approve")
        for item in (a, b):
            with self.subTest(item=item), self.assertRaisesRegex(sqlite3.DatabaseError, "kept"):
                self.conn.execute("DELETE FROM approval_item WHERE id = ?", (item,))
        self.assertEqual(sum(aq.counts(self.conn).values()), 2)


if __name__ == "__main__":
    unittest.main()
