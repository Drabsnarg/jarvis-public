"""Step 4 component 11: the setup scripts CJ runs once (STEP4_DESIGN section 9) and the CLI's
test-alert command. Runs 40_TESTS/test_secrets_scripts.ps1 in Windows PowerShell 5.1 and
PowerShell 7 (recorder writer, no Credential Manager write); test-alert with fake channels."""
import io
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import fake_channels  # noqa: E402
from deploy_support import REPO  # noqa: E402
from engine_support import config_dict, forbid_network_and_spawn  # noqa: E402
from test_deploy_ps import shells  # noqa: E402
from jarvis_engine import cli, config  # noqa: E402

MARKER = "pw-MARKER-never-printed-7Q2"


class SecretsScripts(unittest.TestCase):
    def test_in_both_shells(self):
        found = shells()
        if not found:
            self.skipTest("no PowerShell")
        for shell in found:
            with self.subTest(shell=os.path.basename(shell)):
                cp = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                                     str(REPO / "40_TESTS" / "test_secrets_scripts.ps1"), "-Marker", MARKER],
                                    capture_output=True, text=True, timeout=300)
                print("\n  %s: %s" % (os.path.basename(shell), cp.stdout.strip().splitlines()[-1] if cp.stdout else ""))
                self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
                self.assertIn("RESULT: PASS", cp.stdout)
                self.assertNotIn(MARKER, cp.stdout + cp.stderr)

    def test_the_scripts_are_ascii_and_never_echo(self):
        for name in ("jarvis-secrets-lib.ps1", "set-alert-secrets.ps1", "send-test-alert.ps1"):
            self.assertTrue((REPO / "30_SCRIPTS" / name).read_bytes().isascii(), name)
        main = (REPO / "30_SCRIPTS" / "set-alert-secrets.ps1").read_text(encoding="ascii")
        self.assertIn("Read-Host -AsSecureString", main)
        self.assertNotIn("ConvertFrom-SecureString", main + (REPO / "30_SCRIPTS" / "jarvis-secrets-lib.ps1").read_text())
        self.assertNotIn("PtrToStringAuto", main)

    def test_no_topic_is_made_up_or_shown(self):
        """Audit S4-07 / D30 #2: CJ makes and subscribes to the topic first; the scripts never
        generate one and print status only (the main script only calls the tested setup function)."""
        lib = (REPO / "30_SCRIPTS" / "jarvis-secrets-lib.ps1").read_text(encoding="ascii")
        main = (REPO / "30_SCRIPTS" / "set-alert-secrets.ps1").read_text(encoding="ascii")
        for text in (lib, main):
            self.assertNotIn("New-NtfyTopic", text)
            self.assertNotIn("RandomNumberGenerator", text)
            self.assertNotIn("new topic", text)
        self.assertIn("Invoke-AlertSecretsSetup -Names", main)
        self.assertEqual([l for l in main.splitlines() if "Write-Host" in l and "STOP:" not in l], [])


class TestAlertCommand(unittest.TestCase):
    def run_cmd(self, ch):
        out = io.StringIO()
        with forbid_network_and_spawn():
            code = cli.main(["test-alert"], environ={}, cfg=config.load(config_dict()), channels=ch, out=out)
        return code, out.getvalue()

    def test_sends_one_of_each_and_needs_no_data_folder(self):
        ch = fake_channels()
        code, text = self.run_cmd(ch)
        self.assertEqual(code, 0, text)
        self.assertEqual((len(ch.email.sent), len(ch.push.sent), ch.heartbeat.pings), (1, 1, ["TEST"]))
        self.assertTrue(ch.email.sent[0]["subject"].startswith("[Jarvis TEST] Test alert from Jarvis"))
        self.assertIsNone(ch.email.sent[0]["to"])
        self.assertIn("This is a test you asked for", ch.email.sent[0]["body"])
        self.assertIn("all three sent", text)

    def test_reports_each_failure(self):
        ch = fake_channels()
        ch.email.answer, ch.heartbeat.answer = "auth_error", "no_secret"
        code, text = self.run_cmd(ch)
        self.assertEqual(code, 1)
        self.assertIn("email:    auth_error", text)
        self.assertIn("heartbeat: no_secret", text)
        self.assertIn("push:     sent", text)


if __name__ == "__main__":
    unittest.main()
