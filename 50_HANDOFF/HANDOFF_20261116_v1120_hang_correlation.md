# HANDOFF 2026-11-16 (night) — dashboard hang correlation: every hang during test activity -> STOP before Apply

Builder: Claude Code (Opus 5.5). Read-only. No code changed, nothing killed, staging folder NOT removed,
gate G NOT re-run, Apply NOT run. Rule applied: CJ 19:xx "If hangs line up with suite/D4 runs: STOP before
the Apply and report (the second D4 would likely re-trigger it)."

## State
CJ resumed the dashboard: `resume cj_cli requested` 2026-11-17 00:08:52 UTC (19:08:52 EST), `after_resume`
start pid 71392, serving 8765, beats current. Health 19:21:55 EST: v1.1.19 VERIFIED, ok 42, healthz 200,
failed_marks [], doctor "nothing wrong" (`70_LOGS/v1120_after_resume_health.txt`). CONFIRMED.

## Time bases (CONFIRMED)
- action_log `ts` is UTC. Oct 29 was EDT (UTC-4); from Nov 1 EST (UTC-5).
- TeamViewer `Connections_incoming.txt` is UTC: main-log (local) session 11-16 07:58:48-11:22:38 = incoming
  12:58:47-16:22:37; 11-15 14:12:54-18:34:44 = incoming 19:12:54-23:34:43. The session that began 15:15:26
  EST (desktop pid 15736) is not in the file yet: still open.
- Hang start = first `dashboard_hung` time minus its `beat_age_s` (beat every 15 s, so +-15 s).

## Correlation table
| Hang start (local) | UTC | Test activity at that moment | TeamViewer session active? | System log +-30 min (Kernel-Power, Power-Troubleshooter, NDIS, Tcpip, errors) |
|---|---|---|---|---|
| 2026-10-29 12:09:55 EDT (14 events, no max_restarts) | 16:09:55 | YES: targeted runs `sp02r1_red` (12:08:53), `sp02r1_probe` (12:09:07), `sp02r1_targeted` 109 tests (12:09-12:13); full suite from 12:14 | YES, a second Windows account 10:47:17-16:10:38 UTC (ended 43 s after the hang start) | none |
| 2026-11-06 12:29:14 EST (15 events, max_restarts) | 17:29:14 | YES: M1 investigation `v118_m1_load24` (browser tests with CPU busy 100%; netlog `all-1-22156.netlog.json` written 12:30:00; results 12:53) | YES, a second Windows account 11:48:01-17:49:18 UTC | none |
| 2026-11-12 08:24:47 EST (2 events) | 13:24:47 | YES: full suite `daytime_20261112_full_dfbb554` (08:07-08:33), at `test_private_access.PrivateAccess` | YES, a second Windows account 12:22:46-22:24:05 UTC | none |
| 2026-11-13 18:47:59 EST (3 events) | 23:47:59 | YES: full suite `v1120_s1_fix_full_2` (18:28-18:53), at `test_system_monitor.PersistenceAndHTTP` | NO (last session ended 21:44:53 UTC) | none at the hang (session lock/unlock 566 at 18:20 and 19:05) |
| 2026-11-16 16:46:34 EST (22 events, max_restarts 17:18:21) | 21:46:34 | YES: installer D4 (16:15-17:03), at `test_system_monitor_browser` (16:46:38); then the builder's alone re-runs 17:03-17:30 | YES, CJ session open since 15:15:26 EST | none (566 at 15:15:33 only) |

Evidence: `70_LOGS/v1120_dashboard_actionlog.txt` (Nov 16), live action_log (read-only, mode=ro) for the
other dates, `70_LOGS/v1120_hang_correlation_raw.txt` (TeamViewer list + System events), 70_LOGS run-log
mtimes and "Ran N tests in S" lines, `C:\Jarvis\scratch\u4-*`.

## Reading
- **Test activity: 5 of 5** hangs (CONFIRMED by timestamps). TeamViewer: 4 of 5 (Nov 13 had none), so
  TeamViewer alone does not explain it. No sleep, power or network event at any hang.
- Base rate: about 150 full-suite/D4 runs since Oct 27 and only 3 hangs during full runs, so a run does not
  always cause a hang. Most hangs came from tests that serve the dashboard UI or exercise loopback HTTP
  servers (private_access, system_monitor, browser tests, a CPU-saturating browser load test). HYPOTHESIS:
  heavy test load (Edge + many loopback servers) starves or stalls the live dashboard's loopback self-check
  past the 90 s STALE_S; once hung, restarts during continued load keep failing. Not proven.
- Ruled out (code read): port sharing with the live dashboard (GuiServer `allow_reuse_address=False` +
  `SO_EXCLUSIVEADDRUSE`, server.py:169, 223-225); the test's monitor path uses FakeVolumes and DB-only
  `control.overview`.
- Consequence for the second Apply: D4 runs the full 2210-test suite beside live Jarvis. That is the same
  condition as Nov 12, 13 and 16. A repeat would fail D4 again (the brief then forbids a third Apply) and
  may again put the live dashboard into max_restarts.

## What was NOT done
Gate G re-run, reparse check, staging removal, STEP10, Apply, Part D. D115-A1's one Apply is unused.

## Options for CJ (builder recommendation first)
1. **Recommended:** a Codex/builder investigation of the dashboard hang under suite load (live dashboard hang
   is a production defect: it has emailed alerts on 5 days). Possible fixes are code (e.g. self-check
   tolerance, or the installer pausing the live dashboard during D4) -> fix round, new audit, new tag
   v1.1.21 (v1.1.20 never moves).
2. Run the one Apply anyway, accepting the risk above, with live healthz polled every 30 s during D4.
