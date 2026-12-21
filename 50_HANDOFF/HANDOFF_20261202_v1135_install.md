# HANDOFF 2026-12-02 (night) — v1.1.35 INSTALLED (D152): audit r2 READY, live proof passes: WORKFLOW ACCEPTED

Builder: Claude Code (Opus 5.5), unattended under **D152**. Build: `HANDOFF_20261202_v1135_build.md` (Phase A, items 1-4,
review fixes, fix round 1). Labels: CONFIRMED (ran and saw) / UNVERIFIED / HYPOTHESIS. Times EST unless marked UTC.

## What changed and why
v1.1.35 = v1.1.34 + D152: research sub-agent (`research-helper.sub-1`), route-reason codes (migration 48) with the
task-627 public-web-text fix, unchecked claims shown, Brave dropped. Audit: r1 **NOT READY** at `e1ffd56` (one HIGH:
`public_web` accepted from any wrapper caller), fixed test-first in `06723f7` (provenance-bound one-call token, only from
`cited_research.ask`), fresh r2 **READY** at `4c91e4a` (3 LOW). Codex commits `34a910e`, `3406c61` pushed unchanged.

## Install (Phase D exactly as D150 / D152; every step CONFIRMED, logs in 70_LOGS)
| Step | Result | Evidence |
|---|---|---|
| 3 closing commit | `33a6192` docs only (`v1135_make_docs.py`: 20_SRC pin only, 30_SCRIPTS equal, db.py = migration 48 only; rollback target v1.1.34 / `c0024c9` / manifest `A45B3406...BFE5`; data-restoring rollback 48 -> 47; prose `v1135_playbook_edit.py`) | git |
| 4-5 tag | `v1.1.35` object `70e7215` on `33a6192`; audit_facts READY at `4c91e4a`; local qualify before push; remote-check exit 0; `Tests: 2822`; message written by hand (no rename slip) | `v1135_tag.txt` |
| 6 identity | manifest `8E201FF5...7536`, 574 files, registry `A72BD5D0...7C52`, 0 reparse, 0 pyc | `v1135_identity.txt` |
| re-pin | STEP10 / AUTO `$pin` -> `33a6192` in `7561738` (`8f15c9f`'s message named it but its sed missed; recorded in `7561738`) | git |
| 7 / 8a | preflight clone + check exit 0; clear + scan exit 0; dry run exit 0: `v1.1.35 qualifies (Tests: 2822)`, current v1.1.34 | `v1135_step7_8a.txt`, `v1135_dry_run.txt` |
| 8b | current v1.1.34 / `c0024c9` VERIFIED, manifest `A45B3406`, schema ok 47, healthz 200, 0 pyc; GPU Quadro, gpt-oss:20b 100% GPU; fingerprint `a897e410...`; route facts recorded | `v1135_step8b_reads.txt`, `..._gpu.txt`, `v1135_state_before.txt`, `v1135_route_facts_before.txt` |
| 8c | `jarvis-backup-20261202-224316.jvbk` (6,385,768 bytes) **RESTORE TEST PASSED** (561 hashes, ok 47); self-test 7/7 | `v1135_backup_*.txt` |
| 8d / 9 / 10a | doctor nothing wrong; request + P-10 + P-11 filled (0 placeholders), approved under D152; **FINAL CHECK PASSED** | `v1135_step8d_doctor.txt`, `v1135_fill_step9_run.txt`, `v1135_step10a.txt` |
| 10b | ONE Apply, switch 04:20:19 UTC: **DEPLOYED v1.1.35** (previous v1.1.34; DB backed up `jarvis_20261202-224645_pre-v1.1.35.db`); **D4 Ran 2822, OK (skipped=18)** on the shipped code; INSTALLED / STARTED / HEALTHY YES; exit 4 = acceptance pending; **healthz 72/72 = 200**, worst beat 15.1 s | `v1135_apply.txt`, `v1135_d4_release_tests.txt`, `v1135_d4_healthz_poll.txt`, `v1135_d4_cpu.csv` |
| 11 | all rows pass: current v1.1.35, previous v1.1.34 VERIFIED, manifest / registry = step 6, 1 matched backup ok 47 + manager.zip, **live schema ok 48**, 8c backup unchanged, 1 switch entry, 0 mutation-gate assignments, 0 pyc, 269/269, failed_marks [], doctor nothing wrong; again after the live checks | `v1135_postinstall_state.txt`, `..._after_live.txt` |

## Step 11b: live checks (D152, public questions only, nothing sent)
| # | Check | Result | Label |
|---|---|---|---|
| 1-3 | version, healthz, doctor | v1.1.35; 200; nothing wrong | CONFIRMED |
| 4 | settings unchanged | route facts identical before / after; fingerprint `a897e410...` unchanged; spam-move switch ON (CJ's); send cards 2 (expired, sent) | CONFIRMED |
| 5 | cancel reaches the child | task 653 (public Deep): cancelled through the dashboard at 04:26:22 UTC while phase `sub-agent`; the child had run 1 search; **0 child tool uses after the cancel**; record step 1 `fail` why `cancelled`; `subagent_started` -> `subagent_failed why=cancelled`; task `cancelled`; no report | CONFIRMED |
| 6 | sub-agent proof | task 654 (public Deep, 97 s): parent spawned `research-helper.sub-1`; record: step 1 `manage_agents` pass -> child steps 2-5 (search pass, 3 fetches: 1 pass, 2 `fetch_failed` upstream) -> evidence 4 claims kept, sources [1,2,3], 5 AI calls, 15 s; report section 4 `by research-helper.sub-1`, 4 claims citing the child's pages; child grants use_ai 30/200, web_search 30/200, web_fetch 60/400 (= research-helper's; write_output not given); child used 1/1 search, 3/3 pages, 5/5 AI inside the run (run 26/29); every child use also a `by_child` row for research-helper | CONFIRMED |
| 7 | claims vs task 627 | 20 verified / 0 unchecked / 0 removed (pass 100 %) vs 627: 13 / 0 / 6 (68 %) | CONFIRMED |
| 8 | route reasons | since the switch: `brain_mode` 148 (support checks forced local skip the cloud lanes; providers outside the call's chain), 0 rows without a code; **6 / 6 plan + answer calls on Claude** (+ 1 plan in 653); no privacy skip; `/api/calls` recent items carry `left` (all null: no call left its first choice); "Why it left" column served | CONFIRMED (a non-null "Why it left" live: UNVERIFIED, tests only) |
| 9 | Brave dropped | installed `BUILTIN_ENGINES = "google cse,yahoo"` | CONFIRMED (file read) |
| 10 | nothing sent, health | send cards unchanged; failed tasks 130 (no new failure); healthz 200; step 11 again all pass; **WORKFLOW ACCEPTED v1.1.35** (`v1135_acceptance.txt`, history.json 1 switch + 1 workflow_acceptance) | CONFIRMED |

## Files touched
RESUME.md, 10_DOCS/RELEASES.md, 10_DOCS/*v1135* (release docs), 70_LOGS v1135_* and 70_LOGS/v1135/* (scripts and logs,
force-added), this handoff.

## Known issues and limitations
- Audit r2 LOWs (logged): the child's 240 s limit does not cut a web request in flight; a `use_ai` revoke lands on the
  next use, not on an admitted call; the Research Desk citations heading says every quote was checked even when some
  are marked unchecked. Builder review LOWs: run-wide step ceiling counts record rows only when a research record exists;
  no separate CJ off switch for the research child (it holds no grant research-helper lacks; pause / kill / revoke stop it).
- The task-627 rule is a HYPOTHESIS (page text never stored).
- Full suite: run 2 (2814 OK) was at `62fd9f6`, before fix round 1; the shipped code's full run is D4 (2822 OK).
- **Deviation (reported):** in step 9 a read-only DB query for the private-access setting printed the whole settings
  row to the builder's console, including the stored `password_hash` (a salted hash, not the password). It went to no
  file, log or commit. CJ may want to consider whether to rotate the private-access password; it is off (enabled false).
- CJ's two optional grant changes (research-helper Use AI 45/h; revoke send-card-check Gmail grant 20) are still not
  made; the clicks are in `HANDOFF_20261202_v1134_install.md` "For CJ after ACCEPTED".
- Rollback to v1.1.34 now restores the pre-install database (schema 48 -> 47): P-10 v1135.

## CONFIRMED vs UNVERIFIED
- CONFIRMED: every row above. v1.1.35 is live, healthy and WORKFLOW ACCEPTED.
- UNVERIFIED: a live call that leaves its lane (the codes for privacy / caps are test-proven); a live time-limit stop of
  the child; the next scheduled inbox-watcher run on v1.1.35 (quiet hours until 05:30).

## Resume point
v1.1.35 is done. Next per D150: v1.1.36 (auto-send step 1, own address only). Owner: CJ (picks / pastes the next prompt).
