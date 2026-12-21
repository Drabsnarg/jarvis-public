# HANDOFF 2026-11-30 — v1.1.29 install STOPPED at D4 (one intermittent browser test); v1.1.28 stays live and healthy

Builder: Claude Code (Opus 5.5), unattended under **D144** (CJ via chat 2026-11-29 22:26-22:27 EST; recorded first,
`fab6662`). Labels: CONFIRMED (run and seen), UNVERIFIED, HYPOTHESIS.

## Result in one line
Phases A and B are done: the r4 hostname fix is built, tested and audited **READY** (`AUDIT_20261130_v1129_r3.md` at
`0218c88`). Phase C stopped at the installer's D4: the ONE `-Apply` ran the release's 2655 tests and **one browser test
failed** (`test_v1128_overlays_browser` at 1280 px: "glass toast opens" timed out). The installer stopped before
promote: **INSTALLED: NO, STARTED: NO**. **v1.1.28 never stopped and is healthy.** Under D144 there is no rollback (not
unhealthy) and no second Apply, so the run stops here. **Phases D, E and F (v1.1.30) did not start**: they need v1.1.29
ACCEPTED.

## Phase table
| Phase | Result | Evidence | Label |
|---|---|---|---|
| A: v1.1.29 r4 fix | Done. `query_privacy.private_url` checks a private run's fetch URL hostname included unless the exact host came from the run's own search results; RED 4 failures + 6 errors of 17, then GREEN; focused 944 (22 = stale pin) then 95 OK; re-pin `0218c88`; Full run 1 had 2 browser failures (v1.1.28 UI untouched), CJ's rule applied, Full run 2 **Ran 2655, OK** | `HANDOFF_20261129_v1129_r4.md`, `70_LOGS/v1129d_*` | CONFIRMED |
| B: audit | **READY** at `0218c88`, no finding, first round. Codex `gpt-6-sol`, effort medium, `--sandbox workspace-write` (builder-launched). Its sandbox could not write the main `.git` or use GitHub credentials, so Codex committed its own file in a local clone (`47c0da7`, blob `a239c6af`); the builder fast-forwarded main to that commit and pushed it unchanged. Network access was enabled inside the sandbox for one retry; the sandbox stayed on | `60_AUDIT/AUDIT_20261130_v1129_r3.md`, `70_LOGS/v1129d_codex_audit_run.txt`, `v1129d_codex_audit_push.txt` | CONFIRMED |
| C: install | `audit_facts` = READY / `0218c88`, no code after it. Release docs from the v1.1.28 set, playbooks from the v1.1.27 drafts (no migration: code-only rollback, schema 47 -> 47). Tag `v1.1.29` object `c4614c2` on docs-only `e44f208`, qualified before push, remote-checked. Identity: manifest `A65A0B70...0762`, 557 files, registry `9C29DF37...B9B1`, 0 reparse, 0 pyc. STEP10 / AUTO re-pinned to `e44f208` (`b56e6f7`). Tools clone + preflight exit 0; dry run exit 0. 8b: current v1.1.28 / `7c425c0` VERIFIED, manifest `F54EDD15...5D88`, schema ok 47, healthz 200. 8c: `jarvis-backup-20261130-001706.jvbk` **RESTORE TEST PASSED** (387 hashes, ok 47), self-test 7/7. 8d: doctor nothing wrong. Step 9 filled (0 placeholders). 10a **FINAL CHECK PASSED**. 10b ONE Apply 00:20:00-00:48:28 EST: **DEPLOY FAILED (D4 tests)**, Ran 2655, `FAILED (failures=1, skipped=18)`; INSTALLED NO / STARTED NO / HEALTHY NO; healthz poll 59/59 = 200; recorder 0/160 missed, peak CPU 45.9 %, worst heartbeat 17.4 s; 48 Edge runs on the Quadro D3D11, 0 fallback | `70_LOGS/v1129_tag.txt`, `v1129_identity.txt`, `v1129_step7_8a.txt`, `v1129_dry_run.txt`, `v1129_step8b_reads.txt`, `v1129_backup_testrestore.txt`, `v1129_step8d_doctor.txt`, `v1129_step10a.txt`, `v1129_apply.txt`, `v1129_d4_release_tests.txt` (SHA-256 `E30025B7...506ED`), `v1129_d4_healthz_poll.txt`, `v1129_d4_cpu.csv`, `v1129_install_log.txt` | CONFIRMED |
| D, E, F: v1.1.30 | Not started (gate: v1.1.29 ACCEPTED). Read-only code map and design notes only (`70_LOGS/v1130_design_notes.md`) | — | — |
| G: failed tasks | read-only diagnosis after this stop was recorded: see the section "Phase G" (added below when done) | — | — |

