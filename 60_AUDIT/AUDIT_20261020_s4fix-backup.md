# Audit: S4 fixes and D30 backup

Date: 2026-10-20. Auditor: Codex. Builder: Claude Code.
Range reviewed: 90cff81..f66a460c0c23c538244d9055a96b2caeff3e2aff
Audited HEAD: f66a460c0c23c538244d9055a96b2caeff3e2aff

## 1. Verdict

**NEEDS CORRECTIONS.**

CONFIRMED: the original fixes substantially improve v1, and all four required unrestricted suites pass. Independent probes nevertheless found a pre-existing backup sidecar link that SQLite writes through, a partially completed release switch with an inaccurate rollback report, an unenforced elapsed transport bound, and an unreported backup failure. The checklist also omits required deployed-host acceptance and contains inaccurate recovery expectations.

**Steps 1-4 are NOT collectively DONE pending only the manual go-live gates. v1 is NOT CLEARED for CJ's go-live checklist.** CONFIRMED: this report supplies no READY gate under D24/D28/D29. Counts: **0 CRITICAL, 1 HIGH, 4 MEDIUM, 1 LOW**. The HIGH finding was reproduced against a disposable canary, not production data.

## 2. Findings

### S4B-01 — HIGH — Backup snapshot opens an unchecked pre-existing SHM link

- **Files:** `20_SRC/jarvis_engine/backup.py:148`, `:236`, `:248`.
- **What happens:** CONFIRMED: work cleanup checks snapshot.db, bundle.zip and snapshot.db-journal, but omits snapshot.db-wal and snapshot.db-shm. `snapshot()` then opens the destination with raw sqlite3.connect and uses the backup API. An already present SHM hard link is reached by SQLite.
- **Evidence / confidence: CONFIRMED.** `codex_s4fix_sidecars.py`, outputs `codex_s4fix_sidecars.txt` and `codex_s4fix_sidecars_final.txt`: before invoking run_backup, the probe hard-linked snapshot.db-shm to a 131,072-byte C: canary. After the snapshot, the canary was 32,768 bytes with SQLite SHM data; the encryption callback was reached. The same static journal-link fixture was refused as unsafe_work and its canary remained unchanged. The WAL canary remained unchanged in the tested case, but its link was not refused. No link pointed at T:.
- **Expected:** CONFIRMED against D27/D30: refuse all pre-existing redirected or multiply linked snapshot DB/sidecar entries before SQLite opens anything. This is not the accepted milliseconds-of-open race: the link existed before run_backup.
- **Fix:** check the snapshot and all SQLite sidecars through the full entry guard before connecting; retain appropriate checks around cleanup and snapshot use. Add this static SHM case, and WAL/journal cases, to backup regression tests.

### S4B-02 — MEDIUM — A refused switch can already have changed current; manual rollback reports the wrong release

- **Files:** `30_SCRIPTS/jarvis_release.py:351`, `:354`, `:360`; `30_SCRIPTS/jarvis-deploy-lib.ps1:259`.
- **What happens:** CONFIRMED: switch retargets current before _append_history checks history.json and history.json.tmp. An unsafe history destination therefore causes refusal after the release has changed. Manual rollback assumes a failed native switch left current at the original release.
- **Evidence / confidence: CONFIRMED.** `codex_s4fix_edges.py` plus `codex_s4fix_switch.ps1`, output `codex_s4fix_edges_final.txt`: two qualified disposable releases, then a static hard link on history.json. A refused switch left current=v1.0.1. A subsequent real-library rollback reported “current is still v1.0.1”, while the independent current command returned v1.0.0. The linked history content remained unchanged.
- **Expected:** check all switch write destinations before the first mutation, and report the actual selected release on every failure.
- **Fix:** preflight history and its temporary file before retargeting; handle failures after retargeting explicitly. Query actual current in the manual rollback failure path. Preserve the intentional current junction; refusing every junction indiscriminately would break deployment.

### S4B-03 — MEDIUM — Socket inactivity timeouts do not enforce elapsed send/batch bounds; heartbeat and digest still block pause application

