# HANDOFF 2026-11-16 — v1.1.20 INSTALLED and healthy; workflow acceptance PENDING (spam-filter planner defect)

Builder: Claude Code (Opus 5.5), under D115 + D115-A1 + CJ's later decisions (RESUME). Docs-only in the repo;
no code changed (code diff 6556551..HEAD empty). Live changes are listed under "What the builder changed live".

## Install (CONFIRMED)
- Pre-checks: CJ waived idle Codex ("codex isnt doing anything on this"; heavy-process check
  `70_LOGS/v1120_heavy_check.txt`, CPU 1-7%). Gate G re-run with live Jarvis healthy: both browser tests 3/3
  (`v1120_gate_g2.txt`, `v1120_gate_g2_health.txt`).
- `.staging-v1.1.20`: reparse points 0; removed (D115-A1). First `Remove-Item -Recurse` stopped on the
  Hidden `.git` folder; finished with PowerShell's `Remove-Item -Force` (the PowerShell flag for hidden
  items, not git --force), only on that path (`v1120_staging_removal_try1.txt`, `v1120_staging_removal.txt`).
- Step 10a FINAL CHECK PASSED (`v1120_step10a2.txt`). **Step 10b `-Apply` (the one D115-A1 Apply, now
  spent):** `DEPLOYED v1.1.20`, INSTALLED/STARTED/HEALTHY YES, exit 4 = acceptance pending (`v1120_apply2.txt`).
  D4: `Ran 2210 tests in 1346.693s`, `OK (skipped=18)` (`C:\Jarvis\scratch\u4-v1.1.20-20261116-201102`).
- D4 healthz poll every 30 s (`v1120_d4_healthz_poll.txt`): 48 polls: 47 answered 200 in ~0.02 s, beat age <= 15 s;
  the 1 refusal (20:33:37) is the planned stop/switch. **No dashboard hang during D4.**
- Step 11 (`v1120_postinstall_state.txt`), every row passes: current v1.1.20, commit 103d5e8, audited
  4ff1391, tests 2210; manifest D6B0100C...05D9 and registry FC3913E8...030A equal step 6; previous v1.1.19
  VERIFIED; live schema ok 46; matched backup `jarvis_20261116-201102_pre-v1.1.20.db` ok 42 with its
  `.db.manager.zip`; 8c `.jvbk` unchanged (1794808 bytes, F45ACF4C...9F40); healthz 200, task Running,
  failed_marks []; history: one new `switch`; mutation gates never set in installed 20_SRC; no sends;
  private access off/8766. Built-in SearXNG installed on 127.0.0.1:8891.

