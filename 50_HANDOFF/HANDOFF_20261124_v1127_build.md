# HANDOFF 2026-11-24 — v1.1.27 BUILD (D131 + D132): unsubscribe-length fix, judge fail-safe, gpt-oss reasoning level; ready for the Codex audit

**Audited HEAD for Codex: code candidate `384cdd4`** (the commit the clean Full run 2 ran on; supersedes the round-a
candidate `9c0b61a`). Commits after it are docs/logs only (`git diff 384cdd4 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` must
be empty). No install, no tag. Live: v1.1.26 (INSTALLED, healthy, ACCEPTANCE PENDING), untouched by this build.
Design-only, not for audit as code: `10_DOCS/PROPOSAL_brain_routing_v1.md` (D133, PROPOSED NOT APPROVED).

## Round b evidence (all CONFIRMED: run and read)
| What | Result | File |
|---|---|---|
| Part 1 red on the round-a code (`9c0b61a` + tests) | 6 fail with `incomplete_spam_judgement`, 2 guards pass | console (commit `71d5372`) |
| Part 2 red on `eeb43c0` | 8 fail (no `reasoning` field / pass-through / judge request / retry), 2 guards pass | console (commit `2c5a1a1`) |
| Focused after both fixes | test_v1127 (27) + local-AI, Gmail, sweep, planner modules: Ran 375, OK | console |
| Full run b1, clean clone of `76dd665` | Ran 2522, **1 failure**: `test_v1122_d118_resume...test_fixed_restart_reads_again_and_preserves_observed_protection` (`'done' == 'done'`), 3/3 alone. CAUSE (CONFIRMED): the test made its first attempt fail with a no-answer judge, which D132 now turns into unsure (run done). Recorder 0/177 missed, worst beat 18.7 s | `70_LOGS/v1127b_full_clean.txt` (SHA-256 `948C4A70...93D3A569D`), `v1127b_suite_cpu.csv` (`5FA459E4...945F9509`), `v1127b_resume_alone.txt` |
| Fixture update `384cdd4` (test only, no code) | The first attempt now stops with `gmail_grant_changed` after classify (the fake judge changes the grant), still before any Gmail change; every restart check unchanged, plus a new check that `sweep_protected:s0` was recorded. Module 3/3 OK alone; pins unchanged ("every service pin is current") | `40_TESTS/test_v1122_d118_resume.py` |
| **Full run b2, clean clone of `384cdd4`**, NORMAL priority, `python -B` | **Ran 2522, OK (skipped=17), EXIT CODE 0**, 1459 s, 12:32:11-12:56:40 EST. 2522 = 2504 + 18 new (round b) | `70_LOGS/v1127b2_full_clean.txt` (SHA-256 `8E152F46...1F135F7ED`), console `v1127b2_full_clean_console.txt`, runner `v1127b2_full_clean.ps1` |
| Renderer (b1 and b2) | `EDGE RENDERER: mode=auto flags=--use-angle=d3d11 renderer=ANGLE (NVIDIA Quadro RTX 5000 ... D3D11) fallback=no reason=hardware GPU` | same logs |
| Recorder beside b2 | 130 samples; peak CPU 52.0 %; worst heartbeat 17.7 s; **missed live healthz 0/130** | `70_LOGS/v1127b2_suite_cpu.csv` (SHA-256 `906782B0...2351EC04`), `v1127b2_suite_cpu_summary.txt` |
| Registry re-pin after parts 1-2 | 8 sha256 lines only (`76dd665`); none needed after the fixture update | git |
| Live after b2 (read-only, tools clone of tag v1.1.26) | healthz 200, integrity ok, schema 46, failed_marks [], doctor nothing wrong. Failed tasks 107 -> 109 = tasks 206, 208 (spam-filter 11:30, 12:30 EST, `incomplete_spam_judgement`: the live v1.1.26 code, fixed in this build, not installed) | `70_LOGS/v1127b_postsuite_state.txt`, `v1127b_failed_tasks.txt` |

Note: CJ named the recorder file `70_LOGS/v1127b_suite_cpu.csv`; it holds run b1. Run b2 (the clean one) wrote
`v1127b2_suite_cpu.csv` so that b1's committed evidence was not overwritten.

