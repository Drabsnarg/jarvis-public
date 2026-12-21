# HANDOFF 2026-11-30 — v1.1.30 BUILD (D145): v1.1.29's changes + the overlay-probe fix + the planner op-check

Builder: Claude Code (Opus 5.5), unattended under **D145** (CJ via chat 2026-11-30 11:16 EST, "fix first"; recorded
first, `7222aed`; D144's unattended terms carry). Labels: CONFIRMED (run and seen), UNVERIFIED, HYPOTHESIS.

## Audited HEAD and scope
**Audited HEAD: `ba2c2e0`.** Scope for the audit: `e44f208..ba2c2e0` (e44f208 = the v1.1.29 tag commit; v1.1.29 was
audited READY at `0218c88` in `60_AUDIT/AUDIT_20261130_v1129_r3.md` and never installed; its tag stays where it is).
Commits: `7222aed` D145 (docs), `aea37b8` A.1 overlay probe (test only), `e4ae944` A.2 planner op-check (code + tests),
`ba2c2e0` registry re-pin (8 sha256 values only). Later commits are docs / evidence only (check with `git diff-tree`).

## A.1 — `test_v1128_overlays_browser` at 1280 px: cause = TEST TIMING (CONFIRMED); fixed in the test, 20_SRC unchanged
Full analysis: `70_LOGS/v1130a_overlay_cause.md`. In short: the probe judged "open" and "closed" by paint progress
(computed opacity mid-animation / mid-transition). Headless Edge with `--virtual-time-budget` draws frames rarely:
- the glass toast's fade-in sat at `currentTime 0` (opacity 0) for 3.0-4.0 s of virtual time while `UI.toast` hides it
  at 4.5 s -> the v1.1.29 D4 failure "timeout: glass toast opens" (reproduced in RED);
- `closePanel` hides the panel, and so `#scrim`, 240 ms after close (0 ms with reduced motion); the probe saw opacity 0
  and checked the scrim before that timer -> "backdrop left after esc/x" (the later System Monitor / banner messages in
  r4 run 1 were the same 240 ms window, not a stuck scrim; the timeline shows the timer hiding both on time);
- Windows "Show animations" is OFF on this PC today (`SPI_GETCLIENTAREAANIMATION=False`), so Edge reported reduced
  motion and the scrim case failed every run (12/12). HYPOTHESIS: a remote-desktop session turned it off. Not the GPU
  (every run `ANGLE ... Quadro RTX 5000 ... D3D11`, fallback=no) and not the monitor being off.
Fix (test only): opens = shown and (opacity > 0 or a running CSS animation / transition); closes = overlay not visible
AND no backdrop, polled together with the same limit (a real leftover still fails "backdrop left after ..."); the 1280
probe runs twice with the motion mode forced (`--force-prefers-no-reduced-motion` and `--force-prefers-reduced-motion`,
the page's mode asserted). One new test method (reduced motion); the 900 px test unchanged.
Evidence: RED `70_LOGS/v1130a_red_overlay.txt` (reduced 3/3 FAIL, normal 1/3 FAIL with the D4 message); negative
control `v1130a_negative_control.txt` (stuck scrim and never-shown toast both still caught, both modes, 4/4); alone
**10/10 OK** (`v1130a_overlay_alone10.txt`, 20 probe runs); Full runs below.

## A.2 — planner op-check (test-first; CONFIRMED)
Live cause (read-only, `70_LOGS/v1130a_opnull.txt`, keys only): in tasks 325/346/396 step 2 `gmail` ran with args keys
`['id']` and no `op` -> the tool refused `bad_op` -> `step_check_failed`. Three gaps closed
(`20_SRC/jarvis_engine/task_record.py`, `planner.py`):
1. `parse_plan`: a gmail step whose args are an object without a real Gmail op (`{"id": ...}`, `{"op": null}`, `{}`,
   an unknown op, a placeholder op) -> `PlanRefused("bad_plan", 'step N: a gmail step needs "op" in its args, one of:
   <the agent's ops>')`; the existing planner loop re-prompts once with that fault; still invalid -> `no_valid_plan`, no
   record, no tool; the second identical refusal ends the task with D116's plain reason (existing rule).
2. A valid planned op is KEPT when code defers a gmail step's guessed args (ids planned before the search ran); before,
   the record stored `op None` and the step had to guess the op again (the likely live path).
3. Step time: the step question names the planned op (`STEP_ASK_OP`) or lists the agent's ops; a reply with no op takes
   the planned op; with none planned (or an unknown op) the step is asked once more with the fault (`OP_REPROMPT`);
   still invalid -> step `fail` `no_valid_op`, task `failed` reason `no_valid_op`, the gmail tool is never called.
   Defense in depth: any gmail row reaching the tool without a valid op (an added row, an older record) ends the same way.
**Builder's reading (for the auditor / CJ):** `"args": null` stays a valid gmail plan step: the shipped planning prompt
(`planner.py` `_example`, `PLAN_SYSTEM` text) asks for null args when they depend on an earlier step; its op is then
checked at step time (item 3). Whether an op is GRANTED keeps the existing checks (plan-time "not granted to you";
`grants.use` outside_scope); the new check is "a real Gmail op".
Tests: `40_TESTS/test_v1130_plan_op.py` (11; the recorded live shape and its relatives at plan time and through the task
runner). RED 9/11 on `aea37b8` (`70_LOGS/v1130a_red_plan_op.txt`; the 2 passing are the unchanged-behaviour guards;
one test-only correction recorded in the same log before any code change). GREEN 11/11.
Two older tests pinned the old behaviour and were updated on purpose: `test_v1121_fixround` (a deferred `propose_send`
step now keeps `op propose_send`; the card still waits for CJ's click) and `test_v1125` (`parse_plan` source-hash
tripwire re-pinned to the new source, with a comment).
Focused: 24 planner modules **633 OK** (`70_LOGS/v1130a_focused_plan_op2.txt`; run 1 showed exactly the 2 pinned tests).

## Re-pin and Full suite
`ba2c2e0`: `repin_services.py --write`, 8 sha256 values only (no other line). Launcher `70_LOGS/v1130_full_clean.ps1`
(copied from v1.1.29's, names only; fixed after run 1: a `$Summary` parameter clashed with the script's `$summary`
variable, so run 1's summary line errored AFTER the suite; the summary was then written from the CSV).
- **Full run 1** (clean clone of `ba2c2e0`): **Ran 2667, OK (skipped=17), EXIT CODE 0**, 1795 s; recorder 161 samples,
  peak CPU 49.9 %, worst heartbeat 16.2 s, **0/161 healthz missed**; Edge on the Quadro D3D11, fallback=no; both 1280
  overlay probes passed. `70_LOGS/v1130_full_clean.txt` (SHA-256 `ec70f6b1...0850e`), `v1130_suite_cpu.csv`
  (`2fa490b1...147e`), `v1130_suite_cpu_summary.txt`.
- **Full run 2** (fresh clean clone of `ba2c2e0`): **Ran 2667, OK (skipped=17), EXIT CODE 0**, 1792 s; recorder 160
  samples, peak CPU 51.2 %, worst heartbeat 18.2 s, **0/160 healthz missed**; Quadro D3D11, fallback=no; both 1280
  overlay probes passed. `70_LOGS/v1130_full_clean_run2.txt` (SHA-256 `F5A3AF15...E5CC`), `v1130_suite_cpu_run2.csv`
  (`E77C2BF4...0E13`), `v1130_suite_cpu_run2_summary.txt`.
So the overlay test: alone 10/10 and 2/2 Full runs, 0 failures (D145's bar).

## Live state (read-only, after both suites, 12:44 EST; CONFIRMED)
healthz 200, dashboard 200, failed_marks [], failed agent tasks 128 (unchanged), 0 open alerts; inbox-watcher and
spam-filter scheduled runs done/ok through task 503; schedules+grants fingerprint `5da86aaa...3f1a43` unchanged; spam
switch ON; schema 47 (`70_LOGS/v1130a_live_after_suites.txt`, `v1130a_health_after_suites.txt`). Nothing written to
C:\Jarvis.

## CONFIRMED / UNVERIFIED
CONFIRMED: everything above marked with a run. UNVERIFIED: v1.1.30 on the installed engine (Phase C, after a READY
audit); the planner fix against a real gpt-oss plan (the live failure rate was 3 of 206 tasks; the replay uses the
recorded shapes, not the model); the remote-session cause of Windows' animation setting (HYPOTHESIS).

## Known issues / LOW (not fixed, logged)
- Product race (HYPOTHESIS, never observed): `showPanel` adds `.open` two frames later; a close inside those frames
  lets the late frame re-show a closed panel that is no longer a layer. Details in `v1130a_overlay_cause.md`.
- The 900 px overlay test still takes the motion mode from Windows (it asserts only two results).

## How to test
From `40_TESTS`, NORMAL priority, ProgramFiles variables set (see the launcher):
`python -B -m unittest test_v1130_plan_op test_v1128_overlays_browser test_v1121_fixround test_v1125 test_runtime_registry`

## Audit (Phase B, CONFIRMED)
`60_AUDIT/AUDIT_20261130_v1130.md`: **READY** at `ba2c2e0` (Codex `gpt-6-sol`, effort medium, builder-launched with
`--sandbox workspace-write`; prompt `70_LOGS/v1130b_codex_prompt.md`, run `70_LOGS/v1130b_codex_audit_run.txt`). Codex
could not push: it committed its file in a local clone (`18ba372`, blob `e07ab16a`); the builder checked parent = pushed
main, one file, identical blob, then fast-forwarded main and pushed it unchanged (`70_LOGS/v1130b_codex_audit_push.txt`).
- **LOW (logged, not fixed; CJ's severity policy):** `planner.py:462-474`: an invalid-op step reply followed by an
  unreadable second reply ends `step_check_failed` / `no_matching_tool_call` instead of `no_valid_op`. No gmail tool is
  called either way.
- Codex's sandbox could not run Edge (GPU process crash before page load), so the overlay fix is UNVERIFIED by the
  auditor; the builder's runs (alone 10/10, 2 Full runs, negative control) are the evidence.

## Next single action
Phase C: install v1.1.30 under D145 (tag, backup + AUTO test-restore, STEP10, ONE Apply). Owner: builder.
