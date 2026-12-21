# Audit: S3 fixes and Step 4 (Jarvis v1)

Date: 2026-10-20. Auditor: Codex. Builder: Claude Code.
Range reviewed: b755584..68df016a0933dd344c874d4133672e4b280936ec
Audited HEAD: 68df016a0933dd344c874d4133672e4b280936ec

## 1. Verdict

**NEEDS CORRECTIONS.**

| Part | Verdict | Reason |
|---|---|---|
| A: S3 fixes and CLI race | NEEDS CORRECTIONS | CONFIRMED: the original regressions are repaired, but a future-dated health row remains eligible for a heartbeat (S4-05). |
| B: Step 4 | NEEDS CORRECTIONS | CONFIRMED: deploy containment, pause enforcement during dispatch, automatic rollback and independent push escalation have gaps. Passing normal-path tests do not cover them. |

**Steps 1-4 are not collectively DONE; v1 is not cleared for CJ's go-live checklist.** This audit does not grant the outstanding combined READY gate under D28/D29. CONFIRMED: D24 also requires the deployed-host acceptance checks and a nightly encrypted backup/restore test; those are not completed here. Counts: **0 CRITICAL, 4 HIGH, 4 MEDIUM, 2 LOW**. Every finding below is CONFIRMED for the specified code path or disposable experiment; none asserts that real production damage occurred.

## 2. Findings, highest severity first

### S4-01 — HIGH — Deployment writes through pre-existing destination redirects

- **Files:** 30_SCRIPTS/jarvis-deploy-lib.ps1:31,102; 30_SCRIPTS/jarvis_release.py:141,149,152,326,352.
- **What happens:** the deploy-root check validates the textual path, not its resolved destination or volume. Staging follows a pre-existing releases junction. Backup/restore destinations likewise lack the runtime data-root containment checks. A C: spelling does not establish a C: destination.
- **Evidence / confidence: CONFIRMED.** codex_s4_deploy_path_probe.py used a qualified fixture tag and two disposable C: folders, with releases a junction to the second folder. An injected resolver identified that destination as AITOOLS. D0 returned no refusal, and stage wrote MANIFEST.json through the junction. The existing dataroot guard refused the same redirect. No link pointed toward T:, and no actual T: write was attempted.
- **Expected / fix:** refuse pre-existing redirects and protected-volume destinations before creating, cloning, backing up, moving or restoring anything. Apply resolved-path, reparse-point and injected volume-identity checks to the deployment destinations, including intermediate folders and backup files. Add this fixture regression. This is a static redirect, not D27's accepted late SQLite-sidecar race.

### S4-02 — HIGH — A pause during dispatch does not stop the remaining sends

- **Files:** 20_SRC/jarvis_engine/alerts.py:288,302,356; 20_SRC/jarvis_engine/scheduler.py:70.
- **What happens:** the scheduler checks pause once before entering the job. The dispatcher then polls and sends the batch without rechecking durable pause. Its synchronous network calls can also delay the next core tick.
- **Evidence / confidence: CONFIRMED.** codex_s4_policy_probes_final.txt: a fake push transport paused Jarvis through a separate real guarded connection after the first push. The same job still finished with durable=paused, pushes=3, emails=3. These were fake sends; the pause committed successfully.
- **Expected / fix:** after an in-flight operation returns, check the durable effective pause before starting each subsequent outbound operation, and stop the batch when paused. Keep dispatch work bounded so the core can supervise and apply controls promptly. Add a mid-batch pause test, not only a test that starts already paused.

### S4-03 — HIGH — Automatic failed-start rollback omits database recovery

- **Files:** 30_SCRIPTS/jarvis-deploy-lib.ps1:124-135; compare manual R3 at :153-166.
- **What happens:** after a new release fails its start check, deploy switches current back and starts the old release without restoring the pre-deploy database if a migration occurred. A thrown StartEngine exception bypasses that recovery branch altogether. The recovery start is not verified, and the error text says switched back even when the switch returned failure.
- **Evidence / confidence: CONFIRMED.** codex_s4_deploy_probe.ps1 injected every release step and task action. A simulated schema 4-to-5 migration followed by failed startup selected v1.0.0 again with schema still 5; no restore-db call occurred. The simulated old engine could not open it. A task-start exception left current=v1.0.2 with no mark-failed or rollback call. No production task or database was used. Existing tests cover switching back without this migration failure.
- **Expected / fix:** handle both thrown start errors and timeout failures through a checked recovery path: stop, restore the compatible pre-deploy DB set when necessary using R3, switch, start and verify the previous release. Check all native results and report the actual recovery outcome. Test a migrating release that fails before reporting core_start.

