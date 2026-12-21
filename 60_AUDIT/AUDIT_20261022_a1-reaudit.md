# Audit: A1 scoped re-audit

Date: 2026-10-22. Auditor: Codex. Builder: Claude Code.
Audited HEAD: 406272b61c8b2396eb06a90e8b15347cc3f6084c
Range reviewed: b84319c..406272b61c8b2396eb06a90e8b15347cc3f6084c
Scope: A1-01 through A1-05 and the requested quick v1 regression.

## 1. Verdict

**READY.** CONFIRMED: the five scoped defects are fixed in the exercised cases, all four required mode runs and the additional guarded full suite pass, and the final isolation comparison passes. No new product finding was established in this scope.

**CONFIRMED: v1 is CLEARED for go-live with the team and all D33 operational features switched off, profile home. The tag test count is 922.** This clears the audit prerequisite; it does not declare v1 LIVE. CJ must still perform the real deployed checks (a)-(g). This report does not grant the separate full D33 feature audit.

## 2. A1 status and evidence

All paths in this section are relative to the project. All logs/probes are in gitignored `70_LOGS`.

| ID | Status | Confidence and evidence |
|---|---|---|
| A1-01 | FIXED | CONFIRMED: `20_SRC/jarvis_engine/claude_cli.py:63` runs the runner inside `outbound.bounded` at line 68. The saved `codex_a1_claude_cap.py` now prints pool `(4, 4)`, runner calls `[]`, result false, and workers 0 after release. The normal wrapper refuses too. `SharedOutboundCap` verifies admission, accounting during a runner, and retained accounting after its caller times out until that runner ends. |
| A1-02 | FIXED | CONFIRMED: `20_SRC/jarvis_services/prospecting/pitch.py:24` derives concept sentences only from features; `sample.py:118` reads those features from the built page, and `sample.build` supplies them to the draft. The saved draft rerun, independent HTTPS/contact fixtures, and `DraftMatchesSample` pass. No HTTPS, speed, hosting, current-details or absent-contact promise is made about the concept. |
| A1-03 | FIXED | CONFIRMED: `20_SRC/jarvis_engine/control.py:138` records a task-id cutoff and unique resume token; `core.py:280` consumes it independently of process state; `tasks.py:65` closes only open tasks through that cutoff. The saved running-worker reproduction now has zero open tasks and one logged closure. Running, paused, failed, double-resume, pre-start resume, and post-request task cases pass. |
| A1-04 | FIXED | CONFIRMED for the scoped change-detection behavior: `40_TESTS/test_outbound_inventory.py:109` tracks direct/aliased watched imports and constant getattr forms. The saved direct-os-import reproduction now fails the real gate. Extra parsed-only importlib, __import__, getattr(os, 'system'), aliased os/getattr, and `from subprocess import Popen as P` mutations all fail it. Limits below remain explicit. |
| A1-05 | FIXED | CONFIRMED: `20_SRC/jarvis_engine/channels.py:51` defines EHLO_NAME; `_NamedSMTP` at line 331 supplies it to both guarded classes; the real factory at line 372 passes local_hostname explicitly. Raising and blocking lookup fixtures succeed without invoking those lookups. The guarded email subset and formerly failing queue case pass. |

### Provider coverage and lifetime

CONFIRMED by reading `providers.py`, `production.py` as text only, `openai_compat.py:80`, `claude_cli.py:63`, `ollama.py`, and the outbound search: the complete model-adapter list is Groq, Cerebras and OpenRouter through HttpProvider/urllib_transport; Claude through ClaudeCli; Ollama through OllamaProvider. All real non-local provider operations enter the shared pool. Ollama is the sole model-adapter exemption, explicit under D34. Injected fake transports are test/composition seams, not additional shipped real adapters.

CONFIRMED: email, push, phone acknowledgement poll, watchdog and digest also use the pool. GUI listening, registered-service/backup-tool launches, process supervision, read-only doctor/task and watcher/git queries, and CJ's terminal button are outside it because they are not provider/channel outbound operations. Native volume/path/job/credential-read helpers are not sends. No additional real provider adapter outside the gate was found.

