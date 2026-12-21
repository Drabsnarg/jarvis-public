"""v1.1.42 (D169) migration 53: trusted_hold (held trusted-list sends) and chat_message.origin."""
import sqlite3
import unittest
from engine_support import temp_home
from jarvis_engine import db


class Migration53(unittest.TestCase):
    def setUp(self):
        f = temp_home(); self.base, self.home, self.vols = f.__enter__(); self.addCleanup(f.__exit__, None, None, None)
        self.conn = db.Store(self.home, self.base, self.vols).open(); self.addCleanup(self.conn.close)

    def hold(self):
        cur = self.conn.execute("INSERT INTO trusted_hold (created, release_at, agent, account, to_addr, subject, body) VALUES "
                                "('2026-12-14T00:00:00Z', 2000000000.0, 'a', 'me@example.invalid', 'x@example.invalid', 's', 'b')")
        return cur.lastrowid

    def test_version(self):
        self.assertEqual(db.SCHEMA_VERSION, 53)

    def test_held_row_is_fixed_and_kept(self):
        i = self.hold()
        for sql in ("UPDATE trusted_hold SET to_addr='y@example.invalid' WHERE id=?", "UPDATE trusted_hold SET body='z' WHERE id=?",
                    "UPDATE trusted_hold SET release_at=99 WHERE id=?", "DELETE FROM trusted_hold WHERE id=?"):
            with self.subTest(sql=sql), self.assertRaises(sqlite3.DatabaseError):
                self.conn.execute(sql, (i,))

    def test_state_moves(self):
        ok = [("held", "sending"), ("sending", "sent")]
        i = self.hold()
        for _old, new in ok:
            self.conn.execute("UPDATE trusted_hold SET state=? WHERE id=?", (new, i))
        for bad in ("held", "sending", "undone", "refused", "uncertain"):
            with self.subTest(bad=bad), self.assertRaises(sqlite3.DatabaseError):
                self.conn.execute("UPDATE trusted_hold SET state=? WHERE id=?", (bad, i))
        j = self.hold()
        self.conn.execute("UPDATE trusted_hold SET state='undone' WHERE id=?", (j,))
        with self.assertRaises(sqlite3.DatabaseError):
            self.conn.execute("UPDATE trusted_hold SET state='sending' WHERE id=?", (j,))
        k = self.hold()
        self.conn.execute("UPDATE trusted_hold SET state='sending' WHERE id=?", (k,))
        self.conn.execute("UPDATE trusted_hold SET state='uncertain' WHERE id=?", (k,))
        with self.assertRaises(sqlite3.DatabaseError):
            self.conn.execute("UPDATE trusted_hold SET state='sending' WHERE id=?", (k,))

    def test_chat_origin_values(self):
        for origin in (None, "pc", "phone", "phone_verified"):
            self.conn.execute("INSERT INTO chat_message (ts, role, text, origin) VALUES ('t', 'user', 'x', ?)", (origin,))
        with self.assertRaises(sqlite3.DatabaseError):
            self.conn.execute("INSERT INTO chat_message (ts, role, text, origin) VALUES ('t', 'user', 'x', 'agent')")


    def test_insert_starts_held_and_account_is_fixed(self):
        with self.assertRaises(sqlite3.DatabaseError):
            self.conn.execute("INSERT INTO trusted_hold (created, release_at, agent, account, to_addr, subject, body, state) "
                              "VALUES ('t', 2000000000.0, 'a', 'me@example.invalid', 'x@example.invalid', 's', 'b', 'sent')")
        i = self.hold()
        with self.assertRaises(sqlite3.DatabaseError):
            self.conn.execute("UPDATE trusted_hold SET account='other@example.invalid' WHERE id=?", (i,))

    def test_body_blanked_only_when_final(self):
        i = self.hold()
        with self.assertRaises(sqlite3.DatabaseError):
            self.conn.execute("UPDATE trusted_hold SET body='' WHERE id=?", (i,))
        self.conn.execute("UPDATE trusted_hold SET state='undone' WHERE id=?", (i,))
        self.conn.execute("UPDATE trusted_hold SET body='' WHERE id=?", (i,))
        with self.assertRaises(sqlite3.DatabaseError):
            self.conn.execute("UPDATE trusted_hold SET body='x' WHERE id=?", (i,))

    def test_origin_never_changes(self):
        cur = self.conn.execute("INSERT INTO chat_message (ts, role, text, origin) VALUES ('t', 'user', 'x', 'phone')")
        with self.assertRaises(sqlite3.DatabaseError):
            self.conn.execute("UPDATE chat_message SET origin='pc' WHERE id=?", (cur.lastrowid,))
        self.conn.execute("UPDATE chat_message SET text='y' WHERE id=?", (cur.lastrowid,))

    def test_insert_checks_time_and_addresses(self):
        cols = "INSERT INTO trusted_hold (created, release_at, agent, account, to_addr, subject, body) VALUES (?, ?, 'a', ?, ?, 's', 'b')"
        for rel, acct, to in ((0.0, "me@example.invalid", "x@example.invalid"),
                              (2e9, "", "x@example.invalid"),
                              (2e9, "me@example.invalid", ""),
                              (2e9, "me@example.invalid", "X <x@example.invalid>"),
                              (2e9, "me@example.invalid", "x@example.invalid,y@example.invalid"),
                              (2e9, "a, b@example.invalid", "x@example.invalid")):
            with self.assertRaises(sqlite3.DatabaseError, msg=(rel, acct, to)):
                self.conn.execute(cols, ("t", rel, acct, to))

    def test_gmail_id_only_on_move_to_sent_and_id_fixed(self):
        i = self.hold()
        with self.assertRaises(sqlite3.DatabaseError):
            self.conn.execute("UPDATE trusted_hold SET id=999 WHERE id=?", (i,))
        with self.assertRaises(sqlite3.DatabaseError):
            self.conn.execute("UPDATE trusted_hold SET gmail_id='g' WHERE id=?", (i,))
        self.conn.execute("UPDATE trusted_hold SET state='sending' WHERE id=?", (i,))
        with self.assertRaises(sqlite3.DatabaseError):
            self.conn.execute("UPDATE trusted_hold SET gmail_id='g' WHERE id=?", (i,))
        self.conn.execute("UPDATE trusted_hold SET state='sent', gmail_id='g' WHERE id=?", (i,))
        with self.assertRaises(sqlite3.DatabaseError):
            self.conn.execute("UPDATE trusted_hold SET gmail_id='h' WHERE id=?", (i,))

    def test_conditional_claim_is_the_only_safe_form(self):
        # plan audit r2 M1: releasers must claim with WHERE state='held'; a second claim gets rowcount 0
        i = self.hold()
        self.assertEqual(self.conn.execute("UPDATE trusted_hold SET state='sending' WHERE id=? AND state='held'", (i,)).rowcount, 1)
        self.assertEqual(self.conn.execute("UPDATE trusted_hold SET state='sending' WHERE id=? AND state='held'", (i,)).rowcount, 0)

    def test_final_row_why_and_time_fixed(self):
        # plan audit r3 L2
        i = self.hold()
        self.conn.execute("UPDATE trusted_hold SET state='refused', why='late', state_ts='t1' WHERE id=?", (i,))
        for sql in ("UPDATE trusted_hold SET why='x' WHERE id=?", "UPDATE trusted_hold SET state_ts='t2' WHERE id=?"):
            with self.assertRaises(sqlite3.DatabaseError):
                self.conn.execute(sql, (i,))

    def test_insert_needs_agent_and_integer_task(self):
        # plan audit r4 L3
        sql = ("INSERT INTO trusted_hold (created, release_at, agent, task_id, account, to_addr, subject, body) "
               "VALUES ('t', 2000000000.0, ?, ?, 'me@example.invalid', 'x@example.invalid', 's', 'b')")
        for agent, task in (("", None), ("a", "junk"), ("a", 1.5)):
            with self.assertRaises(sqlite3.DatabaseError, msg=(agent, task)):
                self.conn.execute(sql, (agent, task))
        self.conn.execute(sql, ("a", 7))

if __name__ == "__main__":
    unittest.main()
