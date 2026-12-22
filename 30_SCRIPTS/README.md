# 30_SCRIPTS

## Current navigation — reconciled 2026-11-10

Use the [root README](../README.md) and
[engineering workflow](../10_DOCS/ENGINEERING_GUIDE.md#testing-and-release-workflow)
for current supported commands. Supported release/installer Python is **3.12**;
root audio/tracker requirements are legacy. The installed release is **v1.1.17**;
see the [current release evidence](../10_DOCS/RELEASES.md). Older worked
examples below are historical and may not match the current installer. The
[D92 risk-based policy](../10_DOCS/EXPEDITED_LOCAL_RELEASE_POLICY.md) is
authoritative: release class determines required evidence, and the Full path
remains mandatory for protected release machinery. A documented command alone
does not authorize deployment.

The full `run-test-suite.ps1 -CopyName` runner requires guarded ordinary C: TEMP
outside the installation. Default checkout discovery includes a real-host
installer dry-run test; use focused modules or the disposable-copy gate when the
host must remain untouched. `-Live`, credential setup, real alert sends and
installation/recovery commands are separate opt-ins, not routine cleanup steps.

Private HTTPS is recorded on **9443** via its dedicated backend 8766; never use
local administrative port 8765 as a Serve target. Preserve unrelated mappings.
See [access and diagnostics](../10_DOCS/ENGINEERING_GUIDE.md#local-and-private-access).

Scripts for JARVIS-ENGINE. Entry scripts enforce their own preflights; the installer also accepts its verified bootstrap clone under D43. Source projects remain read-only during runtime operations. Tests can write fixture evidence under this repository's 70_LOGS. PowerShell workflows support Windows PowerShell 5.1 and PowerShell 7. Run one with:

```powershell
powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\<name>.ps1
```

## Scripts CJ runs (Step 2, D25). In this order, each when you are ready

1. **`setup-dev-venv.ps1`**: any time. Creates `C:\JarvisDev\venv` with the exact pins in `requirements-dev-venv.txt` (openpyxl 3.1.5, et-xmlfile 1.1.0, python-dotenv 1.0.1; needs the internet). Afterwards the old tracker's tests can run against a real spreadsheet; the script prints that command. Nothing goes on T:. The folder cannot be changed: before creating anything it checks that `C:\JarvisDev\venv` and every existing part of it are plain folders (no junctions or links), on C:'s own volume, not the AITOOLS volume, and it stops if any of that cannot be read. It checks the venv's `python.exe` the same way before running it. Its checks are tested on throwaway folders by `40_TESTS\test_setup_dev_venv.ps1`, which never runs the script itself.
2. **`probe-credential-store.ps1`**: before entering any key. Writes one dummy credential named `JarvisTest:<random>`, reads it back, deletes it and confirms it is gone. Expect `RESULT: PASS`. It shows each step, never the dummy value.
3. **`set-provider-key.ps1 -Provider groq`** (then `cerebras`, then `openrouter`): after you create each account. Paste the key when asked; nothing shows on screen. It prints `stored` or `not stored: <reason>`. The key goes straight into Windows Credential Manager as `Jarvis/provider/<name>`; never into a file, an environment variable, the database or a log.

Storing keys does not switch anything on: every provider stays disabled with a limit of 0, and spending stays at $0 until v1, until you decide otherwise.

## Scripts CJ runs for Jarvis v1 (Step 4, `10_DOCS/STEP4_DESIGN.md`). In this order

Current status and the single decision list are in [RESUME](../RESUME.md). The remaining host checks are in [GOLIVE_CHECKLIST](../10_DOCS/GOLIVE_CHECKLIST.md); release/version qualifications are in [RELEASES](../10_DOCS/RELEASES.md). Dated handoffs are historical evidence; the newest handoff need not contain setup instructions.

1. **`set-alert-secrets.ps1`**: after you create a Gmail app password, make up an ntfy topic and subscribe to it in the ntfy app (D30 #2: the script never makes up or shows a topic), and create a Healthchecks.io check. It asks for your address, the app password, the topic and the check's ping URL, each with no echo, and stores them in Credential Manager as `Jarvis/alert/<name>`. Prints only `stored` or `not stored: <reason>` for each. `-Only <name>` changes just one.
2. **`set-backup-key.ps1`** (D30): makes the backup key, stores it in Credential Manager as `Jarvis/backup/key` and shows the RECOVERY KEY once: save it in your password manager. It keeps an existing key unless you pass `-Replace`.
3. **`send-test-alert.ps1`**: sends one test email and one test push to you, then one test heartbeat. Prints one line per channel: `sent`, or a short reason such as `auth_error` or `no_secret`.
4. **`deploy-jarvis.ps1 -Tag vX.Y.Z`**: only for a release Codex has said READY to (the tag message names the audit and the test count). Every destination is checked first (no link or junction, never the AITOOLS drive). Copies it to `C:\Jarvis\releases\<tag>`, checks every file against the repo, runs its tests, backs up the database, points `C:\Jarvis\current` at it and restarts the logon task if installed. Any failure stops it with `DEPLOY FAILED (<step>): <why>`; a failed start is rolled back (database included) and the message says what the rollback really did. Uses `jarvis-deploy-lib.ps1` and `jarvis_release.py`.
5. **`install-jarvis-task.ps1`**: once, after the first deploy. Registers the `JarvisEngine` task that starts Jarvis at your logon (not elevated). `uninstall-jarvis-task.ps1` stops Jarvis (it is asked to end cleanly first) and then removes the task.
6. **`rollback-jarvis.ps1 -ExpectedCurrent vX.Y.Z -ExpectedTarget vX.Y.Z`**: only if a deployed version misbehaves. Goes back to the previous release that still checks out, restoring the database backup if the bad version changed it. Both tags are required: if either differs from what it reads, or `releases\history.json.tmp` is left over, it refuses before stopping anything.
7. **`restore-jarvis.ps1 -File <backup>`** (D30): puts an encrypted nightly backup back. Checks it with your key before changing anything, moves the current database aside (never deletes it), restores, notes "restored from <file> at <time>" in Jarvis's records, restarts Jarvis. `-UseRecoveryKey` if the key is not in Credential Manager. Afterwards the doctor shows that as "last restore"; its "last good backup" is the newest one recorded before that copy was made (the copy cannot contain its own success record).

Stopping Jarvis (D176): `jarvis stop` asks the running Jarvis to end cleanly, waits until it has and says what happened. Emails held for the trusted list are refused. It never forces anything, and Jarvis starts again at the next sign-in; to keep it quiet without stopping it, use `jarvis pause`. Deploy, install, rollback, restore and uninstall ask the same way first (`jarvis-stop-lib.ps1`) and then stop the task as before, so a Jarvis that hangs is still ended. Signing out or shutting Windows down is still a hard stop.

Go-live checks (f) and (g) (audit S4B-05) use no extra script: (f) is the deployed command `jarvis acceptance start-fixture | kill-fixture | stop-fixture` (a heartbeat-only test service the running core starts, kills as if it crashed, and stops); (g) needs two qualified releases selected using the current baseline in `10_DOCS/RELEASES.md`; v1.0.1 is history only and must not be used.

The logic of each lives in a function library (`jarvis-deploy-lib.ps1`, `jarvis-task-lib.ps1`, `jarvis-secrets-lib.ps1`, `jarvis-backup-lib.ps1`) tested in both PowerShell versions on throwaway folders (`40_TESTS\test_deploy_scripts.ps1`, `test_deploy_recovery.ps1`, `test_task_scripts.ps1`, `test_secrets_scripts.ps1`, `test_backup_scripts.ps1`); the tests never run these scripts' main parts, never touch `C:\Jarvis` or `C:\JarvisBackup`, never register a task and never write to Credential Manager.

## From v1.0.3: one installer, the tray and a TLS check (D37, A107; `10_DOCS/INSTALLER_DESIGN.md`)

- **`install-jarvis.ps1 -Tag vX.Y.Z`** is a DRY RUN by default. It prints its checks and the full plan and changes nothing; add `-Apply` to do it.
  - It installs, or upgrades the installed release (it sees v1.0.2 and plans an upgrade), through `deploy-jarvis.ps1`'s own steps and audit gate.
  - It registers `JarvisEngine` if it is missing.
  - It writes the "Jarvis" shortcuts (Start menu and Desktop; Edge app mode, else your default browser) and the tray's Startup item, starts the tray, and waits for health.
  - It reports `INSTALLED`, `STARTED` and `HEALTHY` separately and logs to `C:\Jarvis\logs\install_<time>.txt`. `HEALTHY: NO` undoes nothing, and the exit code is 3.
- **`install-jarvis.ps1 -Repair`** puts back what is missing.
- **`install-jarvis.ps1 -Uninstall`** removes the task, the tray item and the shortcuts. It never deletes `C:\Jarvis`, `C:\JarvisBackup` or Credential Manager entries.
- Its logic is in `jarvis-install-lib.ps1` (tests: `40_TESTS\test_install_scripts.ps1`, `test_tray_scripts.ps1`).
- The older `deploy-jarvis.ps1` and `install-jarvis-task.ps1` still work as before.
- **`check-tls.ps1`** (read-only) makes one TLS handshake per address of smtp.gmail.com:465, ntfy.sh and hc-ping.com with Jarvis's own TLS context. It prints `OK` or the reason for each and sends nothing (`10_DOCS/TLS_TRUST_NOTE.md`).
- The tray itself ships in the release (`20_SRC\jarvis_tray\jarvis-tray.ps1`), so it starts at logon even with AITOOLS unplugged.

## Other scripts

- `run-gui-alpha.ps1`: starts the dashboard (D17, D26). See `20_SRC/jarvis_gui/README.md`.
- `make_test_tracker.py`, `download_piper_voice.py`, `test_stt.py`, `test_tts.py`: the legacy engine's scripts, moved here from `scripts/` in Step 2 (unchanged apart from their paths). Not run by the tests; the reasons are in `40_TESTS/legacy/test_legacy_characterization.py`.
