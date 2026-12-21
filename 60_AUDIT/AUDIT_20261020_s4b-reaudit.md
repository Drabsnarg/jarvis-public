# Audit: S4B scoped re-audit and regression

Date: 2026-10-20. Auditor: Codex. Builder: Claude Code.
Range reviewed: 96ea04d..7d1162eea7485d6d9b420af9891761c5c4432f27
Audited HEAD: 7d1162eea7485d6d9b420af9891761c5c4432f27

## 1. Verdict

**NEEDS CORRECTIONS.**

CONFIRMED: five S4B findings are fixed, and S4B-03's caller deadlines and first-tick pause behavior are fixed. An additional independent failure-injection probe found that repeatedly timed-out HTTP operations can accumulate abandoned DNS worker threads without an admission limit (S4BR-01). This prevents a complete S4B-03 cleanup signoff.

**Steps 1-4 are NOT collectively DONE pending only manual gates (a)-(g). v1 is NOT CLEARED for CJ's go-live checklist.** CONFIRMED: this is not a READY audit, and the release qualifier requires READY. Physical acceptance remains required after a corrected build receives READY; simulated acceptance does not make v1 LIVE.

CONFIRMED finding count: 0 CRITICAL, 0 HIGH, 1 MEDIUM, 0 LOW. The MEDIUM finding concerns an injected stalled-DNS case; no actual host DNS outage or resource exhaustion was induced.

## 2. S4B status

| Finding | Status | Evidence and limits |
|---|---|---|
| S4B-01 | FIXED | CONFIRMED: `backup.snapshot` pins the DB and checks all three sidecars before connect. Corrected independent WAL/SHM/journal hard-link probe: `unsafe_work:redirected`, no cipher reached, all 131,072-byte canaries unchanged. Restore-temp sidecar probe: zero connects, no DB created, unchanged canaries. Full snapshot tests also spy on connect and test snapshot.db itself. |
| S4B-02 | FIXED | CONFIRMED: switch preflights root, release, history and history.tmp before retargeting. Saved history hard-link probe leaves current=v1.0.0 and linked history unchanged; rollback's report matches actual current. Tests force history failure after retargeting, successful put-back, failed put-back with truthful current, and first-switch removal. Both shells exercise manual rollback and recovery failure reports. |
| S4B-03 | PARTIAL | CONFIRMED: actual 30-second HTTP and SMTP trickle operations return timeout at 30.031 s and 30.015 s; the HTTP channel reports timeout. Twenty short trickle timeouts per transport leave no outbound threads/sockets. Saved pause probe: first tick 2.141 s, durable=paused, service=paused. Heartbeat/digest are off the tick. However, twenty DNS-stalled HTTP timeouts leave twenty concurrent abandoned threads: S4BR-01. |
| S4B-04 | FIXED | CONFIRMED: saved retention PermissionError probe produces one definitive failed row, exactly one backup_failed WARN, and keeps the encrypted file. Cleanup, retention removal, offsite guard/copy failure, cipher failure, unexpected exceptions before/after copying and lost-worker reporting are exercised by `test_backup_failures`; offsite is recorded failed, not partial. |
| S4B-05 | FIXED | CONFIRMED: registered pinned fixture, autostart=false, fixed launcher, core-owned process/job kill with no PID argument. Independent shipped-policy probe: five restarts, sixth kill failed, one WARN email, one CRITICAL email and push, acknowledgement. Status is a read-only SELECT projection of validated action-log labels; control-character injection is reduced to invalid labels. Release-note-only child qualification and rollback are supported. Host gates remain UNVERIFIED. |
| S4B-06 | FIXED | CONFIRMED: restore X5b writes a distinct restored record with source basename and restore time, without inventing a successful backup. Doctor shows the history actually inside the restored copy and a separate last-restore line. Tests cover restoring the first and second copies. Uninstall stops before unregistering; checklist wording matches. |

## 3. New finding

