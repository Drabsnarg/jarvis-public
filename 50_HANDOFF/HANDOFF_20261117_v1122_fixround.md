# HANDOFF 2026-11-17 — v1.1.22 fix round (D117) — code f8c5d6b, Full suite CLEAN (Ran 2282, OK), Codex audit next

Builder: Claude Code (Opus 5.5), under D117 (D116's standing terms and hard lines carry to v1.1.22). Scope is exactly D117
items 1-6; out of scope (v1.1.23): F2 full build, WATCH LIST 8 cause, auto-send step 1, the two-lane release-tool change.
Live v1.1.21 is unchanged by this round except the D117-A1 Groq settings (RESUME, `70_LOGS/v1121_groq_*.txt`).
Labels: CONFIRMED (ran and saw it), UNVERIFIED (code exists, not run), HYPOTHESIS.

Code range: `391e931..f8c5d6b` (391e931 = tag v1.1.21, never moved). Commits: 4a07851 (items 1, 5, 6), cd3a603 (items 2, 3),
bd89ff7 (item 4), 0106e2c (2e precision run + its findings), 0fc2c57 (send-card replay finding), 6571429 (service re-pin),
f8c5d6b (test_sphere_grants ceiling; Full suite run 1 defect).
Tests: `40_TESTS/test_v1122_fixround.py` (38 tests). Red proof: the FINAL test file run on a clean clone of 391e931:
31 of 38 fail (`70_LOGS/v1122_red_on_391e931.txt`); the 7 that pass there are invariant pins (unchanged refusals, the
read-ids rule, the rules-only fallback, provider timeouts, held rows that must stay open, the "calls everything spam" outcome).
Per-batch red logs: `v1122_red_batch1.txt` (items 1/5/6), `v1122_red_batch2.txt` (2/3), `v1122_red_batch3.txt` (4),
`v1122_red_batch4.txt` (has_field). No schema change (db.py unchanged; schema 46 -> 46).

## What changed and why (by D117 item)

| Item | Change | Files | Evidence | Label |
|---|---|---|---|---|
| 1 send card | `_placeholder` treats "" and whitespace-only as "not known yet"; a draft consumer (propose_send, draft update/delete) planned after a draft step is deferred; at the step, code fills `draft_id` from THIS run's draft step (exactly one created draft; the gate still checks it is the agent's own draft) | task_record.py, planner.py (`_draft_from_record`) | Item1* tests; real-model replay `70_LOGS/v1122_sendcard_replay.txt`: 5/5 runs, card made from the draft step 1 returned, 0 sends | CONFIRMED |
| 1 (found by the replay) | a model-guessed `has_field` check ("send_card") no longer fails a Gmail change/draft/proposal whose tool succeeded: those steps are checked by the tool's own result (`tool_ok`); reads keep their planned checks | task_record.py (`TOOL_CHECKED_OPS`) | `test_a_guessed_result_field_never_fails_a_gmail_change_that_worked`; replay run 1 before the fix | CONFIRMED |
| 2a flagged only | label / archive / mark_spam (and a propose entry with mark_spam) take only ids a classify step of the SAME run flagged; any other id -> `not_flagged_in_this_run` (after the read-ids check, which stays first). Flags live in memory only (like read ids): a resumed run re-reads and re-classifies | agent_tools.py, grants.py (`Context.mail_flagged`) | Item2Flagged | CONFIRMED |
| 2a ids by code | for classify / label / archive / mark_spam the planned op (and label) is kept and `ids` is filled BY CODE at the step: classify = the messages this run read; changes = exactly the flagged ids. No flagged message -> the change step passes as `nothing_flagged` (no model call, no change) | task_record.py (`_code_ids`), planner.py (`_ids_from_run`) | Item2Flagged, precision run | CONFIRMED |
| 2a (found by the precision run) | a plan naming a Gmail op the agent is not granted (archive in label-only) is refused with the exact fault, so the re-prompt fixes the plan instead of the run failing after the labels | task_record.py (`gmail_ops`), planner.py | `test_a_label_only_plan_that_names_archive_is_refused_with_the_exact_fault` | CONFIRMED |
| 2b breaker | flagged > breaker_pct (default 30) % of the messages read in the run, or > breaker_max (default 10): NO change in the run (`breaker_tripped`), agent paused BY CODE (`agents.pause_by_code`: code may pause, never resume), one notice (high) with the counts, task ends `refused` `spam_breaker:<n> of <m> flagged` (never retried). Both thresholds are gmail grant scope keys (1-100 / 1-500), edited on the agent card | agent_tools.py (`_spam_check`), grants.py (`clean_scope`), agents.py, planner.py, agent_work.py, agent-console.js | Item2Breaker | CONFIRMED |
| 2c label-only | spam-filter template ships without archive; the card's "Gmail spam safety" box has one "Archive after labelling" switch (re-grants the gmail scope through the existing `grant` action) | agent_templates.py, agent-console.js | Item2LabelOnlyAndJudge | CONFIRMED (UI: static check only; not clicked in a browser) |
| 2d AI judge | for an agent whose gmail grant can label/archive/mark_spam, classify adds ONE model call ("SPAM CHECK."): headers + 200-char snippet, marked UNTRUSTED; counted as a use_ai use and against ai_calls_per_day; through the agents role with NO forced mode (`mode=None`), so CJ's role chain (Groq `openai/gpt-oss-120b` when enabled, D106) serves first and local qwen3:8b is the fallback; no hosted provider -> local only; no AI answer -> rules only (only CJ's blocklist flags). Code-protected rows (important, allowlist, receipt, reply-needed, trash) are never flagged whatever the AI says | agent_tools.py (`_spam_judge`) | `test_the_spam_check_routes_through_the_agents_role_even_when_the_agent_is_local`, `test_no_ai_answer_falls_back_to_rules_only_and_flags_nothing`, protected-mail test | CONFIRMED (Groq actually serving: UNVERIFIED until live) |
| 2e precision | 10 whole spam-filter runs on real qwen3:8b, fake mixed inbox (6 clear spam, 6 newsletters, 12 real personal/work mostly WITHOUT protective labels): precision 1.00, recall 1.00, 0 newsletters, 0 real mail labelled, breaker 0 trips | 30_SCRIPTS/v1122_spam_precision.py | `70_LOGS/v1122_spam_precision.txt` (SHA-256 428E3A9A...805F) | CONFIRMED (fake inbox only; real inbox UNVERIFIED) |
| 3 limits | runs_per_day / ai_calls_per_day maxima are settings (`agents.limit_maxima`, default 1000 / 5000; `set_limit_maxima` CJ only); templates: spam-filter 96 runs / 600 AI calls, inbox-watcher 288 / 1500; per-run change cap 20 unchanged; Limits box shows use vs limit; runaway alarm (runs today >= 50 and > 3x the 7-day daily average from agent_task) pauses by code + one notice, task `refused` `runaway` | agents.py, agent_templates.py, runtime.py, agent-console.js, agent_work.py | Item3Limits | CONFIRMED |
| 3 (needed for 2d, D117-A1 finding) | the agents lanes' D94 daily cap has a runtime setting (`caps.lane_cap` / `set_lane_cap`, CJ only, agents lanes only); without it Groq can never serve (shipped cap 0) | caps.py, wrapper.py, runtime.py (`lane_cap` action) | `test_the_agents_lane_cap_has_a_runtime_setting`; live finding `70_LOGS/v1121_groq_3_routing2.txt` | CONFIRMED |
| 3 (found by the precision run) | template use_ai grant caps fit the run limits (spam-filter 60/h 600/day, inbox-watcher 120/h 1500/day); grant maxima 600/h, 5000/day (defaults unchanged 30/200) | agent_templates.py, grants.py | `test_template_defaults`; run 8-10 of the first precision run hit the old 30/h cap | CONFIRMED |
| 4a stopwatch | engine_state `perf:stopwatch` (no schema change): chat_first_token_ms (from the start of the chat's model call, queue wait included, to its first streamed text; NOT from CJ's keypress), chat_queue_wait_ms, agent_queue_wait_ms, model_busy_ms; `/api/busy` + the always-on Busy bar shows medians | stopwatch.py, wrapper.py, runtime.py, server.py, busy.js, index.html | Item4Responsiveness (thresholds: chat queue wait and first token <= hold + 1.5 s; cancel < 1 s) | CONFIRMED |
| 4b timeouts + cancel | every model call already has a wall-clock deadline (local 120 s, hosted <= 300 s; pinned by a test); the new local queue wait has a hard limit (chat 180 s, agents 300 s) and checks cancel every 0.2 s; the Busy bar names what runs with a Cancel that calls the EXISTING task_cancel / chat cancel paths | wrapper.py, stopwatch.py, busy.js | Item4Responsiveness, Item4BusyView | CONFIRMED (Cancel button: static check; not clicked in a browser) |
| 4c chat first | a local call that finds the model busy WAITS (no instant local_busy) ; while a chat question waits or is answered (`local:chat_waiting`, set by chat.answer), agents' local calls yield (caps.reserve) and an agent run does not start; agents still run one at a time; waiting_local retry 30 s (was 300) | wrapper.py, caps.py, chat.py, agents.py, agent_work.py | Item4Responsiveness | CONFIRMED |
| 5 stale held | a held launch whose program fingerprint is no longer the registry's is closed as superseded at core start (engine_state marker + action-log row `held/superseded`; the row is kept, never deleted); every count (overview, digest, CLI, report) reads open rows only. The live 2026-11-09 dashboard row closes on the first core start of v1.1.22 | approvals.py, control.py, core.py | Item5StaleHeld | CONFIRMED (live row: UNVERIFIED until install) |
| 6 audit LOWs | LOW 1: a non-string PLAN tool -> PlanRefused ("that tool is not one of your granted tools"); LOW 2: the Fix 3 harness creates its scratch under `70_LOGS/fix3_scratch` | task_record.py, 30_SCRIPTS/v1121_fix3_harness.py | Item6AuditLows | CONFIRMED |

