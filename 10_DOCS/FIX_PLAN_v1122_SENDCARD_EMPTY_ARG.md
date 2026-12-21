# Fix plan v1.1.22: send card fails on an empty-string draft id; spam-filter labels every message read (v1.1.21 live checks)

Written 2026-11-17 by Claude Code (builder) after the v1.1.21 live checks under D116. Docs only; no code changed.
Labels: CONFIRMED (seen), UNVERIFIED (not run), HYPOTHESIS. Next version: v1.1.22 (tags never move; CJ decides scope).

## What failed (CONFIRMED)

Live check "send card" on installed v1.1.21 (`70_LOGS/v1121_live_5_sendcard.txt`):

- Dedicated on-demand agent `send-card-check`, granted gmail `draft` + `propose_send` for the test only.
- Task 15: "Draft a new email to <CJ's own address> ... then propose that draft for sending."
- The plan was accepted on the first attempt (Fix 1 works for the plan line). `task_step` rows:
  - step 1 `gmail draft` -> **pass**, local draft `d4c0524b79f6882502d43f16` in Jarvis's own draft store;
  - step 2 `gmail propose_send` with args `{"op": "propose_send", "draft_id": ""}` -> **fail**,
    evidence `tool_refused:bad_args`; task `failed`, why `step_check_failed`.
- No send card was made. Nothing was sent (Gmail connector `in:sent subject:"send-card check" newer_than:2d` -> 0).
  The agent was paused and its gmail grant revoked afterwards. The local draft is kept (no delete).

## Cause (CONFIRMED by code read and a direct repro)

`20_SRC/jarvis_engine/task_record.py`:
- `_placeholder` (lines 78-91) defers `None`, `"..."`/`"…"`, a full `<angle>` string, an empty list, and nested
  forms. **An empty string `""` is not a placeholder**, so it stays a value.
- The after-read deferral (lines 136-140) covers `web_fetch` after `web_search` and a gmail change op after a gmail
  `search`/`scan`. **A gmail op that consumes a draft id after a gmail `draft` step is not covered.**
- Repro on dev code: `parse_plan` of a two-step draft -> propose_send plan with `"draft_id": ""` returns the step-2
  args unchanged (`{'op': 'propose_send', 'draft_id': ''}`).

Why the earlier evidence missed it: the dev capture (`70_LOGS/v1121_fix1_capture_dev.txt`) measured only that
the send-card PLAN line parsed (5/5); the E2E replay (`v1121_e2e_replay_try4.txt`) ran spam-filter and
inbox-watcher, not send-card. No test ran a send-card plan to the propose step. The Codex audit listed the
send-card click path as not checked.

## Proposed fix (test-first; UNVERIFIED until built)

1. **Red tests first** (`40_TESTS/test_v1122_*.py`), using the live plan shape above (address replaced by
   `cj@example.test`), each seen failing on 391e931:
   - `"draft_id": ""` (and `"id": ""`, `"thread_id": ""`, `"url": ""`) is deferred (args None), never run.
   - a gmail step with op `propose_send` (or a draft `edit`/`discard`) planned after a gmail `draft` step in the
     same plan gets args None (the id is taken from the draft step's result at step time).
   - every existing refusal is unchanged (unknown tool, ungranted tool, bad check, extra keys, too many steps);
     a deferred step still goes through `grants.use` (granted ops, read-ids / own-drafts rule, caps, F0, taint).
   - the step-time ask for a deferred `propose_send` sees the draft step's `draft_id` in its prior results and the
     resulting TOOL line is accepted; `propose_send` still only makes a card (no send path).
2. **Fix at the cause:** treat a whitespace-only string arg as a placeholder in `_placeholder`; add the
   draft -> draft-consumer deferral beside the search/scan rule. No prompt change unless a test shows it is needed.
3. **E2E replay:** extend `30_SCRIPTS/v1121_e2e_replay.py` (or a v1122 copy) with the send-card agent on fake
   Gmail and real qwen3:8b: draft -> propose_send -> card created, 3/3.
4. Also in v1.1.22 (already listed, CJ decides): audit LOW 1 (non-string PLAN `tool` -> PlanRefused), audit LOW 2
   (Fix 3 harness scratch under 70_LOGS), stale held_approval row display, WATCH LIST 8 instrumentation, F2.
5. **Caps (CJ, D116-A2, 2026-11-17 11:27 EST):** raise the `runs_per_day` ceiling to 200 (CJ wants at least 60);
   keep `ai_calls_per_day` max 200; make both easy to change from the agent card.

## Second live failure: spam-filter labels the whole inbox (CONFIRMED; found 2026-11-17 11:30 EST)

After CJ's D116-A2 cap raise (spec v4: runs_per_day 50, ai_calls_per_day 200; no counter touched), task 16
"Filter spam from my inbox" (`70_LOGS/v1121_live_7_spamfilter.txt`, `task_step` rows read with no mail text):
- the plan was accepted on the first attempt (Fix 1): gmail search -> label JARVIS/Spam -> archive -> propose;
- step 1 search: 25 inbox message ids, pass;
- step 2 label: the step-time model put **all 25 ids it had read** into `ids` (no classify step, no selection);
  `grants.use` refused it, `change_cap_reached` (cap 20/run), **before the first effect**; task `failed`
  (`step_check_failed`); no Gmail operation exists; nothing to undo; no answer was written.
- The 20-change cap is what stopped it. With a cap of 25 or more, every message read would have been labelled
  spam (and the next step archived). **Do not schedule spam-filter on v1.1.21.** It is paused again (on_demand).

Cause (HYPOTHESIS, to settle with a red test): the plan has no `classify` step, and nothing in code ties the
ids of a label/archive step to messages judged as spam; the step-time prompt only sees the search rows and
takes "the picked messages" as "all messages". Why the E2E replay missed it (HYPOTHESIS): its fake inbox may
have held only spam-like rows, so labelling everything looked correct (re-read `30_SCRIPTS/v1121_e2e_replay.py`).

Proposed (UNVERIFIED until built, test-first):
1. Red tests from the live shape: a spam-filter label/archive step whose ids are the whole search result is
   refused or narrowed; ids must come from a `classify` result flagged spam (or from CJ's proposal), never from
   a raw search list. Every existing gate unchanged.
2. Spam-filter template/plan rule: search -> classify -> label/archive only the flagged ids (code-enforced, not a
   prompt hope); a run with no flagged message makes no change and says so.
3. E2E replay with a mixed fake inbox (spam + normal mail): 3/3 runs change only the spam rows; normal rows never
   labelled. Then a live re-check on the next release before any schedule is turned on.

## Acceptance consequence

v1.1.21 workflow acceptance stays **PENDING** (D116: a real live-check fail keeps acceptance pending; no
rollback, the install is healthy). Schedules are not turned on (D116-A2's condition, a passing spam-filter check, was not met). v1.1.20's pending acceptance is superseded by
v1.1.21's install.
