# Independent re-audit of SP-01–SP-06

## 1. Verdict

**NEEDS CORRECTIONS.** The six reported reproductions are addressed, but SP-02's submission-failure recovery is incomplete: an injected thread-start failure leaves the worker unable to execute subsequent tasks, which become permanently running. No release clearance is given.

Auditor: Codex, 2026-10-29. Reviewed `71ea33c..1730713`, with handoff `f540a46`. HEAD at session start was `f540a46`; its changes after `1730713` are handoff/RESUME documentation only. Read RESUME first, then the correction handoff and original audit. Confirmed working directory `T:\010_AITOOLS\JARVIS-ENGINE`, volume label exactly `AITOOLS`. File access, command execution and network access were available. No implementation, tests or RESUME edits; no tags, deployment, actual restore, external sends or live process termination.

## 2. Findings

### SP-02-R1 — MEDIUM — Thread-start failure poisons subsequent agent submissions

- **Confidence: CONFIRMED.** Injected failure and exact code path.
- **Files/lines:** `20_SRC/jarvis_engine/worker.py:44-57,98-105`; `20_SRC/jarvis_engine/agent_work.py:119-141`.
- **What happens:** `Worker.submit` assigns `self._thread` before calling `start()`. If start raises (for example a transient inability to allocate a thread), the new agent-work handler marks the first task failed with `submit_RuntimeError`. The worker retains the never-started Thread. The next submission skips thread creation because `_thread` is not None, clears `_done`, and returns True. There is no thread to consume that task. It remains running; subsequent ticks return on `busy()`, and scheduled work for that agent is blocked. `Worker.close` also attempts to join the never-started thread and can raise RuntimeError.
- **Expected:** A refused/failed submission must leave a usable worker, or a clearly failed worker that refuses further submissions and allows tasks to finish with a reason. A task must not be accepted without an executor.
- **Evidence:** `70_LOGS/codex_sp_recovery_probe.py` patches only `threading.Thread.start` to raise on the first apply, removes the patch, queues another task and applies again. Actual result: `first= failed second= running busy= True alive= False ended= False`; the assertion that the second pass completes fails (1 test, 1 failure). Read `busy()` and `close()` to trace indefinite waiting and the shutdown consequence. No real process operation, model call or send occurs.
- **Recommended fix:** Roll back worker thread state when start fails; ensure acceptance means an executor exists, and make close safe after a failed start. Add a regression that injects one start failure through the real Worker, then verifies a later task executes and cleanup succeeds. The existing regression replaces `submit` wholesale, so it does not exercise the partially mutated worker.
- **Scope:** The underlying Worker defect predates this correction range. It is a remaining failure case in SP-02's stated submission-exception recovery, not evidence that the correction introduced the Worker defect. The original output-permission and malformed-URL failures are fixed.

## 3. Verified behavior

All statements below are **CONFIRMED** by exact code review and the cited executions; successful fixture tests do not establish production integration.

| Original finding | Independently verified result |
|---|---|
| SP-01 | Parsed argv selection rejects unrelated scripts referencing home/homework, altered entry points and non-Jarvis launchers; accepts core/current and the exact service launcher fixtures. Rechecking creation time, command line and executable identity prevents a changed/reused identity reaching the fake stop function. The new selector and stop tests passed in Windows PowerShell and pwsh. |
| SP-02 | Unexpected output PermissionError ends the task with a finished timestamp and a worker-connection action-log row; later scheduled work can queue. Malformed model URL is refused and logged in both tool-use/action records without fetching. Tool filesystem errors are logged refusals. Connection-open failures, unexpected callback failures, false submit returns and throwing submit mocks finalize the current task. Additional independent probes show a transient open failure and a callback exception each allow the next task to complete. Thread-start recovery remains the finding above. |
| SP-03 | Granted email-only, push-only and combined notices reach exactly those fake sinks; private note text is absent from transport arguments. Scopes/cards remain separate while held; production holds, retry timing, no repeated successful email, closure after all selected channels and no critical escalation passed. The dashboard request reaches both fake channels exactly once. Read the real core context to confirm it passes `dedupe_min=0`, as the fixtures do. |
| SP-04 | An eligible scheduled task executes around an older quiet-hours-held task; Run now subsequently executes the held task. Selection scans queued tasks in priority/age order and preserves ordering among eligible tasks. |
| SP-05 | With over 1,000 old rows, the actual answer prompt includes the current question and excludes earlier pending and future completed rows. The descending bounded query is reversed for chronological display. |
| SP-06 | Commands derive from this runtime's script folder, with repository, bootstrap-source and release fixture layouts; apostrophes are quoted, missing files suppress commands with an explanation. Read controls.js to confirm it consumes those commands instead of the old T: literal. Commands were inspected, not executed. |

Independent execution evidence, with all disposable data directed into `70_LOGS`:

- `codex_sp_reaudit_targeted.txt`: 50 tests, OK, exit 0 (`test_sphere_corrections`, grants, chat, controls). Includes both PowerShell process-fixture runs.
- `codex_sp_reaudit_adjacent.txt`: 60 tests, OK, exit 0 (sphere, agents, alert policy/model/escalation/dispatch bounds).
- `codex_sp_reaudit_gates.txt`: 24 tests, OK, exit 0 (runtime registry/pins, source warnings, outbound inventory).
- `codex_sp_additional_probe.py` / `.txt`: 3 independent tests, OK: connection retry, worker callback recovery, and five invalid URL forms logged without fetching.
- `codex_sp_identity_probe.ps1`, `codex_sp_identity_powershell.txt`, `codex_sp_identity_pwsh.txt`: each shell passes one positive and four negative identity cases, three changed-identity refusals, and one unchanged identity passed to fake stop. CIM and Stop-Process are replaced locally. Neither probe queries or terminates real processes.
- `git diff --check`: passed.

These passing runs total 137 Python tests, plus the additional PowerShell probe assertions. The separate one-test thread-start probe fails as documented. Existing tests were executed unchanged; custom probes are only in `70_LOGS`.

### Exact builder full-suite accounting

Read both entire final log files, checked their summaries/exit markers and counted the individual skipped entries. These are builder log results, not newly executed full suites:

| Log under 70_LOGS | Logged code HEAD | Tests run | Passed excluding skips | Skipped | Failures/errors | Exit | unittest time |
|---|---|---:|---:|---:|---|---:|---:|
| `sp_correction_nonlive_final.txt` | 1730713 | 1,126 | 1,110 | 16 | none; OK | 0 | 577.628 s |
| `sp_correction_live_final.txt` | 1730713 | 1,126 | 1,119 | 7 | none; OK | 0 | 594.464 s |

Both logs include `RESULT: PASS (60 checks)` for powershell.exe and pwsh.exe. These embedded checks are not 120 additional unittest test cases. The wrapper elapsed times are 580 and 597 seconds, respectively. Calling these results "1,126 passed" is imprecise: unittest's run count includes skips.

The seven common skips are the legacy Piper download, legacy tracker creation, STT, TTS, real XLSX characterization, final-file symlink and GUI resume-file symlink tests. Reasons: optional dependencies/hardware/downloads (five) and missing symlink privilege (two). Non-live additionally skips eight GUI live smoke/read-only cases and the live watcher case (nine); individually counted skip entries match 16 and 7. The builder logs identify the commit and result; logs alone cannot independently prove the exact working-tree state at execution time.

## 4. What could not be checked

- No full-suite rerun this session. The independent focused/adjacent/gate runs above were executed against the unchanged correction code; the two full-suite totals were verified from the requested logs. A broad 69-test attempt (`codex_sp_reaudit_regression.txt`) ended with 3 failures and 3 error records: four A108 restore cases and the backup wrapper's two shell subtests were blocked by `aitools_volume` containment refusals because TEMP/TMP were deliberately under this project's `70_LOGS`. Those outcomes do not establish a correction regression. The other selected modules were then run separately and passed (60 tests). To settle the blocked integration cases, run their disposable fixture suites on an explicitly authorized non-AITOOLS scratch volume. The production guard was not weakened to obtain a pass.
- No host process-stop integration, actual restore, installation, deployment, external notification delivery, provider call or real public-page fetch. Process selection and stop effects used mocked CIM/Stop-Process, while notification delivery used fake sinks. Settle transport integration with a separately authorized real delivery check; settle process/restore integration only in an isolated disposable installation with owned fixture processes.
- Identity recheck and OS stop remain separate operations; no claim of eliminating the final PID-reuse race. Unreadable/unsupported identities fail closed and can leave a database busy. No adversarial filesystem race or persistent DB-write outage was exercised. Settle those with controlled filesystem/DB fault injection and a specified expected recovery policy.
- No new browser rendering/accessibility/performance verification. This re-audit covers the six findings and adjacent correction behavior, not every feature of the earlier sphere release.

## 5. Session record

Commands read project source/history/logs, ran the named unittest modules and custom probes, and checked git status/diff. Python bytecode generation was disabled. TEMP/TMP pointed to `T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS`, so fixture writes/cleanup stayed within this project; no deployed installation was accessed. Probe scripts and text logs are the `70_LOGS/codex_sp_*` files named above; disposable test fixture directories also lived there. An initial PowerShell probe stopped before its assertions because its local variable collided with read-only HOME; the variable was renamed and both shells rerun successfully. Only this report is staged for commit. No RESUME update.

**CJ's one next action:** Give this report to the builder in this project and request correction of SP-02-R1 with a real-Worker start-failure recovery regression, returning the pushed commit hash and updated handoff for re-audit. Expected result: subsequent tasks execute and worker cleanup succeeds after the injected start failure.
