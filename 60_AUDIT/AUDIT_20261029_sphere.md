# Sphere and UI release audit

## 1. Verdict

**NEEDS CORRECTIONS.** The restore can select unrelated Python processes for forced termination, and the new agent and chat paths have reproducible functional failures. This audit does **not** clear v1.0.5 for tagging or installation.

Auditor: Codex. Date: 2026-10-29. Range: `691be35..31c6620` (HEAD at audit start). Read `RESUME.md`, then newest handoff `50_HANDOFF/HANDOFF_20261029_sphere.md`, including its section 9 and the referenced UI section 11. Verified workspace `T:\010_AITOOLS\JARVIS-ENGINE` and volume label exactly `AITOOLS`. File reads, commands and network are available. No product code was edited. Audit output is in `60_AUDIT`; probe scripts and execution logs are in `70_LOGS`. No install, restore, deploy, release tag or live AI/send was performed.

## 2. Findings

### SP-01 — HIGH — Restore may forcibly terminate unrelated Python processes

- **Files/lines:** `30_SCRIPTS/jarvis-backup-lib.ps1:73-90,94-112` (especially 84 and 100).
- **What happens:** `Get-JarvisDbHolderProcess` matches any occurrence of `C:\Jarvis\releases\`, `C:\Jarvis\current\` or `C:\Jarvis\home` anywhere in a Python command line. The last pattern has no path boundary. `Stop-JarvisDbHolders` subsequently force-stops every matching PID after its grace period. This does not establish that a process belongs to Jarvis or holds its database.
- **Expected:** Restore should stop only verified Jarvis processes; unrelated work must remain running.
- **Evidence:** Ran `70_LOGS/codex_sphere_holder_probe.ps1`. Mocked CIM returned `python.exe C:\OtherApp\report.py --destination C:\Jarvis\homework`; the actual selector returned its PID as a Jarvis holder. Output: `Unrelated report.py selected for forced termination: True`. Read the subsequent force-stop path. No real process was killed by this probe.
- **Confidence:** **CONFIRMED** for incorrect selection and the force-stop code path; actual unrelated process termination was deliberately not performed.
- **Recommended fix:** Match parsed executable/script/module identity and bounded Jarvis paths, rather than arbitrary argument substrings. Use verified ownership/identity before force termination. Add negative tests for look-alike paths and unrelated scripts that merely reference Jarvis data, plus positive tests for genuine core/dashboard commands.

### SP-02 — HIGH — Unexpected agent errors leave tasks permanently running

- **Files/lines:** `20_SRC/jarvis_engine/agent_work.py:74-96,103-122`; `20_SRC/jarvis_engine/agent_tools.py:233-236`; `20_SRC/jarvis_engine/grants.py:224-228`; `20_SRC/jarvis_engine/worker.py:73-88`.
- **What happens:** `apply` marks a task running before submission. `run_task` catches only `AgentRefused`. An ordinary output-folder `PermissionError`, or malformed model tool URL such as `https://example.com:bad/`, escapes. The worker records only the exception type; the next tick logs that error but never finishes the task. It remains running until core restart, and the schedule's busy-task check prevents subsequent scheduled tasks for that agent. The malformed URL also skips both required tool-use logging rows because `parts.port` raises before `grants.use` reaches `done`.
- **Expected:** A failed run must enter a terminal failed/refused state with its reason recorded; malformed tool arguments must produce a logged refusal.
- **Evidence:** `70_LOGS/codex_sphere_probe.py` invokes the real `run_task` with an injected output permission failure: `RUN ERROR: PermissionError task state= running`. It also calls actual `grants.use` with a valid fetch grant and malformed port: `BAD URL: ValueError ... new tool-use rows= 0`. Read the worker exception handling and schedule busy query to trace the remaining consequences.
- **Confidence:** **CONFIRMED**.
- **Recommended fix:** Finalize the current task when unexpected execution errors occur, including worker connection/submission failures. Convert expected parsing and filesystem failures to logged tool refusals. Add tests through the real worker for a malformed model URL and denied output write, then verify later scheduled work can proceed.

### SP-03 — MEDIUM — Agent notes never reach the phone or email; test alert misses the phone