### S4BR-01 — MEDIUM — Timed-out DNS operations can accumulate outbound worker threads

- **Files:** `20_SRC/jarvis_engine/outbound.py:50`, `:61`, `:66`, `:70`; `20_SRC/jarvis_engine/channels.py:222`, `:247`.
- **What happens:** CONFIRMED in an injected failure case: each bounded call starts a new daemon thread. At its deadline, it closes registered sockets and abandons the thread, but has no admission limit counting still-alive abandoned workers. The actual HTTP transport can be blocked in `socket.getaddrinfo` before any socket is registered. That thread is removed from tracking only when the operation eventually returns. Twenty sequential timed-out calls therefore leave twenty live workers.
- **Expected:** CONFIRMED against this re-audit's cleanup requirement: repeated timeouts must not create an unbounded number of abandoned workers. A caller receiving its timeout promptly does not establish resource cleanup.
- **Evidence / confidence: CONFIRMED for injected stalled DNS.** `70_LOGS/codex_s4b_dns_workers.py` runs the real HTTP transport, replaces only DNS resolution with an event-controlled stall, and uses 0.15-second deadlines. Output progresses from zero to twenty outbound threads, twenty DNS entries and twenty abandoned entries. All twenty calls return OperationTimeout. Releasing DNS to raise OSError returns all three counts to zero; exit=0. No real DNS lookup, network connection or provider request occurs in this probe. `codex_s4b_stdlib_dns.txt` saves this interpreter's `socket.create_connection`: getaddrinfo runs before socket creation and before settimeout.
- **Practical impact: POSSIBLE.** A sufficiently prolonged resolver stall could accumulate threads as scheduled transport attempts continue. This audit does not establish that Windows DNS normally outlasts the production 30-second deadline, nor that the host actually exhausts resources. Established-response trickle connections cleaned up correctly in forty separate timeout attempts. The handoff's stated TCP/TLS inactivity fallback does not bound the DNS call.
- **Recommended fix:** cap live outbound workers, including abandoned ones, and fail subsequent attempts promptly while that capacity is occupied. Release capacity only when the underlying worker really exits. Preserve caller deadlines and late-socket shutdown. Add a transport regression that holds getaddrinfo across twenty short deadlines, asserts the live-worker cap, then releases it and verifies cleanup. This does not require a production DNS outage to test.

## 4. v1.0.1 qualifier ruling

CONFIRMED: a release-note-only v1.0.1 child commit is accepted; this is not the previously feared docs-child refusal. `jarvis_release.qualify` reads a READY audit from the tag, parses its exact 40-character audited SHA, requires ancestry, and checks the audited-to-tag path diff. The allowed document paths are `10_DOCS/`, `50_HANDOFF/`, `60_AUDIT/`, `70_LOGS/` and `RESUME.md`. A change under 20_SRC, 30_SCRIPTS or 40_TESTS is refused. The second-release test qualifies both tags against the same audited SHA, stages/promotes/switches both, rolls back and compares identical runtime manifests; a subsequent code change is refused.

CONFIRMED recommendation: use exactly the one-line `10_DOCS/RELEASES.md` change specified by RELEASES.md, retain the same exact READY SHA and measured test count, and never move a published tag. No new qualifier exception is necessary for that workflow. If the allowlist is tightened later, permit that exact release-notes file and verify the complete diff against the audited SHA; do not merely trust the commit message or version number. The present report's NEEDS CORRECTIONS verdict cannot qualify either production tag.

## 5. Checklist and D24 acceptance review

CONFIRMED: handoff section 8 supplies concrete setup/deploy/task commands, expected lines, failure paths, a second release and rollback, and planned watchdog downtime. Setup runs before deployment; deploy before task registration; start and doctor before acceptance. The listed R abbreviation is explicitly defined as the full deployed C: entry-point command. Gate (e)'s runtime and commands work from C: with T: unplugged. Nothing in this audit performed those real actions.

