# HANDOFF 2026-12-03 — v1.1.37 (D154) BUILT, AUDITED READY, TAGGED — INSTALL STOPPED at D4 (page-speed limit); v1.1.36 live and healthy

Builder: Claude Code (Opus 5.5), unattended under **D154**. Build: `HANDOFF_20261203_v1137_build.md`. Labels:
CONFIRMED (ran and saw) / UNVERIFIED / HYPOTHESIS. Times EST unless marked UTC. No password / hash / token / key column
was selected.

## What happened
- Build, review fixes and Full suite run 2 (`1f9c53a`): `Ran 2944, OK (skipped=17)`, GPU. CONFIRMED.
- Fresh Codex audit r1 **READY** at `ccca774` (2 LOW). Codex's commit `92e9ea7` fast-forwarded unchanged, pushed. CONFIRMED.
- Install steps 3-10a all passed (CONFIRMED; logs in 70_LOGS):

| Step | Result | Evidence |
|---|---|---|
| 3 closing commit | `78c1806` docs only (`v1137_make_docs.py ccca774`: db.py = migration 50 + GRANT_TOOLS only; 30_SCRIPTS equal; rollback target v1.1.36 / `28ceec4` / manifest `CCFCA952...9B61`; restore 50 -> 49) | git, `v1137/v1137_playbook_edit_review.txt` |
| 4-5 tag | `v1.1.37` object `8950dd0` on `78c1806`; audit_facts READY at `ccca774`; qualified locally before push; pushed; remote-check exit 0; `Tests: 2944` | `v1137_tag.txt` |
| 6 identity | manifest `07E530C5...000C`, 582 files, registry `86FA7060...A7AD`, 0 reparse, 0 pyc; STEP10 / AUTO `$pin` -> `78c1806` (`14faf60`) | `v1137_identity.txt` |
| 7 / 8a | preflight clone + check exit 0; clear + scan exit 0; dry run exit 0, `v1.1.37 qualifies (Tests: 2944)`, current v1.1.36 | `v1137_step7_8a.txt`, `v1137_dry_run.txt` |
| 8b | current v1.1.36 VERIFIED, manifest = target, schema ok 49, healthz 200, 0 pyc; Quadro, gpt-oss:20b 100% GPU; fingerprint `a897e410...` unchanged; route facts = after v1.1.36; private access off / 8766 | `v1137_step8b_*.txt`, `v1137_state_before.txt`, `v1137_route_facts_before.txt` |
| 8c | `jarvis-backup-20261203-175125.jvbk` (6,779,208 bytes, SHA-256 `08359EC0...A0F4`) **RESTORE TEST PASSED** (600 hashes, ok 49, unchanged); self-test 7/7 | `v1137_backup_*.txt` |
| 8d / 9 / 10a | doctor nothing wrong; request + P-10 + P-11 filled (0 placeholders); mutation gates 0 assignments at the tag; **FINAL CHECK PASSED** | `v1137_step8d_doctor.txt`, `v1137_step10a.txt` |
| **10b** | ONE Apply (17:53): **DEPLOY FAILED (D4 tests)**: `Ran 2944, FAILED (failures=2, skipped=18)`. **INSTALLED / STARTED / HEALTHY: NO** — nothing was switched; v1.1.36 stayed current and running. healthz 0 of 247 missed during D4 | `v1137_apply.txt`, `v1137_d4_release_tests.txt`, `v1137_d4_healthz_poll.txt`, `v1137_d4_cpu.csv` |

## The two D4 failures (CONFIRMED) and the cause
Both are `test_v1132_page_speed_browser` "fully loaded" medians over the 2000 ms limit (cold): `drawer:agents` 2113.7 ms
(runs 2198.8 / 2038.1 / 2113.7) and `agent:spam-filter` 2011.3 ms (1988.2 / 2011.3 / 2079.3). Every other test passed.

**Not caused by v1.1.37 (CONFIRMED by A/B):** right after the stop, the same test ran alternately on the v1.1.36 tag and
the v1.1.37 tag on this PC (`70_LOGS/v1137/v1137_ab_speed.txt`): v1.1.36 cold mean 1461 / 1356 ms and it FAILED the limit
once; v1.1.37 1389 / 1346 ms, passed twice. At midday the same test on v1.1.36 averaged about 650 ms (`v1136_full_clean.txt`,
`v1136_d4_release_tests.txt`). The page's request count is unchanged (27-34 per page); `mcp.js` loads nothing until its
Settings fold is opened.
**Why the PC is slower now: HYPOTHESIS** (not proven): the GPU's memory is nearly full (14,211 of 15,360 MiB; gpt-oss:20b
loaded with a 24 h keep-alive), which may slow Edge's GPU compositing; or other load on the PC this afternoon (Defender
scans showed in the recorder). Test that would settle it: run `test_v1132_page_speed_browser` on the v1.1.36 tag once
with the model loaded and once after it unloads (CJ's choice; the builder does not unload models).

## State now (CONFIRMED 19:0x EST)
- Live: v1.1.36, healthz 200, doctor "nothing wrong". Schema 49. Nothing installed, no setting or grant changed.
- Left on C: by the failed deploy: `C:\Jarvis\releases\.staging-v1.1.37` and the scratch `C:\Jarvis\scratch\u4-v1.1.37-20261203-175412`
  (as v1.1.23's were; removing them is CJ's call, D115-A1 precedent). Not touched.
- Tag `v1.1.37` exists (pushed) and stays (tags are never moved or deleted).
- The marker `70_LOGS/v1137_apply.started` exists, so the apply wrapper refuses to run again.
- v1.1.38 (F2 memory) NOT started: D154 gates it on v1.1.37 ACCEPTED.

## Why the builder stopped (D154 stop rules)
The install did not happen, and continuing needs things only CJ may approve: a second `-Apply` of the same tag (the
runbook says "never run -Apply a second time") and removing `.staging-v1.1.37` from C:\Jarvis. Changing the page-speed
limit would be editing a release gate (hard line). So: clean stop, nothing half-done.

## Options for CJ
1. **(Recommended) Retry the same v1.1.37 once.** Approve: (a) removing ONLY `C:\Jarvis\releases\.staging-v1.1.37` after a
   reparse-point check (as D115-A1); (b) ONE more STEP10 `-Apply` of tag v1.1.37 (new marker), run when the PC is quiet;
   (c) optionally, the builder first re-runs the page-speed test on v1.1.36 and only applies if it is back near its
   midday times. Then the D1 live proof, ACCEPTED, and v1.1.38 continues unattended.
2. Same as 1 but CJ first frees GPU memory himself (e.g. lets the model unload) to test the hypothesis.
3. Leave v1.1.37 uninstalled for now.

## Next prompt (for option 1)
"D155: under D154's terms, approve once: remove only C:\Jarvis\releases\.staging-v1.1.37 after a reparse-point check,
then (if a v1.1.36 page-speed re-check is back under the limit) ONE more STEP10 -Apply of tag v1.1.37, then D1 live proof
and ACCEPTED, then continue v1.1.38 (F2 memory) unattended as D154."

## Files touched in this phase
10_DOCS/*v1137* (release docs), 70_LOGS v1137_* and 70_LOGS/v1137/*, RESUME.md, 10_DOCS/RELEASES.md, this handoff.
