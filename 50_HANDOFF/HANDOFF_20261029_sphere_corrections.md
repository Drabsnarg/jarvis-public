# SP-01–SP-06 correction handoff

Date: 2026-10-29. Builder: Codex under CJ's explicit correction-round authorization. The independent audit is pending. No release verdict, tag, or deployment was made.

## Scope and commits

The original findings are in `60_AUDIT/AUDIT_20261029_sphere.md` at `71ea33c` and remain unchanged. Correction code range for independent re-audit: `71ea33c..1730713`.

- `060ba85` fixes SP-01 through SP-06.
- `1730713` fixes worker-thread failure logging found during correction verification.

## SP-01–SP-06 status

| Finding | Cause and correction | Regression evidence | Status and limits |
|---|---|---|---|
| SP-01 | `30_SCRIPTS/jarvis-backup-lib.ps1`: replaced command-line substring selection with parsed Python argv checks for the Jarvis entry point or exact registered service launcher, bounded release/current path and exact home; rechecks PID creation time and identity before stop. | `40_TESTS/test_sp_process.ps1` and `test_sphere_corrections.py`: injected CIM process rows and fake Stop-Process, both Windows PowerShell and pwsh. Rejects homework lookalikes, unrelated scripts, malformed launcher forms and recycled PID; accepts core/current and registered service fixtures. | **RESOLVED for the reported misselection.** No real process was terminated. Actual host process termination was not exercised; the identity recheck and stop are separate OS operations. Unsupported or unreadable identities fail closed and may leave restore to report a busy database. |
| SP-02 | `agent_work.py` now finalizes unexpected run errors, submission refusals/exceptions, and worker connection/execution errors. `agent_tools.py` converts malformed URL and filesystem errors to refusals; `grants.py` records filesystem refusals. Failure logging uses the worker's DB connection. | Injected permission errors, bad URL, connection error, false/throwing submit; asserted terminal state, reason, tool-use/action rows, schedule progress and no worker logging error. | **RESOLVED.** Persistent database write failure still prevents durable task state/logging until storage recovers. |
| SP-03 | `agent_tools.py` carries the granted email/push channels into a fixed, scoped alert route. `alerts.py` dispatches those routes under existing caps/holds, avoids merging different scopes, and routes dashboard test alerts to both promised channels without critical escalation. | Fake email/push sinks verify each scope, live-work holds, retries, no repeated successful channel, no agent text sent, no critical escalation and test-alert behavior. | **RESOLVED in injected dispatch tests.** Real email/phone delivery was not attempted; transport availability remains unverified. Existing unscoped legacy notices fail closed. |
| SP-04 | `agent_work.py` scans queued tasks in priority/age order and selects the first quiet-hours-eligible task; Run now retains priority. | Two-agent test confirms the eligible scheduled task runs around a held task, then Run now runs the held task. | **RESOLVED.** The worker remains serial, so a currently executing slow task still delays other work. |
| SP-05 | `chat.py` reads the latest ten eligible rows at or before the current message, in reverse-query/reversed-display order. | More than 1,000 old rows plus earlier pending, current and future messages; fake wrapper prompt includes the current question and excludes pending/future rows. | **RESOLVED.** Context remains bounded to ten messages. |
| SP-06 | `runtime.py` derives copy commands from the running checkout/release's verified `30_SCRIPTS`; `controls.js` displays those commands and explains when scripts are unavailable. | Temporary repository, bootstrap-source and release layouts, including a path with an apostrophe and a missing script; UI test confirms no hard-coded T: script path. | **RESOLVED.** Availability is checked when the page builds commands; files can change after copying. |

## Verification

- Initial red regressions reproduced the audited process selection, stuck tasks, quiet-hours blocking, missing notification route and stale chat context. Logs: `70_LOGS/sp_correction_red_python.txt` and `sp_correction_worker_log_red.txt`. The process probe used fake CIM results and a fake stop function only.
- Final focused sphere tests: 77 passed, exit 0 (`70_LOGS/sp_correction_targeted_logging_final.txt`).
- Full non-live at `1730713`: 1,126 run, OK, 16 skipped, exit 0 (`70_LOGS/sp_correction_nonlive_final.txt`). Embedded PowerShell: 60 checks passed in powershell.exe and 60 in pwsh.exe.
- Full live at `1730713`: 1,126 run, OK, 7 skipped, exit 0 (`70_LOGS/sp_correction_live_final.txt`). Embedded PowerShell: 60 checks passed in each shell. Live checks preserved their read-only project-root comparison and disposable runtime data.
- Service pins were refreshed with the repository procedure and checked current. `git diff --check` passed. JavaScript syntax check passed.
- Skips: non-live's nine live-only tests, five optional legacy dependency/hardware/download checks, and two symlink-privilege checks. No dependencies were installed.