- **Files:** `20_SRC/jarvis_engine/channels.py:222`, `:223`, `:231`; `20_SRC/jarvis_engine/heartbeat.py:21`; `20_SRC/jarvis_engine/digest.py:226`; `20_SRC/jarvis_engine/alerts.py:332`; `20_SRC/jarvis_engine/core.py:165`.
- **What happens:** CONFIRMED: the HTTP timeout is an inactivity limit, not a deadline for the entire response. SMTP performs multiple operations under a socket timeout. Dispatcher budget checks prevent starting further calls after the budget, but cannot end an in-flight call. Dispatch is off the tick; heartbeat and digest are still synchronous on it.
- **Evidence / confidence: CONFIRMED.** `codex_s4fix_timeout.py` used only a loopback fixture and the real urllib response reader: timeout argument 0.1 s, elapsed 0.766 s, successful response of 12 periodically delivered bytes. No real provider or secret was used. `codex_s4fix_pause_heartbeat.py`, final output: “first_tick_elapsed_s=2.218 durable=paused service=running”; only the following tick paused the fixture service. The initial heartbeat probe lacked a registered self-check node and was corrected; only its _final output establishes this result.
- **Expected:** the claimed per-send elapsed limit must be real, and slow outbound work must not defer the core's pause/supervision indefinitely.
- **Fix:** enforce overall operation deadlines and keep blocking heartbeat/digest work off the core tick. Test a continuously progressing slow response, not only a transport that promptly throws timeout. The successful dispatch-worker pause test does not cover these synchronous jobs.

### S4B-04 — MEDIUM — Unexpected backup worker failures produce neither failure record nor WARN

- **Files:** `20_SRC/jarvis_engine/backup.py:250`, `:293`, `:306`; `20_SRC/jarvis_engine/worker.py:71`.
- **What happens:** CONFIRMED: local retention's os.listdir/remove errors can escape as OSError rather than BackupFailed. backup_pass catches only BackupFailed. Worker stores the exception type, but backup_job never consumes it to record failure or raise backup_failed.
- **Evidence / confidence: CONFIRMED for injected retention access denial.** `codex_s4fix_backup_failure.py/.txt` injects PermissionError at the actual local retention list operation after real encryption. Result: worker_error PermissionError, backup_rows [('ok', 'started')], backup_failed_alerts 0. A finished encrypted file existed. This proves lost failure reporting, not loss of that encrypted copy.
- **Expected:** each failed nightly operation, including retention/cleanup failures, has a truthful outcome in the action log and a WARN as D30 requires.
- **Fix:** normalize operational errors into BackupFailed, and provide a checked reporting path for unexpected worker exceptions. Test retention, cleanup and worker exceptions in addition to no-key/crypto failures.

### S4B-05 — MEDIUM — Four gates alone do not cover the unwaived D24 deployed-host acceptance

- **Files:** `50_HANDOFF/HANDOFF_20261020_s4fix-backup.md:193`, `:199`, `:202`, `:207`; compare `10_DOCS/OPENJARVIS_PARITY_MAP.md:330` and D30's “physical acceptance is NOT waived.”
- **What happens / confidence: CONFIRMED by the exact checklist and D24 text.** Gate (d) unplugs an already running installation for one minute; it does not test startup unplugged, one absent-state event and no alerts over 30 minutes. No checklist step requires the deployed fixture kill/restart/one-email acceptance. Rollback is described for later, needing another release, rather than required acceptance before declaring all Step 4 conditions complete.
- **Expected:** retain these D24 acceptance obligations explicitly. Four D30 gates are necessary; their presence does not establish the missing host cases.
- **Fix:** add mandatory, executable host acceptance steps for the missing D24 cases, with expected results and recovery instructions, before the final LIVE declaration. Supply the approved deployed fixture and second qualified release needed for the kill and rollback checks. Do not represent the fixture-only simulation as physical acceptance.

### S4B-06 — LOW — Restore's doctor expectation and uninstall wording are inaccurate