## The blocker: one intermittent browser test, failing in two full runs
`test_v1128_overlays_browser.OverlayCloseOut.test_every_overlay_follows_the_close_out_rules_at_1280` (v1.1.28 test,
banner contract changed in the v1.1.29 fix round; the v1.1.28 UI code it drives is unchanged since the v1.1.28 tag except
the v1.1.29 status-tag / `--on-failed` / Manrope CSS):
- Full run 1 (`0218c88`): project panel, System Monitor panel, banner: "backdrop left after x/esc: div#scrim.scrim".
- Alone 3x on the same clone: 2/3 OK, 1 failure (the same three scrim messages).
- Full run 2 (`0218c88`): OK.
- D4 (tag `e44f208`, the same code): **"glass_toast": "timeout: glass toast opens"** (a different check).
- r2's Full run (`4f622d3`) logged "project panel: backdrop left after esc" in the 900 px probe, which does not assert it.
By CJ's rule (the same test failing in two full runs is a finding) this is now a **finding**: the probe (headless Edge with
`--virtual-time-budget=180000`, 25 ms polls, 15 s waits) is timing-fragile in more than one check. HYPOTHESIS for the
scrim case: `app.js` closePanel hides the panel and so `#scrim` on a 240 ms timer while the CSS fade is 200 ms; for the
glass toast: not investigated yet. Whether CJ would ever see a wrong state in the real UI is UNVERIFIED (the live
v1.1.28 has the same code).

## Live state (CONFIRMED, read-only after the failed Apply, 00:50 EST)
`current` v1.1.28; healthz 200; dashboard 200; failed_marks []; failed agent tasks 128 (unchanged); 0 open alerts. Left
by the failed Apply, untouched: `C:\Jarvis\releases\.staging-v1.1.29` and `C:\Jarvis\scratch\u4-v1.1.29-20261130-002036`
(`releases\v1.1.29` does not exist). As before, `.staging-v1.1.23` and `u4-v1.1.23-*` untouched. Schedules, grants, the
spam-move switch (ON), lane caps (Claude 0, Codex 0), brain mode (auto) and research-helper (`model local`) unchanged
(`70_LOGS/v1129_state_before.txt`, `v1129_route_facts_before.txt`; nothing was written to C:\Jarvis by the builder).

## What CJ decides (the resume point)
v1.1.29 is used up: the tag never moves and `.staging-v1.1.29` blocks a re-run of the same tag (P-11 / runbook step 10).
Past precedent (D115-A1, D123-A1): CJ approved ONE more Apply of the same tag after removing only the staging folder and
a gate (the failed test passing alone 3 of 3). Past precedent (D124): a skipped release whose changes ship in the next
version with the fix. Options for CJ:
1. **Fix the flaky overlay probe test-first** (test robustness: wait for the scrim and the toast with condition polling,
   or fix the panel close timing in `app.js` if the scrim case is a real UI defect), ship v1.1.29's changes plus that fix
   as **v1.1.30** (Codex audit, install), and move the Claude-main-brain build to **v1.1.31**.
2. Approve, once, the removal of only `C:\Jarvis\releases\.staging-v1.1.29` and one more `-Apply` of v1.1.29 (the same
   intermittent test may fail D4 again: it failed in 2 of the last 4 full runs at 1280 px (r3 OK, r4 run 1
   FAIL, r4 run 2 OK, D4 FAIL) and 1 of 3 alone).

## Next single action
CJ chooses option 1 or 2 above (one line in chat is enough). Owner: CJ.

