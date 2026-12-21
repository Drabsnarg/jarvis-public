"""D30 (PowerShell side): runs 40_TESTS/test_backup_scripts.ps1 in Windows PowerShell 5.1 and
PowerShell 7: the cipher's known-answer vectors, the file format (round trip, wrong key, changed
byte), the backup key setup (made fresh, never replaced silently) and the restore flow on a
disposable stand-in for C:\\Jarvis with one deployed fixture release: a changed file and a wrong key
are refused before anything changes; the right key restores (R3: the old set moved aside), Jarvis
is started and reports in, the plain work files are deleted; a redirected root is refused.

The backup file is made by the real Python side (run_backup's pieces + the pinned tool through the
fixed launcher) with a TEST key; the PowerShell side opens it (cross-language)."""
import base64
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deploy_support import REPO, FixtureRepo, jarvis_release as jr, remove_root, temp_root  # noqa: E402
from engine_support import remove_fixture  # noqa: E402
from test_backup import CRYPT, KEY, OTHER  # noqa: E402
from test_deploy_ps import FAKE_ENGINE, shells  # noqa: E402
from test_engine_dataroot import junction  # noqa: E402

PS_TEST = REPO / "40_TESTS" / "test_backup_scripts.ps1"
TOOL = REPO / "30_SCRIPTS" / "jarvis_release.py"


def live_db(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE schema_version (version INTEGER NOT NULL)")
    c.execute("CREATE TABLE action_log (id INTEGER PRIMARY KEY, ts TEXT, kind TEXT, detail TEXT)")
    c.execute("INSERT INTO schema_version VALUES (5)")
    c.commit()
    c.close()


def backup_file(folder):
    """A real encrypted backup (the pinned tool) of a schema-4 database, and a tampered copy."""
    db = os.path.join(folder, "jarvis.db")
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE schema_version (version INTEGER NOT NULL)")
    c.execute("CREATE TABLE action_log (id INTEGER PRIMARY KEY, ts TEXT, kind TEXT, node TEXT NOT NULL DEFAULT '', "
              "actor TEXT NOT NULL DEFAULT '', code TEXT NOT NULL DEFAULT '', detail TEXT)")  # the columns note-restore writes
    c.execute("INSERT INTO schema_version VALUES (4)")
    c.commit()
    c.close()
    bundle = os.path.join(folder, "bundle.zip")
    with zipfile.ZipFile(bundle, "x") as z:
        z.write(db, "jarvis.db")
        import hashlib
        import json
        z.writestr("BACKUP.json", json.dumps({'format':'jarvis-backup/1','files':{'jarvis.db':hashlib.sha256(Path(db).read_bytes()).hexdigest()}}))
    good = os.path.join(folder, "jarvis-backup-20261021-020000.jvbk")
    CRYPT("encrypt", bundle, good, KEY)
    data = bytearray(Path(good).read_bytes())
    data[len(data) // 2] ^= 0x01
    bad = os.path.join(folder, "tampered.jvbk")
    Path(bad).write_bytes(bytes(data))
    return good, bad


class BackupScripts(unittest.TestCase):
    def test_in_both_shells(self):
        found = shells()
        if not found:
            self.skipTest("no PowerShell")
        for shell in found:
            with self.subTest(shell=os.path.basename(shell)):
                repo = FixtureRepo()
                root, files, jroot = temp_root(), tempfile.mkdtemp(prefix="jx-bk-files-"), temp_root()
                try:
                    repo.audit()
                    repo.tag("v1.0.0")
                    jr.stage(repo.root, "v1.0.0", root)
                    jr.promote(root, "v1.0.0")
                    jr.switch(root, "v1.0.0")
                    live_db(os.path.join(root, "home", "data", "jarvis.db"))
                    fake = os.path.join(root, "fake_engine.py")
                    Path(fake).write_text(FAKE_ENGINE, encoding="utf-8")
                    good, bad = backup_file(files)
                    os.rmdir(jroot)
                    junction(jroot, root)
                    cp = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(PS_TEST),
                                         "-Root", root, "-File", good, "-Tampered", bad, "-KeyB64", KEY, "-OtherB64", OTHER,
                                         "-Python", sys.executable, "-ReleaseTool", str(TOOL), "-FakeEngine", fake,
                                         "-JunctionRoot", jroot], capture_output=True, text=True, timeout=600)
                    print("\n  %s: %s" % (os.path.basename(shell), cp.stdout.strip().splitlines()[-1] if cp.stdout else ""))
                    self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
                    self.assertIn("RESULT: PASS", cp.stdout)
                    for secret in (KEY, OTHER):
                        self.assertNotIn(secret, cp.stdout + cp.stderr)
                finally:
                    if os.path.lexists(jroot):
                        os.rmdir(jroot)  # the junction itself, never its target
                    repo.close()
                    remove_root(root)
                    remove_fixture(files)

    def test_the_scripts_are_ascii_and_only_set_backup_key_shows_a_secret(self):
        names = ("jarvis-backup-lib.ps1", "set-backup-key.ps1", "restore-jarvis.ps1")
        for name in names:
            self.assertTrue((REPO / "30_SCRIPTS" / name).read_bytes().isascii(), name)
        self.assertTrue((REPO / "20_SRC" / "jarvis_engine" / "backup_crypto.ps1").read_bytes().isascii())
        shown = {n: (REPO / "30_SCRIPTS" / n).read_text(encoding="ascii").count("Write-Host $r.RecoveryKey")
                 for n in os.listdir(REPO / "30_SCRIPTS") if n.endswith(".ps1")}
        self.assertEqual({n: c for n, c in shown.items() if c}, {"set-backup-key.ps1": 1}, "the one approved display")
        parse = ("$e = $null; $t = $null; [void][System.Management.Automation.Language.Parser]::ParseFile('%s', [ref]$t, "
                 "[ref]$e); if ($e.Count) { $e | ForEach-Object { $_.Message }; exit 1 } else { 'parsed'; exit 0 }")
        for shell in shells():
            for name in names:  # parsed, never run: their main parts write Credential Manager or stop Jarvis
                cp = subprocess.run([shell, "-NoProfile", "-Command", parse % (REPO / "30_SCRIPTS" / name)],
                                    capture_output=True, text=True, timeout=120)
                self.assertEqual((cp.returncode, cp.stdout.strip()), (0, "parsed"), (shell, name, cp.stdout))
        restore = (REPO / "30_SCRIPTS" / "restore-jarvis.ps1").read_text(encoding="ascii")
        self.assertIn("Read-Host -AsSecureString", restore)
        self.assertIn("-Root 'C:\\Jarvis'", restore)
        self.assertNotIn("-TestRoot", restore)


if __name__ == "__main__":
    unittest.main()