- **Files:** `50_HANDOFF/HANDOFF_20261020_s4fix-backup.md:197`, `:209`; `20_SRC/jarvis_engine/backup.py:244`, `:272`; `20_SRC/jarvis_engine/cli.py:245`; `30_SCRIPTS/uninstall-jarvis-task.ps1:19`.
- **What happens / confidence: CONFIRMED.** Gate (c) expects doctor to show the file just restored as the last good backup. Its snapshot necessarily precedes the later success record, and restore does not add that record. The edge probe recorded a successful backup in the live fixture, decrypted the snapshot, verified integrity=ok, and found backup.last(restored)=(None, None). With older history, doctor instead reports an older copy. The uninstall paragraph also says Jarvis stops at next logoff or after a separate stop, whereas the script calls Stop-ScheduledTask during uninstall.
- **Expected / fix:** document the actual post-restore history behavior or add an accurate restore record/report without fabricating a backup timestamp; correct uninstall's stop description. These documentation inaccuracies do not invalidate the verified cryptographic round trip.

## 3. S4 re-verification

Every result below is **CONFIRMED for the specified code/test path**, not production acceptance.

| Original finding | Status and evidence |
|---|---|
| S4-01 | Partial. Saved releases-junction probe now refuses; full containment tests and independent root/current/release-subfolder/local-backup/offsite/restore-target guard probes refuse redirects. Unknown/AITOOLS volume cases pass. Linked restore-db backup is refused before moving anything. S4B-01 and S4B-02 prevent a blanket containment/pre-write signoff. |
| S4-02 | Original mid-batch case fixed: durable=paused, pushes=1, emails=0. Worker/batch/poll pause tests pass, including a blocked dispatch send and next-tick service pause. Count bound is 10 sends. Elapsed bound and synchronous jobs remain S4B-03. |
| S4-03 | Original migrating-release, thrown start, failed switch-back, failed recovery start/restore/stop cases pass in both shells (19 checks each). One checked recovery path uses R3 and verifies old core_start. Manual switch-side-effect report remains S4B-02. |
| S4-04 | Fixed for tested partial outages: saved push-OK/email-down probe gives 4 pushes, 4 email attempts and 3 escalations; retry spacing, reverse outage, independent channel limits and ack stopping repeats pass. |
| S4-05 | Fixed for tested freshness and jump cases: saved future-row payload=None; malformed/naive/invalid-zone/stale/newest-degraded tests pass. Scheduling uses wall time with monotonic comparison/rebase, not purely monotonic deadlines; 60 s slack and 120 s future-health tolerance are explicit. Backward jump and restart simulations pass. |
| S4-06 | Fixed for ordinary hold/release, failure/backoff, orderly restart and daily deduplication tests. Saved hold at 07:00 releases one email at 07:01. This is not a claim of crash-atomic exactly-once SMTP delivery. |
| S4-07 | Fixed: no generator; no-echo input; status-only output. Both shells' 43 checks cover the 12 whole-setup reader/writer combinations plus short/long/empty/error paths. No real secret stored. |
| S4-08 | Original import issue fixed. Full suite runs the rendered entry-point command from a copied C: release layout and plain working directory with PYTHONPATH removed. --help succeeds; status/doctor/resume reach the CLI and refuse the intentionally non-production home. Actual deployed recovery remains a manual acceptance. |
| S4-09 | Fixed for tested stopped/stale/future/malformed/degraded rows. Saved stopped-core view is red, ok=False; JS uses server status. Green requires live core plus fresh newest OK health. |
| S4-10 | Fixed for tested actual crash loop/window/deduplication. Real fixture tests report 3 restarts in 30 minutes and separately test 5 recorded restart times. Old saved probe changes only lifetime .restarts, so its new “0” result does not test the new restart_times record; it is not evidence of regression. |

CONFIRMED: old saved probes were rerun first; incompatible old pin fields/job-function lists stop as recorded. Current pin/import probes independently refuse changed/shadowed/namespace code, keep optional/.pth/cache/nondeclared code from executing, and recover parent/child inherited pause. The old deploy PowerShell stub stops at the newly required guard because it supplies no guard answer; current recovery tests exercise the intended path.

## 4. D30 review

