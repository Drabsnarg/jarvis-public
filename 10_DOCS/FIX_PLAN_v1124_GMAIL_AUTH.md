# Fix plan — v1.1.24 acceptance blocked by Gmail authorization (live checks 5 and 6)

Written 2026-11-21 by Claude Code (builder) under D125. Labels: CONFIRMED (run and seen), UNVERIFIED, HYPOTHESIS.
v1.1.24 is installed and healthy; this plan is about acceptance only. No rollback (D125: only for an unhealthy
install or a failed step 11; both are fine). No second Apply.

## What failed

| Check | Result | Evidence | Label |
|---|---|---|---|
| 5 spam sweep on schedule (label-only, journal, report from journal) | Every run since 2026-11-18 ends `failed / tool_error` at step 1 `gmail search`: "Google authorization could not be completed (HTTPError)". No Gmail change is made. Same on v1.1.24 (task 79, manual run 00:36) | `70_LOGS/v1124_live_5_failsteps.txt`, `v1124_live_5_manual.txt` | CONFIRMED |
| 6 inbox-watcher posts notices | Every run since 2026-11-19 ends `failed / step_check_failed`, same Gmail error at step 1; no notice. Same on v1.1.24 (task 80) | same | CONFIRMED |
| Started before the install | Last good spam-filter run 2026-11-18 19:02 UTC (task 23); last good inbox-watcher run 2026-11-18 21:13 EST (task 37); 26 + 20 failed runs, all on v1.1.22 before tonight | `v1124_live_5_failsteps.txt` | CONFIRMED |
| No scheduled run 23:30 and 00:30 | By design: default quiet hours 23:00-05:30 America/New_York (`availability.py:47`), both agents `quiet: null`; next scheduled runs 05:30 | `v1124_live_5_schedstate.txt` | CONFIRMED |
| Cause of the HTTPError | The stored Google refresh token no longer works (expired or revoked; for an OAuth app in "testing" status Google expires refresh tokens after 7 days, and Gmail was connected about 2026-11-11 to 11-14) | — | HYPOTHESIS |

## Gaps this exposed (for a later release; CJ decides scope)

1. **Silent failure.** 46 failed scheduled runs over two days raised no notice to CJ (`new notifications: 0`). A Gmail
   authorization failure should raise one deduplicated notice ("Reconnect Gmail") and pause the Gmail agents.
2. **Wrong state shown.** `/api/gmail` still reports the account `status: connected`; the settings card has an
   `expired: "Reconnect your account"` state (`settings.js:29`) that the token-refresh failure never sets.
3. **Model manager keep-alive (LOW).** `local_models.test`/`switch` load the model with `keep_alive="30m"`
   (`local_models.py:215,270`); a later chat on the same loaded model keeps that 30 min until the model reloads
   (observed 0.50 h, then 24.00 h after a reload; Ollama behaviour HYPOTHESIS). Use the host setting there too.

## Steps

1. **CJ (one action):** Jarvis dashboard -> Settings -> Accounts & Connectors -> Gmail card -> **Reconnect**, and finish
   Google authorization in the browser that opens. Send back "reconnected" (or the message the card shows).
2. **Builder, after step 1:** one manual spam-filter and inbox-watcher run (`70_LOGS/v1124_live/lc_task.py`), then the
   next scheduled runs after 05:30 (`lc_sched.py`): spam sweep label-only (archive OFF), journal written, report from
   the journal; inbox-watcher posts notices; health after each. All pass -> record ACCEPTED for v1.1.24 with
   `jarvis_release.py acceptance --root C:\Jarvis --tag v1.1.24 --record "ACCEPTED: ..."` (D125). Schedules unchanged.
3. If Reconnect does not fix it: read the HTTP status of the token refresh (category only) and plan a v1.1.25 fix;
   acceptance stays pending.