### S4-04 — HIGH — Failed email suppresses repeat pushes for an urgent alert

- **File:** 20_SRC/jarvis_engine/alerts.py:360-363.
- **What happens:** escalation is considered only when no initial channel remains due. If the first push succeeds but email continues failing, email remains due forever and the already-working push channel never repeats.
- **Evidence / confidence: CONFIRMED.** codex_s4_probes.txt: one CRITICAL alert, fake email returning auth_error, successful fake push, four passes more than 15 minutes apart: push calls=1, email calls=4, escalations=0. The ordinary both-channels-succeed escalation tests pass.
- **Expected / fix:** schedule repeat pushes independently of pending initial email delivery. Keep each channel's due state, escalation interval and rate limit independent. Add the partial-channel-outage regression.

### S4-05 — MEDIUM — Future health timestamps are accepted as current health

- **File:** 20_SRC/jarvis_engine/selfcheck.py:70-79.
- **What happens:** the age test rejects only ages greater than 900 seconds. A negative age is accepted. A backward clock adjustment can therefore leave a previously written future row eligible; wall-clock scheduling can also postpone the next check after such an adjustment.
- **Evidence / confidence: CONFIRMED** for heartbeat eligibility: codex_s4_probes.txt inserted a newest OK row one year ahead in a disposable database; heartbeat_payload returned status=OK. The actual system clock was not changed.
- **Expected / fix:** fail closed for a negative age beyond an explicitly allowed clock tolerance, malformed timestamps and invalid timezone information. Test future, stale and invalid rows alongside newest-degraded-row refusal.

### S4-06 — MEDIUM — A held morning digest is dropped until the next day

- **Files:** 20_SRC/jarvis_engine/digest.py:171-174; 20_SRC/jarvis_engine/scheduler.py:83-87.
- **What happens:** live-production hold returns ok, and the scheduler advances the daily slot. Turning the mode off does not release that morning's pending summary. A send failure similarly consumes the daily slot.
- **Evidence / confidence: CONFIRMED.** codex_s4_policy_probes_final.txt: digest held at 07:00; next_due became 2026-10-21 07:00. Mode turned off at 07:01: email calls remained zero. The design says it waits until the mode is turned off.
- **Expected / fix:** preserve a pending digest and retry/release it when allowed, while preventing duplicate successful daily sends. Test hold, release, failure and restart.

### S4-07 — MEDIUM — Secret setup prints the generated ntfy bearer secret