| Area | Result |
|---|---|
| Cipher | **CONFIRMED:** AES-256-CBC/PKCS7 then HMAC-SHA256. Fresh 16-byte RNG IV; 32-byte RNG master key. Separate encryption/MAC keys are HMAC-derived with distinct fixed labels. The MAC covers magic/header, IV and ciphertext. |
| Authentication order | **CONFIRMED:** Python compare_digest; PowerShell fixed-length XOR accumulation with no content-dependent early exit. This confirms constant-work comparison logic, not a machine-code timing certification. Tag verification precedes decryption/output creation; restore verifies before making its work directory. Header/IV/ciphertext/tag flips and wrong key were independently refused with no plaintext output. Both shells pass NIST AES-CBC and RFC 4231 HMAC vectors and fresh-IV checks. |
| Snapshot/config | **CONFIRMED:** conn.backup gives an integrity-checked SQLite copy. Bundle contains DB, BACKUP.json and the release's default_config.json/registry.json, not Credential Manager data. This is an allowlist of shipped config files, not arbitrary secret scrubbing. Snapshot sidecar handling is unsafe: S4B-01. |
| Key/sinks | **CONFIRMED:** runtime wiring reads through BackupKey/Credential Manager; cipher key is stdin-only, not argv/env. Setup generates and returns a new recovery key only on successful write; its main is the sole approved display. Existing-key refusal/explicit replacement and sink tests pass. Actual Credential Manager operation was not invoked. |
| Destinations/retention | **CONFIRMED:** local/offsite folder guards check resolved paths, components and non-AITOOLS known identity; offsite defaults OFF, copies authenticated encrypted bytes only, and default retention keeps 14 exact-named backups. Redirected/unknown/protected-volume fixtures refuse. S4B-01 concerns the separate plaintext work area. Retention error reporting is S4B-04. |
| Restore | **CONFIRMED:** real cipher plus PowerShell library round trip on disposable C: roots; wrong key/tamper before writes; guarded unpack; stop; R3 move-aside of DB/WAL/SHM; integrity check; start/core_start verification. Invalid outcomes are checked in the reviewed sequence. No production restore performed; doctor expectation is S4B-06. Encrypted input is read/authenticated, not written through; this is distinct from the guarded writable restore-db destination and linked DB backup checks. |
| Operations | **CONFIRMED:** daily 02:00 registered local job is pause-aware, normally logs outcome and raises WARN; registered pinned crypto tool is rechecked before each launch, run by the fixed absolute PowerShell launcher in a Job Object with timeout. Changed/unregistered tool tests refuse. Doctor shows stored good-backup time/age. Unexpected worker failure handling remains S4B-04. backup-now intentionally allows CJ's explicit command while paused; that builder default still awaits CJ's decision. |

## 5. test-critical and earlier regression checks

CONFIRMED: test-critical persists a TEST-labelled CRITICAL alert through raise_alert, uses the ordinary dispatcher, repeats push and accepts normal token-checked phone acknowledgement. The suite verifies persistence, repeated invocation refusal while open, escalation and no further repeat after ack. It introduces no recipient argument: existing channel guards restrict email to the configured own address and push to the configured topic. Dispatch pause checks apply to this alert; recording an alert while paused does not authorize sending it while paused.

| Earlier item | Re-verified evidence |
|---|---|
| S3-1 | **CONFIRMED:** current registry/launcher/import/pin tests and saved updated pin probe pass; backup tool pin verified separately. No real Claude/provider or production.py import invoked. |
| S3-2 | **CONFIRMED:** saved parent/child probe pauses both, resumes both; independent/failed/child-only pause cases remain covered by the full suites. |
| S3-3 | **CONFIRMED:** Store recursive_triggers=1; saved INSERT OR REPLACE, REPLACE, reused-ID and ON CONFLICT update probes refuse; action-log tests pass. |
| S3-4 | **CONFIRMED:** saved thrown self-check writes degraded and withholds heartbeat; future/malformed health now refuses; self-check/heartbeat/end-to-end tests pass. S4B-03 qualifies responsiveness, not the tested fail-closed payload rule. |
| S3-5 | **CONFIRMED:** injected identity rebases to E:, with absent/ambiguous/reused-letter cases in full suites. Physical unplug/reassignment was not performed. |
| Earlier wrapper/DB/CLI behavior | **CONFIRMED:** all full-suite characterization, policy, cap, isolation and migration tests pass; separate first-access stress: 200/200, zero thread exceptions, exit 0. D27's late sidecar race remains accepted, not fixed; S4B-01 is outside that waiver. |

