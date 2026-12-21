"""SQLite contract for the engine store (Phase 0 f.5, D24 Step 2 item 6), on temp data roots only.

FinalFile (audit S2-1): the database file itself and its -wal/-shm/-journal sidecars are guarded,
not just the folders. Links are real (junctions and hard links inside disposable C: temp folders;
file symlinks only where Windows grants the privilege); the AITOOLS volume is always a fake answer
from an injected resolver, never the real T:. A stopping observer replaces sqlite3.connect, so each
refusal is shown to happen BEFORE SQLite is reached."""
import contextlib
import os
import sqlite3
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import AITOOLS_VOL, C_VOL, FakeVolumes, temp_home  # noqa: E402
from jarvis_engine import db  # noqa: E402
from jarvis_engine.dataroot import DataRootRefused  # noqa: E402

SIDECARS = ("-wal", "-shm", "-journal")


class SqliteReached(Exception):
    pass


@contextlib.contextmanager
def stop_at_sqlite():
    """Replace sqlite3.connect with an observer that records the target and stops."""
    seen = []

    def observer(database, *a, **kw):
        seen.append(os.fspath(database))
        raise SqliteReached(database)

    with mock.patch.object(db.sqlite3, "connect", observer):
        yield seen


def junction(link, target):
    cp = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True)
    if cp.returncode != 0:
        raise unittest.SkipTest("could not create a junction: %r" % cp.stderr.decode(errors="replace"))


