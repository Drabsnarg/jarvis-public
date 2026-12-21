# HANDOFF 2026-12-07 — v1.1.37 (R1 MCP client) INSTALLED and WORKFLOW ACCEPTED (D155, Apply attempt 2)

Builder: Claude Code (Opus 5.5), unattended under **D155** (D154 terms carried). Build: `HANDOFF_20261203_v1137_build.md`;
attempt 1 stop: `HANDOFF_20261203_v1137_install_stop.md`. Request for this attempt: `10_DOCS/RELEASE_v1137_REQUEST_A2_D155.md`.
Labels: CONFIRMED / UNVERIFIED / HYPOTHESIS. No password / hash / token / key column selected. Nothing sent.

## What changed and why
No code change since the 2026-12-03 tag (`v1.1.37` object `8950dd0` on `78c1806`, unchanged). D155 item 1 finished the
install that stopped at D4 on 2026-12-03 (two page-speed medians 2113.7 / 2011.3 ms; the A/B then showed v1.1.36 equally slow).

## Steps and evidence (all CONFIRMED)
| Step | Result | Evidence (70_LOGS) |
|---|---|---|
| Staging moved (never deleted) | 0 reparse points; `.staging-v1.1.37` -> `releases\_to_delete\.staging-v1.1.37-moved-20261207-100938`; 10,287 files, same list SHA-256 before / after | `v1137_move_staging.txt` |
| Pre-Apply speed check | v1.1.36 / v1.1.37 tag checkouts: cold loaded mean 606 / 603 ms, worst page median 669 / 641 ms, OK / OK (12-03 evening 1356-1461 ms). GPU 14.3 / 15.4 GB used with gpt-oss:20b loaded both times, CPU 1-6 % | `v1137/v1137_prespeed.txt` |
| 7 / 8a | tools clone `jx-recovery-tools-df4ca923d638` at `78c1806`, check exit 0; clear + scan exit 0; dry run exit 0, qualifies (Tests 2944), current v1.1.36 | `v1137_a2_prep.txt`, `v1137_a2_dry_run.txt` |
| 8b / 8d | current v1.1.36 VERIFIED, previous v1.1.35, manifest CCFCA952...9B61, schema ok 49, 0 pyc, healthz 200; doctor nothing wrong; state + route facts before | `v1137_a2_prep.txt`, `v1137_a2_state_before.txt`, `v1137_a2_route_facts_before.txt` |
| 8c | self-test 7/7; backup `jarvis-backup-20261207-101511.jvbk` (8,317,816 bytes, SHA-256 FF260642...1338) **RESTORE TEST PASSED** (768 hashes, ok 49, unchanged) | `v1137_a2_backup_*.txt` |
| 9 / 10a | request A2 filled; **FINAL CHECK PASSED** | `10_DOCS/RELEASE_v1137_REQUEST_A2_D155.md`, `v1137_a2_step10a.txt` |
| 10b ONE Apply (attempt 2, 10:17-10:52) | `DEPLOYED v1.1.37 (previous: v1.1.36; database: BACKED UP ...\jarvis_20261207-101805_pre-v1.1.37.db)`, INSTALLED / STARTED / HEALTHY **YES**, exit 4 (acceptance pending). **D4 `Ran 2944`, `OK (skipped=18)`**, Edge ANGLE D3D11 on the Quadro; page speed cold mean 617 ms, worst median 678 ms. healthz **72/72 = 200** | `v1137_a2_apply.txt`, `v1137_a2_d4_release_tests.txt`, `v1137_a2_d4_healthz_poll.txt`, `v1137_a2_d4_cpu.csv` |
| 11 | current v1.1.37 / previous v1.1.36 VERIFIED; manifest 07E530C5...000C and registry 86FA7060...A7AD = step 6; 1 matched backup ok 49 + manager.zip; live ok 50; 8c backup unchanged; 1 switch entry; 0 gate assignments; 0 pyc; 20_SRC 273/273 (0 extra / missing / changed); healthz 200; P03 exit 0; doctor nothing wrong. Again after the live checks: same | `v1137_a2_postinstall_state.txt`, `v1137_a2_postlive_state.txt` |

## Live checks (runbook 11b) — all pass (CONFIRMED)
| # | Check | Result |
|---|---|---|
| 1-3 | version, healthz, doctor | v1.1.37; 200; nothing wrong |
| 4 | settings unchanged | route facts before = after (claude_first, Claude cap 100, Codex 0); fingerprint `a897e410...` same; spam switch ON (CJ's); failed tasks 130 -> 130 |
| 5 | unregistered server on the live engine | `mcp_unknown_server`, 0 connections / processes; one refusal journal row (agent `live-check`) |
| 6 | real server, INSTALLED code, scratch data root, network blocked | `jarvis_engine from: C:\Jarvis\current\20_SRC`; local-context MCP 10 tools; ONE granted read call `jarvis_health` ok (`mcp:stdio`), result tainted (create_task refused); ungranted `mcp_not_granted`; unregistered `mcp_unknown_server`; mcp-searxng list only (4 tools) |
| 7 | MCP page | `/mcp.js` 200 (no innerHTML), index has the fold + script, `/api/mcp` 200: 0 servers / tools / grants / calls |
| 8-9 | grants / schema | 0 `mcp` grants; schema 50; mcp_server / mcp_tool 0 rows |
| 10 | sends / failures / tree | auto_send rows since the install 0; failed 130; tree re-verify VERIFIED, 0 pyc |
**WORKFLOW ACCEPTED v1.1.37** recorded with `jarvis_release.py acceptance` (history.json 2026-12-07 15:56:37 UTC) (`v1137_a2_acceptance.txt`).

## Deviation noted
The first run of check 6 imported the repo's `20_SRC` (the check script inserts `40_TESTS` after the code root, and
`engine_support` puts the repo first). The repo's 20_SRC equals the tag (STEP10's diff check), but the run was redone on the
installed code with `70_LOGS/d155/run_realserver_installed.py` (imports engine_support first; the check script unchanged). The
log holds the redo only.

## UNVERIFIED / HYPOTHESIS
- Why the PC was slow on 2026-12-03 evening: HYPOTHESIS only. The GPU-memory idea is weakened: today the same model was loaded and
  GPU memory as full, yet pages loaded in about 600 ms. Other load that evening (Defender scans seen in the recorder) is untested.
- The MCP page in a real browser by CJ (served and source-checked only). A real agent MCP call on the live engine (no grant exists; CJ's).

## Known issues
Audit r1 LOWs and the build limitations stand (logged, not fixed). Left on C: for CJ: `releases\_to_delete\.staging-v1.1.37-moved-*`,
`scratch\u4-v1.1.37-20261203-175412`, `scratch\u4-v1.1.37-20261207-101805` (installer scratch; not touched).