| Gate | Review |
|---|---|
| (a) urgent alert / phone ack | CONFIRMED fixture routing, repeat and token-checked ack. Default dispatch is every 30 s and push repeat is 15 min; under healthy channels the stated within-minute expectation is consistent. The 30-minute no-repeat check follows acknowledgement. UNVERIFIED real phone delivery/button. |
| (b) missed watchdog / recovery | CONFIRMED code withholds heartbeat for failed health. Checklist correctly leaves Healthchecks unpaused during this deliberate stop, waits 20 min for period 5 + grace 10, then starts and allows 6 min for recovery. UNVERIFIED external DOWN/UP emails. |
| (c) encrypted backup / restore | CONFIRMED fixture crypto/restore and truthful history wording. Uses saved recovery key, preserves the failed set, allows 6 min before doctor. Planned downtime addresses watchdog suspension. UNVERIFIED live data, task and real recovery-key entry. |
| (d) running unplug/replug | CONFIRMED watcher polls mounts every 30 s and logs transitions without raising mount alerts; status counts events since core_start. Within 60 s is consistent under ordinary scheduling. UNVERIFIED physical drive. |
| (e) start unplugged, 30 min | CONFIRMED the instructions now include stop, unplug, restart from C:, an initial one-event/zero-alert check, a full 30-minute absence window, and replug/recovery. Repeated absence does not log repeated changes. Status timestamp formatting truncates to seconds, so “same line” means the same start/event/count values. The 30 minutes is an actual observation window, not the watchdog grace period; the running healthy core continues pings. UNVERIFIED physical run. |
| (f) fixture crash loop | CONFIRMED five allowed restarts within 3600 s, delays 1/2/4/8/16 s, sixth exit failed; ordinary supervision polls each tick. One successful WARN email within the dedupe window and one successful CRITICAL email at the limit match code and independent fake delivery. Push repeats every 15 min until ack, subject to the configured repeat cap. Instructions correctly say outside quiet hours and include ack/cleanup. “Exactly one email” is a healthy-delivery acceptance expectation, not a guarantee against duplicate delivery if SMTP succeeds but its response is lost/timed out. UNVERIFIED real host delivery. |
| (g) second release / rollback | CONFIRMED release-note-only child qualifies with unchanged runtime code, and rollback/read-back recovery paths work on disposable roots. Checklist pauses Healthchecks, verifies v1.0.1, rolls back, checks v1.0.0 and resumes watchdog. UNVERIFIED deployed task/current and real rollback. |

CONFIRMED: no additional missing or unsafe checklist step was established in this scoped review. S4BR-01 must be corrected before the READY prerequisite. Previously open CJ choices in the handoff remain choices, not approvals supplied by this audit.

| D24 Step 4 item | Re-verified result |
|---|---|
| 1: cold absence 30 min, mount/unmount <=60 s, C: log | CONFIRMED injected-volume/fake-clock tests and status projection; physical checks (d)/(e) UNVERIFIED. |
| 2: killed fixture, restart, one email | CONFIRMED real disposable process and fake delivery, plus six-kill shipped-policy probe; host gate (f) UNVERIFIED. |
| 3: templates, dedupe, limits, ack, CRITICAL push | CONFIRMED alert/channel/policy and end-to-end tests; no provider required. Deadline cleanup is qualified by S4BR-01. |
| 4: failed health withholds heartbeat | CONFIRMED fake end-to-end and heartbeat/health-age tests; external gate (b) UNVERIFIED. |
| 5: accurate node summaries | CONFIRMED data/HTTP summary, stopped/stale health-tile and actual restart-count paths; visual browser inspection UNVERIFIED. |
| 6: qualification, rollback, U4 fail-fast, first deploy | CONFIRMED disposable release/containment/switch tests and both shells' fail-fast/recovery tests; gate (g) UNVERIFIED. |
| 7: encrypted backup / offsite / restore | CONFIRMED real cipher on disposable roots, wrong-key/tamper refusals, guarded destinations, 14-copy retention, offsite encrypted-only/default-off, pause-aware nightly job and failure WARN; gate (c) UNVERIFIED. |