CONFIRMED: admission is held until the worker thread actually ends (`outbound.py:_prune`), including an overdue fake Claude runner. The real runner uses subprocess.run with a timeout and returns only after that call completes; its bounded wrapper does not release admission merely because the waiting caller times out. The cap is per interpreter, not machine-wide. `10_DOCS/OUTBOUND_INVENTORY.md` and `STEP4_DESIGN.md` section 16 accurately distinguish the core's pool from the separate CJ-run test-alert and bench pools. Separate future service-process model wiring still requires an explicit accounting decision.

UNVERIFIED: a real Claude child/provider operation was prohibited. The measured lifetime tests use fake runners, and no real Claude networking is claimed. After separately enabling/configuring that lane, the exact existing command to exercise it is `python -B C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py --home C:\Jarvis\home bench general`; real child lifetime additionally requires recording outbound.pressure during that command, including a timeout. That future enablement is outside this clearance.

### Draft and resume details

CONFIRMED: the no-contact/http fixture retains `[YOUR NAME / WHAT YOU DO]`, `[YOUR CONTACT DETAILS - CJ fills this in before sending]`, the THEIR PHONE / EMAIL blank, sender-name, postal-address, opt-out and sample-link blanks. The concept/non-affiliation notice and H4 subject/name cleaning remain intact. Observations about the original site's HTTP or measured load time remain observations, not claims about the concept.

CONFIRMED: independent fixtures with an HTTPS business URL and neither, either, or both contact fields make contact claims only for text actually present in the sample header. All concept sentences pass the separate test parser. Removing the viewport omits the phone-layout sentence. Removing the displayed phone text removes its parsed feature. An HTTPS source URL never becomes a sample-hosting promise.

CONFIRMED: healthy running workers retain their PID without start/stop/restart rows or added alert/delivery rows. Paused and failed cases still resume and close once. Two resumes before one tick do not duplicate closure, and a task created after the request is not prematurely closed. A resume made with no core running closes once at the first tick after startup (`codex_a1r_resume_edges.py`), settling the handoff's previously unverified case.

### Inventory and SMTP limits

CONFIRMED: the scanner's own module documentation and inventory describe a review/change-detection gate, not a sandbox. The requested ordinary spellings fail the actual gate. `codex_a1r_scanner_limits.py` also records misses: `__import__('os').system(...)`, `importlib.import_module('os').system(...)`, an aliased `from importlib import import_module as im; im('subprocess')`, and computed getattr names return no sites. These fixture lines were parsed only, never executed. The FIXED status does not claim complete Python capability detection. Runtime-built names, exec, external modules and hidden indirection remain beyond the gate.

CONFIRMED: the source search and AST review find no getfqdn/gethostbyaddr call in a send path and no other SMTP construction in 20_SRC. Mentions in channels documentation and the GUI bind comment are not calls. Both guarded SMTP classes supply jarvis.local even when constructed without a hostname; the real factory supplies it explicitly. The loopback sink sees that EHLO name. With getfqdn/gethostbyaddr/gethostname patched to raise, sending succeeds and none is called; with lookup functions patched to wait, sending still succeeds in under two seconds and never enters them. Inventory notes correctly explain that standard-library internal calls cannot be found by its source scan; behavior tests cover this gap. Real Gmail acceptance is still unverified.

## 3. New findings

CONFIRMED: none established in this scoped re-audit (0 CRITICAL, 0 HIGH, 0 MEDIUM, 0 LOW). The scanner limits and per-process pool qualification above are retained limitations, not claims of hidden active sends or a machine-wide cap.

## 4. Independent test runs

