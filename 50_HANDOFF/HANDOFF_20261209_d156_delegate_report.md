# HANDOFF 2026-12-09: D156 delegate-and-report (B1, B2, B7)

Branch `feat/d156-delegate-report` (NOT merged; main stays docs-only until the v1.1.38 install finishes).
Release path: risky (touches schema, chat confirm and the core tick), so full D155 path applies before any install.

## What changed and why
- **Migration 52, table `chat_task`** (db.py): link row task_id -> agent_task, qid (the confirmed card's chat identity,
  generation:id), question_id, reply_id (card row), reported_ts, report_id. Triggers: no DELETE; the link never changes
  except reported_ts/report_id, set once. SCHEMA_VERSION 52; test_engine_db pin 51 -> 52 (commented).
- **chat_report.py (new)**
  - `link_task` (B2): called in `chat._confirm_configuration`'s task branch right after `agents.task_create`, inside the
    existing `agents.atomic`, so the task and its link commit or roll back together. Confirm is still CJ-only (core actor refused).
  - `report_pass(conn, log)` (B1): run on the core tick next to `chat.apply` (`Core._chat_report`, errors logged and
    retried next tick). Lock-free read first; BEGIN IMMEDIATE only when something is due; one chat_message
    (role jarvis, state done) plus the guarded `UPDATE ... WHERE reported_ts IS NULL` in one transaction. No model call;
    the module does not import the AI engine or the answer path.
  - `reply_to` = the confirmed card's row id only if that row still exists as a jarvis row and its current qid (generation:id)
    equals the stored qid; otherwise NULL (Clear, then a reused id, never gets the old report).
  - Text: outcome first (claims._plain_why / agents.RUN_WHY), step counts, then "Open its record: Agents -> <agent> -> Tasks (task N)."
  - Quoting rule (fails closed): a short (500 chars), secret-redacted result is quoted ONLY for a done task whose task_record
    exists, has empty taint, no memory fact use, and whose checkpoint has no mail/web/public marker. Anything else:
    state and counts only. Task text, goal, step args and evidence are never in the report. Raw `why` is never quoted.
  - `waiting_on_cj(conn, task)` (B7), read-only, code-only: pending unexpired send_proposal for this task (approve/reject
    in Notifications, sent once after approve); agent paused (Resume in the agent console); Gmail sign-in failed
    (gmail_auth.FIX wording); cap / ai_budget / refused_cap (Agents -> agent -> Limits, or ask tomorrow); provider/quiet
    waits ("Not waiting on you: ... resumes on its own").
  - `progress()` (B2): chat facts tool `task_progress` (registered in chat.TOOLS): up to 4 latest chat-started tasks,
    steps with tool/state, current step (task_record.first_unfinished), sub-agent names from rows with a parent_step.
    No args, goal, evidence or result text. Note chat.facts() puts every tool into every chat prompt, so it is bounded.
- **GUI**: `runtime._task_page` adds `waiting_on_cj` per task; `agent-console.js` taskList renders it as one line.

## Design choices (judgment calls, recorded)
1. Held reports: a task still unfinished that waits on CJ (pending send card, paused agent, Gmail sign-in failed) gets ONE
   "on hold" report, and that is its one report; the final outcome is then not posted again. Waits that end by themselves
   (provider, quiet hours, local busy) are NOT reported, so the result still reaches chat. Cap/budget are terminal
   `refused` states, so they are covered by the terminal report.
2. A task retried by CJ after a failed report is not reported a second time (one report per task, as specified).
3. Reports stay after Clear as an orphan reply (reply_to NULL); the link table survives Clear by design.
4. A pending send card on a `done` task adds the "Waiting on you" line to its terminal report.

## Files
20_SRC/jarvis_engine/{db.py, chat.py, core.py, chat_report.py(new), registry.json(re-pinned)},
20_SRC/jarvis_gui/{runtime.py, static/agent-console.js}, 40_TESTS/{test_d156_delegate_report.py(new), test_engine_db.py},
70_LOGS/d156/{d156_red,d156_green,d156_focused_*}.txt

## How to test
From inside 40_TESTS, with ProgramFiles='C:\Program Files', ProgramFiles(x86)='C:\Program Files (x86)',
ProgramW6432='C:\Program Files' set and ANTHROPIC_BASE_URL unset: `python -B -m unittest test_d156_delegate_report`.

## CONFIRMED / UNVERIFIED
- CONFIRMED: RED run (70_LOGS/d156/d156_red.txt: 25 tests, 1 failure, 21 errors; the migration, no-link and CJ-only tests
  already passed there because the migration was committed with the tests); GREEN 25/25; focused results in d156_focused_*.txt.
- UNVERIFIED: live behavior on the installed app (a real chat-started research task reporting once); the browser rendering of the new
  agent-console line (only source-checked); behavior of a task retried after its report; Gmail-failed case tested with
  `gmail_auth.agent_paused` patched, not with a real failed account.

## Limits
Result quoting is bounded and only for untainted tasks, so web research tasks (tainted) show counts and "open its record".
`task_progress` shows sub-agents by name only. No B3-B6, B8 work.

## Focused run (70_LOGS/d156/d156_focused.txt, sections a-d)
a: 105 tests OK (1 skipped). b: 107 tests, 1 failure: test_v1132_views gmail brief timing (0.72 s vs 0.45 s limit; timing only,
passed on rerun in section d, 77 tests OK). c: 158 tests, 2 failures: test_v1138_memory pinned schema 51 exactly; fixed to
>= 51 / current (D156 change, section d re-run OK). No source-gate list needed updates (test_step2_gates, test_outbound_inventory passed).
