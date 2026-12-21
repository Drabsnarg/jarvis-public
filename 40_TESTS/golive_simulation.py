"""Go-live checklist, simulated (the newest handoff's "GO-LIVE CHECKLIST", gates (a)-(g)). Not a test
module. A PASS here is NOT physical acceptance: the gates are passed only on the deployed PC.

Runs, step by step, the tests that perform each checklist step with fakes and disposable temp
roots, and prints one PASS/FAIL line per step plus what part stays real-world only. Nothing real
is sent, stored, installed or deployed: no Credential Manager write, no scheduled task, no
C:\\Jarvis, C:\\JarvisDev or C:\\JarvisBackup, no network.

    python -B 40_TESTS\\golive_simulation.py > 70_LOGS\\s4_golive_sim.txt
"""
import os
import sys
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

STEPS = [
    ("1 accounts (Gmail app password, ntfy topic, Healthchecks)", [],
     "real-world only: CJ's accounts; nothing to simulate"),
    ("2 set-alert-secrets: status only, topic typed by CJ, never shown",
     ["test_secrets_ps.SecretsScripts"], "the real Credential Manager write"),
    ("3 set-backup-key: 32-byte key stored, recovery key shown once",
     ["test_backup_ps.BackupScripts.test_the_scripts_are_ascii_and_only_set_backup_key_shows_a_secret",
      "test_backup_ps.BackupScripts.test_in_both_shells"], "the real Credential Manager write"),
    ("4 send-test-alert: one email, one push, one heartbeat",
     ["test_secrets_ps.TestAlertCommand"], "real delivery to CJ's inbox, phone and Healthchecks"),
    ("5 tag after READY: qualified tag, audit, test count, moved tag refused",
     ["test_deploy.Qualify"], "the real tag on GitHub"),
    ("6 deploy: guarded, staged, own tests, switch, first deploy started=False",
     ["test_deploy_ps.DeployScripts", "test_deploy_containment", "test_deploy_recovery_ps"], "C:\\Jarvis itself"),
    ("7 install the logon task (definition only, injected Register)",
     ["test_task_ps.TaskScripts"], "Register-ScheduledTask under CJ's account"),
    ("8 start and doctor",
     ["test_runtime_cli.Cli.test_doctor", "test_backup.Commands.test_backup_now_and_the_doctor"],
     "the task running as CJ with Credential Manager readable"),
    ("gate a: a real CRITICAL test alert, phone acknowledge stops it",
     ["test_backup.Commands.test_test_critical_goes_through_the_normal_router_until_acknowledged",
      "test_step4_e2e"], "the real ntfy push and the Acknowledge button"),
    ("gate b: a failing check withholds the heartbeat; recovery resumes it",
     ["test_heartbeat.Heartbeat", "test_health_age"], "Healthchecks' own email to CJ after the grace period"),
    ("gate c: backup and restore",
     ["test_backup.RoundTrip", "test_backup.Offsite", "test_backup.Guard", "test_backup.NightlyJob"],
     "the live install's database and C:\\JarvisBackup"),
    ("gate d: unplug and replug AITOOLS (seen within 60 s, no alert)",
     ["test_digest.MountTiming", "test_runtime_watcher"], "the physical drive"),
    ("gate e: start with AITOOLS unplugged (one absent event, no alert)",
     ["test_digest.MountTiming", "test_runtime_watcher"], "the physical drive at a real logon start, 30 minutes"),
    ("gate f: kill the acceptance fixture: detect, restart, one urgent alert at the limit",
     ["test_acceptance.Commands", "test_acceptance.Shipped", "test_step4_e2e"],
     "the deployed fixture, the real email and push"),
    ("gate g: second release v1.0.1, real rollback to v1.0.0",
     ["test_acceptance.SecondRelease", "test_deploy_switch", "test_deploy_ps.DeployScripts", "test_deploy_recovery_ps"],
     "C:\\Jarvis, the logon task and the real tags"),
    ("uninstall",
     ["test_task_ps.TaskScripts"], "the real task"),
]


def main():
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    os.environ.pop("JARVIS_GUI_LIVE", None)
    loader = unittest.defaultTestLoader
    failed = 0
    print("Go-live checklist, simulated on %s" % time.strftime("%Y-%m-%d %H:%M:%S"))
    for title, names, real in STEPS:
        if not names:
            print("SKIP  %-70s (%s)" % (title, real))
            continue
        suite = unittest.TestSuite(loader.loadTestsFromName(n) for n in dict.fromkeys(names))
        stream = open(os.devnull, "w")
        try:
            res = unittest.TextTestRunner(stream=stream, verbosity=0).run(suite)
        finally:
            stream.close()
        ok = res.wasSuccessful()
        failed += 0 if ok else 1
        print("%s  %-70s %d tests%s; real-world part: %s" % ("PASS" if ok else "FAIL", title, res.testsRun,
                                                              "" if ok else " (%d failed)" % (len(res.failures) + len(res.errors)),
                                                              real))
    print("RESULT: %s" % ("ALL SIMULATED STEPS PASS" if not failed else "%d STEP(S) FAILED" % failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