- **Files/lines:** `20_SRC/jarvis_engine/agent_tools.py:210-218`; `20_SRC/jarvis_engine/alerts.py:36,432-437`; `20_SRC/jarvis_engine/page_requests.py:44-46`; `20_SRC/jarvis_gui/runtime.py:819-822`.
- **What happens:** `notify_cj` reports success after creating an INFO `agent_notice`. INFO has no delivery routes (`ROUTES['info'] == ()`), so neither phone nor email is attempted. The grant's selected `channels` are not used. Separately, the dashboard's test alert is WARN, routed to email only, while the API success message promises both email and phone.
- **Expected:** An authorized notification should reach the selected CJ channels under the existing limits, with the fixed sentence promised by the handoff. The test-alert behavior and message should agree.
- **Evidence:** Actual in-memory migration, grant, tool use and alert creation in `70_LOGS/codex_sphere_probe.py`: `NOTIFY ... ok: True ... level= info delivery routes= ()`. Read `Dispatcher.due`, which selects exclusively from that route table, and the WARN test-alert path. No external send was attempted.
- **Confidence:** **CONFIRMED**. This is a deterministic routing problem, not merely an untested real phone integration.
- **Recommended fix:** Route agent notices explicitly to the channels CJ granted without turning them into unrelated critical escalation behavior. Make the dashboard test exercise its promised channels. Test the full tool/request-to-dispatch path using fake email and push sinks and assert both presence and absence of sends for channel scopes.

### SP-04 — MEDIUM — One agent's quiet hours block other agents' eligible queued work

- **Files/lines:** `20_SRC/jarvis_engine/agents.py:452-456`; `20_SRC/jarvis_engine/agent_work.py:112-122`.
- **What happens:** The scheduler selects only the oldest queued task (after priority). If that task's agent is in quiet hours, `apply` returns without considering another task. Every subsequent tick selects the same held task. Other agents without quiet hours wait too; priority Run now can bypass this, but ordinary queued and scheduled work cannot.
- **Expected:** Hold that agent's task while allowing eligible tasks for other agents to run, retaining Run now priority and ordering among eligible tasks.
- **Evidence:** Probe queues `quietone` first and `readyone` second, injects their respective quiet settings, and executes actual `agent_work.apply` three times. Output: `QUEUE: [('quietone', 'queued'), ('readyone', 'queued')] submitted= 0`.
- **Confidence:** **CONFIRMED**.
- **Recommended fix:** Select the first eligible queued task rather than returning on the first held one. Add a two-agent regression test, including an eligible scheduled task and the Run now override.

### SP-05 — MEDIUM — Chat stops including current questions after 1,000 stored rows

- **Files/lines:** `20_SRC/jarvis_engine/chat.py:62-65,185-190`.
- **What happens:** `answer` reads the earliest 1,000 rows (`ORDER BY id LIMIT 1000`), then takes their last ten turns. Once the current message falls beyond that window, it is absent from the prompt. Later questions therefore receive answers based on old conversation plus current status facts. The count includes both user and Jarvis messages, so ordinary use reaches this at roughly 500 exchanges.
- **Expected:** Include the current question and the most recent relevant turns up to it, regardless of total stored history.
- **Evidence:** Probe inserts 1,000 old rows and sends `CURRENT QUESTION ZEBRA`, then invokes actual `chat.answer` with a fake wrapper recording its prompt. Output: `CHAT: current question in model prompt= False last turn= CJ: OLD 999`.
- **Confidence:** **CONFIRMED**.
- **Recommended fix:** Query recent turns bounded by the current message ID in descending order, reverse them for the model, and ensure the current message is present. Test histories beyond the limit and pending messages.

### SP-06 — LOW — Settings copy commands assume the repository is on T:

- **Files/lines:** `20_SRC/jarvis_gui/static/controls.js:294-336` (hard-coded script paths in backup/scripts settings).
- **What happens:** Restore, install, repair, deploy, rollback and AI-check copy commands name `T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS`. They fail on a differently lettered AITOOLS drive or the supported bootstrap installation using `C:\Jarvis\source`. This is conditional portability breakage; these paths exist on this audit machine.
- **Expected:** Display commands using a verified available script location for that installation, or clearly identify when the required checkout is unavailable.
- **Evidence:** Read the literal command generation and the bootstrap's `C:\Jarvis\source` clone path. Commands were not executed against alternative installations.
- **Confidence:** **CONFIRMED** for hard-coded commands and their mismatch with supported paths; alternate-host execution was not performed.
- **Recommended fix:** Supply the verified script path from the installation/runtime context and cover both repository and bootstrap layouts.

## 3. What works