## Part D results
| Check | Result | Evidence | Label |
|---|---|---|---|
| Agents to templates | spam-filter and research-helper (pre-existing, use_ai only) edited to the template spec (v2->v3) and given the template grants; inbox-watcher created from its template card (card grants = template) | `v1120_partd_1_agents.txt` | CONFIRMED |
| spam-filter first run | **FAIL.** Task 5 "Filter spam from my inbox": 4 x `no_valid_plan`, then `cap`; 0 steps; no Gmail change | `v1120_partd_2_spamfilter.txt` | CONFIRMED |
| spam-filter cause | qwen3:8b plans `"expect": {"messages": [...]}`; `[...]` is not JSON (task_record.py:49-52 "the PLAN line is not JSON"); prompt placeholders `{...}` at planner.py:27; one re-prompt (planner.py:102-114; the live re-prompt reply, 56 tokens, was not captured: that it fails the same way is UNVERIFIED). First reply reproduced 3/3 (68 tokens, as live) with the installed prompts and the pure template spec | `v1120_partd_planner_repro.txt` | CONFIRMED |
| spam-filter partial changes | none: task 5 has no step rows and no task record (0 steps ran); nothing to undo. (The account journal read 0 operations, but it also showed 0 after the two draft creates, so it is not cited as proof.) Agent **paused** (schedule already on_demand) | `v1120_partd_6_spamfilter_pause.txt` | CONFIRMED |
| Undo one move | NOT RUN (no move exists) | - | - |
| inbox-watcher review run | PASS: task 7 done, 4 tool steps on ollama qwen3:8b, 25 messages read, 3 would-be notices, 0 delivered; but 4 `no_valid_plan` attempts first (~21 min; replies not captured; repro refused only 1 of 3, so the cause for this agent is UNVERIFIED) | `v1120_partd_4_inboxwatcher.txt` | CONFIRMED |
| inbox-watcher live (CJ's deliver mode) | PASS: mode set live; task 8 done; 3 mail notices in Jarvis notifications (3 unread); 5 `no_valid_plan` first (~26 min). Tray toast not observed | `v1120_partd_5_watcher_live.txt` | CONFIRMED (tray UNVERIFIED) |
| Research Desk endpoint | set by `use_builtin`: SearXNG http://127.0.0.1:8891/search, state ready (8891 answered 200; 8888 also answers) | `v1120_partd_7_research_endpoint.txt` | CONFIRMED |
| research-helper web task | first run (task 6) `setup_required` before the endpoint; second (task 9): web_search passed (5 results), answer refused `refused_sources` because the one-step plan never fetched the page it cited (citations gate behaved correctly) | `v1120_partd_3_research.txt`, `v1120_partd_8_research2.txt` | CONFIRMED: search works; cited report FAIL |
| Claims gate, 4 questions | true action: no note ("searched" is a checked verb, claims.py:36,129-130; backed by research-helper's search); false send: "Not done: nothing was sent..."; archive B2: "Not done: no message was archived" (per-id wrong-target wording not exercisable, no real archive); A/B: only the send flagged | `v1120_partd_9_claims.txt` | CONFIRMED (wrong-target id path UNVERIFIED) |
| Send card | **FAIL.** Dedicated agent `send-card-check` (gmail draft+propose_send). Tasks 10, 11: draft created in Jarvis's own draft store (ids f4491ce9eb8a5100e80080c6, 401e0dd15f015d42846d1c4a; local records, not Gmail drafts: gmail_workflows.py:415-423; Gmail connector list_drafts finds none), propose_send planned with a placeholder draft_id (task 10 my task text `<the draft_id from step 1>`; task 11 the model's `"..."`, the same planner defect) -> "That draft was not found". No card, no proposal; card id/created/expiry: none exist | `v1120_partd_10_sendcard.txt` | CONFIRMED |
| Nothing sent | Jarvis send_proposal rows 0; Gmail connector `in:sent subject:"send-card check" newer_than:2d` -> 0 threads | same | CONFIRMED (same mailbox as Jarvis's: UNVERIFIED) |
| Test agent cleanup (CJ) | `send-card-check` **paused**, gmail grant (draft, propose_send) **revoked**; agent, tasks and its two local drafts kept (no delete); nothing was added to Gmail | same | CONFIRMED |
| Groq routing (D110) | NOT MET: no Groq key Jarvis can use. Jarvis's provider-credential list is empty; one orphan `Jarvis/provider/<id>` entry exists with no label (provider unknown, not read; HYPOTHESIS: left by the old Providers-form save bug, WATCH LIST 7). Groq left disabled, as D110 ships it (disabled, cap 0; CJ enables) | this session | CONFIRMED (presence only) |
| Local routing / fallback | every model call since install served by ollama qwen3:8b (40 ok, avg 2544 ms, max 9875 ms); claude, groq, cerebras, openrouter `refused_disabled` | call_log | CONFIRMED |
| Nightly backup | Backup Center: "Daily at 02:00 local time" (registry job `backup`, missed=run_once) | API read | CONFIRMED |
| Health after each load | healthz 200 after every run; final: v1.1.20 VERIFIED, ok 46, failed_marks [], doctor nothing wrong | `v1120_partd_final_health.txt` | CONFIRMED |
| Schedules | NOT turned on: spam-filter cannot plan and each refused attempt uses a daily run; inbox-watcher plans only after 4-5 refusals. Left on_demand (watcher in live mode) | - | decision for CJ |
| Workflow acceptance | **PENDING** (CJ decision: not recorded while spam-filter fails) | - | - |

## What the builder changed live (all reversible)
spam-filter and research-helper specs v2->v3 and grants (template; research-helper's data class changed sensitive -> public; version 2 can be restored with rollback); inbox-watcher created; watcher rules mode
review->live; Research Desk endpoint -> built-in 8891; spam-filter paused; send-card-check created, used,
paused, gmail grant revoked; 8 chat messages (template card + 4 claims questions). Nothing deleted or sent.

## Real send, later (replaces "click the pending send card")
A send proposed **in chat** cannot be sent: chat's confirm refuses with `gmail_mutations_disabled` (the gate
is never set in 20_SRC). The path that sends is an **agent's send card**: give an on-demand agent gmail ops
`draft` and `propose_send`, ask it (Run now, not a schedule) to draft a mail to yourself and propose it, then
open **Send cards** and click Send within about 10 minutes (the card expires; send_cards.py:84, 139-141).
Until the v1.1.21 planner fix, the local model may plan the draft id as a placeholder, as in tasks 10-11.

## v1.1.21
Fix plan and Codex prompt: `C:\Users\cdreh\_investigations\V1120_S4\V1121_FIX_PLAN.md`,
`CODEX_REAUDIT_PROMPT_v1121.md`. Fix 1: planner placeholders (failing tests from the captured line); Fix 2:
refused planning burns runs_per_day (agents.py:906, agent_work.py:150-160); Fix 3: dashboard hang under load
(WATCH LIST 8). v1.1.20 never moves.

## Known issues
WATCH LIST 8 (dashboard hang under load) and 9 (planner) open; Groq key absent; tray toast unverified; two
local test drafts in Jarvis's store; the orphan provider credential is unexplained.