## Older tests changed on purpose (D117 behaviour change)
- `test_agent_gmail.stand_in_classify` (new helper): tests about OTHER mechanics (journal, caps, undo, crash recovery, taint,
  claims) that change mail without a classify step now use this explicit stand-in (every message the run read counts as
  flagged). Used by `test_v1120_s2.Base`, `test_v1120_s2.SpamFilterTemplate` (20-cap test), `test_v1120_s4.NestedChildClaims`,
  `test_v1121_fixround` (op-as-tool test). The flagged rule, judge and breaker themselves are tested without it.
- `test_v1120_s2.SpamFilterTemplate`: template caps and label-only scope; `test_v1120_s3.PlannedTemplates` spam test: now the
  real v1.1.22 flow (classify + judge + archive switch on; breaker 100% because its search reads only the spam sender).
- `test_v1121_fixround`: for classify/label/archive/mark_spam an empty or `[...]` ids is kept as op + `ids: []` for code
  (was: whole args deferred); `test_agents` refusals: 99 runs is now legal, 1001 is the refused value; `test_gui_v02` script
  list + `/busy.js`; `test_job_checkpoints` / `test_job_recovery`: waiting_local retry 30 s.

## Real-model evidence (qwen3:8b, loopback Ollama, fake Gmail; nothing under C:\Jarvis)
- `v1122_spam_precision.txt`: 10/10 done, precision 1.00, recall 1.00, 0 real/newsletter labelled. CONFIRMED.
- `v1122_sendcard_replay.txt`: 5/5, card from step 1's draft, 0 sends. CONFIRMED.
- `v1122_e2e_replay_v1121script.txt` (the v1.1.21 replay on new code): inbox-watcher plans first try, done, 3 notices;
  spam-filter on that tiny 9-message mailbox (3 spam = 33%) trips the breaker: no change, paused (by design). CONFIRMED.