## Round b files touched
`20_SRC/jarvis_engine/`: agent_tools.py (fail-safe, judge request, retry, `JUDGE_TOKENS`, `EMPTY_ANSWER`), fixed_mail.py
(unjudged line in the report), grants.py (`Context.mail_unjudged`), openai_compat.py (`AttemptRequest.reasoning`),
ollama.py (`reasoning_level`, `LEVELS`), wrapper.py (`call(..., reasoning=)`, `_local_request`), registry.json (re-pin).
`40_TESTS/`: test_v1127.py (18 new tests in round b; 27 in all), test_v1122_d118_resume.py (fixture, above).
No release tool, installer, STEP10, schema, migration, GUI, permission or grant change. Schema 46.

## For Codex (round b)
Check: an unjudged message can never be flagged, labelled, moved or counted by the breaker (`_spam_check` flagged list,
breaker count); a stop still stops; the level reaches only gpt-oss models and only with thinking off; the retry happens
only on the three empty-answer reasons and counts as its own `use_ai`; the d118 fixture change keeps that test's
restart checks.

Commits: `a09a7aa` D131 recorded (docs only) -> `63a3e88` tests (red) -> `944268b` fix -> `9c0b61a` registry re-pin.
D131 (CJ, 2026-11-24, "fix first"): this fix ships as v1.1.27; the UI-cleanup pass moves to v1.1.28.

## Round b (D132, CJ 2026-11-24 11:25 EST "add judge fix"): judge fail-safe + gpt-oss reasoning level
Commits: `a8d23d5` D132/D133 recorded -> `71d5372` part 1 tests (red) -> `eeb43c0` part 1 fix -> `2c5a1a1` part 2
tests (red) -> `8711652` part 2 fix -> `933a5b4` part 2 evidence (logs) -> `76dd665` registry re-pin (8 sha256 only).
Note on order: the part 1 red tests (`71d5372`) were committed before the D132 row (`a8d23d5`), because a RESUME edit
failed the first time; both are before any code change.

### Part 1: judge fail-safe (`agent_tools._spam_check`, `fixed_mail.sweep`, `grants.Context.mail_unjudged`)
- Before: in the fixed spam sweep, ONE message the judge could not answer raised `ToolRefused("incomplete_spam_judgement")`
  and failed the whole run (live: every spam-filter run 11-23 13:30 to 11-24 10:30 except one).
- Now: such a message (empty answer, malformed answer, call refused, every provider capped, or the agent's daily AI
  budget spent) gets verdict `("unsure", None)`, is added to `ctx.mail_unjudged`, and is **never flagged**, not even by
  CJ's blocklist. So it is never labelled or moved, and it never counts toward the breaker (which counts
  `ctx.mail_flagged`). The run goes on. The classify output gets `unjudged` (count) and `spam_unjudged: true` per row.
  The sweep's report (and the preview text) ends with "N message(s) could not be judged and were left unchanged (unsure)."
- Kept: a stop/pause during judging (`ctx.should_stop()` true) still raises and changes nothing. The non-sweep (planned)
  path is unchanged (it was already rules-only on no answer).
- Tests (`test_v1127.JudgeFailSafe`, `JudgeFailSafeUnit`): empty -> unsure and the run continues with the same single
  move for the judged spam; malformed -> unsure; every provider refused/capped -> done, no change; 11 unjudged of 19 do
  not trip the breaker or pause the agent; preview reports unjudged; all-judged runs say nothing; an unjudged
  blocklisted message is not flagged; a stop still stops. 6 red on `9c0b61a` (`incomplete_spam_judgement`).