## Next prompt (for option 1, if CJ picks it)
"Under D144's terms: v1.1.29 is skipped (tag kept). Build v1.1.30 = v1.1.29 + a test-first fix for the intermittent
`test_v1128_overlays_browser` 1280 px probe (scrim after close, glass toast opens): find the cause, fix the test's waits or
the UI timing, prove it alone 10 of 10 and in two Full runs; Codex audit; install v1.1.30 the same way as phase C.
The Claude-main-brain scope (D144 phase D) moves to v1.1.31."

## Overlay probe: causes and fix plan (read-only analysis; nothing changed)
- D4 check `glass_toast`: `UI.toast` (`20_SRC/jarvis_gui/static/ui.js:348-356`) shows the toast and hides it itself after
  4500 ms; the probe waits up to 600 x 25 ms for it to read as visible. HYPOTHESIS: under headless Edge
  `--virtual-time-budget=180000` virtual time can jump to the next timer while no frame renders, so the toast's fade-in
  never reads as visible before its 4.5 s auto-hide ("timeout: glass toast opens"). The scrim case (r4 Full run 1) has
  the same shape: `app.js` closePanel hides the panel (and so `#scrim`) on a 240 ms timer while the fade is 200 ms.
- Fix plan, test-first: (1) measure: run the 1280 px probe alone 20 times on the tag code and record the failure rate and
  which checks fail; (2) fix the probe, not the product, unless (1) shows a real UI state: wait for the end state with
  condition polling (scrim hidden AND panel hidden; toast visible OR its text set, before the auto-hide), or pause the
  toast's auto-hide timer while the probe checks it, or run this probe without virtual time; (3) prove: 20/20 alone and
  two clean Full runs; (4) Codex audit (test-only change), then install.

## Phase G: failed live tasks (READ-ONLY; nothing changed) — `70_LOGS/v1129g_failed_tasks.txt`
Script `70_LOGS/v1129i_live/lc129g_failed.py` (DB `mode=ro`, no Jarvis import; ids, codes, tools and model names only,
no task text, args, evidence text or mail). CONFIRMED:
- **128 failed tasks**, ids 6..396 (2026-11-17 .. 2026-11-28). **125 of them are before the v1.1.28 install**: spam-filter
  `tool_error` 57 (ids 28..244) and `incomplete_spam_judgement` 20 (174..230), the v1.1.26 / v1.1.27 defects fixed by D131
  (unsubscribe length) and D132 (judge fail-safe); inbox-watcher `empty_thinking` 13 + `waiting_provider:empty_thinking` 2
  (fixed by v1.1.28 D137 Part B; the last one, 264, is the single v1.1.27-window failure); inbox-watcher
  `step_check_failed` 27, of which 26 failed the plan's `gmail search` `min_items` check (a run with no new mail failed
  its own "at least N items" check; none since v1.1.27); send-card-check 3, research-helper 2, spam-filter 1 (all
  2026-11-17/18, early builds).
- **Since the v1.1.28 install (2026-11-26 12:20 UTC): 3 failures of 206 tasks** (70 inbox-watcher, 136 spam-filter; 0
  spam-filter failures).
- **Tasks 325, 346, 396 (inbox-watcher, scheduled): one cause.** Step 1 `gmail search` passed; step 2 was a planned
  `gmail` step **with no op** (`op: null`), written by the local planner gpt-oss:20b; the gmail tool refused it
  (`{"ok": false, "why": "bad_op", "op": null, "check": "tool_refused:bad_op"}`), the step's `tool_ok` check failed, the
  task ended `step_check_failed` and the later `notify_cj` steps never ran. Task 346's first attempt had ended
  `waiting_provider:no_answer_twice` (the blank-answer path), the second produced the bad plan. Plan validation accepted
  a gmail step without an op.
- **Fix plan (not built; CJ decides):** (a) test-first, plan validation (`task_record.parse_plan` / planner) refuses a
  gmail step whose op is missing or not in the agent's granted ops, so it becomes `no_valid_plan` and the existing
  re-plan / stop-after-two-identical rule applies instead of a failed run; and/or (b) make inbox-watcher a fixed workflow
  like the D118 spam sweep (search new mail -> code rules -> `mail_notices` notify), which removes planner variability
  for a job whose steps never change. Either needs its own test with the captured plan shape `{"tool": "gmail", "args":
  {}}` and a Codex audit.