## 6. Earlier regression checks

CONFIRMED: saved `codex_s4fix_*` executable probes were rerun before the new probes and suites. Four old probes intentionally assert the former vulnerabilities; their assertion/OperationTimeout exits are preserved, not counted as test-suite failures. The corrected sidecar probe completes all three cases. The old aggregate rerun catches and prints its historical compatibility stops; its overall zero exit is not a claim that those obsolete assertions passed.

| Earlier finding | Re-verified evidence |
|---|---|
| S3-1 | CONFIRMED registry/package/import/pin tests, saved shadow/namespace/pin probes; changed imports refused and fixed launcher retained. No Claude/provider call or production.py import performed. |
| S3-2 | CONFIRMED saved parent/child pause and resume both work; ancestor/failed/independent pause tests retained. |
| S3-3 | CONFIRMED saved REPLACE/upsert/reused-ID probes refuse append-only log mutation; SQL trigger tests retained. |
| S3-4 | CONFIRMED thrown self-check becomes degraded and withholds heartbeat; end-to-end failed DB check stops pings. |
| S3-5 | CONFIRMED saved identity rebase and watcher tests, including absent/ambiguous/reused-letter cases; physical relocation UNVERIFIED. |
| S4-01 | CONFIRMED destination/sidecar/junction hard-link refusals and canary preservation, now including S4B-01/02 fixes. |
| S4-02 | CONFIRMED saved mid-batch pause: durable paused, one push, zero emails; heartbeat/digest off tick and first-tick pause tested. Cleanup caveat S4BR-01. |
| S4-03 | CONFIRMED R3 recovery, thrown start/stop, failed restore/switch-back/restart and truthful manual reports in both shells. |
| S4-04 | CONFIRMED saved partial-outage test: four pushes, four failed email attempts, three escalations; independent channels and ack retained. |
| S4-05 | CONFIRMED future health returns None; freshness, malformed/stale/newest-degraded and backward-clock scheduling tests retained. |
| S4-06 | CONFIRMED held digest releases at 07:01; saved worker retry timestamp preserves failure backoff; ordinary restart/day dedupe tests retained. No crash-atomic SMTP exactly-once claim. |
| S4-07 | CONFIRMED no-echo topic entry and status-only secret setup, both shells' 43 checks; no real credential write. |
| S4-08 | CONFIRMED copied-C: rendered entry-point tests, clean cwd/PYTHONPATH cases; old bare module probe is obsolete and not proof of regression. |
| S4-09 | CONFIRMED stopped-core tile red/ok=False, server-derived JS status and fresh-live-core tests. |
| S4-10 | CONFIRMED actual restart-time/window/dedupe tests. The old probe mutates lifetime .restarts only; its zero window count is expected, not evidence about recorded restart_times. |

CONFIRMED D30 crypto: saved edge probe reran real encryption/decryption; header, IV, ciphertext and tag flips and wrong key all refused with no plaintext output. Restored snapshot integrity is ok. Cipher known-answer tests and guarded encrypted-only offsite/retention/restore tests remain in the suite. Restore history is now described truthfully.

CONFIRMED D27 wording remains accurate: pre-existing redirects and DB/sidecar links are in scope and refused before open; an already-running same-user process racing a sidecar into the open is an explicitly accepted residual risk, including cases where SQLite has already written before a post-check or a journal disappears before checking. This audit does not call that race fixed. Legacy `20_SRC/core/memory.py` remains outside the v1 guarded runtime.

## 7. Suite and PowerShell results

CONFIRMED: all four independent full suites completed in the required order. `PYTHONDONTWRITEBYTECODE=1`, `python -B`, `GIT_OPTIONAL_LOCKS=0` and canonical `C:\Users\Drabsnarg\AppData\Local\Temp` TEMP/TMP were set. JARVIS_GUI_LIVE was absent for non-live and 1 for live. The saved runner records the exact commands, stdout/stderr and native exit codes.