## 6. D24 Step 4 acceptance and checklist review

| D24 item | Audited result |
|---|---|
| 1: cold-start absent 30 min; mount/unmount <=60 s | **CONFIRMED fixture logic:** MountTiming and watcher identity/process tests. **UNVERIFIED host acceptance:** S4B-05; gate (d)'s short running unplug test is insufficient for the cold-start case. |
| 2: killed fixture -> restart -> exactly one email | **CONFIRMED:** real disposable service killed in test_step4_e2e; exactly one fake email. **UNVERIFIED deployed-host delivery:** missing required host-fixture procedure, S4B-05. |
| 3: templates, dedupe, limits, ack, CRITICAL push | **CONFIRMED fixture paths:** alerts/channels/policy/escalation/test-critical and end-to-end tests. **UNVERIFIED real phone action:** gate (a). |
| 4: failed self-check stops heartbeat/external alarm | **CONFIRMED:** end-to-end/self-check/heartbeat tests withhold fake ping after DB-check failure. **UNVERIFIED real watchdog DOWN/UP mail:** gate (b). S4B-03 remains. |
| 5: accurate node summary | **CONFIRMED data/HTTP:** digest/node summary/GUI tests, including stopped/stale tile. **UNVERIFIED visual inspection:** command in section 10. |
| 6: qualification, U4 fail-fast x3, rollback, first deploy | **CONFIRMED fixture tests:** repeatedly exercised across four suites in both shells; actual disposable junctions and R3 sets. S4B-02 remains. **UNVERIFIED production task/deploy/rollback:** steps 8-10 and a required second qualified release; S4B-05. |
| 7: encrypted C:/offsite backup and restore | **CONFIRMED real-cipher fixture round trips**, offsite default OFF under D30 and encrypted-only when enabled. **Not accepted:** S4B-01/S4B-04. **UNVERIFIED live recovery-key restore:** gate (c). |

CONFIRMED: the end-to-end fake test ran in all four suites: real fixture kill -> restart limit -> persisted CRITICAL -> fake push/email -> escalation -> phone ack -> logged actions -> failed self-check -> heartbeat withheld. It neither sent real alerts nor established external service behavior.

CONFIRMED checklist positives: READY prerequisite; Gmail 2-Step Verification before app password; ntfy subscription before no-echo topic entry; Healthchecks period 5 min/grace 10 min/email to CJ; backup key before deployment; actual measured 659 test count with instructions to substitute the audit count; deploy before task installation; planned downtime; required gates (a)-(d); rollback/uninstall instructions. Missing/inaccurate parts are S4B-05/S4B-06. Defaults and phone/doctor account decisions still marked open in the handoff have not been approved by this audit.

## 7. Independent suite and PowerShell results

CONFIRMED: Python -B, PYTHONDONTWRITEBYTECODE=1 and GIT_OPTIONAL_LOCKS=0. Canonical C: TEMP/TMP were used for unrestricted acceptance runs. JARVIS_GUI_LIVE was absent for non-live and 1 for live. No tracked code/test/config was edited.

| Log in 70_LOGS | Exact unittest summary | Exit |
|---|---|---|
| codex_s4fix_nonlive_1.txt | `Ran 659 tests in 291.390s` / `OK (skipped=16)` | `exit=0` |
| codex_s4fix_nonlive_2.txt | `Ran 659 tests in 293.041s` / `OK (skipped=16)` | `exit=0` |
| codex_s4fix_live_1.txt | `Ran 659 tests in 328.567s` / `OK (skipped=7)` | `exit=0` |
| codex_s4fix_live_2.txt | `Ran 659 tests in 323.744s` / `OK (skipped=7)` | `exit=0` |

CONFIRMED: stdout/stderr buffering places some PowerShell summaries after unittest's OK. The literal final four lines of **each** of the four logs are:

```text
  powershell.exe: RESULT: PASS (20 checks)

  pwsh.exe: RESULT: PASS (20 checks)
exit=0
```