CONFIRMED: canonical C: TEMP/TMP, PYTHONDONTWRITEBYTECODE=1, Python -B and GIT_OPTIONAL_LOCKS=0 were used for the successful runs. The four host mode runs are sequential, non-live twice then JARVIS_GUI_LIVE=1 twice, using `python -B -m unittest discover -s 40_TESTS -t 40_TESTS`. Host-prefixed logs distinguish these complete successful reruns from the saved sandbox failures.

The following table reproduces each successful suite's exact final summary/result/exit lines; there is a blank line between `Ran ...` and `OK ...` in each log.

| Log under 70_LOGS | Exact final lines | Confidence |
|---|---|---|
| codex_a1r_host_nonlive_1.txt | `Ran 922 tests in 624.873s` / `OK (skipped=16)` / `exit=0` | CONFIRMED |
| codex_a1r_host_nonlive_2.txt | `Ran 922 tests in 626.773s` / `OK (skipped=16)` / `exit=0` | CONFIRMED |
| codex_a1r_host_live_1.txt | `Ran 922 tests in 657.507s` / `OK (skipped=7)` / `exit=0` | CONFIRMED |
| codex_a1r_host_live_2.txt | `Ran 922 tests in 688.795s` / `OK (skipped=7)` / `exit=0` | CONFIRMED |
| codex_a1r_guarded.txt | `Ran 922 tests in 665.903s` / `OK (skipped=16)` / `PRODUCTION IMPORTED False` / `GUARD refused real non-loopback network attempts: 0 []` / `exit=0` | CONFIRMED |

CONFIRMED: each of these five full runs contains both powershell.exe and pwsh.exe PASS results for backup 30, deploy 40, deploy recovery 26, secrets 43, and task-definition 20 checks. Separate `codex_a1r_venv_powershell.exe.txt` and `codex_a1r_venv_pwsh.exe.txt` each end `RESULT: PASS (39 checks)` / `exit=0`.

CONFIRMED: `codex_a1r_golive.txt` ends `RESULT: ALL SIMULATED STEPS PASS` / `GUARD refused real non-loopback network attempts: 0 []` / `exit=0`. Every simulatable checklist step passes, including gates (a)-(g); accounts and actual host acceptance remain explicitly real-world only. Expected invalid-argument/HTTP negative-test output and an unclosed-file ResourceWarning remain in logs; this is not a warning-free claim.

### Saved failures and probe exits