class FinalFile(unittest.TestCase):
    """S2-1: refuse a redirected final DB file or sidecar before sqlite3.connect is reached."""

    def setUp(self):
        self._home = temp_home()
        self.base, self.home, self.vols = self._home.__enter__()
        self.data = os.path.join(self.home, "data")
        os.makedirs(self.data)
        self.db = os.path.join(self.data, db.DB_NAME)
        self.outside = os.path.join(self.base, "outside")  # a sibling of the data root, still in temp
        os.mkdir(self.outside)
        self.links = []

    def tearDown(self):
        for link in self.links:  # junctions are removed with rmdir, which never touches their target
            if os.path.lexists(link):
                os.rmdir(link)
        self._home.__exit__(None, None, None)

    def junction(self, link, target):
        junction(link, target)
        self.links.append(link)

    def assert_refused_before_sqlite(self, resolver=None, category=None):
        with stop_at_sqlite() as seen:
            with self.assertRaises(DataRootRefused) as cm:
                db.Store(self.home, self.base, resolver or self.vols).open()
        self.assertEqual(seen, [], "sqlite3.connect was reached")
        if category:
            self.assertEqual(cm.exception.category, category, str(cm.exception))
        return cm.exception

    def test_control_a_clean_root_reaches_sqlite(self):
        with stop_at_sqlite() as seen:
            with self.assertRaises(SqliteReached):
                db.Store(self.home, self.base, self.vols).open()
        self.assertEqual(seen, [self.db])  # the observer is wired: refusals below are real

    def test_final_file_junction(self):
        self.junction(self.db, self.outside)
        self.assert_refused_before_sqlite(category="redirected")
        self.assertEqual(os.listdir(self.outside), [])

    def test_final_file_hard_link(self):
        Path(self.outside, "elsewhere.db").write_bytes(b"")
        os.link(os.path.join(self.outside, "elsewhere.db"), self.db)
        self.assert_refused_before_sqlite(category="redirected")

    def test_final_file_symlink(self):
        target = os.path.join(self.outside, "elsewhere.db")
        Path(target).write_bytes(b"")
        try:
            os.symlink(target, self.db)
        except OSError as ex:
            self.skipTest("file symlinks need Developer Mode or elevation here (%s)" % ex.winerror)
        self.assert_refused_before_sqlite(category="redirected")

    def test_final_file_is_a_folder(self):
        os.mkdir(self.db)
        self.assert_refused_before_sqlite(category="not_a_file")

    def test_pre_planted_sidecar_links(self):
        for suffix in SIDECARS:
            with self.subTest(sidecar=suffix, kind="junction"):
                link = self.db + suffix
                self.junction(link, self.outside)
                self.assert_refused_before_sqlite(category="redirected")
                os.rmdir(link)
            with self.subTest(sidecar=suffix, kind="hard link"):
                src = os.path.join(self.outside, "side" + suffix)
                Path(src).write_bytes(b"")
                os.link(src, self.db + suffix)
                self.assert_refused_before_sqlite(category="redirected")
                os.remove(self.db + suffix)
        self.assertEqual(sorted(os.listdir(self.outside)), sorted("side" + s for s in SIDECARS))

    def test_redirect_to_a_fake_aitools_volume(self):
        Path(self.db).write_bytes(b"")
        names = [db.DB_NAME] + [db.DB_NAME + s for s in SIDECARS]
        for name in names:
            path = os.path.join(self.data, name)
            Path(path).touch()

            class OnAitools(FakeVolumes):  # only this entry answers as the AITOOLS volume
                def volume_of(self, p, path=path):
                    return AITOOLS_VOL if os.path.normcase(p) == os.path.normcase(path) else C_VOL

            class ResolvesToT(FakeVolumes):  # the entry's real path is elsewhere (a fake T: path)
                def realpath(self, p, path=path, name=name):
                    if os.path.normcase(p) == os.path.normcase(path):
                        return "T:\\010_AITOOLS\\fake\\" + name
                    return super().realpath(p)

                def volume_of(self, p):
                    return AITOOLS_VOL if p.upper().startswith("T:") else C_VOL

            with self.subTest(name=name, by="volume identity"):
                self.assert_refused_before_sqlite(OnAitools(), category="aitools_volume")
            with self.subTest(name=name, by="real path"):
                self.assert_refused_before_sqlite(ResolvesToT(), category="redirected")
            if name != db.DB_NAME:
                os.remove(path)

    def test_handle_check_after_connect_closes_and_refuses(self):
        """Containment during the open (audit R7-2): the held handle reports its true place for the
        pre-connect check, so sqlite3.connect is really reached and returns one real connection;
        only then does the handle report another place. The open must refuse and that connection
        must be closed."""
        opened = []

        class MovedAfterConnect(FakeVolumes):
            def handle_path(self, fd):
                if opened:  # a real connection exists: from now on the file "moved"
                    return "T:\\010_AITOOLS\\fake\\jarvis.db"
                return super().handle_path(fd)

        real_connect = sqlite3.connect

        def spy(*a, **kw):
            conn = real_connect(*a, **kw)
            opened.append(conn)
            return conn

        with mock.patch.object(db.sqlite3, "connect", spy):
            with self.assertRaises(DataRootRefused) as cm:
                db.Store(self.home, self.base, MovedAfterConnect()).open()
        self.assertEqual(cm.exception.category, "redirected")
        self.assertEqual(len(opened), 1, "sqlite3.connect must be reached exactly once")
        self.assertIsInstance(opened[0], sqlite3.Connection)
        with self.assertRaises(sqlite3.ProgrammingError):
            opened[0].execute("SELECT 1")  # closed by Store.open

    def test_handle_check_control_same_resolver_shape_opens(self):
        """Control for the test above: the same resolver that never reports a move lets the open
        succeed, so the refusal above comes from the post-connect check, not from setup."""
        class Truthful(FakeVolumes):
            def handle_path(self, fd):
                return super().handle_path(fd)

        conn = db.Store(self.home, self.base, Truthful()).open()
        try:
            self.assertEqual(conn.execute("SELECT 1").fetchone(), (1,))
        finally:
            conn.close()

    def test_the_entry_is_pinned_while_sqlite_opens_it(self):
        """While the guard holds the checked file, the name cannot be swapped for another file."""
        seen = []

        def observer(database, *a, **kw):
            for op in (lambda: os.rename(database, database + ".moved"), lambda: os.remove(database)):
                try:
                    op()
                    seen.append("swapped")
                except OSError:
                    seen.append("blocked")
            raise SqliteReached(database)

        with mock.patch.object(db.sqlite3, "connect", observer):
            with self.assertRaises(SqliteReached):
                db.Store(self.home, self.base, self.vols).open()
        self.assertEqual(seen, ["blocked", "blocked"])
        self.assertTrue(os.path.isfile(self.db))

    def test_a_normal_open_still_works_with_sidecars_present(self):
        store = db.Store(self.home, self.base, self.vols)
        with store.connect() as holder:
            holder.execute("INSERT INTO engine_state VALUES ('k', 'v', 't')")
            self.assertTrue(os.path.exists(self.db + "-wal"))
            with store.connect() as second:  # a second open sees regular sidecars and passes
                self.assertEqual(second.execute("SELECT value FROM engine_state").fetchone(), ("v",))