## Service re-pin, release docs
- `registry.json`: 8 sha256 values only; `python -I -B 30_SCRIPTS\repin_services.py` -> "every service pin is current".
- `10_DOCS/*v1122*` (runbook, STEP10, preflight, P-10, P-11, AUTO test-restore + self-test) generated by
  `70_LOGS/v1122_make_release_docs.py` from the v1.1.21 docs at 391e931, then hand-edited: pins `6571429`, trees 30_SCRIPTS
  `48302e8d...`, 20_SRC `d0bc2f8d...`, preflight blob `a71474e5...`, rollback target v1.1.21 / 391e931 / manifest 093318BF...,
  schema 46 -> 46 (code-only rollback expected). install/deploy/rollback/release/recovery scripts and the state checks are
  unchanged since 391e931 (CONFIRMED, empty diff).
- **Finding in the v1.1.21 P-10 (approved under D116, not edited):** its matched-backup check filters `jarvis_*_pre-v1.1.21.db`
  but matches the regex `_pre-v1\.1\.20\.db$`, so it would count 0 backups and stop. Cause CONFIRMED: my v1.1.21 doc
  generator (`70_LOGS/v1121_make_release_docs.py`) replaced version strings literally, which does not reach the escaped
  regex; the v1.1.20 P-10 at 103d5e8 was correct (`pre-v1.1.20` and `pre-v1\.1\.20`). Fixed in the v1.1.22 runbook and
  P-10 (`pre-v1\.1\.22`) and checked by grep; the v1.1.22 generator has the same blind spot, so every escaped version
  string in `10_DOCS/*v1122*` was grepped by hand (3 found, 3 fixed). Rolling back v1.1.21 is not planned; if
  it ever is, that line must be corrected first (CJ decides).

