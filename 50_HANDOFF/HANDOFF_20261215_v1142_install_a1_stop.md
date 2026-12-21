# v1.1.42 Apply attempt 1 refused at D4 (launch environment); attempt 2 under D160 / D174

**What happened (CONFIRMED).** Runbook step 12, `70_LOGS\v1142_apply.ps1 -Attempt 1`, 2026-12-15 16:20-16:56 EST. The installer's own test
gate (D4) ran the release's suite: `Ran 3778 tests`, `FAILED (failures=1, skipped=19)`, the one failure
`test_brain.Routing.test_claudes_runtime_cap` (`(False, 'refused_cap') != (True, 'refused_cap')`), with the log line
`claude attempt 1 failed: key_present_blocked` (`C:\Jarvis\scratch\u4-v1.1.42-20261215-162054\release_tests.txt`).
Result: `DEPLOY FAILED (D4 tests)`, `INSTALLED: NO`, `STARTED: NO`, `HEALTHY: NO` (`70_LOGS/v1142_apply_console.txt`).

**Cause (CONFIRMED).** The Apply was launched from a builder shell that still had `ANTHROPIC_BASE_URL` set (the Claude desktop session
sets it; removing it in an earlier tool call does not carry over). `claude_cli.BLOCKED_ENV` (`20_SRC/jarvis_engine/claude_cli.py:36`)
correctly refuses the Claude lane when that variable is present, so the test's first call failed. The same test passes with the variable
removed (`python -B -m unittest test_brain`: 18 OK), and the clean Full run at 2993415, launched with it removed, was OK (3778, skipped 19).
Not a defect in the release. The same thing caused one of the two failures in the first v1.1.42 Full run.

**Live (CONFIRMED after the refusal).** `C:\Jarvis\current\RELEASE.json` tag v1.1.41, `/healthz` 200; no `jarvis_*_pre-v1.1.42.db`
was made (the deploy stopped before its database backup). Nothing was switched.

**Retry decision (D174, builder, under D160 item 3).** One retry, attempt 2, with the variable removed in the same command as the Apply.
The gate is unchanged (same tag, same suite, same D4). Precedent: v1.1.38 retried a non-speed D4 refusal (browser race) under D160 item 2/3.
D155's speed-rule retry clause does not apply and is not used. A second failure for any reason stops v1.1.42.
Before attempt 2: `.staging-v1.1.42` MOVED (never deleted) to `C:\Jarvis\releases\_to_delete\.staging-v1.1.42-moved-20261215-165953`
(0 reparse points, 3837 files, same list SHA-256; `70_LOGS/v1142_a2_move_staging.txt`); prep attempt 2 exit 0 (v1.1.41 VERIFIED, manifest
`A6967DB0...6869`, schema ok 52; `70_LOGS/v1142_a2_prep.txt`); backup `jarvis-backup-20261215-170034.jvbk` (12120328 bytes, SHA-256
`A91891D5...A0F4`) RESTORE TEST PASSED (`70_LOGS/v1142_a2_backup.txt`); STEP10 FINAL CHECK PASSED (`70_LOGS/v1142_a2_step10.txt`).

**Follow-up (backlog).** `test_claudes_runtime_cap` (and any Claude-lane test) depends on the ambient environment; the test should clear
`BLOCKED_ENV` names for its own engine so a builder shell cannot fail it.