| Log in 70_LOGS | Exact unittest summary | Exit |
|---|---|---|
| codex_s4b_nonlive_1.txt | `Ran 701 tests in 442.622s` / `OK (skipped=16)` | `exit=0` |
| codex_s4b_nonlive_2.txt | `Ran 701 tests in 495.982s` / `OK (skipped=16)` | `exit=0` |
| codex_s4b_live_1.txt | `Ran 701 tests in 527.857s` / `OK (skipped=7)` | `exit=0` |
| codex_s4b_live_2.txt | `Ran 701 tests in 528.234s` / `OK (skipped=7)` | `exit=0` |

CONFIRMED: the literal final four lines of EACH of these four logs are:

```text
  powershell.exe: RESULT: PASS (20 checks)

  pwsh.exe: RESULT: PASS (20 checks)
exit=0
```

CONFIRMED: in EACH suite, BOTH Windows PowerShell 5.1 and PowerShell 7 report backup **30**, deploy **40**, deploy recovery **26**, alert secrets **43** and task definitions **20** checks, all `RESULT: PASS`. Separate venv-guard runs in both shells report `RESULT: PASS (39 checks)`, `exit=0`. Separate end-to-end run: `Ran 2 tests in 1.024s`, `OK`, `exit=0`. Independent six-kill probe: `Ran 1 test in 1.412s`, `OK`, `exit=0`. Go-live simulation: `RESULT: ALL SIMULATED STEPS PASS`, `exit=0`.

CONFIRMED: the live mode enables nine opt-in tests; it does not remove the remaining seven skips. Legacy package/network/audio exclusions and two file-symlink privilege cases are not counted as verified behavior. The logs also retain expected negative-test argparse stderr, PowerShell native-stderr wrappers and ResourceWarnings; this is not a warning-free-suite claim. Passing tests do not cover the injected DNS resource-accumulation case until a regression for S4BR-01 is added.

## 8. SQLite connect inventory

CONFIRMED inventory saved in `70_LOGS/codex_s4b_connect_sites.txt`:

| Site | Guard / purpose |
|---|---|
| `20_SRC/jarvis_engine/backup.py:164` | Snapshot destination after pin_file checks DB and WAL/SHM/journal, held-handle verification before/after copy, and post-close entry checks. No additional connect exists in that backup module. |
| `20_SRC/jarvis_engine/db.py:220` | Store connection after full folder/DB/sidecar guard and pin, with verification and post-prepare sidecar checks. |
| `20_SRC/core/memory.py:8` | Unchanged legacy raw connect; not used by the v1 runtime. It is not a guarded v1 backup connection. |
| `30_SCRIPTS/jarvis_release.py:468`, `:469` | backup_db read-only source and new destination; source DB/WAL/SHM and destination plus all three sidecars preflighted; destination entries required absent. |
| `30_SCRIPTS/jarvis_release.py:479` | Read-only schema/integrity query; restore callers guard their writable data/temp entries first. Independent unpack temp probe checks all three sidecars before connect. This helper itself is not a general guarded-open API. |
| `30_SCRIPTS/jarvis_release.py:539` | note_restore after data DB/WAL/SHM/journal entry checks; post-close check too. |
| `30_SCRIPTS/jarvis_release.py:580` | Read-only wait_start poll for a matching release core_start; not a writable snapshot creation path and not a standalone guarded Store open. |

CONFIRMED: these distinguish the fixed nightly backup path from the explicit deploy/restore helpers and legacy API; not every occurrence in the repository is claimed to call pin_file.

## 9. Proofs and saved probes