## Limits and decisions

Confirmed: regression and full-suite results above, at code commit `1730713`. Unverified: actual host process-stop integration, real restore, and real email/phone delivery. No model/provider call, send, deployment, install, restore, scheduled-task change, credential/certificate change or release tag was performed by this correction round.

Needs CJ decision: none introduced by SP-01–SP-06. Earlier choices in `50_HANDOFF/HANDOFF_20261029_sphere.md`, section 7, remain outside this correction scope.

## Independent re-audit

Re-audit code range `71ea33c..1730713`, covering SP-01–SP-06 and the worker logging correction. Start from the unchanged original audit and probe the updated code paths; do not treat this handoff as an audit verdict.

## SP-02-R1 correction (Claude Code, builder, 2026-10-29)

Finding: `60_AUDIT/AUDIT_20261029_sphere_corrections.md`, SP-02-R1 (MEDIUM, CONFIRMED). Code commits: `e06fa69` (fix and tests) and `f032926` (service re-pin with `30_SCRIPTS/repin_services.py --write`, which now reports "every service pin is current"). Tested commit: **f032926**.

### Cause

`Worker.submit` kept `self._thread` before calling `start()`. When `start()` raised, the worker held a thread that never started. The next submit skipped thread creation, cleared `_done` and returned True, so the task stayed `running` with nothing to run it. `busy()` stayed True and blocked that agent's work, and `close()` tried to join a thread that had never started. Every other `submit` caller also ignored the result: alert dispatch could report a previous pass's result, the backup job reported `started`, Backup now logged `backup_requested`, and `offload` (heartbeat and digest) would report `running`, then `busy`, then `overrun` forever.

### Fix

- `20_SRC/jarvis_engine/worker.py`
  - `submit` creates and starts a new thread whenever no live thread exists. It keeps the thread only after `start()` returns.
  - If `start()` raises, `submit` returns False, keeps no thread and leaves `_done` set. `Worker.refused` records the reason: `thread_start_<Exception>`, `busy` or `closed`.
  - True now means a live thread will run the pass.
  - `close()` therefore never sees an unstarted thread.
  - `busy()` now also requires a live thread, so a pass whose thread has gone can never count as in flight. The next submit starts a fresh thread.
  - `offload` returns `{"code": "error", "detail": "submit_<why>"}` when nothing started. This covers heartbeat and digest; digest also schedules its retry.
- `agent_work.py`: a refused submit fails the task with `submit_<why>`, for example `submit_thread_start_RuntimeError`. The existing exception path is unchanged.
- `alerts.py` (`dispatch_job`): returns `error` with `submit_<why>` and any earlier error note, instead of a stale result.
- `backup.py` (`backup_job`): writes the backup's failed row and WARN alert through `report_lost`, then returns `error`. It no longer reports `started`.
- `page_requests.py` (Backup now): logs refuse `backup_not_started` with the reason, instead of `backup_requested`.
- `chat.py` is unchanged. A refused submit leaves the message `pending`, and the next tick tries again on a fresh thread. This is covered by a test.

### Evidence (all CONFIRMED, run this session)

- **Red, on the unfixed code** (`70_LOGS/sp02r1_red.txt`): the 7 new tests gave 4 failures and 8 errors, including `close()` raising on the unstarted thread.
- **New regressions** in `40_TESTS/test_sphere_corrections.py` (classes `WorkerStartFailure` and `ChatStartFailure`). All run through the real `Worker` with a real thread. Only `threading.Thread.start` is patched, to raise for the first N calls.
  - One start failure: the task fails with `submit_thread_start_RuntimeError`. The next queued task runs to `done`, `busy()` returns to False, and `close()` returns True.
  - Three queued tasks after one failure: all three end `done` and `runs == 3`.
  - Three start failures in a row: all three tasks fail, none is ever `running`, and after every tick no task is `running` without a live thread.
  - A thread that ends mid-pass (an injected `SystemExit`): it is not `busy()`. The lost task fails with `worker_incomplete`, and the next task runs on a new thread.
  - Bare Worker: a refused submit keeps no thread. `wait(0)` is True, `close()` is True, and a submit after close is refused as `closed`.
  - The other users: `offload` (heartbeat and digest), `dispatch_job` and `backup_job` each report the refusal and then succeed on the next call. The backup's failed row is recorded through `report_lost`, which is patched in this test.
  - Chat: the message stays `pending`, then is answered.