## Known limits (UNVERIFIED or by design)
- Tool calls have per-request transport timeouts (Gmail 10 s/request, public fetch and SearXNG socket timeouts) and cancel is
  checked between requests and steps; a single tool call has no whole-call wall-clock kill (a mutating call cannot be safely
  killed mid-effect). By design.
- The breaker's denominator is the messages the run READ (its search/scan/read results), not the whole inbox.
- Groq serving the spam check is UNVERIFIED until live (needs the provider enabled, the agents role chain, and a runtime lane
  cap > 0: D117-A1 set the first two on live v1.1.21; the lane cap setting exists only from v1.1.22).
- Busy bar and agent-card controls are checked statically (strings/wiring) and through the API; no browser click test.
- WATCH LIST 8 (beat stall under load) is out of scope.

## Full suite (NORMAL priority, ProgramFiles set, clean clone, run alone, live healthz polled every 30 s)
- Run 1, clean clone of `6571429` (`70_LOGS/v1122_full_clean.txt`, SHA-256 B55B96AE...3DAC): Ran 2282, FAILED (failures=2).
  (a) `test_sphere_grants.RatesRevokeAndTools.test_rate_caps`: MY defect, CONFIRMED: it expects a grant of 500/hour to be
  refused, but item 3 raised the grant ceiling to 600/hour; the test now uses `grants.MAX_PER_HOUR + 1` (commit f8c5d6b,
  40_TESTS only). (b) `test_a109_sphere_browser...test_a_malformed_palette_link_is_ignored_safely`: Edge hung 180 s with an
  empty DOM; Developer Mode is off (AllowDevelopmentWithoutDevLicense=0); alone 3/3 OK, ~8 s each
  (`70_LOGS/v1122_sphere_palette_alone3.txt`); it passed in run 2, so it failed in one full run only (not a finding under the
  standing rule). Cause UNVERIFIED (HYPOTHESIS: the known browser stall under suite load).
- **Run 2, clean clone of `f8c5d6b` (the final code commit): Ran 2282 tests in 1546.658s, OK (skipped=18)**
  (`70_LOGS/v1122_full_clean2.txt`, SHA-256 A8810084B936C76F01E1736591D8522AB2AC7C6CC7BA666807B589A77F8EEA3A). The runner's
  `EXIT CODE:` field came out blank (the process handle did not report it); the evidence is the unittest `OK` line and the
  runner's exit 0. Code `f8c5d6b` = `6571429` + that one test file (`git diff --name-only`).
- Live v1.1.21 during both runs (`70_LOGS/v1122_full_clean_healthz_poll.txt`): run 1 55/55 healthz 200, max beat 15.9 s;
  run 2 52/52 200, max beat 15.8 s. No restart.
- Release docs re-pinned to `f8c5d6b` (trees unchanged: 30_SCRIPTS 48302e8d..., 20_SRC d0bc2f8d...); the preflight's blob
  changed with its pin comment: a71474e5e70daeaf5e9f304b055cee4b72830bd7, equal to STEP10's `$preBlob` (checked).

## How to run the focused tests
`cd 40_TESTS; $env:ProgramFiles='C:\Program Files'; python -B -m unittest test_v1122_fixround test_v1121_fixround test_v1120_s2 test_v1120_s3 test_v1120_s4 test_agent_gmail test_agents test_local_lane test_job_checkpoints test_job_recovery test_gui_v02`

## Codex CLI attempt (once, sandbox ON)
2026-11-17 13:42 EST, `codex exec --sandbox workspace-write` (Codex v0.169.0): every command refused, `windows sandbox failed: helper_unknown_error: setup refresh had errors`; Codex read nothing, wrote no audit, changed nothing (`70_LOGS/v1122_codex_cli_attempt.txt`). HYPOTHESIS: the same WRITE_DAC cause as for v1.1.21 (repo owner is an orphaned SID; one-time fix in `HANDOFF_20261117_v1121_fixround.md`). The audit is handed to CJ's Codex app (D116-A1: CJ's own Codex app session counts).
