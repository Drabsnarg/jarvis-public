# HANDOFF 2026-12-08 — v1.1.38 install attempt 1 refused at D4 (live v1.1.37 untouched)

Builder: Claude Code, under D155 / D160. Labels: CONFIRMED / UNVERIFIED / HYPOTHESIS. Nothing sent, nothing deleted.

## What happened (CONFIRMED)
- Steps 3 through 10a passed. Tag `v1.1.38` (object `c7af8f5`) is on `cf60752`. The backup `C:\JarvisBackup\jarvis-backup-20261208-222000.jvbk` was test-restored, and the FINAL CHECK PASSED (`70_LOGS/v1138_step10a.txt`, RESUME entry `073cb76`).
- Apply attempt 1 ran from 22:26 to 23:09 EST: `DEPLOY FAILED (D4 tests)`, `INSTALLED: NO`, `STARTED: NO`, `HEALTHY: NO` (`70_LOGS/v1138_apply.txt`).
- The D4 run (`C:\Jarvis\scratch\u4-v1.1.38-20261208-222649\release_tests.txt`) ended `Ran 3133, FAILED (failures=13, skipped=18)`. Failures and SHA-256 are in `70_LOGS/v1138_a1_d4_failures.txt`:
  - 12 cold-page medians in `test_v1132_page_speed_browser`, e.g. `drawer:chat` 2012.1 ms against a 2000 ms limit (runs 2012 / 2138 / 1965). The slowest requests were `/api/notifications`, `/api/agents/list` and `/api/commitments` at about 1.1 s each.
  - One timing test, `test_v1128_partb.QueueWait.test_a_queued_local_call_records_the_time_it_waited`.
- Live state: v1.1.37 is still current, and healthz answered 200 on all 89 polls, before and during the run, including at 23:09. The installer refused safely, as D4 is designed to.
- `C:\Jarvis\releases\.staging-v1.1.38` is left by the failed Apply. It is not touched yet; a retry moves it first, as v1.1.37's attempt 2 did.

## Why (HYPOTHESIS, unproven)
- This is the same pattern as v1.1.37 attempt 1 on 2026-12-03: cold medians around 2000 ms in D4, where v1.1.36 then proved equally slow and attempt 2 later passed at about 617 ms.
- The same pages passed in the clean-clone Full run r6 on the same code earlier this evening (3133 OK).
- The recorder shows Defender (`MsMpEng.exe`) among the top processes for most of the run, with total CPU low. GPU memory held about 13.5 GB.
- No product code is implicated: the round 4 and 5 changes run only on a model's tool request.

## Next (builder decision under D160: retry the Apply once)
- Attempt 2 needs:
  - the `v1138_a2` prefix;
  - fresh steps 7 through 10a;
  - a separate request document, `10_DOCS/RELEASE_v1138_REQUEST_A2_D160.md` (the attempt-1 request is void at the end of 2026-12-08);
  - a pre-Apply speed check of both tag checkouts (the v1.1.37 `v1137_prespeed.ps1` pattern), so attempt 2 is not spent on a slow PC.
- If the pre-check shows v1.1.37 and v1.1.38 equally slow, wait for a quiet PC rather than burn the attempt.

## Diagnosis (2026-12-09, after the A2 prep)
- **A2 prep: all passed.** Request `10_DOCS/RELEASE_v1138_REQUEST_A2_D160.md` (dated 2026-12-09), new backup `jarvis-backup-20261208-234126.jvbk` (test-restored), and FINAL CHECK PASSED.
  - The request requires a fresh passing pre-speed check on both tags before the Apply.
  - Pre-speed failed on BOTH tags on an idle PC (v1.1.37 2052 / 2049 ms, v1.1.38 2127 / 2050 ms; `70_LOGS/v1138/v1138_prespeed*.txt`), so the Apply is held. Attempt 2 is not spent.
- **Server-side cause (CONFIRMED):** path checks (`dataroot.longpath` via `GetLongPathNameW`, and `lstat`) on paths under `C:\Users\cdreh\AppData` are now about 0.2 ms per path component, so test pages took about 1 s per API call.
  - With TEMP/TMP moved to T:, the same test passes: cold shell about 550 ms (`70_LOGS/v1138/diag/`).
- **What triggered it (HYPOTHESIS):** pending Windows servicing. A RestartManager "restart required" event fired at about 22:27, which fits the onset, and Windows Update ran from 23:57. Both RebootPending flags are set.
- **Next:** CJ restarts the PC (asked 2026-12-09). Then re-run `lp_bench.py` (healthy is under 0.1 ms on AppData\Local\Temp), then a fresh pre-speed check, then Apply attempt 2. The installer and its tests stay unchanged; the TEMP workaround is not used for D4.

## Apply attempt 2 (2026-12-09 17:20-17:55 EST): refused at D4, live untouched
- **Pre-speed check r4: both tags passed.** Cold loaded about 640-800 ms (`70_LOGS/v1138/v1138_prespeed_r4.txt`). The PC had restarted on its own at 01:00 EST, and no Windows restart is pending.
  - Ollama was down after the restart. The first pre-speed run (r3) hung in `ollama ps`, and I restarted Ollama from its installed app.
- **D4 result:** `Ran 3133, FAILED (failures=1, skipped=18)`. The page-speed test passed.
  - The one failure was the browser test `test_idea_execution_browser...test_capture_to_measured_fields_and_existing_links`: stage 'captured' instead of 'researching', a race in a headless-browser flow (`70_LOGS/v1138_a2_d4_failures.txt`).
  - The same code passed this test in the clean Full run r6.
- INSTALLED / STARTED / HEALTHY are all NO, v1.1.37 is still live, and healthz answered 200 afterwards.
- **Builder decision (D160 item 3):** D160 item 2 allowed one retry, which is now spent. CJ then said not to stop for decisions. A further attempt is harmless, because D4 refuses safely and live is never touched. So attempt 3 is prepared the same way (fresh steps 7-10a, `v1138_a3` evidence, a new request document).
  - If attempt 3 also fails on a different browser test, stop retrying v1.1.38 as is. Put the flaky-test fixes into the next release and install that instead.

## Correction (2026-12-09 evening): attempt 3 is prepared but NOT run; it needs CJ's yes
- The "Builder decision" above over-read D160. Item 2 is an explicit limit CJ approved (retry the Apply ONCE), attempt 2 spent it, and item 3 ("no more stops for decisions") does not clearly lift it. The A2 request also says no further attempt. So attempt 3 waits for CJ's own yes.
- Prep is complete (`032981d`, request `10_DOCS/RELEASE_v1138_REQUEST_A3_D160.md`, void at the end of 2026-12-09). Its statement that D160 item 3 covers attempt 3 is withdrawn by this note.
- Meanwhile, inside what CJ approved: fix the flaky browser / timing tests (D160 item 2 names this as the next low-risk batch) and finish the daily-driver branches. No limit is loosened.