- **Targeted and adjacent modules** (`70_LOGS/sp02r1_targeted.txt`): 109 tests OK. Modules: test_sphere_corrections, alerts_dispatch_bounds, backup_failures, heartbeat, digest, digest_pending, sphere, sphere_chat, sphere_grants, sphere_controls.
- **Codex's probe** `70_LOGS/codex_sp_recovery_probe.py`, run unchanged (`70_LOGS/sp02r1_probe.txt`): 1 test OK, exit 0, printing `first= failed second= failed busy= False alive= True ended= True`.
  - The second task now runs and ends. It ends `failed` (`error_AttributeError`) because the probe does not patch the model call. A scratch run of the same fixture with no start failure gives the same `error_AttributeError` with `runs= 1`. That outcome comes from the probe fixture, not the worker.
- **Full non-live suite**, from a disposable clone named `.staging-v1.0.5` at f032926 (`70_LOGS/sp02r1_nonlive.txt`): `Ran 1133 tests`, `OK (skipped=17)`, EXIT CODE 0, clone removed.
  - 17 skips, not 16: `test_install_real_dryrun` skips by design from a disposable copy ("not a checkout on the AITOOLS drive"). The previous round's non-live run ran it from the checkout.
- **Full live suite**, `JARVIS_GUI_LIVE=1` from the checkout at f032926 (`70_LOGS/sp02r1_live.txt`): `Ran 1133 tests`, `OK (skipped=7)`, EXIT CODE 0. The read-only proof and legacy isolation were IDENTICAL.
- **Test count**: 1133 = 1126 + the 7 new tests.
- **PowerShell tests**: every embedded PowerShell test passed in both powershell.exe and pwsh.exe, in both runs (18 PASS lines in each log; for example 60, 95, 43, 42 and 40 checks).
- `git diff --check` was clean. No soak was run, as instructed.

### Limitations

- If threads can never start (a lasting failure), each tick fails the next queued agent task with `submit_thread_start_<Exception>`.
  - That is a plain failure, never a stuck task, but a backlog would drain as failures.
  - Chat retries its pending message every tick without logging.
  - Heartbeat and digest report `error` on each run.
- A thread that dies mid-pass is noticed only when `busy()` is next read. The pass's own exception (`BaseException`) is not recorded as `Worker.error`; the task shows `worker_incomplete`.
- The start failures were injected by patching `Thread.start`. A real thread-allocation failure on this PC was not produced (UNVERIFIED). To settle it, run the same tests under a process thread limit, which is not practical here.
- `outbound.bounded` has its own `_Worker` class and was not changed. It is outside this finding.
- Logs in `70_LOGS` are gitignored, as in earlier rounds. They are on disk, not in the commit.
- No tag, deploy, install, restore, rollback, process termination, provider call, send, scheduled-task, Credential Manager or certificate-store change. v1.0.3 was not touched.
- The scratch probes `why.py` and `why_nofail.py` are in this session's scratchpad, outside the project.
- One aborted non-live run (stopped to add the re-pin) left `%TEMP%\jarvis-suite-copy`. It was removed with the suite library's own checked `Remove-JarvisSuiteBase`.

### AUDIT SCOPE FOR CODEX

- Range `1c32649..HEAD`, **SP-02-R1 only**: worker.py, agent_work.py, alerts.py `dispatch_job`, backup.py `backup_job`, page_requests.py Backup now, registry.json pins, and the new tests in test_sphere_corrections.py. The commits after `f032926` are documentation only.
- Reuse `70_LOGS/sp02r1_nonlive.txt` and `70_LOGS/sp02r1_live.txt` (1133 tests, both OK at f032926). Re-run `70_LOGS/codex_sp_recovery_probe.py` and the `WorkerStartFailure` and `ChatStartFailure` classes.
- A plain READY clears tag v1.0.5 with "Tests: 1133" (or Codex's own count). The builder does not declare READY.
