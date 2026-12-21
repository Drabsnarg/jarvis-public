# HANDOFF 2026-12-02 — v1.1.34 INSTALLED (D150 / D151): fix round 3 (option B), audit r4 READY, live checks pass: WORKFLOW ACCEPTED

Builder: Claude Code (Opus 5.5), under **D150** and **D151**. Earlier: `HANDOFF_20261202_v1134_build.md` (Phase A, items
1-7, fix rounds 1-3), `HANDOFF_20261202_v1134_stop_audit.md` (the r3 stop). Labels: CONFIRMED (ran and saw) /
UNVERIFIED / HYPOTHESIS.

## What changed and why
1. **D151 recorded** (`3b58069`): CJ chose option B: the ntfy builder helper leaves the release, with an allow rule.
2. **Fix round 3** (`1fda4bf`, test-first): `30_SCRIPTS/ntfy.ps1` -> `70_LOGS/tools/ntfy.ps1`, its test ->
   `70_LOGS/tools/test_ntfy.py`; the filter is an ALLOW rule (plain words only, 16+ character words refused unless an
   ISO date / time, hex ids only as 7-character short shas). RED `v1134_r4fix_red.txt` (24 failures), GREEN
   `v1134_r4fix_green.txt` (7 OK). `30_SCRIPTS` at the tag is the v1.1.33 tree (`7126c84a...`). No 20_SRC or product
   test change. Host focused run `v1134_r4_host_focused.txt`: Ran 155 OK (GPU).
3. **Audit r4** (fresh Codex, `--sandbox workspace-write`): **READY at 1fda4bf**, 2 LOW (the same two, logged). Codex's
   commit `3d45d7b` (one file, blob `13110cc8`) fast-forwarded and pushed unchanged by the builder.
4. **Install** (Phase D exactly as D150; all steps CONFIRMED, logs in 70_LOGS):