CONFIRMED PowerShell results in **both Windows PowerShell 5.1 and PowerShell 7**, repeatedly within the suites: backup **28**, deploy **37**, deploy recovery **19**, alert secrets **43**, task definitions **20** checks, all RESULT: PASS. No real task registration occurs in these tests. Separate venv guard logs `codex_s4fix_venv_ps51.txt` and `codex_s4fix_venv_ps7.txt`: `RESULT: PASS (39 checks)`, `exit=0` each.

CONFIRMED transparency: the initial restricted run is preserved as `codex_s4fix_initial_restricted.txt`: `Ran 659 tests in 154.222s`, `FAILED (failures=33, errors=208, skipped=16)`, `exit=1`. Short TEMP spelling DRABSN~1 versus resolved Drabsnarg triggered guard refusals; sandbox CIM restrictions also denied scheduled-task definition objects. Canonical temp paths and approved unrestricted tests produced the four runs above. Early saved-probe output using the short temp path is retained; canonical reruns establish the product results. This failed environmental run is not hidden or counted as an acceptance pass.

## 8. Read-only, C:, task and leftover proofs

CONFIRMED preconditions: project cwd was T:\010_AITOOLS\JARVIS-ENGINE; approved read-only Get-Volume returned exactly AITOOLS. Git fetch succeeded after the sandbox's FETCH_HEAD restriction was escalated. The tree was clean, HEAD equalled origin/main at f66a460, and f66a460 was in history (ancestor exit 0); the 90cff81..HEAD log was listed. RESUME, newest handoff, previous audit/probes, Step 4 design, D24/D27-D30 and the relevant changed implementation were reviewed. File reading and command execution were available; Windows metadata, tests and Git operations needing broader access used explicit tool approval.

CONFIRMED: `codex_s4fix_compare.txt` reports before -> prelive, prelive -> postlive and before -> postlive: **14 repositories each, changed=[], file_list_differences=0**. Each repo comparison includes HEAD, status and index timestamp. This project's 224-file lists compare names, sizes and last-write times, excluding .git/70_LOGS.

CONFIRMED in all three snapshots: C:\Jarvis=False, C:\JarvisDev=False, C:\JarvisBackup=False; Jarvis scheduled tasks=[], jx-* temp folders=[], Python processes=[]. Final proof: `PROOF RESULT: IDENTICAL AND NO LEFTOVERS`, `exit=0`.

CONFIRMED supplementary wider scan: **109,701 files across the 14 repositories**, excluding .git, node_modules, this project's 70_LOGS and 999_PCARCHIVE; metadata differences=[] and exit=0. Its baseline was captured **during live run 1**, with the comparison after live run 2. It therefore supplements, rather than extends backward, the full-window 14-repo/224-project-file proof. Extended Windows paths resolved the initial long-path scan failure. The scan writes only its JSON/output under 70_LOGS.

CONFIRMED: no 30_SCRIPTS main was executed for real. Library functions were exercised through approved injected/disposable tests and probes. No production folder was created, no scheduled task registered, no credential written, no real email/push/watchdog/provider call or Claude spawn intentionally invoked, and production.py was not imported by the audit scripts. The timeout probe's HTTP traffic was loopback only; Git fetch/push are the authorized external Git operations. No packet-capture claim is made.

CONFIRMED: fixtures used disposable C: temp roots; redirect targets were also C: and protected/unknown volume identities were injected. Scratch files/logs are confined to 70_LOGS; only this report is a tracked edit. 999_PCARCHIVE was excluded. The authorized report commit/index change is separate from the pre/post test read-only comparison.

## 9. Saved probes and outputs

All paths below are in `70_LOGS`; **CONFIRMED** saved locally and gitignored.