- Independent HTTP probes passed invalid Host, invalid Origin, missing token, route size limits (agents 24 KB, chat 8 KB, others 1 KB), and expected GET behavior for sphere layout, control, agents, chat and brain. Removed `/api/layout` returned 404. Evidence: `70_LOGS/codex_sphere_api_probe.py` and `.txt`. These tests use a disconnected runtime; they verify route defenses, not every successful action.
- Real `install-jarvis.ps1 -Repair` and `bootstrap-jarvis.ps1 -WhatIf` completed in Windows PowerShell and PowerShell 7 with dry-run messages. Logs: `70_LOGS/codex_sphere_repair_{powershell,pwsh}.txt` and `codex_sphere_bootstrap_{powershell,pwsh}.txt`. No Apply command was issued.
- Real `install-jarvis.ps1 -Tag v1.0.3` dry runs in both shells returned the expected exit 2 and already-installed refusal, after showing the plan. Logs: `70_LOGS/codex_sphere_installed_tag_{powershell,pwsh}.txt`.
- Independently downloaded the seven vendored three.js/font/license files from the exact upstream tag/commit in `THIRD_PARTY.md`, hashed the response bytes in memory, and compared with both shipped files and the manifest. All seven matched. Evidence: `70_LOGS/codex_sphere_vendor_probe.py` and `.txt`. No upstream content was installed or saved. Read the shipped license text and self-only script/font CSP.
- Read grant enforcement: catalog refusal, current kill/pause checks, fresh live grant, rate checks, then scoped tool dispatch. DB migration constrains grant tool names and CJ granters. The AITOOLS read branch calls the existing guard; missing label wiring refuses folder reads.
- Read the public-fetch transport: checks all resolved addresses before connecting to the selected checked address, TLS uses the hostname, no proxy or redirect follow, bounded response and D31 wrapper. This is code-path verification, not a real public-site integration test.
- Read chat's read-only fact collectors, private context, send secret refusal, reply redaction and narrow draft field checks. The history-window defect above remains despite those protections.
- Read layout coordinate validation, 500-node bound and 2D migration; browser code hides overlapping label boxes and suppresses easing/breathing/traveling dots for reduced motion at page load. Viewed the supplied expanded-sphere screenshot; a screenshot does not prove live interactions or performance.

Independent full runs at `31c6620`:

| Mode | Result | Runner elapsed | Evidence |
|---|---|---|---|
| Normal, this checkout | Ran 1114, OK (skipped=16), exit 0 | 588 s | `70_LOGS/codex_sphere_nonlive.txt` |
| Live, this checkout | Ran 1114, OK (skipped=7), exit 0 | 599 s | `70_LOGS/codex_sphere_live.txt` |

These runs overlapped in time. They include the required sphere, controls, grants, chat, agents, brain, vendor, outbound inventory, source gates, migration wording, bootstrap, installer, backup, restore and UI modules, including PowerShell test wrappers in both shells. The normal run has one fewer skip than the builder's disposable-copy run because `test_install_real_dryrun` runs from the real AITOOLS checkout. Remaining skips concern live-only checks in normal mode, unavailable legacy optional dependencies/hardware/network downloads, and file-symlink privileges. No dependency was installed to remove a skip.

The reported dashboard WAL-sidecar error did not recur in either run. That does not prove the builder's D27 explanation. Passing suites do not cover the multi-agent quiet-hours queue, old-history chat window, unrelated-process selector negative case, full notification dispatch path, or unexpected agent-error completion reproduced above.

## 4. What could not be checked

- No real local AI answers, real public-page fetch, phone/email delivery, real-drive agent grant, physical drive removal, installation, restore or rollback was performed. Settle with isolated integration checks after the findings are fixed, then the handoff's approved go-live checks. Existing mock tests cannot establish these integrations.
- No real GPU/frame-rate or assistive-technology test. The Health `frameMs` calculation measures CPU time inside the frame callback; a value below 16 ms alone does not establish 60 presented frames per second. Settle using actual frame intervals/browser performance measurements with 80 nodes on the target GPU and keyboard/screen-reader checks.
- Did not execute the optional full-suite disposable clone: that runner explicitly creates/removes a clone outside this project's permitted workspace. Full suites run from this checkout instead. Existing tests create and clean their own disposable fixtures as part of their execution.
- Scope is a substantial multi-round change. Passing suites and these probes do not establish correctness of every UI action, every concurrent grant/confirmation interaction, or every filesystem race. The known D27 database-sidecar race is not treated as proven merely because the builder suggested it.

**CJ's one next action:** Give this audit to Claude Code in this project, ask it to correct SP-01 through SP-06 with regression coverage, and send back the pushed commit hash and updated handoff for re-audit. Expected result: corrected behavior and passing full suites; do not tag v1.0.5 from this verdict.