CONFIRMED preconditions: file reading and command execution were available; the sandbox's volume-metadata and FETCH_HEAD restrictions were resolved with approved host commands. Network access was restricted, with the required Git fetch succeeding through approved execution. Cwd was `T:\010_AITOOLS\JARVIS-ENGINE`; `(Get-Volume -DriveLetter T).FileSystemLabel` returned exactly `AITOOLS`. After fetch, the initial tree was clean, HEAD and origin/main were both `7d1162eea7485d6d9b420af9891761c5c4432f27`, and `git merge-base --is-ancestor 96ea04d HEAD` exited 0. The range log was listed and saved. RESUME was read first, then the newest handoff, prior audit/probes, design, parity decisions and changed implementation were reviewed.

CONFIRMED: `codex_s4b_compare.txt` reports `prelive -> postlive repos 14 14 changed [] file_list_differences 0`, `PROOF RESULT: IDENTICAL; NO NEW LEFTOVERS (baseline temp folders retained)`, `exit=0`. Each repository comparison includes HEAD, status, index SHA-256 and index modification timestamp. The project comparison includes 237 file metadata entries, excluding .git/70_LOGS/archive. The wider capture contains **109,512 files** before and after BOTH live runs, with `changed []`. That scan covers the 14 repositories' names/sizes/mtime, excluding .git, node_modules, this project's 70_LOGS and 999_PCARCHIVE; it is not a content-hash proof of the entire T: volume. Final report edits and the authorized audit commit/index update follow this comparison window.

CONFIRMED in both snapshots: `C:\Jarvis=False`, `C:\JarvisDev=False`, `C:\JarvisBackup=False`; Jarvis scheduled tasks=[]; Python processes=[]. The same one pre-existing folder, `C:\Users\Drabsnarg\AppData\Local\Temp\jx-demo-kggdj8i5`, appears in both snapshots. Its creation metadata is 19:23:03; this session's saved probe execution began at 19:28:37. It was left untouched. There are **no new jx-* leftovers**, rather than a claim that no baseline folder existed. Metadata evidence is saved in `codex_s4b_baseline_temp.txt`.

CONFIRMED: only this audit report is shown by project `git status --porcelain`; `git check-ignore` confirms the logs/probes are ignored. No code/test/config was edited. No 30_SCRIPTS production main was run; tests exercise libraries/release helpers on disposable roots. No production C: folder was created, task changed, application credential stored, real email/push/watchdog/provider request sent, Claude spawned, or production.py imported by this audit. Loopback fixtures and authorized Git fetch/push are distinct from those prohibited production actions; no packet-capture claim is made. No archive was traversed by the wide scan.

CONFIRMED saved independent evidence under gitignored `70_LOGS`:

- `codex_s4b_preconditions.txt`: verified cwd/label/fetch/status/SHA/ancestry and range log.
- `codex_s4b_runs.ps1`: canonical C: TEMP/TMP, no bytecode, optional Git locks disabled, saved probes first, then four suites and pre/post live captures.
- `codex_s4b_saved_{sidecars,timeout,pause_heartbeat,backup_failure,edges,reruns}.txt`: original probe reruns, including expected old-assertion stops; original sources retained as codex_s4fix_*.py.
- `codex_s4b_sidecars.py/.txt`: corrected former-vulnerability assertion, all three sidecars completed.
- `codex_s4b_restore_links.py/.txt`: restore temp DB sidecars, connect spy and canaries.
- `codex_s4b_deadlines.py/.txt`: twenty HTTP plus twenty SMTP short trickle timeouts, per-attempt socket/thread counts, actual 30-second deadline operations and final zero leftovers.
- `codex_s4b_dns_workers.py/.txt`, `codex_s4b_stdlib_dns.txt`: S4BR-01 reproduction and local stdlib path.
- `codex_s4b_sixkills.py/.txt`: shipped five-restart/sixth-kill policy, one fake urgent email/push, ack and status-label guard.
- `codex_s4b_extra.ps1`, `codex_s4b_e2e.txt`, `codex_s4b_golive_sim.txt`, `codex_s4b_venv_{powershell,pwsh}.txt`: separate fake end-to-end, checklist simulation and both-shell venv checks.
- `codex_s4b_connect_sites.txt`, `codex_s4b_changed_code.txt`: static connect inventory and scoped implementation diff.
- `codex_s4b_snapshot.ps1`, `codex_s4b_{prelive,postlive}.json`, `codex_s4b_snapshot_{prelive,postlive}.txt`: repository/project/folder/task/process captures.
- `codex_s4b_tree.py`, `codex_s4b_tree_{prelive,after}.json`, `codex_s4b_tree_{prelive,after}.txt`: wider file metadata window, `changed []`.
- `codex_s4b_compare.py/.txt`, `codex_s4b_baseline_temp.txt`: full comparison, exact suite/final-line extraction, and retained baseline-folder evidence.

