# Handoff: S4 fixes + D30 encrypted backup (Jarvis v1, round 2)

Date: 2026-10-20. Builder: Claude Code (Opus 5.5), machine CJ, Python 3.12.10, Windows PowerShell 5.1 and PowerShell 7.6.7.
Answers: `60_AUDIT/AUDIT_20261020_s3fix-step4.md` (Codex, commit `90cff81`: NEEDS CORRECTIONS, S4-01..S4-10) and CJ's brief of 2026-10-20 (D30).
Range: `90cff81..HEAD`. Evidence labels: **CONFIRMED** = I ran it and saw the result. **UNVERIFIED** = code exists, not run for real. **HYPOTHESIS** = a possible explanation, not proven.

## 1. In plain words

- **All ten problems Codex found are fixed, each with a test that failed first.** Deploys and rollbacks now refuse to write through a redirected folder or onto the AITOOLS drive; a pause stops alerts mid-batch and a slow send can no longer hold Jarvis up; a failed upgrade really goes back (database included) and says truthfully what happened; your phone keeps getting urgent alerts even if email is down; a bad clock or a stale health check can no longer fake "healthy"; a held morning summary still goes out that day; the setup script never shows your ntfy topic; the commands in alerts work as typed; the dashboard's health light is green only when Jarvis is really running and healthy; and the "gave up" alert states the real number of restarts.
- **Jarvis now makes an encrypted backup every night at 2:00** into `C:\JarvisBackup`, keeps the last 14, and only your key opens them. You get the key's recovery copy once, to save in your password manager. An offsite folder is optional and off. A restore script checks the backup before touching anything and keeps the old database aside.
- **There is a "test urgent alert" command** for the go-live check, and the go-live checklist below is rewritten as numbered steps with what you should see and what to do if you don't.
- **Nothing real has been sent, stored, installed or deployed.** All tests use fakes and throwaway folders. `C:\Jarvis`, `C:\JarvisDev` and `C:\JarvisBackup` do not exist; no task is registered.
- **v1 is not live yet**: it needs Codex's READY, then the checklist, including your four real-world checks (D30 #3).

## 2. The S4 findings

