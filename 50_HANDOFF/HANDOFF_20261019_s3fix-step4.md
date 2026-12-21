# Handoff: S3 fixes + D22 Step 4 (Jarvis v1: alerts, dead-man's switch, digest, deploy/rollback, logon service)

Date: 2026-10-19. Builder: Claude Code (Opus 5.5), machine CJ, Python 3.12.10, Windows PowerShell 5.1 and PowerShell 7.6.7.
Answers: `60_AUDIT/AUDIT_20261019_d27-step3.md` (S3-1 HIGH, S3-2..S3-5 MEDIUM, the CLI flake) and CJ's Step 4 brief.
Range: `b755584..HEAD`. Gate: D29 (one combined Codex audit of the S3 fixes and Step 4).
Evidence labels: **CONFIRMED** = I ran it and saw the result. **UNVERIFIED** = code exists, not run. **HYPOTHESIS** = a possible explanation, not proven.

## 1. In plain words

- **The five problems Codex found are fixed, each with a test that failed before the fix.** Jarvis now runs only code you approved, with nothing planted next to it able to sneak in; resuming a parent brings its children back; the record of what Jarvis did can't be overwritten; a crash inside the health check stops the heartbeat; and the watcher follows the AITOOLS drive to a new letter.
- **The test that sometimes failed is explained and fixed.** When Jarvis and the command line opened a brand-new database at the same instant, one of them gave up at once. It now waits up to 30 seconds. 200 tries: 16 failures before, none after.
- **Jarvis v1 is built.** It emails you when something breaks and also pushes urgent problems to your phone, repeating until you press Acknowledge (on the phone, the dashboard or the command line). It pings an outside watchdog every 5 minutes only while it is really healthy, sends a plain morning summary at 7:00, and writes a suggested fix in your inbox when a helper keeps failing. Every message comes from fixed templates, so it goes out with every AI service down; no AI is used anywhere.
- **It runs only from a checked release on C:**, never from this development folder. A deploy script copies a Codex-approved release, checks every file against git, runs its tests, backs up the database and switches over in one step; a rollback goes back. A logon task starts it when you log on.
- **Nothing real has been sent or installed.** Every email, push and heartbeat in the tests went to fakes; `C:\Jarvis` does not exist; no task is registered; no secret is stored. Going live is the checklist at the end, when you are ready.

## 2. Part A: the S3 fixes and the CLI flake