| Log or probe/output pair under 70_LOGS | Exact result or final evidence | Confidence |
|---|---|---|
| codex_a1r_nonlive_1.txt (sandbox) | `Ran 922 tests in 591.072s` / `FAILED (failures=1, errors=6, skipped=16)` / `exit=1` | CONFIRMED: PowerShell 7 launch and CIM permission restrictions; host rerun passes. |
| codex_a1r_nonlive_2.txt (sandbox) | `Ran 922 tests in 590.096s` / `FAILED (failures=1, errors=6, skipped=16)` / `exit=1` | CONFIRMED: same restrictions; host rerun passes. |
| codex_a1r_runner.txt | Get-ScheduledTask Access denied; stopped at pre-live capture, so no sandbox live suites ran | CONFIRMED; complete host captures used instead. |
| codex_a1r_venv_pwsh_sandbox.txt | pwsh.exe could not be accessed; final `exit=` has no numeric child exit because launch failed | CONFIRMED; host check passes. |
| codex_a1r_extra_shorttemp.txt | `Ran 23 tests in 5.881s` / `FAILED (errors=17)` / `exit=1` | CONFIRMED: my first extra-probe invocation inherited shortened DRABSN~1 TEMP, refused as redirected. Canonical-path rerun below passes. |
| codex_a1r_rerun_codex_a1_claude_cap.txt | runner calls `[]`, workers 0 after; original reproduction assert stops it; guard refused 0; `exit=1` | CONFIRMED: expected disappearance of original defect. |
| codex_a1r_rerun_codex_a1_resume.txt | open task count 0; requested/closed logged; old reproduction fails; guard refused 0; `exit=1` | CONFIRMED: expected disappearance. |
| codex_a1r_rerun_codex_a1_independent.txt | actual direct-import gate passes=False, sites={'os.system'}; guard refused 0; `exit=1` | CONFIRMED: expected disappearance; original probe stops before drafts, hence separate draft checks. |
| codex_a1r_rerun_a1fix_probe_draft.txt | `A1-02 RE-CHECK: ALL HOLD`; 11 checks; guard refused 0; `exit=0` | CONFIRMED |
| codex_a1r_rerun_codex_a1_focused.txt | `Ran 91 tests in 130.375s` / `OK`; guard refused 0; `exit=0` | CONFIRMED |
| codex_a1r_rerun_a1fix2_email_guarded.txt | `Ran 49 tests in 104.639s` / `OK`; guard refused 0; `exit=0` | CONFIRMED |
| codex_a1r_rerun_codex_a1_history.txt | `HISTORICAL BEFORE/AFTER REPRODUCED`; guard refused 0; `exit=0` | CONFIRMED: historical failing-before cases are intentional. |
| codex_a1r_rerun_codex_a1_qualification.txt | actual v1.0.0 refused as not annotated; guard refused 0; `exit=0` | CONFIRMED: old probe prints hard-coded 904; it does not measure current count. |
| codex_a1r_qualification.py/.txt | actual same refusal; corrected printed count 922; guard refused 0; `exit=0` | CONFIRMED: 922 is established by full suites, not this print. |
| codex_a1r_extra.py/.txt | `Ran 23 tests in 20.013s` / `OK`; `EXTRA PROBES HOLD; production not imported`; guard refused 0; `exit=0` | CONFIRMED |
| codex_a1r_resume_edges.py/.txt | `Ran 8 tests in 1.784s` / `OK`; pre-start and double-before-tick checks hold; guard refused 0; `exit=0` | CONFIRMED; includes inherited running/paused/double cases. |
| codex_a1r_scanner_limits.py/.txt | `Change-detection limits reproduced; no fixture code executed`; guard refused 0; `exit=0` | CONFIRMED |

## 5. Quick go-live regression and what works

| D24 acceptance item | Confidence and current evidence |
|---|---|
| Step 4.1 mount timing / start absent | CONFIRMED fixtures: test_digest.MountTiming, test_runtime_watcher; physical drive remains outstanding. |
| Step 4.2 killed helper, restart, one email | CONFIRMED fake test_step4_e2e and test_acceptance; real channels remain outstanding. |
| Step 4.3 alert template, dedupe/rate/ack/push | CONFIRMED current alert tests, focused E2E and simulation. |
| Step 4.4 failing health withholds heartbeat | CONFIRMED test_heartbeat, test_health_age, E2E and simulation. |
| Step 4.5 accurate node summary/digest | CONFIRMED digest/node/GUI data tests; visual judgment is unverified. |
| Step 4.6 qualification/deploy/recovery/rollback | CONFIRMED disposable deploy/qualification/containment/recovery and both-shell tests; real tag/install remain outstanding. |
| Step 4.7 encrypted backup/restore | CONFIRMED disposable real-cipher round trips, wrong-key/tamper/sidecar/retention/offsite cases and both-shell checks. |
| Step 5.1 pitch queue, killed team service alert, independent builder | CONFIRMED test_step5_e2e and test_team_runtime.Failures, including focused/extra reruns. |
| Step 5.2 GUI approve/reject and log | CONFIRMED test_gui_approvals, queue tests and fake E2E. |
| Step 5.3 exact payload/destination, expiry/replay, lost link | CONFIRMED test_approval_queue and GUI token/Host/Origin tests; no actual phone was used. |
| Step 5.4 no unapproved outreach | CONFIRMED ApprovedGoesNowhere, fake E2E counters and source tracing: approving sends nothing. |

