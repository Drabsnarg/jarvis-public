# HANDOFF 2026-12-01 — v1.1.33 BUILD (D147): Claude / Codex subscription lanes answer again; audited HEAD 9da10df

Builder: Claude Code (Opus 5.5), under **D147** (CJ 2026-12-01 10:31 EST, queued until v1.1.32 was ACCEPTED, which it
is: `HANDOFF_20261201_v1132_install.md`). For the auditor (a fresh Codex run). Labels: CONFIRMED / UNVERIFIED / HYPOTHESIS.

## Why (CONFIRMED)
Since CJ set the Claude cap (100) and claude_first on 2026-12-01, every real Claude call on v1.1.31 / v1.1.32 ended
`bad_response` in 0.3-1.4 s and the local model answered instead (call_log; `70_LOGS/v1132_scorecard_before.md` item 1).
Cause (scratch repro `70_LOGS/v1132_scratch/scorecard_before/lane_repro/lane_cancel_repro.txt`): `subscription_lanes.run_cli`
called the caller's `cancelled()` every 0.2 s on the `jarvis-outbound` worker thread; chat.py `stopped()` and agents.py
`cancelled()` read a SQLite connection made with `check_same_thread=True` on the caller's thread -> `ProgrammingError`
-> wrapper.call's generic handler -> `bad_response`. The Codex lane (`codex_cli`) has the same path (its cap is 0).

## What changed (test-first)
| Commit | Change | Files |
|---|---|---|
| b831348 | `outbound.bounded(..., cancelled=, on_cancel=)`: the caller's check is asked on the CALLER's thread every `CANCEL_POLL_S` (0.2 s) inside the existing wait loop (`_overdue` watch); its first True calls `on_cancel()` once; an exception in the check counts as not cancelled. `claude_cli` / `codex_cli`: the worker and `run_cli` read only a `threading.Event` that CJ's cancel sets. `run_cli`: a check that raises counts as not cancelled (`_asked`). | `outbound.py`, `subscription_lanes.py`, `claude_cli.py`, `codex_cli.py` |
| 9da10df | re-pin (8 sha256) | `registry.json` |
Unchanged: every lane lock (no tools, `--tools ""`, empty MCP config, subscription sign-in check, ANTHROPIC_* refused,
empty work folder, kill-on-close job, timeouts, caps, mail and private routing). Nothing visual.

## Tests
- New `40_TESTS/test_v1133_lane_cancel.py` (3): a thread-bound SQLite cancel check -> both lanes answer; a cancel
  accepted while the CLI runs still ends it (`cancelled`, < 10 s of a 30 s answer); a check that raises is not a cancel.
  The CLI is a local stand-in started through the REAL `run_cli` (no network, no model).
- RED on `f29ad79` (= v1.1.32 code): 4 errors, the exact `sqlite3.ProgrammingError` (`70_LOGS/v1133_red_lane_cancel.txt`).
  GREEN 3 OK.
- Older test changed on purpose: `test_v1123.ClaudeAdapter.test_timeout_and_cancel` asserted the runner receives CJ's own
  check (the defect); it now asserts a thread-safe flag reaches the runner and CJ's check never does (annotated D147).
- 22 related modules (lanes, outbound, wrapper, brain, injection, private research): 411 tests; the only failure before
  the test change was that one.
- Real CLI proof (repo code, real `claude.exe`, thread-bound cancel check, one subscription call):
  `answer 'OK' | spawned True | 2.12 s` (`70_LOGS/v1133_real_claude_proof.txt`).
- **ONE Full suite on a clean clone of `9da10df`: Ran 2725, OK (skipped=17), EXIT CODE 0**, 2074 s (`70_LOGS/v1133_full_clean.txt`, SHA-256 `AE8F14EC...78EC`); Edge on the Quadro, 0 fallback; recorder (`v1133_suite_cpu.csv` SHA-256 `D1A614C9...BBE4`): 184 samples, peak CPU 43.7 %, worst heartbeat 15.0 s, 0 of 184 healthz missed. Live healthz 200 after.

## CONFIRMED vs UNVERIFIED
- CONFIRMED: cause, fix, tests, the real-CLI proof above.
- UNVERIFIED until install: Claude answering live chat / planner / inbox-watcher / Deep research (D147 live proof).

## Known issues and limitations
- Other BROKEN items not taken (not small-and-safe or not code): SearXNG engines (external / config), voice (needs a
  software install). The cold `#drawer=` link race (PARTLY, `HANDOFF_20261201_v1132_install.md` finding 2) is left for
  a later release (D147 scope = BROKEN items).
- The research-helper's AI caps are a rolling 24 h (`grants.py:414`): today's two scorecard runs used 60/60, so the
  D147 Deep-research proof can run only after about 10:10 EST 2026-12-02 (CJ-only cap; not changed).