| Item | Fix | Test (failing run before the fix) | Commit |
|---|---|---|---|
| S3-1 HIGH | Registry format 2: a service approves whole package folders; the pin covers every `.py` in them. Recomputed at registry load (held + logged `at=load`) and right before every start and restart. A stdlib-named module or folder in the code root is refused (`shadowed`). Services run `python -I -B -c BOOT`: only the standard library on `sys.path`; one finder loads only the approved names, from `.py` source only (no planted or cached `.pyc`, no `.pyd`). | `test_runtime_pin.py` (the audit's `datetime.py`, the optional-import fixture inside and outside the package, a compiled-only module, a file added or removed between starts, a changed tree at load, the interpreter's flags and path) - `70_LOGS/s3_1_before.txt` | `5d7a37f` |
| S3-2 | The core tracks every service's effective (inherited) pause each tick; when it clears, a descendant the pause had stopped comes back; its own pause, failed or held state is kept. | `test_runtime_inherited.py` (3-level tree, independently paused child, failed child, denied child-only resume, engine resume) - `s3_2_before.txt` | `7269795` |
| S3-3 | Migration 4: a BEFORE INSERT trigger refuses a reused id (INSERT OR REPLACE, REPLACE, upserts); every connection sets `recursive_triggers=ON`. Wording: **application/SQL-level append-only; a same-user program controlling the DB file is out of scope (D27).** | `test_runtime_actionlog.Table.test_replace_and_upsert_cannot_overwrite_a_row` - `s3_3_before.txt`; the audit's own probe now refused (`s3_3_audit_probe_rerun.txt`) | `5bec92e` |
| S3-4 | Each self-check part is wrapped; an exception is that part's failure and a degraded health row is written; a scheduler-level error in the job writes `degraded, error=<type>`; the heartbeat reads only the newest health row. | `test_runtime_selfcheck` (healthy then an exception in alert/DB/state; job-level error) - `s3_4_before.txt`; audit probe now `None` (`s3_4_audit_probe_rerun.txt`) | `953e5b3` |
| S3-5 | `mount.locate` returns the one AITOOLS volume; the root moves onto its current letter unless already on that letter or that same volume (GUID and serial); nothing is read with zero or several AITOOLS volumes. | `test_runtime_watcher` (E: with T: reused, zero, several, folder mount) - `s3_5_before.txt`; audit probe now watches `E:` (`s3_5_audit_probe_rerun.txt`) | `8801921` |
| CLI flake | **Root cause CONFIRMED:** `PRAGMA journal_mode=WAL` on a brand-new file fails at once with "database is locked" while another opener is in its first write (SQLite does not wait on the busy timeout for it; a 4-line probe showed the refusal after 0.00 s with timeout=30). The store retries for at most 30 s. The CLI test now reports a dying core thread instead of timing out silently. | `40_TESTS/stress_first_access.py`: before 16/200 failed (`cli_flake_stress_before.txt`), after 0/200 (`cli_flake_stress_after.txt`); the CLI test 20/20 OK (`cli_flake_repeat20.txt`); deterministic tests in `test_engine_db` | `fcc504f` |

Also fixed while building (CONFIRMED by tests): a resume of a failed helper landing in the same tick it failed was never seen by the core (Step 3 code, `154c567`); a rollback could have picked a release that had just failed to start (`3292a9f`, before it was committed); and a real deploy could never have passed its own test step, because an export of only `20_SRC` and `40_TESTS` cannot run this repo's suite, so a release is now staged as a full clone (`a317114`).

## 3. Decisions recorded (`1ecaa76`)

- **D29** (parity map): Step 4 started before a READY re-audit of S3; this audit covers both.
- **CJ's Step 3 answers** (parity map under D23, STEP3_DESIGN section 13): watcher git queries are part of the read-only collector inside its Job Object; "approved by commit" is strict in Step 4 (release folder only); timings 300 s / 300 s / 5 per hour; network drift that freezes on hover or with a panel open, still with reduced motion; a template proposed-fix task.

## 4. Part B: Step 4 components (design `10_DOCS/STEP4_DESIGN.md`, `846e748`)