## 10. What works and what could not be checked

CONFIRMED: guarded snapshots, switch preflight/put-back/read-back, timely caller transport timeout, same-tick pause application, backup failure reporting with retained ciphertext, registered fixture control, real disposable process supervision, fake alert escalation/ack, fail-closed heartbeat, docs-only second-release qualification, and truthful restore history all work in the tested paths. The tests use disposable C: roots and fake secrets/delivery; no link points at T:.

UNVERIFIED real-host behavior is intentionally outside the authorized execution scope. After corrections and a READY audit, exact settling commands/actions are:

- Credential access: handoff steps 4/5 (`powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\set-alert-secrets.ps1`, then `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\set-backup-key.ps1`); deploy/install/start as steps 8-10, then `python -B C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py --home C:\Jarvis\home doctor` as CJ.
- Real TLS/channel delivery: `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\send-test-alert.ps1`; expect all three sent and actual receipt. The deadline probes used loopback without TLS; they do not prove a real server's behavior.
- Gates (a)/(b): deployed entry point above with `test-critical`, tap phone Acknowledge, then `status` and observe 30 min; `Stop-ScheduledTask -TaskName JarvisEngine`, wait 20 min and receive DOWN, then `Start-ScheduledTask -TaskName JarvisEngine`, wait <=6 min and receive UP/doctor healthy.
- Gate (c): deployed entry point with `backup-now`; `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\restore-jarvis.ps1 -File C:\JarvisBackup\<emitted filename> -UseRecoveryKey`; wait 6 min, then deployed doctor. The emitted filename cannot be specified before a real backup exists.
- Gates (d)/(e): handoff steps 14/15, physically unplug/replug and run deployed `status`; for (e), stop task, unplug, start task and observe the entire 30 min. No shell command substitutes for the physical mount change.
- Gate (f): deployed entry point with `acceptance start-fixture`, then `acceptance kill-fixture` six times, each after the previous restart; verify one real urgent email and push, acknowledge, then `resume --service acceptance-fixture` and `acceptance stop-fixture` as step 16.
- Gate (g): execute RELEASES.md's one-line-note/tag commands only after READY/v1.0.0, then `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\deploy-jarvis.ps1 -Tag v1.0.1`; `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\rollback-jarvis.ps1`; deployed doctor/status must identify v1.0.0. Follow the checklist's watchdog pause/resume.
- Visual acceptance: `python -B 40_TESTS\demo_step3.py`, inspect http://127.0.0.1:8799/ in Chrome, including 390 px/reduced motion/hover/node panels. Data/HTTP tests do not establish appearance.
- Fresh 30-minute soak: not run in this re-audit; settling command `python -B 40_TESTS\soak_step4.py --minutes 30`. Builder's previous soak results are not adopted as this session's proof.
- Real DNS-stall duration/resource exhaustion: not induced. The deterministic command `python -B 70_LOGS\codex_s4b_dns_workers.py` settles the missing worker-cap behavior without causing a real outage; production DNS timing is not claimed.

CONFIRMED: next owner action is to return S4BR-01 to the builder for correction and a scoped follow-up. No go-live action is authorized by this verdict.