CONFIRMED: the current registry pins pass the runtime/registry tests. Cloud/Claude providers ship disabled/cap 0; general, prospecting and research lanes are off/cap 0. Team switch absent means off, its service autostarts are false, areas/categories empty, and production search/fetch/renderer stubs refuse. Local switch absent means off even though the local provider's enabled flag permits a later CJ switch. Connector switches are off; no production OAuth transport exists. Research has no request and no autostart; training is off/budget 0 with a stub runner; imported skills begin quarantined without an execution path. Profile defaults home. New UI/data code being present is not an automatic team/provider enablement.

CONFIRMED: S4BR checklist steps 1-18 and checks (a)-(g) remain consistent with the exercised v1 behavior when the count is updated to 922 and new operational switches stay off. Planned downtime requires the documented watchdog pause/resume; do not pause during the missed-ping test. Resume does not acknowledge a critical alert. The old six-minute deployment estimate is not supported by these roughly 10-11.5-minute suites. No actual v1.0.0 tag exists; read-only qualification correctly refuses it. A future annotated tag must name this committed READY report and `Tests: 922`; no tag was made or moved here.

## 6. Preconditions, proofs and saved artifacts

CONFIRMED: file reading and command execution were available. Network was restricted; authorized Git fetch required host execution after a sandbox FETCH_HEAD denial. Get-Volume also required host permission and returned exactly AITOOLS. Working directory was `T:\010_AITOOLS\JARVIS-ENGINE`. RESUME was read first, then the newest specified handoff, Audit 1/probes and changed source. After fetch the tree was clean, HEAD equaled origin/main at the audited SHA, and 406272b was in history. The range log was listed: ae38d52, 9479667, 07aef9d, f476fd2, a0ce8b3, 7e50aff, 406272b. Session model selection was not changed through tools.

CONFIRMED final proof: `codex_a1r_final_compare.txt`, exit 0, compares pre-live to the final idle capture. All 14 repository HEADs, porcelain status, index SHA-256 and index timestamps match. All 109,584 file metadata records match. This covers repository trees under T:\010_AITOOLS, excluding .git, node_modules, 70_LOGS and 999_PCARCHIVE; it is not a content-hash scan of the whole T: volume. All three C: production folders remain absent; matching Jarvis tasks remain empty. No jx-* folder was added or removed; the sole baseline demo folder remains. Python 0 -> 0, Edge 22 -> 22 with the same PIDs, Ollama 0 -> 0; process additions/removals are both empty.

CONFIRMED capture timing disclosure: the automatic immediate post-live snapshot overlapped the separately guarded suite's running fixture processes. Repositories and file lists already matched there, but it contained two active temporary fixtures and three Python processes. `codex_a1r_host_compare_initial_complete.txt` therefore stops at its no-new-temp assertion, exit 1. After all tests and the simulation exited, a fresh final capture and comparison passed. The earlier `codex_a1r_host_compare_initial.txt` was invoked before the snapshot file crawl finished and failed on the not-yet-written tree JSON, exit 1. Both timing failures remain saved; neither is presented as an isolation PASS.

CONFIRMED saved infrastructure/evidence in 70_LOGS:

- `codex_a1r_runs.ps1`, `codex_a1r_host_runs.ps1`, their runner/progress logs and six mode logs (two failed sandbox plus four passing host runs).
- `codex_a1r_guarded_suite.py`, `codex_a1r_guarded.txt`; the unchanged `s4br_probe_guard.py` wraps every network-capable probe and the simulation.
- `codex_a1r_snapshot.ps1`, `codex_a1r_tree.py`, host variants, host prelive/postlive/final state and tree JSON; initial/final comparison scripts and outputs; `codex_a1r_final_snapshot.txt`.
- The retained original `codex_a1_claude_cap.py`, `codex_a1_resume.py`, `codex_a1_independent.py`, `codex_a1_focused.py`, `codex_a1_history.py`, `codex_a1_qualification.py`, `a1fix_probe_draft.py`, `a1fix2_email_guarded.py`, with fresh `codex_a1r_rerun_*` outputs listed above. Publishing/infrastructure scripts from the old audit were not mistaken for probes or run.
- New `codex_a1r_extra.py`, `codex_a1r_resume_edges.py`, `codex_a1r_scanner_limits.py`, `codex_a1r_qualification.py` and outputs; failed short-TEMP output retained separately.
- `codex_a1r_preconditions.txt`, `codex_a1r_changed_code.txt`, `codex_a1r_changed_detail.txt`, `codex_a1r_numbered.txt`, `codex_a1r_outbound_search.txt`, `codex_a1r_d24.txt`, `codex_a1r_summaries.py/.txt`, both-shell venv logs and `codex_a1r_golive.txt`.
- `codex_a1r_report_check.py/.txt`: CONFIRMED the actual release parser reads this report as READY with the audited SHA; guard refused 0, exit 0. This validates report format, not a nonexistent tag.