| # | Component | Main files | Commit |
|---|---|---|---|
| 1 | Alert model and router (migration 5, config `alerts`, templates, routes, dispatch job) | `alerts.py`, `db.py`, `config.py`, `registry.json` | `14116ce`, `675b4ea` |
| 2 | Dedupe, rate limit, quiet hours, live-production mode | `alerts.py` | `3276b9a` |
| 3 | Escalation and acknowledge (GUI, CLI `ack`, phone via ntfy button + polled `<topic>-ack`) | `alerts.py`, `cli.py` | `8c3377e` |
| 4 | Email adapter (Gmail SMTP over TLS, own address only) + `AlertSecrets` | `channels.py`, `keystore.py` | `d2d1b5b` |
| 5 | ntfy adapter (own topic only; ack polling) | `channels.py` | `6d8b3b1` |
| 6 | Heartbeat sender (OK / PAUSED / withheld) + alert-path readiness | `heartbeat.py`, `channels.py`, `alerts.py` | `31bc2df` |
| 7 | Digest builder and daily job; node summaries; watcher needs/summary fields and a 30 s drive check | `digest.py`, `aitools_watcher.py` | `67dd11d` |
| 8 | Proposed-fix task writer | `tasks.py` | `154c567` |
| - | WARN alert on an unexpected restart (D24 item 2's one email) | `supervisor.py`, `core.py` | `6a787d1` |
| 9 | Deploy, rollback, manifest checks; strict release-folder runtime; `run_jarvis.py` | `release.py`, `cli.py`, `30_SCRIPTS/jarvis_release.py`, `jarvis-deploy-lib.ps1`, `deploy-jarvis.ps1`, `rollback-jarvis.ps1` | `3292a9f` |
| 10 | Logon task install/uninstall | `jarvis-task-lib.ps1`, `install-jarvis-task.ps1`, `uninstall-jarvis-task.ps1` | `0ef7e3e` |
| 11 | Secrets and test-alert scripts; CLI `test-alert`; secret-sink test | `jarvis-secrets-lib.ps1`, `set-alert-secrets.ps1`, `send-test-alert.ps1` | `f356695` |
| 12 | Doctor additions | `cli.py` | `d0a991c` |
| 13 | GUI: alerts panel, toggles, health tile, suggested fixes in the inbox, node summaries, drift | `jarvis_gui/runtime.py`, `server.py`, `static/alerts.js`, `network.js`, `index.html`, `app.css`, `app.js` | `e54655e` |
| - | End-to-end acceptance; soak script; scripts README | `test_step4_e2e.py`, `soak_step4.py`, `30_SCRIPTS/README.md` | `7731fbf`, `4993da8` |
| - | Releases staged as a full clone at the tag | `jarvis_release.py`, `deploy_support.py` | `a317114` |

## 5. D24 Step 4 acceptance

| # | Item | Result | Test / evidence |
|---|---|---|---|
| 1 | Unplugged at start: one `not_mounted_here`, no alert in 30 min; plug -> `mounted(T)` within 60 s; unplug within 60 s; all in SQLite on C: | **PASS with injected volumes**; physical plug on the host UNVERIFIED | `test_digest.MountTiming` (fake clock: one row in 30 min, no alert, each change seen at the next 30 s check, full run at once on mount) |
| 2 | `taskkill` the fixture -> exit logged, restart, one alert email | **PASS (fakes)** | `test_step4_e2e.test_one_kill_gives_exit_restart_and_exactly_one_email` (real fixture killed with `os.kill`; exactly one email) |
| 3 | Template-first (all providers down), dedupe and rate limit, ack stops escalation, push for CRITICAL | **PASS (fakes)** | `test_alerts_model` (wrapper patched to fail: still sent), `test_alerts_policy`, `test_alerts_escalation`, `test_channels_push` (button -> ack), `test_step4_e2e` |
| 4 | A failing self-check stops the heartbeat | **PASS (fakes)** | `test_heartbeat`, `test_step4_e2e` (no ping after the failure; `withheld` logged) |
| 5 | Clicking a node gives an accurate summary without raw logs | **PASS (data)**; seen in a browser: UNVERIFIED | `test_digest.NodeSummaries`, `test_gui_step4.test_suggested_fixes_and_node_summaries` (the Use tab's first line) |
| 6 | Release qualification and rollback: f.3 (a)-(e), U4 fail-fast x3, first deploy | **PASS on disposable roots and a fixture repo**; on DRABSNARGS-PC with the real repo: UNVERIFIED | (a) plain tag refused, nothing staged; (b) moved tag refused; (c) the repo unchanged by a deploy (fixture repo; the real T: repo is only read by `git clone`); (d) failed start switches back; (e) R3 restore with a non-empty WAL gives the backup's exact count; U4: pass, failing test, wrong N; first deploy with no DB: `test_deploy.py`, `test_deploy_ps.py` (26 checks in PS 5.1 and 7) |
| 7 | Nightly encrypted backup to C: and offsite, never T:, restore test | **NOT BUILT** | Not in this session's component list; offsite target (6.13) and key custody (6.14) are CJ's |

D24 says Step 4's tests run "on DRABSNARGS-PC from a deployed C: release". Everything above ran from this repo with fakes and disposable roots, by instruction; the deployed run is the go-live checklist (section 11).

## 6. Test results

All runs below are on the final code (`a317114`, with this handoff and the final RESUME in place; the live runs check RESUME's plain wording). The same four runs on `4993da8` were also 587 OK, exit 0 (`70_LOGS/step4_*_at4993da8.txt`).

| Run | Result | Log |
|---|---|---|
| Full suite, non-live, run 1 | `Ran 587 tests`, `OK (skipped=16)`, `exit=0` | `70_LOGS/step4_nonlive.txt` |
| Full suite, non-live, run 2 | `Ran 587 tests`, `OK (skipped=16)`, `exit=0` | `70_LOGS/step4_nonlive_run2.txt` |
| Full suite, `JARVIS_GUI_LIVE=1`, run 1 | `Ran 587 tests`, `OK (skipped=7)`, `exit=0` | `70_LOGS/step4_live.txt` |
| Full suite, `JARVIS_GUI_LIVE=1`, run 2 | `Ran 587 tests`, `OK (skipped=7)`, `exit=0` | `70_LOGS/step4_live_run2.txt` |
| PowerShell venv-guard tests, 5.1 / 7 | `RESULT: PASS (39 checks)` each, `exit=0` | `70_LOGS/step4_ps51.txt`, `step4_ps7.txt` |
| New PowerShell tests (inside the suite), both shells | deploy 26, task 20, secrets 14 checks PASS each | the live/non-live logs above |
| Legacy subset, 3 runs | each `Ran 22 tests`, `OK (skipped=5)`, `exit=0`, isolation IDENTICAL | `70_LOGS/step4_legacy_x3.txt` |
| 30-minute soak (22:31-23:01) | `RESULT: IDENTICAL, NO NETWORK`, exit 0: 14 repos and 109,474 files unchanged, 6 watcher runs (ok), 6 self-checks, 6 heartbeats (`sent_ok`, to spy channels), 60 dispatch runs, 30 TCP-table samples, 0 non-loopback attempts | `70_LOGS/step4_soak.txt` |
| Earlier 30-minute soak (20:31-21:01) | reported DIFFERENT only because my own checkpoint changed this project's `RESUME.md` during the window; otherwise clean; rerun above | overwritten by the rerun; recorded in commit `8dfd344` |
| The release's own suite from an export of 20_SRC + 40_TESTS only | `Ran 552`, 6 failures, 10 errors: it needs the whole checkout -> staging changed to a clone (`a317114`) | `70_LOGS/step4_u4_export_try.txt` |
| The release's own suite from a clone at HEAD (the D4 step's situation) | `Ran 587 tests`, `OK (skipped=16)`, exit 0 | `70_LOGS/step4_u4_clone_try.txt` |

Skips: non-live 16 (5 legacy needing packages/hardware/network, 2 file-symlink cases without privilege, 9 live-only); live 7 (the 5 legacy and the 2 symlink cases). The suite grew from 473 (the audit's count) to 587.

## 7. Proofs

All **CONFIRMED** on this machine:
- **T: over 30 minutes:** the soak above, `IDENTICAL` across 14 repos and 109,474 files (outside `.git`, `node_modules` and this project's `70_LOGS`).
- **14-repo read-only proof:** the live suite runs wrote `gui_alpha_readonly_proof_*.txt`, `RESULT: IDENTICAL`; the live watcher test: 14 repos and 199 project files unchanged, every write under the temp data root, only read-only git queries.
- **No real network:** the soak's audit hook and TCP samples (0 non-loopback); every test of a channel uses a fake transport with sockets refused by an audit hook; `production.py` is imported by no test.
- **C: proof** (`70_LOGS/step4_c_proof.txt`): `C:\Jarvis` False, `C:\JarvisDev` False, scheduled tasks named like Jarvis: 0, `schtasks /Query /TN JarvisEngine`: not installed.
- **Nothing left behind:** no `jx-*` folder in `%TEMP%` and no python process running `jarvis_services`, `fx_services`, the demo or a soak after the last run. Four `jx-*` folders left by my own failed test setups earlier today were found and removed with `remove_fixture`, and the test bases now register their cleanups at once so that cannot recur; the trial export and clone folders and the demo folders were mine and removed.
- **Paths written by this session's experiments:** `jx-*` folders in `%TEMP%` (all removed), this session's scratchpad, and `70_LOGS`.

## 8. CONFIRMED vs UNVERIFIED

**CONFIRMED** (run and seen): everything marked PASS in sections 2 and 5 and the runs in section 6; the real watcher starts and runs under the new isolated launcher (the soak's watcher runs, all `ok`, against the real `T:\010_AITOOLS`); the in-place junction retarget (`FSCTL_SET_REPARSE_POINT`) on disposable folders; the read-only `schtasks /Query` answer "not installed"; one screenshot of the Board showing the new alerts section (health tile, both toggles, "No open alerts") against the demo before Chrome closed.

**UNVERIFIED**, with the step that settles it:
- **Real email, push, heartbeat and acknowledgement from the phone.** Settle: go-live steps 2-3; expect `sent` three times, the email and the push on the phone, the check green on Healthchecks; then press Acknowledge on a test push of a CRITICAL alert.
- **ntfy's http action posting to `<topic>-ack` and the JSON poll format** (from memory of ntfy's docs, no network used). Settle: the phone acknowledgement above; `jarvis_engine status` shows `ack` by `cj_phone`.
- **Healthchecks storing the `PAUSED` body** (HYPOTHESIS from its docs). Settle: pause Jarvis, wait one interval, open the check's event log.
- **Gmail SMTP with an app password on 465.** Settle: go-live step 3.
- **Deploy, rollback and the task on the real machine.** Settle: go-live steps 4-7.
- **The scheduled task running `pythonw` as CJ, and Credential Manager readable from it** (Phase 0 f.4 assumption). Settle: go-live step 7; `doctor` shows the four secrets stored and a heartbeat sent.
- **Visual:** pulses, the drift freezing under the pointer, the alerts panel with an alert, 390 px width, reduced motion. Settle: `python -B 40_TESTS\demo_step3.py`, open the page in Chrome with those settings (the extension was not connected for the rest of this session).
- **Physical unplug/plug of AITOOLS** (now within 60 s). Settle: go-live step 8.

## 9. Known issues and limitations

- `registry.json` must be re-pinned in every change that touches `jarvis_engine`, `jarvis_gui` or `jarvis_services` (the pin now covers whole package trees). `test_runtime_registry` fails until it is.
- Changing any file in an approved tree holds every service that approves that tree (by design).
- A WARN email goes out for every unexpected restart (deduped 15 min). Builder's default.
- The watcher's summary now copies each project's plain summary and up to 5 Needs-you items (capped) into Jarvis's own folder on C: for the digest; the digest emails them to CJ's own address only.
- A rollback picks the previous release that never failed to start; a release that failed to start is recorded and skipped.
- The backup (D24 item 7) is not built.
- The doctor's task check starts `schtasks.exe /Query` (read-only, CJ-run command). It is the fourth spawn site in the gate test.
- `READY WITH MINOR FIXES` is not accepted by the qualify step (f.3 allows it with listed fixes); only `READY`.
- Open issues in RESUME are otherwise unchanged (R7-1 accepted risk, legacy data path, autocrlf, and others).

## 10. Needs CJ decision

1. **Dispatch Codex** for the combined audit below (D29).
2. **Numbers** (builder's defaults in `default_config.json`): escalate every 15 min up to 8 times; 15-minute dedupe; 10 emails and 20 pushes per hour; quiet hours 22:00-07:00; digest 07:00; mount check every 30 s; a WARN email on each unexpected restart.
3. **Phone acknowledgement path** (open question 6.15 for acks): the ntfy button posts to `<topic>-ack` and Jarvis polls it outbound. Confirm that is acceptable as part of grant (b).
4. **The doctor's read-only `schtasks /Query`**: confirm, like the watcher's git queries.
5. **Backup (D24 item 7)**: offsite target (6.13) and where the encryption key lives (6.14), so it can be built.
6. **The 14 project descriptions** and the other open items from earlier rounds are unchanged (RESUME).

## 11. GO-LIVE CHECKLIST FOR CJ

Each step in order; each says what you should see. Nothing here has been run.

1. **Create the three accounts.** (a) Gmail: Google Account -> Security -> 2-Step Verification on -> App passwords -> create one named "Jarvis"; you see a 16-letter password once. (b) ntfy: install the ntfy app on your phone; you will subscribe to the topic in step 2. (c) Healthchecks.io: create a free account and a check named "Jarvis" with period 5 minutes and grace 10 minutes; copy its ping URL (`https://hc-ping.com/...`).
2. **Store the secrets:** `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\set-alert-secrets.ps1`. Type your address, the app password, press Enter at the topic (it makes one and shows it once; subscribe to it in the ntfy app now), paste the ping URL. Expect `stored` four times.
3. **Test the channels:** `...\30_SCRIPTS\send-test-alert.ps1`. Expect `email: sent`, `push: sent`, `heartbeat: sent`, then the email in your inbox, the push on your phone and the Healthchecks check green.
4. **Tag a release after Codex says READY:** once the audit file is committed, `git tag -a v1.0.0 -m "Jarvis v1`n`nAudit: 60_AUDIT/<that file>.md`nTests: 587"` (the count from the release's own non-live run) and `git push origin v1.0.0`. Expect the tag on GitHub.
5. **Deploy:** `...\30_SCRIPTS\deploy-jarvis.ps1 -Tag v1.0.0`. Expect `DEPLOYED v1.0.0 (previous: ; started: False)` and `C:\Jarvis\releases\v1.0.0`; anything else prints `DEPLOY FAILED (<step>): <why>`.
6. **Install the logon task:** `...\30_SCRIPTS\install-jarvis-task.ps1` (a normal, non-admin prompt). Expect `INSTALLED JarvisEngine: ...pythonw.exe -I -B "C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py" --home "C:\Jarvis\home" core`.
7. **Start it and confirm the first heartbeat:** `Start-ScheduledTask -TaskName JarvisEngine` (or log off and on). Within 5 minutes: `python -B C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py --home C:\Jarvis\home doctor` shows the four secrets stored, "this code runs from release v1.0.0", the task Running, and the last heartbeat `sent_ok`; the Healthchecks check shows a new ping.
8. **Optional physical check:** unplug AITOOLS for a minute and plug it back; `... status` shows `watch not_mounted_here` then `watch mounted` within a minute each.

## 12. Files touched (b755584..HEAD)

- `10_DOCS/`: `OPENJARVIS_PARITY_MAP.md` (D29, Step 3 answers), `STEP3_DESIGN.md` (section 13), new `STEP4_DESIGN.md`.
- `20_SRC/jarvis_engine/`: new `alerts.py`, `channels.py`, `heartbeat.py`, `digest.py`, `tasks.py`, `release.py`, `run_jarvis.py`; changed `registry.py`, `registry.json`, `launcher.py`, `supervisor.py`, `core.py`, `db.py`, `actionlog.py`, `selfcheck.py`, `scheduler.py`, `control.py`, `config.py`, `default_config.json`, `keystore.py`, `cli.py`, `production.py`.
- `20_SRC/jarvis_services/`: `aitools_watcher.py`, `mount.py`.
- `20_SRC/jarvis_gui/`: `runtime.py`, `server.py`, `static/alerts.js` (new), `network.js`, `index.html`, `app.css`, `app.js`.
- `30_SCRIPTS/`: new `jarvis_release.py`, `jarvis-deploy-lib.ps1`, `deploy-jarvis.ps1`, `rollback-jarvis.ps1`, `jarvis-task-lib.ps1`, `install-jarvis-task.ps1`, `uninstall-jarvis-task.ps1`, `jarvis-secrets-lib.ps1`, `set-alert-secrets.ps1`, `send-test-alert.ps1`; `README.md`.
- `40_TESTS/`: new `test_runtime_pin.py`, `test_runtime_inherited.py`, `stress_first_access.py`, `alert_support.py`, `test_alerts_model.py`, `test_alerts_policy.py`, `test_alerts_escalation.py`, `test_channels_email.py`, `test_channels_push.py`, `test_heartbeat.py`, `test_digest.py`, `test_tasks.py`, `deploy_support.py`, `test_deploy.py`, `test_deploy_ps.py`, `test_deploy_scripts.ps1`, `test_task_ps.py`, `test_task_scripts.ps1`, `test_secrets_ps.py`, `test_secrets_scripts.ps1`, `test_alert_sinks.py`, `test_gui_step4.py`, `test_step4_e2e.py`, `soak_step4.py`; changed `runtime_support.py`, `test_runtime_*` (registry, approvals, actionlog, selfcheck, watcher, cli, core, killswitch), `test_engine_db.py`, `test_step2_gates.py`, `test_gui_v02.py`.
- `50_HANDOFF/` this file; `RESUME.md`.
- Not touched: `CLAUDE.md`, `AGENTS.md`, `10_DOCS/LEGACY_CLAUDE_20260525.md`, `10_DOCS/ENGINE_NOTES.md`, `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md`, the legacy code.
- No 30_SCRIPTS script was run for real; nothing installed; no real email, push, heartbeat, provider call or Credential Manager write; no task registered; `production.py` not imported by any test; network only git and 127.0.0.1.

## AUDIT SCOPE FOR CODEX

- **Range:** `b755584..HEAD`.
- **Part A (S3 fixes + the flake):** S3-1 (whole-tree pin over `registry.manifest`; `verify` at load and before every start/restart; the `BOOT` finder: only approved names, source-only; the stdlib shadow check; can anything planted in or beside an approved tree still run?), S3-2 (`Core._apply` with `_eff_prev`), S3-3 (migration 4 trigger + `recursive_triggers`; the reworded guarantee), S3-4 (`selfcheck.run`, the scheduler `on_error` hook, newest-row heartbeat), S3-5 (`mount.locate`, `rebase` by GUID and serial), the CLI flake (root cause and the bounded WAL retry; `stress_first_access.py`).
- **Part B (Step 4, against `10_DOCS/STEP4_DESIGN.md` and D24's Step 4 list):** template-first alerts with no model path; own channels only (recipient/topic refusal before the transport); escalation and acknowledgement (token hashing, refusal paths, the polled ack topic); quiet hours, live-production mode, dedupe, rate limit; the heartbeat only on the newest OK health row, PAUSED while paused, withheld otherwise; secrets never in any sink (`test_alert_sinks.py`); injected transports with real ones only in `production.py`; the digest's data (now including project summaries and Needs-you items); the proposed-fix task; release qualification, staging checked against git, manifests, the single-call junction switch, R3 restore, the strict release-folder runtime; the logon task definition; the scripts' fail-fast steps and refusals in both shells; the GUI's two new POST routes and their guards; the doctor's read-only task query; migration 5's action-log rebuild (rows and ids kept).
- **Suggested commands:** `python -B -m unittest discover -s 40_TESTS -t 40_TESTS`, again with `JARVIS_GUI_LIVE=1`; `python -B 40_TESTS\stress_first_access.py --rounds 200`; `python -B 40_TESTS\soak_step4.py --minutes 30`; `python -B 40_TESTS\demo_step3.py` for the page.