### Part 2: why gpt-oss:20b answered blank (diagnosed on the live model, NON-mail prompts only)
Request settings (CONFIRMED from code + live settings, `70_LOGS/v1127_reqsettings.txt`, `v1127_settings.txt`):
| Call | Model | think sent | num_predict | num_ctx | format/JSON mode | temperature | keep_alive | timeout |
|---|---|---|---|---|---|---|---|---|
| Spam judge (`agent_tools._spam_judge`) | gpt-oss:20b (`brain:local_model`; no routine model) | `false` | 512 | 32768 | none | 0 | not sent (host) | 120 s (shipped ollama `timeout_s`) |
| Alert 18 = `brain_forced_failed` 2026-11-22 11:30:34 UTC (06:30:34 EST), from `planner.model_call` 11:30:18 UTC -> ollama gpt-oss:20b `bad_response` HTTP 200, no tokens out, 16.0 s | gpt-oss:20b | `false` | 1024 (agent `caps.max_tokens`) | 32768 | none | unset | not sent | 120 s |
Live probes (`70_LOGS/v1127_live/gptoss_probe.py`, invented forum posts, `70_LOGS/v1127_probe.jsonl`, summary
`v1127_probe_summary.txt`):
| Config (gpt-oss:20b, temp 0, ctx 32768) | prompts | empty | stopped at limit | valid JSON | had thinking | tokens med/max |
|---|---|---|---|---|---|---|
| think:false, 512 (judge as it was), easy | 40 | 0 | 0 | 40 | **40** | 94/229 |
| think:false, 512, hard mixed-signal | 40 | 0 | 0 | 40 | **40** | 217/425 |
| think:false, 2048, hard | 40 | 0 | 0 | 40 | 40 | 212/**664** |
| think:false, 256, hard | 40 | **8** | 10 | 31 | 40 | 212/256 |
| think:false, 128, hard | 20 | **15** | 15 | 5 | 20 | 128/128 |
| think:"low", 256, hard | 40 | 0 | 0 | 40 | 40 | 29/127 |
| think:"low", 512 / 1024, hard | 40 / 40 | 0 / 0 | 0 / 0 | 40 / 40 | 40 / 40 | 29/102 |
- CONFIRMED: gpt-oss ignores `"think": false` (thinking text in 100 % of replies) and reasons at its default level.
- CONFIRMED: when that reasoning reaches num_predict the answer is empty or cut (`empty_thinking`, which the wrapper logs as
  `bad_response`, HTTP 200, no tokens: exactly the live call_log rows). One hard prompt needed 664 tokens: over 512.
- CONFIRMED: `think: "low"` cuts reasoning about 7x (max 102 tokens) and gave 0 empty at every budget tried.
- Through the repo's real adapter (`v1127_live/adapter_probe.py`, `70_LOGS/v1127_adapter_probe.txt`): before (512, no
  level) 60/60 answered, after (1024, low) 60/60 answered. These non-mail prompts do not reproduce the live ~17 % rate
  at 512 (live mail rows are evidently harder); the before/after difference is shown at the tighter budget above.
- Fix (config, test-first): new optional `AttemptRequest.reasoning`; `ollama.reasoning_level` sends the level only to
  gpt-oss models and only while thinking is off (other models keep `false`; thinking on wins; unknown levels ignored);
  `wrapper.call(..., reasoning=)` -> `_local_request` -> the request. The judge asks for `reasoning="low"`, `max_tokens`
  1024 (`JUDGE_TOKENS`), and retries ONCE only on an empty answer (`empty_thinking` / `thinking_no_answer` /
  `empty_reply`; the retry is its own `use_ai` use; refusals/caps are not retried); a second empty = Part 1's unsure.
  Tests `test_v1127.ReasoningLevel`, `JudgeRequest` (8 red on `eeb43c0`).
- NOT changed (CJ decides): the planner's calls (alert 18 and the inbox-watcher `empty_thinking` failures have the same
  cause; low reasoning could lower plan quality), chat, and every other caller.
- Missed health check 10:11:00 (v1.1.27 first suite), report only: the suite's test server logged no request from
  10:09:50 to 10:11:49 (CONFIRMED, counted), the live engine logged no call, task or alert in 15:08-15:13 UTC
  (CONFIRMED), and CPU was 26-39 % with Defender (MsMpEng) and one svchost the busiest, GPU memory ~95 % full. The heartbeat was
  late twice (28.7 s at 10:10:32, 22.5 s at 10:11:00). HYPOTHESIS: a brief stall of the live engine's HTTP thread
  (over the recorder's 5 s timeout) from machine contention; cause UNVERIFIED (the engine wrote no log for the window).
  Settling check: run the recorder alone against the idle engine for 30 minutes and see if misses recur.

### Part 3: routing proposal (design only, D133 PROPOSED NOT APPROVED)
`10_DOCS/PROPOSAL_brain_routing_v1.md`. It also records (CONFIRMED) that the spam judge already sends sender, subject,
a 200-character snippet and category labels to the hosted Groq provider whenever Groq is not capped (D106 role chain).

## What changed and why (round a, D131)
v1.1.26 live check 6 (spam-filter "Test without acting", task 132) and every scheduled spam-filter run from 11-22 10:30
to 11-23 09:30 failed at classify with `Invalid unsubscribe metadata`. `gmail_triage._snapshot` raised when a message's
`unsubscribe` value (the List-Unsubscribe header) was not a string or was over 2048 characters. One such message
aborted the whole classify, so the whole sweep. `_snapshot` is also the check used by classify (`classify_messages`,
`needs_reply`, `suggest_sender_rules`), Triage preview, trash/untrash, apply_agent and undo, so that one message blocked
all of those.

Fix (`20_SRC/jarvis_engine/gmail_triage.py:58-63`): such a value is treated as **absent** (`""`). It is never cut
short (a cut link is broken or points somewhere else), and it no longer refuses the message. Why "absent" and not
"cut to 2048":
- Nothing judges a message by this value. Classify output already drops it (`gmail_triage.py:309`,
  `gmail_workflows.py:331`), so no verdict and no action changes.
- The dashboard already shows no unsubscribe link for a value over 2048 (`settings.js:408`, `unsubscribeTargets`), so
  what CJ sees is unchanged.
Every other check in `_snapshot` is unchanged and still refuses: message type, id, labels, received time, thread id.
A value of exactly 2048 characters is kept as it was. No change to what any action does, and no change to
permissions, grants or agent logic.

## Files touched
- `20_SRC/jarvis_engine/gmail_triage.py`: 1 line changed (`raise` -> `unsubscribe = ""`) and a 3-line comment.
- `20_SRC/jarvis_engine/registry.json`: 8 service sha256 pins re-hashed by `30_SCRIPTS/repin_services.py --write`.
  Hashes-only diff: 8 lines removed, 8 added, all `"sha256": ...` (aitools-watcher, dashboard, acceptance-fixture,
  prospecting-manager, site-finder, sample-maker, research-agent, searxng; the same 8 as v1.1.26).
- `40_TESTS/test_v1127.py`: new, 9 tests.
No release tool, installer, STEP10, schema, migration, GUI or 30_SCRIPTS change. Schema 46.

## Tests (how to run: `cd 40_TESTS; python -B -m unittest -v test_v1127`)
| Test | Proves | On v1.1.26 code | After |
|---|---|---|---|
| Classify.test_an_over_long_value_is_dropped_not_refused | 2100+ chars -> `""`, same classification as no header | ERROR (refused) | ok |
| Classify.test_a_non_string_value_is_dropped_not_refused | None / int / list / dict / bytes -> `""` | ERROR x5 | ok |
| Classify.test_a_value_of_exactly_2048_is_kept_unchanged | boundary kept | ok | ok |
| Classify.test_a_missing_value_is_still_empty | no header -> `""` | ok | ok |
| Classify.test_every_other_validation_still_refuses | bad id / labels / received / thread id / non-dict still raise | ok | ok |
| Workflows.test_one_bad_header_no_longer_aborts_the_whole_classify | the agent `classify` op judges all 3; no `modify` | ERROR | ok |
| TriagePaths.test_preview_trash_and_untrash_work_with_an_over_long_header | preview shows `""`; confirm + undo work | ERROR | ok |
| Sweep.test_the_preview_judges_every_message_and_changes_nothing | the live failure: preview `done`, no Gmail change | FAIL (`failed`, `tool_error`, as live task 132) | ok |
| Sweep.test_the_scheduled_sweep_acts_exactly_as_before | same single move (add SPAM, remove INBOX), same steps | FAIL | ok |

## Evidence (all CONFIRMED: run and read)
| What | Result | File |
|---|---|---|
| Red on a clean clone of `63a3e88` (new tests + v1.1.26 code) | Ran 9, FAILED (failures=2, errors=8): the 6 RED tests fail on `Invalid unsubscribe metadata`, 3 guards pass | `70_LOGS/v1127_red.txt` |
| Focused after the fix (working tree at `944268b`) | test_v1127 + test_gmail_triage + test_gmail_workflows + test_v1126 + test_v1126r2 + test_v1122_fixround: Ran 141, OK | console only |
| **ONE Full suite, clean clone of `9c0b61a`**, NORMAL priority, ProgramFiles set, `python -B` | **Ran 2504 tests, OK (skipped=17), EXIT CODE 0**, 2234 s, 10:06:54-10:44:22 EST. 2504 = 2495 (v1.1.26) + 9 new | `70_LOGS/v1127_full_clean.txt` (SHA-256 `A91FC1F1...EB3BDCF`), console `v1127_full_clean_console.txt`, runner `v1127_full_clean.ps1` |
| Renderer | `EDGE RENDERER: mode=auto flags=--use-angle=d3d11 renderer=ANGLE (NVIDIA Quadro RTX 5000 ... D3D11) fallback=no reason=hardware GPU` | same log |
| CPU recorder beside it | 189 samples; peak CPU 38.8 % (10:10:32); worst heartbeat 28.7 s (10:10:32); **missed live healthz 1 of 189** (10:11:00, beat 22.5 s, CPU 27.9 %) | `70_LOGS/v1127_suite_cpu.csv` (SHA-256 `DBAD4F63...F5076499D`), `v1127_suite_cpu_summary.txt` |
| Live install after the suite (read-only, tools clone of tag v1.1.26 `23b42dc`, `python -I -B`, clone removed) | healthz 200, integrity ok, schema 46, `failed_marks []`, doctor "nothing wrong" | `70_LOGS/v1127_postsuite_state.txt` (runner `v1127_postsuite_state.ps1`) |

The one missed healthz sample is new (v1.1.26 runs: 0). The live engine was healthy before and after. HYPOTHESIS: a
brief stall of the live engine under suite load near 10:10-10:11, when the heartbeat peaked. Not investigated further.

## Live failed tasks 67 -> 107 (read-only; counts and error classes only, no mail text)
`70_LOGS/v1127_failed_tasks.txt` (script `v1126_live/lc126_failed.py 132`) and `70_LOGS/v1127_judge_counts.txt`
(script `v1127_live/lc127_judge.py`: agent_tool_use, agent_task, call_log; call_log holds no prompt or reply text).
- 17 x spam-filter `tool_error`, classify `Invalid unsubscribe metadata`: tasks 134-166, 11-22 11:30 to 11-23 09:30.
  **This build's bug.** They stop after task 166. Tasks 168, 170, 172 (11-23 10:30-12:30) are `done`.
  HYPOTHESIS: the message with the long header left the inbox around then (message not read).
- **15 x spam-filter `incomplete_spam_judgement` at classify: tasks 174-204 (every run except 176, 11-23 13:30 to
  11-24 10:30). A second, different failure; NOT fixed here.** CONFIRMED from call_log:
  - the hosted judge (Groq `openai/gpt-oss-120b`) answers `refused_cap` on every attempt since 11-23 15:00 (204 rows),
    so every judge call falls back to local `gpt-oss:20b`;
  - local judges most messages `ok`, then returns `bad_response` (HTTP 200, no output tokens) for one message:
    42 `bad_response` and 3 `http_error 500` since 11-23 15:00. Task 204: call 1 ok, call 2 `bad_response`.
    Task 202: 16 ok, the 17th `bad_response`;
  - `_spam_judge` (`agent_tools.py:471-477`) then returns None, and the sweep raises
    `ToolRefused("incomplete_spam_judgement")` (`agent_tools.py:513-515`). One message aborts the whole run.
  - It is not the agent's daily AI-call cap: 199 `use_ai` grant uses in 24 h, all ok.
  Consequence: **v1.1.27 alone will probably not make live check 6 pass** while the hosted cap is used up and that
  message is in the inbox. Possible fix (needs CJ's go: it changes what the sweep does on a failed judgement, which is
  agent logic): a message the judge cannot answer is treated as `unsure` (no change) and the run goes on, with a count
  of unjudged messages in the report. Alternative: settle the Groq cap, which is a provider setting, not code.
- 8 x inbox-watcher `empty_thinking` (1 as `waiting_provider:empty_thinking`): the known planner issue, unchanged.

## CONFIRMED vs UNVERIFIED
- CONFIRMED: everything in the Evidence table; the red-to-green tests; the hashes-only registry diff; the failed-task
  breakdown above.
- UNVERIFIED: that the live header was over 2048 characters rather than a non-string. The fix covers both, so this
  does not affect it. Settling test (read-only, lengths only): count inbox messages whose List-Unsubscribe length is
  over 2048.
- UNVERIFIED: the fix on live mail. It needs an install (READY audit + CJ's go). Settling test after install: a
  no-action preview reaches the judge for every message, with no `Invalid unsubscribe metadata`.

## Known issues and limitations
- The `incomplete_spam_judgement` failure above (open; CJ decides).
- 1 missed live healthz sample during the suite (above).
- v1.1.28 = the UI-cleanup pass (CJ's prompt of 11-22/11-23), not started.
- The test clone `70_LOGS/jx-v1127-full-5cad5877` is kept for inspection (gitignored, like earlier ones).

## For Codex
Audit `9c0b61a`. Check that the change is exactly one validator line plus the re-pin, that every other `_snapshot`
check still refuses, and that no path now acts on an `unsubscribe` value it used to refuse.