| Finding | Fix | Test (failed before the fix; log) | Commit |
|---|---|---|---|
| S4-01 HIGH deploy containment | `jarvis_release.py` reuses the runtime data-root guard (`dataroot.check` / `check_entries`) for every destination and every folder on the way: staging, promote, switch, history, backup-db, restore-db and a new guarded `mkdir`; `guard` and `mkdir` steps for PowerShell; the deploy/rollback library guards the root at D0/R0 and makes folders only through the tool (no `New-Item` of a destination). Refused: a link or junction on any component, a resolved path that differs, the AITOOLS volume and unknown volumes (identity injected in tests), fail closed. | `test_deploy_containment.py` (the audit's pre-existing `releases` junction fixture; a junction anywhere above; AITOOLS / unknown volume; redirect after staging; backup-file and sidecar; backup outside the root; restore into a redirected data folder; redirected backups folder; the CLI `guard`/`mkdir`) and junction cases in `test_deploy_scripts.ps1` (both shells) - `70_LOGS/s4_01_before.txt`, `s4_01_after.txt`; audit probe now refused `redirected` (`s4_01_audit_probe_rerun.txt`) | `7e35c3c` |
| S4-02 HIGH pause during dispatch | The dispatcher re-reads the durable effective pause right before EVERY outbound call (the phone poll, each email, each push); paused -> the rest of the batch is not sent and one `deliver stopped_paused` row is logged. Bounded: at most `max_sends_per_pass` (10) sends and `dispatch_budget_s` (60 s) per pass. Passes run on a supervised worker thread (`worker.py`, its own guarded DB connection); the tick waits at most 2 s; a pass still running is reported `busy`, or `overrun` past the budget plus two send timeouts. | `test_alerts_dispatch_bounds.py` (the audit's mid-batch pause; a hung transport while the very next tick applies the pause; the batch cap; the phone poll; worker shutdown) - `s4_02_before.txt` (the tick waited 90 s on slow sends); audit probe now `pushes=1 emails=0` (`s4_02_audit_probe_rerun.txt`) | `0f3f24b` |
| S4-03 HIGH rollback with DB recovery | One checked recovery path (`Invoke-JarvisRecovery`) for BOTH a thrown start and a start that never reports `core_start`: mark failed, stop, put back the pre-deploy database the R3 way if it changed, switch back, start, and VERIFY the previous release reports `core_start`. Every native result is checked; the message states the real outcome ("rolled back to v1.0.0, the database was put back..., and it reported in", or "recovery FAILED: ... ; Jarvis is stopped and current is ..."). The D6 stop and the hand rollback are checked the same way. | `test_deploy_recovery.ps1` via `test_deploy_recovery_ps.py` (fake steps: migrating release, thrown start, failed switch back, failed and thrown recovery start, failed restore, failed stop, first deploy, rollback; 19 checks per shell) and real-tool migrating and thrown-start cases in `test_deploy_scripts.ps1` - `s4_03_before.txt` (16 of 19 failed against the old library), `s4_03_after.txt` | `9898fef` |
| S4-04 HIGH independent escalation | Each channel keeps its own schedule: the push repeats every `escalate_min` after its last successful push whatever the email does; a failed channel is retried every `retry_min` (new, 5) on its own; rate limits per channel. | `test_alerts_escalation.PartialOutage` (the audit's case: push works, email always fails; retry spacing; ack stops both; push down / email up) - `s4_04_before.txt`; audit probe now `push calls=4 ... escalations=3` (`s4_04_audit_probe_rerun.txt`) | `aaaab56` |
| S4-05 MEDIUM health age | `selfcheck.fresh()`: the newest health row must be at most 900 s old and at most `FUTURE_TOLERANCE_S` (120 s) in the future, readable, with a valid time zone; else no heartbeat. The scheduler compares wall time with monotonic time between passes and moves due times back after a backward jump; after a restart a saved due time more than one interval ahead is reset (`job_skip clock_moved_back`). | `test_health_age.py` (future, stale, malformed, date-only and naive rows; newest degraded row; backward jump in-process and across a restart; forward jump) - `s4_05_before.txt`; audit probe `FUTURE HEALTH: None` | `d6fa84e` |
| S4-06 MEDIUM held digest | The day's digest is pending from its slot until sent (`engine_state`, survives a restart). Held: retried every minute, sent once live-production mode is off. Failure: retried after 5, 10, 20 minutes, given up after 4 tries (logged). Never twice a day; unsent at midnight it expires (logged). The scheduler accepts `retry_s` from a job. | `test_digest_pending.py` (hold -> release; failure -> retry -> success; give up; restart without duplicate; midnight expiry) - `s4_06_before.txt`; audit probe now `DIGEST RELEASED 07:01: email calls= 1` | `588260b` |
| S4-07 MEDIUM topic display | D30 #2: no topic is ever made up or printed. CJ makes it up and subscribes first, types it with no echo; empty -> not stored; under 16 or over 64 characters refused; status only. The setup loop is a library function (`Invoke-AlertSecretsSetup`) so its whole console output is tested. | `test_secrets_scripts.ps1` (every reader x writer branch, all output streams searched for a marker secret; 43 checks per shell) + static checks in `test_secrets_ps.py` - `s4_07_before.txt` (the old library printed a generated topic) | `258a23f` |
| S4-08 MEDIUM runnable commands | `alerts.cli_command()` renders `python -B C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py --home C:\Jarvis\home <cmd>` in every template and the suggested-fix task. | `test_alert_commands.py` (every template; the task text; the rendered command run from a plain C: temp folder with no PYTHONPATH against a temp release layout: `--help` exits 0, `status`/`doctor`/`resume` reach Jarvis's own command line) - `s4_08_before.txt` | `4bc8073` |
| S4-09 LOW health tile | Status green/amber/red from the server: green only when the core is running now AND the newest health row is fresh AND OK. Stopped core: red "Jarvis isn't running."; stale/untrusted: amber "Last check 2 hours ago."; failed: red. The last healthy check is shown separately. The page colours the tile from that status only. | `test_gui_health_tile.py` (the audit's stopped-core case; stale, future and unreadable rows; failed check; no check yet; the JS condition) - `s4_09_before.txt`; audit probe now `status red` | `682eb4b` |
| S4-10 LOW restart count | The supervisor keeps each restart's time for the service's window; the core stores `restarts=N,window_s=W` on the alert; the template says "restarted it N times in the last W minutes"; without that record it says "several times". The dedupe count is said separately ("this alert was raised N times"). | `test_alert_restart_text.py` (a real crash loop: 3 restarts in 30 minutes; the audit's case; restarts outside the window; dedupe; an old alert) - `s4_10_before.txt`. The audit's probe sets `restarts=5` without any real restart, so it now reads "0 times in the last 10 minutes", which is what the supervisor actually recorded | `756ad2b` |

Each finding's audit probe was rerun unchanged where it still applies (`70_LOGS/s4_0N_audit_probe_rerun.txt`). The S4-03 deploy probe defines a fake `Invoke-JarvisPy` without the new `guard` step, so it now stops at D0 (`the containment guard gave no answer`); the same scenarios run, with the guard answered, in `test_deploy_recovery.ps1`.

## 3. D30 (CJ, approved 2026-10-20)

Recorded in `10_DOCS/OPENJARVIS_PARITY_MAP.md` (D30) and `10_DOCS/STEP4_DESIGN.md` section 14 (`f1f1e84`, `015a2a4`).
1. Nightly encrypted backup (SQLite snapshot + config, AES-256 authenticated, .NET from PowerShell as a pinned registered tool through the fixed launcher; key in Credential Manager; recovery key shown once by a CJ-run script only; `C:\JarvisBackup` with the full guard, 14 copies; offsite optional, default off, encrypted file only, never AITOOLS; restore verifies the MAC first, stops Jarvis, R3, restores, checks integrity, restarts; pause blocks the job; failure -> WARN).
2. ntfy topic: CJ creates and subscribes first, enters it with no echo; never generated or printed.
3. Go-live gates (a) real CRITICAL + phone acknowledge, (b) a missed watchdog ping -> Healthchecks email -> recovery, (c) backup and restore on the live install, (d) unplug/replug AITOOLS with Jarvis running. v1 is LIVE only after all four pass.

**The builder's choice (D30 #1 asked for the simpler of two):** the PowerShell module called by the core's backup job through the fixed launcher, not a PowerShell-only scheduled task. Reason: it keeps one scheduler, the durable pause, the action log and the WARN alert in one place, and adds no second launcher or scheduled task.

## 4. The backup design (as built, `085954e`)

- **Cipher** `20_SRC/jarvis_engine/backup_crypto.ps1`: built-in .NET only (`Aes`, `HMACSHA256`, `RandomNumberGenerator`; AES-GCM is missing from Windows PowerShell 5.1's .NET Framework, so AES-256-CBC + HMAC-SHA256, encrypt-then-MAC). Keys derived from the 32-byte master: `enc = HMAC(key, "jarvis-backup v1 enc")`, `mac = HMAC(key, "jarvis-backup v1 mac")`. File `JVBKUP01 | IV(16) | ciphertext | tag(32)`. Decryption checks the tag (constant-time) BEFORE decrypting or writing. Known answers: NIST SP 800-38A F.2.1/F.2.5 (AES-128/256-CBC) and RFC 4231 case 2 (HMAC-SHA256), both shells.
- **Registered and pinned:** `registry.json` `tools.backup-crypto` (SHA-256 of the file, CRLF read as LF). `launcher.run_tool` is the launcher's second fixed form: Windows PowerShell 5.1 by absolute path, `-NoProfile -NonInteractive -ExecutionPolicy Bypass -File <pinned script>`, plain-token arguments only, its own Job Object, no window, the minimal environment, a time limit (600 s), the pin recomputed right before the start. The key is passed on stdin only.
- **Job** `backup` (daily 02:00, effects `local`, never while paused) runs on its own worker thread (own guarded DB connection). Steps: pause re-read; key; the local folder through the full guard with itself as the allowed base, created folder by folder; snapshot (SQLite backup API, `integrity_check`) + `config/default_config.json` + `config/registry.json` + `BACKUP.json` zipped in `<JARVIS_HOME>\backup-work`; encrypt to `.partial-<name>`; tag re-checked in Python (`hmac`); rename; plain files deleted; newest 14 kept (only exact backup names deleted); offsite (if set) the same guard, the encrypted file copied, checked, renamed, same retention. One `job_run` row (`file=...,offsite=...` or a fixed failure word); a WARN alert `backup_failed` on failure.
- **Key** `Jarvis/backup/key` (base64 of 32 random bytes): written only by `set-backup-key.ps1`, which shows it once as the recovery key and keeps an existing key unless `-Replace`. Read only through `production.backup_wiring` (`keystore.BackupKey().read`).
- **Restore** `restore-jarvis.ps1 -File <backup> [-UseRecoveryKey]`: X0 inputs + guard; X1 tag check before anything is written; X2 decrypt into a guarded `C:\Jarvis\restore-work\<time>`; X3 `jarvis_release.py unpack-backup` (only `jarvis.db`, integrity and schema checked); X4 stop (checked); X5 R3 `restore-db` (live set moved to `C:\Jarvis\backups\rolled-back_<tag>_<time>`, never deleted); X6 start and wait for `core_start`; work files deleted.
- **CLI:** `backup-now` (the same steps at once; allowed while paused because CJ asked; logged as `cj_cli`), `test-critical` (gate (a): a real persisted CRITICAL alert labelled TEST through the normal router; refused while one is open). `doctor` adds "the backup key is stored", a problem if the last backup attempt failed, and "last good backup: <file>, <time> (<age>)".
- **Config** `default_config.json` `backup`: `local_dir` `C:\JarvisBackup`, `keep` 14, `offsite_dir` `null` (off); checked as text at load (absolute drive path, no network path, no `..`, no stream, offsite differs from local) and by the full guard before every write.

## 5. D24 Step 4 acceptance (updated)

| # | Item | Result | Test / evidence |
|---|---|---|---|
| 1 | Unplugged at start: one `not_mounted_here`, no alert in 30 min; plug -> `mounted(T)` <= 60 s; unplug <= 60 s; all in SQLite on C: | **PASS with injected volumes**; physical: gate (d), UNVERIFIED | `test_digest.MountTiming`, `test_runtime_watcher` |
| 2 | `taskkill` the fixture -> exit logged, restart, one alert email | **PASS (fakes)** | `test_step4_e2e.test_one_kill_gives_exit_restart_and_exactly_one_email` |
| 3 | Template-first, dedupe, rate limit, ack stops escalation, push for CRITICAL | **PASS (fakes)**, now including a pause mid-batch (S4-02), a partial outage (S4-04), runnable commands (S4-08), the real restart count (S4-10) | `test_alerts_*`, `test_alerts_dispatch_bounds`, `test_alert_commands`, `test_alert_restart_text`, `test_step4_e2e`; real phone path: gate (a), UNVERIFIED |
| 4 | A failing self-check stops the heartbeat | **PASS (fakes)**, now failing closed on future/stale/invalid rows and a clock jump (S4-05) | `test_heartbeat`, `test_health_age`, `test_step4_e2e`; the external warning: gate (b), UNVERIFIED |
| 5 | Clicking a node gives an accurate summary without raw logs | **PASS (data)**; tile truthful (S4-09) | `test_digest.NodeSummaries`, `test_gui_step4`, `test_gui_health_tile`; seen in a browser: UNVERIFIED |
| 6 | Release qualification and rollback: f.3 (a)-(e), U4 fail-fast x3, first deploy | **PASS on disposable roots and a fixture repo**, now with containment (S4-01) and a checked recovery (S4-03) | `test_deploy`, `test_deploy_containment`, `test_deploy_ps` (37 checks per shell), `test_deploy_recovery_ps` (19 per shell); real machine: checklist steps 8-10, UNVERIFIED |
| 7 | Nightly encrypted backup to C: and offsite, never T:, restore test | **BUILT; PASS on disposable roots** with the real cipher | `test_backup` (18 tests), `test_backup_ps` (28 checks per shell: vectors, format, key setup, restore flow); live: gate (c), UNVERIFIED |

## 6. Test results (final code)

All runs on the final code (HEAD before this handoff: `b4e6b20`; this handoff and RESUME change only docs). Every log ends with its exit line.

| Run | Result | Log (70_LOGS) |
|---|---|---|
| Full suite, non-live, run 1 | `Ran 659 tests`, `OK (skipped=16)`, `exit=0` | `s4fix_nonlive_1.txt` |
| Full suite, non-live, run 2 | `Ran 659 tests`, `OK (skipped=16)`, `exit=0` | `s4fix_nonlive_2.txt` |
| Full suite, `JARVIS_GUI_LIVE=1`, run 1 | `Ran 659 tests`, `OK (skipped=7)`, `exit=0` | `s4fix_live_1.txt` |
| Full suite, `JARVIS_GUI_LIVE=1`, run 2 | `Ran 659 tests`, `OK (skipped=7)`, `exit=0` | `s4fix_live_2.txt` |
| PowerShell tests inside the suite, both shells | deploy 37, deploy recovery 19, task 20, secrets 43, backup 28 checks: PASS in powershell.exe and pwsh.exe | the four logs above |
| PowerShell venv-guard tests, 5.1 / 7 | `RESULT: PASS (39 checks)` each, `exit=0` | `s4fix_ps51.txt`, `s4fix_ps7.txt` |
| Legacy subset, 3 runs | each `Ran 22 tests`, `OK (skipped=5)`, `exit=0`, isolation IDENTICAL | `s4fix_legacy_x3.txt` |
| CLI first-access stress, 200 rounds | `RESULT: NO FAILURE IN 200 ROUNDS`, 0 thread exceptions, `exit=0` | `s4fix_stress.txt` |
| 30-minute soak (13:06-13:36), committed registry, real watcher, spy channels | `RESULT: IDENTICAL, NO NETWORK`, `exit=0`: 14 repos and 109,498 files unchanged; 6 watcher runs (ok), 6 self-checks, 6 heartbeats (`sent_ok` to a spy), 60 dispatch runs; 0 non-loopback attempts (core and watcher), 30 TCP samples | `s4fix_soak.txt`, `s4fix_soak_console.txt` |
| Go-live simulation | every simulated step PASS (`RESULT: ALL SIMULATED STEPS PASS`), `exit=0` | `s4_golive_sim.txt` |
| Before/after per finding | each `s4_0N_before.txt` fails, `s4_0N_after.txt` passes (S4-10: `s4_10_*`) | `s4_01_*` .. `s4_10_*` |
| Checkpoint full runs | Part 1: 611 OK; Part 2: 639 OK; Part 3: 659 OK (`s4_part3_full.txt`; a first Part 3 run had 1 failure in a test that compared the alert-secret list with the shared fake list after I added the backup-key marker; fixed in `f022137`) | `s4_part1_full.txt`, `s4_part2_full.txt`, `s4_part3_full.txt`, `s4_part3_full_try.txt` |

Skips: non-live 16 (9 live-only, 5 legacy needing packages/hardware/network, 2 file-symlink cases without privilege); live 7. The suite grew from 587 (the audit's count) to 659.

## 7. Proofs

All **CONFIRMED** on this machine (`70_LOGS/s4fix_proof.ps1`, output `s4fix_proof.txt`, read-only queries only, run after the soak and the test runs):
- **The other 13 AITOOLS repos** are identical to Codex's final audit snapshot (`codex_s4_final.json`): HEAD, status and index time, 13 of 13. This repo changed only by this session's commits.
- **T: files unchanged over 30 minutes:** the soak above, 14 repos and 109,498 files IDENTICAL (outside `.git`, `node_modules` and this project's `70_LOGS`); the live suite's read-only proofs and the legacy isolation proofs, IDENTICAL.
- **C: roots:** `C:\Jarvis` False, `C:\JarvisDev` False, `C:\JarvisBackup` False.
- **No Jarvis scheduled task:** 0 tasks named like *Jarvis*; `schtasks /Query /TN JarvisEngine`: not installed.
- **No leftovers:** 0 `jx-*` folders in %TEMP%; 0 python processes running services, fixtures, the demo or a soak; 0 PowerShell processes running the backup cipher. RESULT: CLEAN.
- **Zero real network:** the soak's audit hook and TCP samples (0 non-loopback); every channel test uses a fake transport; `production.py` is imported by no test; the cipher runs locally. Git was used for fetch/pull at the start and for pushes at checkpoints (never during the soak).
- **Nothing real:** no real email, push, heartbeat or provider call; no Credential Manager write (tests use recorders and fake backends; the backup key in tests is a fixed TEST key); no scheduled-task change; no `claude` spawn; no 30_SCRIPTS main part run for real.
- **Paths written by this session:** this repo (commits), its `70_LOGS`, `jx-*` folders in %TEMP% (all removed), and this session's scratchpad.

## 8. CONFIRMED vs UNVERIFIED

**CONFIRMED** (run and seen): everything marked PASS above and every run in section 6; the cipher's known answers in Windows PowerShell 5.1 and PowerShell 7; a real backup made by the pinned tool through the launcher and opened by the PowerShell restore (cross-language); the guard refusing real junctions (and injected AITOOLS/unknown volumes) for deploy, rollback, backup and restore destinations; a hung fake send not delaying the next tick's pause by more than the 2 s wait.

**UNVERIFIED**, with the step that settles it (all in the checklist below):
- Real email, push, heartbeat; the ntfy Acknowledge button posting to `<topic>-ack` and Jarvis reading it (from ntfy's documentation, not tried). Settle: checklist steps 6 and 11 (gate a).
- Healthchecks emailing CJ after a missed ping and again on recovery; a stored `PAUSED` body. Settle: step 12 (gate b).
- The real Credential Manager writes and reads (`set-alert-secrets.ps1`, `set-backup-key.ps1`, the restore's key read) and the task running as CJ reading them. Settle: steps 4, 5, 10, 13.
- The real deploy to `C:\Jarvis`, the logon task, rollback on the real machine. Settle: steps 8-10; rollback needs a second qualified release.
- Backup and restore on the live install, including the recovery key typed back. Settle: step 13 (gate c).
- Physical unplug/plug of AITOOLS. Settle: step 14 (gate d).
- Visual: the dashboard tile colours, drift and the alerts panel in a browser. Settle: `python -B 40_TESTS\demo_step3.py`, open http://127.0.0.1:8799/ in Chrome.

## 9. Known issues and limitations

- D30 landed as one commit (`085954e`): every 20_SRC change re-pins the registry, so its parts could not be separately green.
- Only alert dispatch and the backup moved off the tick thread. The heartbeat (one ping) and the digest (one email) still send from the tick, each bounded by the 30 s transport timeout.
- A send already in flight when CJ pauses still completes (it started before the pause); nothing after it starts. A hung send ends at the transport timeout; core shutdown waits at most 10 s for a worker.
- The pinned tool is checked right before it starts; a same-user program swapping the file in that instant is the D27 accepted risk, as for services.
- The cipher reads the whole bundle into memory (fine for a database far below 1 GB).
- Restore puts back the database only; the config in the backup is for reference (the release carries its config).
- `backup-now` runs while paused (CJ's own command). The nightly job does not.
- Clock-jump detection uses a 60 s slack; a smaller backward step delays a job by at most that step.
- `test-critical` refuses while a TEST alert is still open (acknowledge it first).
- `READY WITH MINOR FIXES` is still not accepted by the deploy's qualify step (only `READY`).
- Open issues in RESUME are otherwise unchanged (R7-1 accepted risk, legacy data path, autocrlf, others).

## 10. Needs CJ decision

1. **Dispatch Codex** for the audit scope below.
2. **New defaults** (builder's, in `default_config.json`): email/push retried every 5 minutes after a failure (`retry_min`); at most 10 sends per pass and 60 s per pass; a held digest retried every minute, a failed one after 5/10/20 minutes, at most 4 tries a day; health rows up to 120 s in the future accepted; backup 02:00, 14 copies, offsite off.
3. **`backup-now` while paused** is allowed because it is CJ's own command. Confirm, or it can refuse while paused.
4. **Still open from the last round:** the alert numbers (15-minute repeats up to 8, quiet 22:00-07:00, digest 07:00, hourly limits), the phone acknowledgement path through ntfy (6.15), the doctor's read-only `schtasks /Query`, the 14 project descriptions.
5. **Optional:** the cipher could instead call Windows' own crypto library (CNG) directly from Python, with no PowerShell child; the D30 wording chose .NET from PowerShell, so it was not done.

## 11. GO-LIVE CHECKLIST FOR CJ

Do these in order, only after Codex says **READY** for this round. Each step gives the exact command, what you should see, and what to do if you see something else. Steps marked *(simulated)* were run here with fakes and throwaway folders (`python -B 40_TESTS\golive_simulation.py`, output `70_LOGS/s4_golive_sim.txt`: every simulated step PASS); nothing in this list has been run for real. Commands that start with `powershell` are typed in a normal (not administrator) PowerShell window; `R` below stands for the deployed command line, typed in full each time:

`python -B C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py --home C:\Jarvis\home`

**Planned downtime.** From step 6 on, Healthchecks expects a ping every 5 minutes (plus 10 minutes' grace) and emails you when one is missing. Between step 6 and step 10 Jarvis is not running yet, and later steps 12-13 stop it on purpose. Either do steps 6-10 within about 15 minutes, or press **Pause** on the check in Healthchecks after step 6 and **Resume** after step 10. Do the same before any later deploy, rollback or restore (each stops Jarvis for about a minute).

### A. Accounts (real-world only)

1. **Gmail app password.** Google Account -> Security -> turn on **2-Step Verification** -> then **App passwords** -> create one named "Jarvis".
   - Expect: a 16-letter password, shown once. Keep that page open for step 4.
   - If "App passwords" is missing: 2-Step Verification is not on yet (or the account does not allow app passwords); turn it on and look again.
2. **ntfy topic.** Install the ntfy app on your phone. Make up a topic name of 16-64 letters, digits, `-` or `_` (your password manager's generator is ideal; anyone who knows it can read your alerts). In the app: Subscribe -> server ntfy.sh -> that topic.
   - Expect: the topic listed in the app. Nothing else to subscribe to (Jarvis itself reads the acknowledgement topic).
3. **Healthchecks.** Create a free account at healthchecks.io -> Add Check -> name "Jarvis", **Period 5 minutes, Grace 10 minutes**. Integrations -> Email -> your own address (confirm it if asked) and make sure it is ticked for this check. Copy the ping URL (`https://hc-ping.com/...`).
   - Expect: the check listed as "new"; the email integration listed as active.
   - If the email integration says unconfirmed: click the link in the confirmation email first.

### B. Secrets and the backup key

4. **Store the alert secrets** *(simulated)*:
   `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\set-alert-secrets.ps1`
   Type your address, the app password, the ntfy topic from step 2 and the ping URL (nothing shows while you type).
   - Expect four lines: `email: stored`, `gmail_app_password: stored`, `ntfy_topic: stored`, `healthchecks_url: stored`. The script never shows any of them.
   - If `ntfy_topic: not stored: too short (16 or more characters)` or `empty`: rerun with `-Only ntfy_topic`. If `not stored: Windows error <n>`: send me that line.
5. **Make the backup key** *(simulated)*:
   `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\set-backup-key.ps1`
   - Expect `backup key: stored`, then **YOUR RECOVERY KEY** (44 characters). Save it in your password manager NOW; it is never shown again. Close the window after.
   - If `not stored: a backup key already exists`: a key is already there; keep it if you saved its recovery key. Only if you did not, rerun with `-Replace` (backups made with the old key then need the old recovery key).
6. **Test the three channels** *(simulated)*:
   `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\send-test-alert.ps1`
   - Expect `email:    sent`, `push:     sent`, `heartbeat: sent`, `Result: all three sent`; then the test email in your inbox, the test push on your phone, and a ping on the Healthchecks check. Now see "Planned downtime" above.
   - If `email: auth_error`: the app password is wrong; rerun step 4 with `-Only gmail_app_password`. `push: http_error` or no push: check the topic in the app equals what you typed (`-Only ntfy_topic`). `heartbeat: no_secret`: the URL must start with `https://` (`-Only healthchecks_url`). Anything else: send me the lines.

### C. Release, install, start

7. **Tag the release** *(simulated on a fixture repo)*, once Codex's READY audit file is committed and pushed:
   `git -C T:\010_AITOOLS\JARVIS-ENGINE tag -a v1.0.0 -m "Jarvis v1" -m "Audit: 60_AUDIT/<the READY audit file>.md" -m "Tests: 659"`
   then `git -C T:\010_AITOOLS\JARVIS-ENGINE push origin v1.0.0`.
   - Expect: the tag on GitHub. **659** is the test count measured in this handoff (`Ran 659 tests`); if Codex's READY audit reports a different count for the audited code, use Codex's number.
   - If the push is refused: send me the message. Never move a tag that is already on GitHub (the deploy refuses a moved tag); make the next number instead (v1.0.1).
8. **Deploy** *(simulated on throwaway roots)*:
   `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\deploy-jarvis.ps1 -Tag v1.0.0`
   - It takes about 5 minutes (it runs the release's own 659 tests). Expect the line `The JarvisEngine task is not installed yet, so nothing was started` and `DEPLOYED v1.0.0 (previous: ; started: False)`; `C:\Jarvis\releases\v1.0.0` and `C:\Jarvis\current` exist.
   - If `DEPLOY FAILED (<step>): <why>`: nothing is live; send me the line. `D0 inputs ... REFUSED ... redirected` or `aitools_volume` means a folder on the way to C:\Jarvis is a link; do not work around it.
9. **Install the logon task** *(simulated with an injected register)*, in a normal (not administrator) window:
   `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis-task.ps1`
   - Expect `INSTALLED JarvisEngine: ...pythonw.exe -I -B "C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py" --home "C:\Jarvis\home" core`.
   - If access is denied: you are in an administrator window or another account; use your own normal window.
10. **Start and check** *(doctor simulated)*: `Start-ScheduledTask -TaskName JarvisEngine`, wait 6 minutes, then `jarvis doctor`.
    - Expect every line `[ok]` (including the four alert secrets, "the backup key is stored" and "the last watchdog heartbeat went out (sent_ok)"), `[info] this code runs from release v1.0.0`, `[info] logon task JarvisEngine: Running`, `Result: nothing wrong`; on Healthchecks the check turns green with a ping every 5 minutes. Resume the Healthchecks check if you paused it.
    - If a secret shows PROBLEM: the task cannot read Credential Manager as you (the open assumption); send me the doctor output. If the task is not Running: `Get-ScheduledTaskInfo -TaskName JarvisEngine` and send me LastTaskResult.

### D. The four go-live gates (D30 #3; v1 is LIVE only when all four pass)

11. **Gate (a): a real urgent alert and the phone Acknowledge** *(simulated with fakes)*: `jarvis test-critical`
    - Expect `Recorded TEST urgent alert <n>.` and, within a minute, a push "Jarvis CRITICAL: TEST: urgent alert test" with an **Acknowledge** button, plus an email. About 15 minutes later the push comes again. Tap **Acknowledge** on the phone; within a minute `jarvis status` shows `Open alerts: 0`, and no more pushes come in the next 30 minutes.
    - If no push: check the app's subscription (step 2). If Acknowledge does nothing after 2 minutes: stop it with `jarvis ack --id <n>` and send me what happened (the phone path then fails this gate).
12. **Gate (b): a missed watchdog ping, then recovery** (real-world only; the "failing check withholds the heartbeat" logic is simulated): `Stop-ScheduledTask -TaskName JarvisEngine`, wait 20 minutes.
    - Expect an email from Healthchecks that the "Jarvis" check is DOWN. Then `Start-ScheduledTask -TaskName JarvisEngine`; within 6 minutes a second email that it is UP again, and `jarvis doctor` says `nothing wrong`.
    - If no DOWN email after 20 minutes: in Healthchecks, check the email integration is ticked for this check and confirmed.
13. **Gate (c): backup and restore on the live install** *(simulated on throwaway roots)*:
    - `jarvis backup-now` -> expect `Backup written: jarvis-backup-<date>-<time>.jvbk (<n> bytes) in C:\JarvisBackup.` and `Offsite copy: off (not set up).`
    - Restore that file with the recovery key you saved (this proves the key works):
      `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\restore-jarvis.ps1 -File C:\JarvisBackup\<that file> -UseRecoveryKey`
      -> expect `RESTORED into release v1.0.0: RESTORED ok <n> (failed set kept in C:\Jarvis\backups\rolled-back_v1.0.0_<time>) (started: True)`; then `jarvis doctor` says `nothing wrong` and shows that file as the last good backup. (Jarvis's record goes back to the moment of the backup, a few minutes.)
    - If `RESTORE FAILED (X1 check): ... nothing was changed`: the key does not match; try without `-UseRecoveryKey` (the stored key) and tell me which one worked. Any other `RESTORE FAILED`: send me the line; the old database is kept in `C:\Jarvis\backups`.
14. **Gate (d): unplug and replug AITOOLS with Jarvis running** *(simulated with injected volumes)*: unplug the drive, wait 1 minute, `jarvis status`; plug it back, wait 1 minute, `jarvis status`.
    - Expect under "Last events": `watch` ... `not_mounted_here` after the unplug and `watch` ... `mounted` after the replug, each within a minute; no alert email; `jarvis doctor` still `nothing wrong`.
    - If nothing changes after 2 minutes: send me the `jarvis status` output.
15. **v1 is LIVE** when gates (a)-(d) all passed. Tell me (or Codex) which passed, and paste any line that looked wrong.

### E. Rolling back, stopping, uninstalling

- **Stop everything at once:** `jarvis pause` (the kill switch: nothing runs or sends; heartbeats say PAUSED so Healthchecks does not alarm). `jarvis resume` undoes it.
- **Go back to the previous release** (needs a second deployed release): pause the Healthchecks check, then `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\rollback-jarvis.ps1` -> expect `ROLLED BACK from <new> to <old> (started: True)`. Any `ROLLBACK FAILED (...)` says where it left things; send me that line.
- **Put a backup back:** step 13's restore command with any file from `C:\JarvisBackup`.
- **Uninstall:** `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\uninstall-jarvis-task.ps1` (removes only the task; Jarvis stops at the next logoff or with `Stop-ScheduledTask -TaskName JarvisEngine` first). Pause or delete the Healthchecks check. `C:\Jarvis` (data and releases) and `C:\JarvisBackup` stay until you remove them by hand; keep the backups and the recovery key if you may want the data back. The Credential Manager entries (`Jarvis/alert/*`, `Jarvis/backup/key`) can be removed in Windows' Credential Manager.

## 12. Files touched (90cff81..HEAD)

- `10_DOCS/`: `OPENJARVIS_PARITY_MAP.md` (D30), `STEP4_DESIGN.md` (section 9 topic wording, section 12 item 7, new section 14).
- `20_SRC/jarvis_engine/`: new `worker.py`, `backup.py`, `backup_crypto.ps1`; changed `alerts.py`, `cli.py`, `config.py`, `core.py`, `default_config.json`, `digest.py`, `keystore.py`, `launcher.py`, `production.py`, `registry.json`, `registry.py`, `scheduler.py`, `selfcheck.py`, `supervisor.py`, `tasks.py`.
- `20_SRC/jarvis_gui/`: `runtime.py`, `static/alerts.js`, `static/app.css`.
- `30_SCRIPTS/`: new `jarvis-backup-lib.ps1`, `set-backup-key.ps1`, `restore-jarvis.ps1`; changed `jarvis_release.py`, `jarvis-deploy-lib.ps1`, `jarvis-secrets-lib.ps1`, `set-alert-secrets.ps1`, `README.md`.
- `40_TESTS/`: new `test_deploy_containment.py`, `test_alerts_dispatch_bounds.py`, `test_deploy_recovery.ps1`, `test_deploy_recovery_ps.py`, `test_health_age.py`, `test_digest_pending.py`, `test_alert_commands.py`, `test_gui_health_tile.py`, `test_alert_restart_text.py`, `test_backup.py`, `test_backup_ps.py`, `test_backup_scripts.ps1`, `golive_simulation.py`; changed `alert_support.py`, `runtime_support.py` (the isolation hook accepts the launcher's second fixed form), `test_alerts_escalation.py`, `test_alerts_model.py`, `test_channels_email.py`, `test_deploy.py`, `test_deploy_ps.py`, `test_deploy_scripts.ps1`, `test_runtime_registry.py`, `test_secrets_ps.py`, `test_secrets_scripts.ps1`, `test_step4_e2e.py`, `test_tasks.py`.
- `50_HANDOFF/` this file; `RESUME.md`.
- Not touched: `CLAUDE.md`, `AGENTS.md`, `10_DOCS/LEGACY_CLAUDE_20260525.md`, `10_DOCS/ENGINE_NOTES.md`, `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md`, the legacy code.

Commits: S4-01 `7e35c3c`, S4-02 `0f3f24b`, S4-03 `9898fef`, S4-04 `aaaab56`, S4-05 `d6fa84e`, S4-06 `588260b`, S4-07 `258a23f`, S4-08 `4bc8073`, S4-09 `682eb4b`, S4-10 `756ad2b`; D30 records `f1f1e84` (+ `015a2a4`); D30 build `085954e`; test fix `f022137`; go-live simulation and README `3529432`; checkpoints `753b1cb`, `a1614f7`, `fd32210`, `b4e6b20`.

## AUDIT SCOPE FOR CODEX

- **Range:** `90cff81..HEAD`.
- **S4-01..S4-10:** each fix against its finding, with its regression test and the audit's probe rerun (section 2). In particular: the containment guard on every deploy/rollback/backup/restore destination and intermediate folder (`jarvis_release.contained`, `safe_makedirs`, the `guard`/`mkdir` steps, `Test-JarvisGuard`/`New-JarvisFolder`); the dispatcher's per-send pause check, bounds and worker (`alerts.Dispatcher.may_send`, `worker.py`, `dispatch_job`); `Invoke-JarvisRecovery` and every checked native result; per-channel schedules; `selfcheck.fresh` and the scheduler's clock rebase; the pending digest; the secrets setup's console output; `alerts.cli_command`; `health_status`; `restarts_in_window`.
- **D30:** the parity map entry and STEP4_DESIGN section 14.
- **Backup/restore:** `backup.py`, `backup_crypto.ps1` (scheme, tag check before decryption, key on stdin only), the registry `tools` section and `launcher.run_tool` (the second fixed launcher form: is it still only the fixed launcher? pin checked before every run?), `keystore.BackupKey` (only the wiring reads it), the guard on local and offsite destinations, retention (deletes only exact backup names), `set-backup-key.ps1` (the one approved secret display), `restore-jarvis.ps1` / `jarvis-backup-lib.ps1` (tag before any write, R3, truthful report), `unpack-backup`.
- **test-critical:** a real persisted CRITICAL alert through the normal router, escalation and phone acknowledgement, labelled TEST.
- **Go-live checklist review:** section 11, against D24 and D30 #3.
- **Suggested commands:** `python -B -m unittest discover -s 40_TESTS -t 40_TESTS`, again with `JARVIS_GUI_LIVE=1`; `powershell -NoProfile -ExecutionPolicy Bypass -File 40_TESTS\test_setup_dev_venv.ps1` (and with `pwsh`); `python -B 40_TESTS\stress_first_access.py --rounds 200`; `python -B 40_TESTS\soak_step4.py --minutes 30`; `python -B 40_TESTS\golive_simulation.py`.