- **Files:** 30_SCRIPTS/jarvis-secrets-lib.ps1:57; 30_SCRIPTS/set-alert-secrets.ps1:91.
- **What happens:** pressing Enter for a generated topic embeds its plaintext in the returned status and prints it. This contradicts this audit's requested never-prints-secrets criterion and the design's stored-only output claim. The handoff does disclose the one-time display, so this is a requirements inconsistency as well as an output sink gap.
- **Evidence / confidence: CONFIRMED** by the exact return/Write-Host path and the injected PowerShell tests, which extract the generated topic from that return string. No real secret was stored. ntfy documents that the topic functions as a password: [ntfy publishing documentation](https://docs.ntfy.sh/publish/).
- **Expected / fix:** under the stated no-print requirement, have CJ choose/subscribe to the topic first and enter it with no echo; return only status. Alternatively obtain an explicit decision changing that requirement before retaining a secret-display workflow. Extend sink coverage to this setup branch; current application sink tests do not cover its console output.

### S4-08 — MEDIUM — Recovery commands in alerts are not runnable from the normal working folder

- **Files:** 20_SRC/jarvis_engine/alerts.py:64,75,86,124; 20_SRC/jarvis_engine/tasks.py:56.
- **What happens:** the templates instruct CJ to run python -B -m jarvis_engine, but deployment does not install that package into the interpreter's module search path. The logon task's working directory is C:/Jarvis, not the release's 20_SRC folder.
- **Evidence / confidence: CONFIRMED.** codex_s4_ui_probe.txt ran the exact module-help form from a disposable C: working folder: exit 1, No module named jarvis_engine. The isolated module-help check from the project root also failed. The checked entry-point script adds the source folder itself; these template commands do not use it.
- **Expected / fix:** render recovery commands through C:/Jarvis/current/20_SRC/jarvis_engine/run_jarvis.py with --home C:/Jarvis/home, as the handoff's doctor command already does. Test the displayed command from an ordinary C: working directory without PYTHONPATH.

### S4-09 — LOW — Health tile can remain green with no running core

- **Files:** 20_SRC/jarvis_gui/runtime.py:215; 20_SRC/jarvis_gui/static/alerts.js:78.
- **What happens:** the tile's green condition uses the last health code and last successful heartbeat outcome, without requiring a live core or fresh timestamps. A separate sentence warns that the core is not running, but the tile still says healthy and stays green.
- **Evidence / confidence: CONFIRMED.** codex_s4_ui_probe.txt returned ok=True, core_running=False and text=Jarvis is healthy; the exact JS green condition evaluated true. No browser rendering was claimed.
- **Expected / fix:** derive the overall tile status from liveness and freshness as well as the last outcomes; distinguish historical success from current health. Add stopped-core and stale-row coverage.

### S4-10 — LOW — Failure alert reports the dedupe count as restart attempts

- **Files:** 20_SRC/jarvis_engine/alerts.py:62,115; 20_SRC/jarvis_engine/core.py:83-86.
- **What happens:** the max_restarts template uses alert.count, which counts alert occurrences, not supervisor restarts. A newly raised failure alert normally has count=1 regardless of actual restart attempts.
- **Evidence / confidence: CONFIRMED.** codex_s4_restart_text_probe.txt set a non-started fixture node's recorded restarts to 5 and invoked the real failure callback. The alert said restarted it 1 times within an hour. No service was launched or message sent.
- **Expected / fix:** persist/render the real restart count and window, or omit the numeric claim. Keep the dedupe count separate and test the message against supervisor state.

## 3. Part A status, re-verified

| Item | Result and independent evidence |
|---|---|
| S3-1 | CONFIRMED fixed for tested import cases. Whole .py trees are pinned; load and each launch/restart call verify. Shipped datetime shadow is held. New package source and between-start changes are refused with held/log records. Optional modules outside declared packages, project .pth files and source-less cached bytecode did not execute. A new namespace source tree changed the pin and was held. Interpreter tests verify -I -B and restricted paths. |
| S3-2 | CONFIRMED fixed. Updated saved parent/child probe recovered both children; suite tests also preserve independent pause/failed state and reject child-only resume beneath a paused parent. |
| S3-3 | CONFIRMED fixed. UPDATE, DELETE, INSERT OR REPLACE, REPLACE INTO, explicit reused id and ON CONFLICT DO UPDATE all refused. Store connections report recursive_triggers=1. GUI and CLI use Store; migration-only raw in-memory connections do not set the pragma, but the insert trigger still refuses replacement. Wording correctly limits protection to application/SQL append-only behavior under D27. |
| S3-4 | CONFIRMED original exception bug fixed: saved probe now writes degraded and returns no heartbeat. Newest row only is read. Scheduler-level self-check exceptions use Core._job_error. Future timestamps remain S4-05. A deliberately throwing fake heartbeat sender escapes into scheduler error handling rather than producing a success; direct probe did not invalidate health or add a heartbeat outcome. Real channel transport failures are categorized by the adapter. |
| S3-5 | CONFIRMED fixed for injected identities: saved probe rebases to E:. Tests cover reused old letter, same GUID/serial, zero/multiple volumes and ambiguous mounts; no collection on ambiguous/absent identity. Physical reassignment was not performed. |
| CLI first access | CONFIRMED: 200/200 stress rounds passed, no thread exceptions. Independent fresh-DB lock probe reproduced immediate raw WAL refusal after 0.000 s despite timeout=30; Store refused after 30.235 s, then opened normally once the lock was released. Retry has a 30 s deadline with up to a backoff interval of overshoot; it is not an exact 30.000 s wall-clock deadline. |

CONFIRMED: original saved probes were rerun unchanged where safe. The shipped-pin probe stops on its old selfcheck-only job-function list; the optional-import probe stops on removed Entry.files. The new pin probe uses current registry fields and JOB_FUNCTIONS. The old log probe now stops at the intended IntegrityError. These compatibility/expected-refusal results are not product regressions. The inherited-resume half was independently rerun in the updated probe. The old mutation controller writes fixture copies on T:, so it was read but not rerun under this session's C:-only fixture rule; the corresponding guarded-open regression test passed in all suites. Saved breakaway probe again returned Windows error 5 and Helper stopped: True.

## 4. Step 4 acceptance table

These are fixture/test results, not a claim that prohibited production acceptance was performed.

| D24 item | Re-verified result | Limit / exact settling test |
|---|---|---|
| 1: mount timing, unplugged 30 min, plug/unplug within 60 s | CONFIRMED: test_digest.MountTiming and watcher identity/process tests pass; injected 30-minute interval gives one absent-state event and no alert, changes are detected on the 30 s poll. | UNVERIFIED physical deployed check. After clearance, start the deployed task with AITOOLS absent, observe 30 min, connect/disconnect and run the deployed entry point with --home C:/Jarvis/home status; verify SQLite watch rows and <=60 s changes. |
| 2: killed fixture, exit, restart, one email | CONFIRMED: test_step4_e2e runs a real disposable service, kills it and verifies exactly one fake email. | UNVERIFIED real delivery; run the corrected deployed-host acceptance with CJ's own channels after clearance. |
| 3: templates, dedupe, limits, acknowledgement, CRITICAL push | CONFIRMED normal paths in test_alerts_*, test_channels_* and the end-to-end test; no provider dependency. GUI, CLI and phone acknowledgements are logged; invalid/replayed phone acknowledgements are refused. | Not complete: S4-02/S4-04 and setup sink S4-07. Real phone path remains UNVERIFIED; receive an actual persisted CRITICAL test alert after startup, tap Acknowledge and verify cj_phone acknowledgement with the deployed status command and no later repeat. |
| 4: failing health check stops heartbeat | CONFIRMED fake-channel heartbeat and end-to-end tests: OK, distinct PAUSED body, degraded -> withheld; shipped interval 300 s. | Future-row gap S4-05. UNVERIFIED external warning: after clearance stop the task, wait the configured period plus grace and confirm CJ receives the watchdog warning; restart and confirm recovery. |
| 5: accurate node summary without raw logs | CONFIRMED data/HTTP tests in test_digest.NodeSummaries and test_gui_step4; proposed fixes appear in inbox and action log without AI or code edits. | S4-08/09/10 qualify user-facing accuracy. UNVERIFIED visual layout: python -B 40_TESTS/demo_step3.py --port 8799; inspect desktop and 390 px Chrome, reduced motion, hover freeze and an open node panel. |
| 6: qualified release, rollback, U4, first deploy | CONFIRMED fixture qualification refusals, manifest checks, actual disposable junction retarget, R3 non-empty-WAL restore, first-deploy no-DB path; deploy PowerShell tests pass repeatedly in both shells. C: full clone runs all 587 tests successfully. | Not complete: S4-01/S4-03. UNVERIFIED actual task/deploy/rollback: after fixes and READY, run the handoff's deploy/install/start commands, then a controlled second-qualified-release rollback and verify the deployed doctor/status results. |
| 7: encrypted nightly C: and offsite backup plus restore | CONFIRMED NOT BUILT from design, source review and absence of an implementation/test in this change. | Required D24 gate, not an undisclosed coding defect. Recommend it block go-live unless CJ explicitly revises that gate. After implementation: run its disposable encrypted backup/restore acceptance and demonstrate restored DB integrity and expected rows from both copies. No existing command currently settles an unbuilt feature. |

CONFIRMED end-to-end fake acceptance was executed in all four required suites and the C: clone: kill through the restart limit -> CRITICAL -> fake push plus email -> repeat -> phone acknowledgement -> no more repeats -> logged actions -> failed self-check withholds heartbeat. It covers working channels, not S4-04's email outage.

CONFIRMED: Twilio is off, and enabling its flag is refused because no adapter exists. Recommend that it **not** block go-live with the agreed push/email arrangement; retaining it off is explicit in this design. Backup is different because D24 expressly requires it.

## 5. Full-clone, adapter, script and GUI review

- **CONFIRMED:** clone uses --no-hardlinks and checks the detached checkout against the qualified commit's tracked blobs. Local untracked secrets, data and audit logs are not copied. Initial clone 70_LOGS held only .gitkeep. This is a full Git clone: it retains Git history/objects/refs and an origin URL pointing to the source repo; it does not minimize .git internals. No claim is made that it purges historical secrets. The release's own tests currently depend on repository files/history.
- **CONFIRMED:** the C: clone's 587-test non-live suite passed from a disposable working folder/home; cleanup succeeded and clone pins resolved to its C: 20_SRC with no load problems. Non-live tests still query real T: volume metadata in test_engine_dataroot and test_runtime_watcher, so the literal claim that they never touch T: is too strong. Real-project collection is opt-in. No real C:/Jarvis data was created or used. S4-01 prevents a blanket deployment containment signoff.
- **CONFIRMED:** normal core CLI startup resolves its release root, verifies the manifest and refuses the dev tree. Service pins resolve under that release. The explicit one-off test-alert script runs its entry point from the dev checkout; it is not a deployed-core startup, and this differs from design section 9's current-release wording.
- **CONFIRMED:** adapters require injected transports. Real wiring is in production.py, read as source only. SMTP_SSL and HTTPS use ssl.create_default_context with certificate checks. Recipient/topic mismatch is refused before transport. Channels read through AlertSecrets, categorize transport failures and do not expose exception text. Application secret-sink tests cover DB/WAL/SHM, logs, digest, GUI-related data and tokens with fake markers; the secret-entry output exception is S4-07.
- **CONFIRMED:** task definition uses CJ's current account, Interactive logon, Limited privileges, pythonw -I -B and the C:/Jarvis/current entry point; one instance, no execution limit, three one-minute restarts, battery allowed. No Highest run level. Injected install/uninstall tests pass in PowerShell 5.1 and 7. Install checks the textual runtime root and entry point; it does not establish destination volume identity. Task scripts register/unregister through explicit main-script callbacks, not during these tests. Deploy/secrets label checks do not substitute for destination containment.
- **CONFIRMED:** alert routes share token, exact loopback Host/Origin, JSON and size checks. Acknowledgements/toggles are logged; JS inserts text through textContent. No new GUI launcher route was introduced. Motion code stops positional drift on hover/open panel/reduced motion; static tests pass. Seeing the rendered behavior remains UNVERIFIED as described in item 5 above.

## 6. Go-live checklist review

**CONFIRMED by tracing the scripts:** secrets -> explicit channel test -> qualified tag -> deploy -> task install -> start is a workable first-install order, after corrections and READY. The first deploy deliberately reports started=False before the task exists. The annotated tag needs the committed audit file, audited SHA and current exact test count. A READY WITH MINOR FIXES audit is rejected by the current qualifier; that stricter limitation is disclosed.

| Handoff step | Review |
|---|---|
| 1: accounts | Correctly includes Gmail 2FA, ntfy app, Healthchecks 5-minute period and 10-minute grace. These are already present, not missing steps. Confirm the Google account permits app passwords. |
| 2: secrets / phone subscription | Subscription is already included. Resolve S4-07 before recommending blank-topic generation under a no-print rule. Run as the same CJ account that will own the task. |
| 3: channel test | Explicit one-off send is correctly separate from autonomous runtime. It proves delivery only; current cmd_test_alert sends no phone acknowledgement action and persists no alert, so it cannot validate phone acknowledgement. |
| 4: tag | Correct order after committed READY audit; use actual count at the corrected release, not blindly 587 after new tests are added. |
| 5: deploy | First-install expected result matches the code; do not run until S4-01/S4-03 are fixed. |
| 6: install | Correct non-admin CJ account and Limited definition. Actual permissions and Credential Manager availability under that task remain unverified. |
| 7: start / doctor | Entry-point command is usable. A successful startup marker alone is not end-to-end monitoring acceptance: verify continued ticks, sent_ok and external receipt, then pause/PAUSED/resume and the phone ack path. |
| 8: physical test | The handoff calls this optional, but D24's physical deployed-host acceptance has not been waived. Do not describe all Step 4 gates as satisfied without that test or an explicit gate revision. |

**Missing steps to add before clearance:** configure and test the watchdog's notification destination to CJ, including deliberately missing a ping and confirming recovery; a persisted CRITICAL alert/phone acknowledgement test after runtime startup; the required encrypted backup/restore acceptance; recorded approval of the still-open defaults/phone path/doctor-query decisions. Plan deliberate downtime for the gap between test ping and first running task. Add a supported, explicit CRITICAL test command/fixture rather than presenting the current non-persistent test-alert as an ack test. Correct template commands and the deploy failure paths first.

**CONFIRMED documentation check, not real integration execution:** Google's documentation requires 2-Step Verification for app passwords ([Google](https://support.google.com/mail/answer/185833?hl=en)). ntfy documents JSON HTTP actions ([ntfy](https://docs.ntfy.sh/publish/#action-buttons)); Healthchecks documents POST-body storage ([ping API](https://healthchecks.io/docs/http_api/)) and additional grace after the expected period ([schedules](https://healthchecks.io/docs/configuring_checks/)). A PAUSED body is distinguishable in the event log; it does not itself mean the Healthchecks check has been administratively paused. Real account/app behavior is still UNVERIFIED.

## 7. Independent test record

CONFIRMED: commands used PYTHONDONTWRITEBYTECODE=1 and python -B -m unittest discover -s 40_TESTS -t 40_TESTS, with live mode unset for the first two and JARVIS_GUI_LIVE=1 for the last two. All output is saved. Unittest summary lines are below verbatim; buffered PowerShell summaries can appear after them. Each log's final exit line is shown.

| Log under 70_LOGS | Exact unittest summary | Final line |
|---|---|---|
| codex_s4_nonlive_1.txt | Ran 587 tests in 276.412s; OK (skipped=16) | exit=0 |
| codex_s4_nonlive_2.txt | Ran 587 tests in 301.918s; OK (skipped=16) | exit=0 |
| codex_s4_live_1.txt | Ran 587 tests in 284.986s; OK (skipped=7) | exit=0 |
| codex_s4_live_2.txt | Ran 587 tests in 331.402s; OK (skipped=7) | exit=0 |
| codex_s4_clone_probe.txt | Ran 587 tests in 256.246s; OK (skipped=16) | clone_suite_exit= 0; cleanup= []; exit=0 |
| codex_s4_stress.txt | rounds: 200; 200 ok; thread exceptions outside the rounds: 0 []; RESULT: NO FAILURE IN 200 ROUNDS | exit=0 |
| codex_s4_ps51.txt | RESULT: PASS (39 checks) | exit=0 |
| codex_s4_ps7.txt | RESULT: PASS (39 checks) | exit=0 |

CONFIRMED: every required full run reports, for both powershell.exe and pwsh.exe, RESULT: PASS (26 checks) for deploy, RESULT: PASS (14 checks) for secrets, and RESULT: PASS (20 checks) for task tests. Their Python wrappers assert each PowerShell child exit is zero. Those are injected/disposable tests, not real main-script execution. The clone run repeats these too.

CONFIRMED coverage limits: non-live skips include nine opt-in live tests, five legacy dependency/hardware/network cases and two privileged file-symlink cases; live skips retain the latter seven. ResourceWarnings for unclosed test file/scandir objects appeared, without test failures. The suites demonstrate their assertions; the independent probes demonstrate uncovered failures. No new 30-minute soak was run; the builder's saved soak is historical evidence, not independently repeated proof in this session. Exact repeat command: python -B 40_TESTS/soak_step4.py --minutes 30 --out 70_LOGS/codex_s4_soak.txt (uses spy channels and disposable data).

## 8. Read-only, C:, task and leftover proofs

**CONFIRMED preconditions:** RESUME.md read first; newest handoff read, then prior audit/probes, design, specified parity decisions and changed implementation/tests. Working folder was T:/010_AITOOLS/JARVIS-ENGINE; Get-Volume identified T: exactly as AITOOLS. Required git fetch succeeded after sandbox escalation. Initial tree was clean; HEAD and origin/main both equaled the audited SHA; 68df016 was in history. The full git log b755584..HEAD was listed. GIT_OPTIONAL_LOCKS=0 preceded Git work and was inherited by test subprocesses.

**CONFIRMED final proof:** codex_s4_before.json, prelive.json, postlive1.json, postlive2.json and final.json, compared in codex_s4_compare_final.txt / codex_s4_final_proof.txt:

- All 14 repo HEAD/status/index-time records identical; zero Git-query errors.
- All 200 project-file path/size/mtime records identical, excluding .git internals and 70_LOGS; these snapshots precede creating this report.
- C:/Jarvis=False and C:/JarvisDev=False throughout.
- Scheduled tasks matching *Jarvis*: zero throughout.
- Baseline and final jx-* temp folders: zero. Baseline and final Python processes: zero. Live run 2's boundaries also compare identical with zero of both.

CONFIRMED qualification: the pre-live-1 snapshot overlapped the deliberately running C: clone probe (two temp folders and three Python processes captured with command lines). They were gone after live run 1; they were active work, not unexplained leftovers. Baseline-to-final is identical. The first comparator treated PowerShell 5.1/7 punctuation sort-order differences as file differences; ordinal entry comparison corrected this, and the actual file records were identical. The initial intermediate output is retained with the corrected/final outputs. A final supplemental import probe explicitly injected an undeclared disposable C: folder onto sys.path before the unchanged BOOT filter: its planted module did not execute (codex_s4_pin_probes_final.txt, exit=0). The subsequent afterreport.json snapshot again showed zero temp folders, Python processes and Jarvis tasks, with both real C: roots absent; its 201st project file is this report.

CONFIRMED scope of writes: only this report is a tracked project change; probes/output are in ignored 70_LOGS, and fixtures were disposable C: temp folders. No production script main, task registration, real provider/alert/heartbeat, Credential Manager API call, claude spawn or production.py import was intentionally invoked; code/tests use fakes on these paths. No archive was accessed. Network access used Git, public documentation and loopback tests, not production integrations. File proofs compare metadata rather than full content hashes, and they do not prove absence of a write that restores all metadata. This is not a whole-machine packet capture.

## 9. Saved probes and what remains unverified

New probe/controller sources under 70_LOGS (each has saved output, directly or through its controller):

- codex_s4_snapshot.ps1; codex_s4_live_runs.ps1; codex_s4_final_proof.ps1; codex_s4_compare.py.
- codex_s4_probes.py; codex_s4_pin_probes.py; codex_s4_policy_probes.py.
- codex_s4_deploy_probe.ps1; codex_s4_deploy_path_probe.py; codex_s4_clone_probe.py.
- codex_s4_ui_probe.py; codex_s4_restart_text_probe.py; codex_s4_wal_probe.py.

CONFIRMED: saved originals were not edited. Existing stress_first_access.py and audit_step3_breakaway.py outputs are codex_s4_stress.txt and codex_s4_breakaway.txt. The final policy evidence is codex_s4_policy_probes_final.txt; its earlier output used the wrong connection for the probe's logger and was superseded after correcting the probe, without application changes. Full-suite, PowerShell, snapshot, comparison and clone logs named above are retained and ignored by Git.

**What works (CONFIRMED):** original S3 exploit cases now refuse or cannot import planted code; inherited recovery works; SQL action-log conflicts refuse; self-check exceptions degrade; volume identity rebasing works; the CLI first-access race did not recur in 200 trials. Normal fake-channel alert routing/policy/ack, TLS configuration, application sink checks, proposed-fix inbox/log records, manifest/tag refusals, actual disposable junction switching, manual R3 restore, task-spec tests and GUI HTTP guards pass independently.

**UNVERIFIED real integrations and installation:** intentionally excluded by CJ. After corrections, READY and authorization, exact entry commands are powershell -ExecutionPolicy Bypass -File T:/010_AITOOLS/JARVIS-ENGINE/30_SCRIPTS/set-alert-secrets.ps1; then send-test-alert.ps1 at the same path; deploy-jarvis.ps1 -Tag <qualified-tag>; install-jarvis-task.ps1; Start-ScheduledTask -TaskName JarvisEngine; python -B C:/Jarvis/current/20_SRC/jarvis_engine/run_jarvis.py --home C:/Jarvis/home doctor. Add the persisted CRITICAL ack acceptance described above; the current test-alert command cannot settle it. Actual rollback requires a second qualified release and powershell -ExecutionPolicy Bypass -File T:/010_AITOOLS/JARVIS-ENGINE/30_SCRIPTS/rollback-jarvis.ps1, followed by the deployed doctor/status checks and DB integrity/row comparison. None was run here.

**UNVERIFIED physical/visual/privileged cases:** exact tests are given in acceptance items 1 and 5. With Windows Developer Mode or suitable symlink privileges, rerun python -B -m unittest discover -s 40_TESTS -t 40_TESTS to settle the two skipped symlink cases. Legacy skipped cases need their stated dependencies/hardware/network first; those are outside this audit's allowed real-provider scope. No claim is made that merely removing a skip proves the hardware path.

**Commit boundary:** final test proofs were captured before this report existed. The authorized final commit/push intentionally changes this repository's HEAD and index; it is not part of the runtime read-only comparison. The final chat records the audit commit SHA and push result.
