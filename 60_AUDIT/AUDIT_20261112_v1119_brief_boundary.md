# JARVIS-ENGINE v1.1.19 candidate — diff audit

Audited HEAD: ddf602fc3ea02fef76f1249ea26314389b947082
Scope: `dfbb554..ddf602f`, limited to `20_SRC`, `40_TESTS`, and the v1.1.19 handoff. The source and tests are identical between `3a3b01b` and this HEAD. No checks were delegated.

## Verdict

**READY** — The scoped boundary change passes the focused tests, preserves the tested brief output and send checks, and leaves the Gmail and Calendar mutation gates closed by default. The prior private-access browser failure remains unresolved, but the supplied evidence has one failed Full run followed by two passing Full runs; it is not a confirmed release blocker for this diff.

## Findings

### LOW — New backlog test leaves an OS temporary directory

- **File and lines:** `40_TESTS/test_gui_server_backlog.py:32-34, 64-66`.
- **What happens:** `tempfile.mkdtemp()` creates `jx-backlog-*` outside the project, and the `finally` block closes the server and view without removing that directory. **CONFIRMED** by the exact code path; the focused run exercised this test. I did not inspect or remove the directory outside the project.
- **What should happen:** Test scratch output should remain under `70_LOGS` and be cleaned after the test.
- **Recommended fix:** Make the server root a scoped temporary directory under `70_LOGS` and close its context in `finally`.

### LOW — “Every pending chat row uses `chat.send`” is too broad

- **File and lines:** `20_SRC/jarvis_engine/chat.py:760-781`; normal dashboard send is `20_SRC/jarvis_gui/runtime.py:2427-2432`.
- **What happens:** The existing `no_think` confirmation copies an earlier question into a new pending user row through `_ask_without_thinking`, without `chat.send`. **CONFIRMED** by the SQL insert and call path. A copied `/brief` row would still hit `answer()` at `chat.py:494-499` and receive `BRIEF_IN_DASHBOARD`; the current dashboard brief produces no `no_think` card. This does not change the tested normal send path.
- **What should happen:** The ingress claim should say that ordinary dashboard sends use `chat.send`, while the existing retry action can enqueue a copied question.
- **Recommended fix:** Correct the handoff wording; no release code change is needed for this diff.

## What works

- **CONFIRMED:** `git rev-parse HEAD` returned the audited hash; drive `T:` is labeled exactly `AITOOLS`; `git diff --name-only 3a3b01b ddf602f -- 20_SRC 30_SCRIPTS 40_TESTS` was empty. The diff of `test_step2_gates.py` from `dfbb554` to `3a3b01b` was empty.
- **CONFIRMED:** A direct search of `20_SRC/jarvis_engine` found no executable `jarvis_gui` import, dynamic import, or string-built import. Matches were comments/docs and unrelated standard-library or package imports. `test_step2_gates` passed.
- **CONFIRMED:** `chat.check` enforces CJ actor, nonempty bounded text, and secret scanning before `RuntimeView.chat_action` calls `_brief_chat_text`. `brief_wanted` defers to an active agent wizard. `record_answered` stores the user and reply rows as `done`, with `chat_sent` and `chat_answered` logs, inside `agents.atomic` (`agents.py:260-279`); the failed-log-write test verifies rollback. The accepted differences are the immediate reply, a blocking POST during Situation reads, and action-log actor `cj_gui`.
- **CONFIRMED:** `daily_brief.chat_text` formats local data and makes no model/provider call. On the dashboard path, connected fake Gmail/Calendar output matches the golden text asserted by `test_brief_gui_answer`; no model or provider call, Gmail/Calendar mutation, or mailbox subject in a model request was observed in those tests. The golden capture's claimed origin at `ee11af7` was not independently reproduced.
- **CONFIRMED:** A brief reaching `chat.answer` without the dashboard returns `BRIEF_IN_DASHBOARD` before the model path or source read. The direct-worker test passed.
- **CONFIRMED:** `runtime.py:958,1822,2448-2451` uses `getattr(..., False)` for the Gmail and Calendar mutation gates. No Gmail module changed in this diff; the only Calendar module change is a docstring word. The later boundary/backlog/test commits did not change these modules.
- **CONFIRMED:** The seven changed registry fields are `sha256` values only. Direct `registry.tree_pin` recomputation found zero mismatches across seven service entries; `test_system_monitor_packaging` passed.
- **CONFIRMED:** `GuiServer.request_queue_size` and the private-access proxy backlog are both 64. The new 64-request burst test passed for `/` and `/api/chat`; the focused command completed `Ran 33 tests ... OK`. No existing test assertion of backlog 5 was found. A barrier with a 10-second arrival limit, 30-second socket timeouts, and 64 simultaneous threads can still be sensitive to a heavily loaded Windows host; no flake occurred in this run.
- **CONFIRMED:** The handoff's Full-run log exists and records `Ran 1767 tests`, `OK (skipped=18)`, with the private-access browser test in the log. This is builder-run evidence, not an independent Full run.

## What I could not check

- **UNVERIFIED:** The backlog mismatch caused the earlier `test_private_access_browser` `RemoteDisconnected`. The handoff reports a reproduced backlog-5 burst defect, a 0/10 ordering reproduction, and passing f61fe71 and 3a3b01b Full runs. Causation remains a hypothesis. A repeated failing private-access browser test under the new backlog, with backend accept/connection traces, would settle whether the intermittent defect persists. I did not rerun that test or the Full suite, as requested.
- **UNVERIFIED:** Real-account Gmail/Calendar behavior, installed-host behavior, version approval, schema rollback, and recovery-tools preflight were outside this diff audit. The handoff says no v1.1.19 recovery-tools preflight exists; this audit does not qualify installation.
- **CONFIRMED, recorded only:** `20_SRC/jarvis_engine/pilot.py:80,104,126` imports `jarvis_services.prospecting.sources`, an upward import outside `test_step2_gates` coverage and outside this diff.

## Execution and repository state

Focused command: `$env:PYTHONPATH='T:\010_AITOOLS\JARVIS-ENGINE\40_TESTS'; python -B -m unittest test_step2_gates test_brief_gui_answer test_chat_gmail test_gui_server_backlog test_system_monitor_packaging` — 33 tests, OK. No real Gmail/Calendar calls, installation, tag, or Full-suite run were made. The pre-existing untracked files were left untouched.

The request explicitly prohibits staging. This report was therefore written but not staged, committed, or pushed; a commit requires staging the report first.