class Contract(unittest.TestCase):
    def test_research_migration_upgrades_schema_41_with_existing_grant(self):
        conn = sqlite3.connect(":memory:", isolation_level=None)
        self.addCleanup(conn.close)
        # v1.1.20 s3 (F1 schema 43, send cards 44): slice off 42-44 to start from 41; the upgrade reaches the current version
        with mock.patch.object(db, "MIGRATIONS", [m for m in db.MIGRATIONS if m[0] <= 41]):
            db.migrate(conn)
        conn.execute("INSERT INTO agent_grant(agent,tool,scope,per_hour,per_day,given_by,given_ts) "
                     "VALUES('reader','fetch_public_url','{}',1,1,'cj_gui','2026-11-11')")
        self.assertEqual(db.migrate(conn), db.SCHEMA_VERSION)
        self.assertEqual(db.SCHEMA_VERSION, 53)  # v1.1.42 (D169): 53 trusted_hold + chat_message.origin; D156: 52 chat_task (chat-started task link + its one report); v1.1.38: 51 F2 memory facts; v1.1.20 s3: 43 task record (F1), 44 send cards, 45 F2, 46 memory state; v1.1.28: 47 queue wait; v1.1.35: 48 route reason; v1.1.36: 49 auto-send journal; v1.1.37: 50 MCP
        self.assertEqual(conn.execute("SELECT tool FROM agent_grant").fetchone()[0], "fetch_public_url")
        conn.execute("INSERT INTO agent_grant(agent,tool,scope,per_hour,per_day,given_by,given_ts) "
                     "VALUES('reader','web_search','{}',1,1,'cj_gui','2026-11-12')")
        self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_wal_full_integrity_and_schema(self):
        with temp_home() as (base, home, vols):
            store = db.Store(home, base, vols)
            with store.connect() as c:
                self.assertEqual(c.execute("PRAGMA journal_mode").fetchone()[0], "wal")
                self.assertEqual(c.execute("PRAGMA synchronous").fetchone()[0], 2)  # FULL
                self.assertEqual(c.execute("SELECT MAX(version) FROM schema_version").fetchone()[0], db.SCHEMA_VERSION)
                tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                self.assertLessEqual({"call_log", "engine_state", "schema_version"}, tables)
            self.assertEqual(store.path, os.path.join(home, "data", "jarvis.db"))
            with store.connect() as c:  # a second open does not migrate twice
                self.assertEqual(c.execute("SELECT COUNT(*) FROM schema_version").fetchone()[0], len(db.MIGRATIONS))

    def _fresh_db_locked_by_another_opener(self, home):
        """A brand-new jarvis.db whose first opener is still inside its first write (the CLI flake:
        the core and the CLI opening a fresh data root at the same instant)."""
        data = Path(home, "data")
        data.mkdir(parents=True)
        other = sqlite3.connect(str(data / db.DB_NAME), isolation_level=None, check_same_thread=False)
        other.execute("BEGIN IMMEDIATE")
        other.execute("CREATE TABLE first_writer (i)")
        return other

    def test_a_fresh_database_another_opener_holds_still_opens_in_wal(self):
        """Root cause of the CLI flake: the WAL switch fails at once with 'database is locked' (it
        never waits on the busy timeout); the store now retries it for a bounded time."""
        import threading
        with temp_home() as (base, home, vols):
            other = self._fresh_db_locked_by_another_opener(home)
            threading.Timer(0.5, lambda: (other.execute("COMMIT"), other.close())).start()
            with db.Store(home, base, vols).connect() as conn:
                self.assertEqual(conn.execute("PRAGMA journal_mode").fetchone()[0], "wal")

    def test_the_wal_retry_is_bounded(self):
        with temp_home() as (base, home, vols), mock.patch.object(db, "WAL_SWITCH_WAIT_S", 0.3):
            other = self._fresh_db_locked_by_another_opener(home)
            try:
                with self.assertRaises(db.DbRefused):
                    db.Store(home, base, vols).open()
            finally:
                other.execute("COMMIT")
                other.close()

    def test_connections_are_closed(self):
        with temp_home() as (base, home, vols):
            store = db.Store(home, base, vols)
            with store.connect() as c:
                pass
            with self.assertRaises(sqlite3.ProgrammingError):
                c.execute("SELECT 1")

    def test_outcome_and_class_are_checked_by_the_schema(self):
        with temp_home() as (base, home, vols):
            with db.Store(home, base, vols).connect() as c:
                row = ("c", 0, "t", "d", "a", "", "l", "public", "p", "m.f", "nope")
                with self.assertRaises(sqlite3.IntegrityError):
                    c.execute("INSERT INTO call_log (call_id, attempt_no, ts_start, day, agent, ancestors, lane, "
                              "data_class, purpose, caller, outcome) VALUES (?,?,?,?,?,?,?,?,?,?,?)", row)
                with self.assertRaises(sqlite3.IntegrityError):
                    c.execute("INSERT INTO call_log (call_id, attempt_no, ts_start, day, agent, ancestors, lane, "
                              "data_class, purpose, caller, outcome) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                              row[:7] + ("secret",) + row[8:10] + ("ok",))

    def test_newer_database_is_refused(self):
        with temp_home() as (base, home, vols):
            store = db.Store(home, base, vols)
            with store.connect() as c:
                c.execute("INSERT INTO schema_version VALUES (?, 'later')", (db.SCHEMA_VERSION + 1,))
            with self.assertRaisesRegex(db.DbRefused, "newer"):
                store.open()

    def test_not_a_database_or_corrupt_is_refused(self):
        with temp_home() as (base, home, vols):
            os.makedirs(os.path.join(home, "data"))
            Path(home, "data", "jarvis.db").write_bytes(b"this is not a database" * 100)
            with self.assertRaises(db.DbRefused):
                db.Store(home, base, vols).open()
        with temp_home() as (base, home, vols):
            store = db.Store(home, base, vols)
            with store.connect() as c:
                c.execute("CREATE TABLE filler (x TEXT)")
                c.executemany("INSERT INTO filler VALUES (?)", [("x" * 500,) for _ in range(400)])
                c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            raw = bytearray(Path(store.path).read_bytes())
            page = 4096
            for i in range(3 * page, min(len(raw), 6 * page)):
                raw[i] = 0xFF  # scribble over pages in the middle of the file
            Path(store.path).write_bytes(bytes(raw))
            with self.assertRaises(db.DbRefused):
                store.open()

    def test_guard_runs_before_anything_is_created(self):
        with temp_home() as (base, home, vols):
            with self.assertRaises(DataRootRefused):
                db.Store(home, base, FakeVolumes(volume_fn=lambda p: AITOOLS_VOL)).open()
            self.assertFalse(os.path.exists(home))
            with self.assertRaises(DataRootRefused):
                db.Store("", base, vols).open()
            with self.assertRaises(DataRootRefused):
                db.Store(r"T:\010_AITOOLS\JARVIS-ENGINE\x", base, vols).open()  # outside the base: nothing touched


if __name__ == "__main__":
    unittest.main()