| Step | Result | Evidence |
|---|---|---|
| 3 closing commit | `c0024c9` docs only (`v1134_make_docs.py`: 20_SRC pin only, 30_SCRIPTS checked equal; rollback target v1.1.33 / `cc6aff0` / manifest `4CEF0E73...9759`; prose `v1134_playbook_edit.py`, `v1134_runbook_edit.py`) | git |
| 4-5 tag | `v1.1.34` object `8b05509` on `c0024c9`; audit_facts READY at 1fda4bf; local qualify before push; remote-check exit 0; `Tests: 2755` (the release's discovered count; 2761 at 1f3ffad minus the moved ntfy test) | `v1134_tag.txt` |
| 6 identity | manifest `A45B3406...BFE5`, 569 files, registry `64A24ED0...C5B6`, 0 reparse, 0 pyc | `v1134_identity.txt` |
| re-pin | STEP10 / AUTO `$pin` -> `c0024c9` (`c5e1c88`) | git |
| 7 / 8a | preflight exit 0; caches cleared; scan exit 0; dry run exit 0: `v1.1.34 qualifies (Tests: 2755)`, `Found: current release v1.1.33` | `v1134_step7_8a.txt`, `v1134_dry_run.txt` |
| 8b | current v1.1.33 / `cc6aff0` VERIFIED, manifest `4CEF0E73`, schema ok 47, healthz 200, 0 pyc; GPU / route facts / state recorded (fingerprint `a897e410...`) | `v1134_step8b_reads.txt`, `..._gpu.txt`, `v1134_route_facts_before.txt`, `v1134_state_before.txt` |
| 8c | `jarvis-backup-20261202-140523.jvbk` (6,141,208 bytes) **RESTORE TEST PASSED** (533 hashes, ok 47); self-test 7/7 | `v1134_backup_*.txt` |
| 8d / 9 / 10a | doctor nothing wrong; request + P-10 + P-11 filled (0 placeholders), approved under D150 / D151; **FINAL CHECK PASSED** | `v1134_step8d_doctor.txt`, `v1134_fill_step9_run.txt`, `v1134_step10a.txt` |
| 10b | ONE Apply, switch 19:40:40 UTC: **DEPLOYED v1.1.34** (previous v1.1.33; DB backed up `jarvis_20261202-140809_pre-v1.1.34.db`); D4 **Ran 2755, OK (skipped=18)**, Edge on the Quadro (54 GPU runs, 0 fallback); INSTALLED / STARTED / HEALTHY YES; exit 4 = acceptance pending; **healthz 69/69 = 200**, worst beat 14.9 s | `v1134_apply.txt`, `v1134_d4_release_tests.txt`, `v1134_d4_healthz_poll.txt`, `v1134_d4_cpu.csv` |
| 11 | all rows pass (current v1.1.34, previous v1.1.33 VERIFIED, manifest / registry = step 6, 1 matched backup ok 47, live ok 47, 8c backup unchanged, 1 switch entry, 0 mutation-gate assignments, 0 pyc, 269/269, failed_marks [], doctor nothing wrong) | `v1134_postinstall_state.txt` |

## Step 11b: live checks (D151 list)
| # | Check | Result | Label |
|---|---|---|---|
| 1-3 | version, healthz, doctor | v1.1.34; 200; nothing wrong | CONFIRMED |
| 4 | settings unchanged | route facts identical before / after; schedules + grants fingerprint `a897e410...` unchanged; spam-move switch ON (CJ's) unchanged; send cards 2 (expired, sent) as before | CONFIRMED |
| 5a | Deep research on Claude (task 609's question) | task 627 done/ok, 91 s; 10 sources, 5 sections, 8 citations; **claims kept 13 of 19 (68 %)** vs task 609's 19 of 30 (63 %); sized to the grant (caps ai_calls 30, claims 4 per section); 24 AI calls; plan / answer: 4 x `claude` ok + 2 answered by local ollama because the Claude lane refused those two prompts (`refused_class`: the unchanged v1.1.33 privacy check on web-excerpt prompts, `subscription_lanes.admit`); support checks 18 x local; 1 claim never checked (removed, as today) | CONFIRMED (cause of the 2 refusals: HYPOTHESIS, no prompt text is logged) |
| 5b | Quick research | task 628 done/ok, 30 s, started with only 6 of 30 hourly AI calls left: sized to 6 (task 554's shape, which failed on v1.1.33); **claims kept 4 of 4**; 2 x `claude` ok, 4 local checks | CONFIRMED |
| 6 | per-engine search counts | installed `BUILTIN_ENGINES` = `google cse,yahoo,brave`, gap 3.0 s; no dropped engine asked; per query **google cse 20, yahoo 7**, 24-26 results; **brave refused ("too many requests") in every query of both probes**, also 6 min after the runs when its suspension had expired (the first query of probe 2 was a fresh upstream refusal) | CONFIRMED: search works on 2 of 3 engines; the 3 s gap does NOT keep brave answering |
| 7 | each side tab by direct link | Automation, Backup, Gmail, Search, File Inbox opened cold by `#drawer=` on the live dashboard: 5 / 5 open with the right title (Quadro D3D11, fallback no) | CONFIRMED |
| 8 | failed-job windows | page: "130 failed jobs in total (1 in the last 24 h, 6 in the last 7 days)" = an independent read-only count | CONFIRMED |
| 9 | the next inbox-watcher run | task 630 (20:30 UTC, the first scheduled run on v1.1.34) done/ok in 16 s, no `step_check_failed`; both planner calls answered by `claude` (4.0 s, 4.2 s) (`v1134_live_9_inbox_watcher.txt`) | CONFIRMED |
| 10 | nothing sent, no new failure, health | send cards unchanged (2: expired, sent); spam-filter 626 / 629 done/ok; failed tasks still 130 (no new failure); 0 open alerts; failed marks cleared; step 11 again after the live checks: all rows pass (`v1134_postinstall_state_after_live.txt`); **WORKFLOW ACCEPTED v1.1.34** by the release tool (`v1134_acceptance.txt`, history.json 1 switch + 1 workflow_acceptance) | CONFIRMED |

## Files touched
RESUME.md, 10_DOCS/RELEASES.md, 10_DOCS/*v1134* (release docs), `70_LOGS/tools/` (moved helper + test), `.gitignore`,
70_LOGS v1134_* (scripts and logs, force-added), this handoff, `50_HANDOFF/HANDOFF_20261202_v1134_build.md` (fix round 3).

## Known issues and limitations
- **The v1.1.34 tag message misnames v1.1.33 as v1.1.34 in 3 places** ("v1.1.34 (live, ACCEPTED) plus", "a rollback
  to v1.1.34", "30_SCRIPTS unchanged since v1.1.34"): my generator's rename ran after the new text was inserted.
  Wording only (qualify reads the Audit / Tests lines); the tag is never moved. Recorded in `70_LOGS/v1134_tag.ps1`.
- **Brave** is refused upstream from this PC even with the 3 s gap; Jarvis searches with google cse + yahoo meanwhile.
  Options for CJ: keep it (it may recover), or drop brave from `BUILTIN_ENGINES` in a later release.
- **Deep claims**: the share kept rose (63 % -> 68 %) but the count fell (19 -> 13) because the 30-per-hour grant now
  sizes Deep to 4 claims per section (45 per hour would allow 6). One claim that was never checked was removed;
  CJ wants such claims shown "unchecked" in a future release (D151).
- 2 Deep answer calls went local by the existing privacy check (not a v1.1.34 change; safe fallback).
- The installed folder is a full checkout of the tag, so `C:\Jarvis\current\70_LOGS\tools\ntfy.ps1` and its test exist
  on disk there (as every committed 70_LOGS file does). They are outside the manifest and the pinned trees, Jarvis never
  runs them, and no topic file is there (git-ignored).
- Audit LOWs (logged, not fixed): `claims_that_fit` floor with 1-2 calls left; a future-dated failed row counts in the
  recent windows. Live `agent_task.ts` values are not ISO; the windows read `finished_ts` first (no unparseable rows live).

## CONFIRMED vs UNVERIFIED
- CONFIRMED: every row above (ran and read). v1.1.34 is live, healthy and WORKFLOW ACCEPTED.
- UNVERIFIED: whether Brave recovers on its own later; whether a 45-per-hour grant would keep Deep claims at 6 per
  section live (test: after CJ raises it, one Deep run with the hour clear, claims cap 6 in `caps`).

## For CJ after ACCEPTED (the builder made neither change)
1. Raise research-helper's hourly AI calls 30 -> 45 (when no research run is going): dashboard -> left rail **Agents**
   -> **research-helper** -> tab **Tools & grants** -> card **Use AI** -> **Revoke** -> confirm **Revoke**; the card now
   shows a form: **An hour** = `45`, **A day** = `200` -> **Grant** -> confirm **Grant**. Expected: the card says
   "granted", Limit "45 an hour, 200 a day". (There is no edit button; a grant's limit changes by revoke + grant.)
2. Revoke send-card-check's Gmail grant (grant id 20, the only active one): dashboard -> **Agents** ->
   **send-card-check** -> **Tools & grants** -> card **Use your Gmail** -> **Revoke** -> confirm **Revoke**. Expected:
   the card shows "off". Its Use AI grant (id 11) is separate and stays unless you revoke it too.

## Resume point
v1.1.34 is done. Next releases per D150: v1.1.35 (sub-agents proven live), v1.1.36 (auto-send step 1, own address).
Follow-ups for CJ to schedule: brave (keep or drop), unchecked claims shown "unchecked" (D151), the 2 audit LOWs.