- `codex_s4fix_reruns.py` / `codex_s4fix_reruns.txt`: old S4/pin/health/log/policy/UI/restart probes, compatibility stops and canonical reruns. Original sources remain beside outputs. Initial individual reruns use `codex_s4fix_rerun_*.txt`, including the old deploy .ps1 stub.
- `codex_s4fix_edges.py` + `codex_s4fix_switch.ps1` / `codex_s4fix_edges_final.txt`: actual switch/rollback report, cryptographic region tampering/wrong key, snapshot record loss, destination junctions, linked backup refusal. Earlier edge outputs record harness iterations; final output is authoritative.
- `codex_s4fix_sidecars.py` / `codex_s4fix_sidecars_final.txt`: pre-existing WAL/SHM/journal hard links and canary sizes/content.
- `codex_s4fix_timeout.py` / `codex_s4fix_timeout.txt`: loopback progressing-response timeout.
- `codex_s4fix_pause_heartbeat.py` / `codex_s4fix_pause_heartbeat_final.txt`: durable pause while synchronous heartbeat is in flight.
- `codex_s4fix_backup_failure.py` / `codex_s4fix_backup_failure.txt`: retention access error and missing WARN/outcome.
- `codex_s4fix_snapshot.ps1` / `codex_s4fix_{before,prelive,postlive}.json`, corresponding snapshot .txt files; `codex_s4fix_compare.py` / `codex_s4fix_compare.txt`.
- `codex_s4fix_tree.py` / wide-tree JSON snapshots and `codex_s4fix_tree_*final.txt`: supplementary wider file metadata window, with its timing limit stated above.
- `codex_s4fix_suites.ps1` / four suite logs and preserved initial restricted log; separate `codex_s4fix_venv_ps51.txt`, `codex_s4fix_venv_ps7.txt`, `codex_s4fix_stress.txt`.

CONFIRMED: an early edge harness left its own sqlite connection open; the process exited, then the saved rerun explicitly removed that one identified fixture via the bounded fixture remover. The corrected harness closes it explicitly. Final leftover proof governs the cleanup result, not the early warning.

## 10. What works and what could not be checked

CONFIRMED: original partial-outage escalation, mid-batch dispatch pause, migration/start recovery tests, health freshness, ordinary pending digest, topic no-echo/status-only setup, runnable CLI entry point, health tile and real restart-count paths work in the independently run fixtures. Authenticated encryption and ordinary cross-language restore work. These successes do not cover the new negative-path findings.

**UNVERIFIED, intentionally not run under this audit's prohibitions**, with the settling commands/actions after corrections and READY:

- Credential Manager/setup and task's access as CJ: `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\set-alert-secrets.ps1`, then `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\set-backup-key.ps1`; after approved deploy/install/start, `python -B C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py --home C:\Jarvis\home doctor`.
- Real delivery and phone acknowledgement: the same deployed entry-point prefix with `test-critical`, tap the phone button, then `status`; confirm acknowledgement and no repeat, as gate (a) specifies. Basic delivery command: `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\send-test-alert.ps1`.
- Real watchdog DOWN/UP: `Stop-ScheduledTask -TaskName JarvisEngine`, wait 20 minutes and confirm CJ's DOWN email; `Start-ScheduledTask -TaskName JarvisEngine`, then doctor and confirm UP email. Do not pause Healthchecks during this deliberate missed-ping test.
- Live backup/recovery key: deployed entry-point `backup-now`; then `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\restore-jarvis.ps1 -File C:\JarvisBackup\<the emitted filename> -UseRecoveryKey`; doctor, with S4B-06's expectation corrected.
- Physical mount behavior: gate (d)'s unplug/replug plus deployed `status`; also start the task with AITOOLS unplugged, observe for 30 minutes, then plug/unplug and verify the logged transition/alert requirements. Commands are `Start-ScheduledTask -TaskName JarvisEngine` and the deployed `status`. No command substitutes for physically changing the mount.
- Actual deployed fixture kill/rollback acceptance: **no complete approved host-fixture command is supplied by this handoff** (S4B-05). The builder must supply the qualified fixture/PID and second qualified release; then the required operations are `taskkill /F /PID <that fixture PID>` and `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\rollback-jarvis.ps1`, followed by deployed doctor/status. The placeholders cannot safely be guessed.
- Visual browser layout: `python -B 40_TESTS\demo_step3.py`, inspect http://127.0.0.1:8799/ in Chrome at desktop/390 px and with reduced motion. No visual rendering approval is claimed.
- A fresh 30-minute soak was not run: exact fixture command `python -B 40_TESTS\soak_step4.py --minutes 30`. Earlier reports' soak claims were read, not adopted as proof of this session.

CONFIRMED: the only next owner action requested is to return this report to the builder for corrections and a new handoff; go-live is not authorized by this audit.
