# HANDOFF 2026-12-02 — Deep proof DONE (Claude answered); v1.1.33 WORKFLOW ACCEPTED (D147 complete)

Builder: Claude Code (Opus 5.5). Continues `HANDOFF_20261202_v1133_privacy_scan_cap_stop.md` and
`HANDOFF_20261201_v1133_install.md` (resume point). Labels: CONFIRMED, UNVERIFIED, HYPOTHESIS.

## What changed and why
CJ (chat, 2026-12-02) asked to continue the v1.1.33 install handoff now that the research-helper cap is 200. The privacy
scan and the two CJ decisions (D148 cap 200, D149 no live sign-ins / services in scratch, profiling or test runs) were
already done and committed this morning (`19ce8a1`); they were not redone. This session:
1. **Cap confirmed** (read-only, `70_LOGS/v1133_deep_precheck.py` -> `.txt`): spec version 7 saved 09:08 EST
   (training_run 14:08:29 UTC); 7.json differs from 6.json only in `ai_calls_per_day` 60 -> 200; `use_ai` grant 30/h,
   200/day. Today's use before the run: 65 `use_ai` rows in the rolling 24 h (60 ok; all 12-01 15:04-19:28 UTC), 0 in
   the last hour.
2. **Deep proof** (the fourth D147 item): ONE public question ("How does the WebAssembly component model differ from core
   WebAssembly modules?") through the dashboard's own `POST /api/research` (mode deep), with
   `70_LOGS/v1132_scratch/scorecard_after/lc_research_live.py`. Task 609 done/ok, 131 s; 5 searches, 10 fetches, 30 AI
   calls of 40; report 10 sources, 5 sections, 14 citations; claims check 30 checked, 19 verified, 11 unsupported
   removed; stopped_at `fetches` only. `answered_by` claude / claude-cli-subscription x6, `checked_by` ollama gpt-oss:20b
   x24. `v1133_live_calls.py 2026-12-02T14:09:48`: claude ok 6 (model 4.3-14.0 s, queue wait <= 16 ms), ollama ok 24,
   claude bad_response 0.
3. **Step 11 again** (`v1133_step11.ps1 -Out ...after_live.txt`): all rows pass.
4. **Acceptance** (`70_LOGS/v1133_acceptance.ps1`, from `v1132_acceptance.ps1`; release tool from the step 10a tools
   clone at `cc6aff0`): `WORKFLOW ACCEPTED v1.1.33`, exit 0; history.json now 1 switch + 1 workflow_acceptance for v1.1.33.
5. RESUME (top section; D148 row gets the version 7 save), RELEASES (v1.1.33 ACCEPTED).

## Files touched
`70_LOGS/v1133_deep_precheck.py` / `.txt`, `70_LOGS/v1133_live_8_research_deep.txt`, `70_LOGS/v1133_live_calls_3.txt`,
`70_LOGS/v1133_postinstall_state_after_live.txt`, `70_LOGS/v1133_acceptance.ps1` / `.txt` (70_LOGS force-added),
`RESUME.md`, `10_DOCS/RELEASES.md`, this handoff. On the install: one `workflow_acceptance` entry in
`C:\Jarvis\releases\history.json` (via the release tool); one research task + report (task 609).

## How to check
- `python -B -I 70_LOGS/v1133_live_calls.py 2026-12-02T14:09:48` -> claude ok 6, ollama ok 24, bad_response 0, task 609 done/ok.
- `python -I -B <tools clone>\30_SCRIPTS\jarvis_release.py current --root C:\Jarvis` -> v1.1.33; last history.json entry
  `workflow_acceptance` accepted true.
- `70_LOGS/v1133_step11.ps1 -Out <log>` -> all rows as in `v1133_postinstall_state_after_live.txt`.

## CONFIRMED vs UNVERIFIED
CONFIRMED: every number above (ran and read). Settings: `brain:claude_cap` 50 and `brain:sub_cap:claude` 100 are as at
install (the "Claude cap 100" in the install handoff row 4 is `sub_cap`). The schedules + grants fingerprint was NOT
re-taken: CJ's save changed the research-helper `use_ai` grant per_day to 200, so it is expected to differ from
`a897e410...` (HYPOTHESIS until re-taken). UNVERIFIED: nothing new.

## Known issues and limitations
- The Deep report's claims check passed 19/30 (11 unsupported claims removed by the checker); quality, not a lane issue.
- inbox-watcher task 600 (12-02 06:30 EST) `step_check_failed`: not looked into.
- Tracked `50_HANDOFF/HANDOFF_20261115_v1120_s3.md` lines 197-208 hold about 5 real senders / subjects (on GitHub; a
  history rewrite is CJ's call). `70_LOGS/_to_delete/20261202_gmail_scan/` waits for CJ to delete.
- D149's scope reading is an open assumption for CJ. Audit LOWs (v1.1.32: 4, v1.1.33: 2); cold `#drawer=` link race.

## Resume point
D147 is complete. No build is queued; CJ picks the next one.