CONFIRMED guard limitation: the saved guard is a process-wide Python audit hook allowing loopback; child processes do not inherit it. Reviewed fixed-launcher/fixture wiring and injected transports constrain those children, but this is not OS firewall or packet-capture proof. No real web request/provider call, message, OAuth, Claude spawn, Credential Manager write, production.py import, scheduled-task change, real 30_SCRIPTS execution or production C: directory creation was performed. PowerShell tests construct task definitions and inject registration; snapshots only query tasks. Scratch files/probes are in 70_LOGS; disposable fixtures are on C:. No archive was traversed. The only tracked edit is this report, created after proof captures.

## 7. What could not be checked

UNVERIFIED: actual Gmail acceptance of EHLO jarvis.local, TLS delivery, phone acknowledgement, watchdog DOWN/UP, live secrets/task identity, physical drive events, deployed backup/restore and real rollback were prohibited. After tagging/setup, the exact settling commands/tests remain:

| Check | Settling command or exact manual test (not run here) |
|---|---|
| Initial real channel/EHLO acceptance | `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\send-test-alert.ps1`; require all three sent and receipt. |
| Task identity/secret access | `python -B C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py --home C:\Jarvis\home doctor`; require running core and healthy checks as CJ. |
| (a) critical/phone ack | Same deployed entry point with `test-critical`, tap phone Acknowledge, then `status`; no repeat for 30 minutes, checklist step 11. |
| (b) watchdog | `Stop-ScheduledTask -TaskName JarvisEngine`; wait 20 minutes for DOWN; `Start-ScheduledTask -TaskName JarvisEngine`; verify UP/doctor within six minutes. |
| (c) backup/restore | Deployed entry point with `backup-now`; `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\restore-jarvis.ps1 -File C:\JarvisBackup\<emitted filename> -UseRecoveryKey`; doctor after six minutes. |
| (d/e) physical drive | Checklist steps 14/15: physical unplug/replug and task start while absent; deployed `status` each minute, one absent event/no alert during the 30-minute absent-start check. |
| (f) deployed fixture | Deployed `acceptance start-fixture`, then `acceptance kill-fixture` six times, waiting for each restart; verify critical email/push, acknowledge, resume then stop as step 16. |
| (g) real rollback | Following RELEASES.md's second docs-only release: `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\deploy-jarvis.ps1 -Tag v1.0.1`; then `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\rollback-jarvis.ps1`; doctor/status must show v1.0.0. |
| Visual appearance | `python -B 40_TESTS\demo_fullrun.py`; manually inspect the local demo in Chrome, then Ctrl+C. |

UNVERIFIED: no fresh 30-minute soak or actual resolver outage was required/run in this scoped session. The exact fixture-soak settling command is `python -B 70_LOGS\s4br_probe_guard.py 40_TESTS\soak_step5.py` (its default is 30 minutes). Deterministic DNS-stall/cap regressions did pass in the full/focused suites; they do not measure a real Windows resolver outage.

CONFIRMED next owner action: CJ creates and pushes the annotated v1.0.0 tag using this READY report and Tests: 922, before following the physical go-live checklist with all new operational features off.
