# HANDOFF 2026-12-03 — v1.1.36 INSTALLED (D153): auto-send step 1 (own address only), audit r1 READY, WORKFLOW ACCEPTED

Builder: Claude Code (Opus 5.5), unattended under **D153** (D144-D152 terms carry). Build: `HANDOFF_20261203_v1136_build.md`
(Phase 0, Phase A map, changes, the send-path refusal table, review). Labels: CONFIRMED (ran and saw) / UNVERIFIED /
HYPOTHESIS. Times EST unless marked UTC. No password / hash / token / key column was selected in any read (D153).

## What changed and why
v1.1.36 = v1.1.35 + auto-send step 1 ONLY: Jarvis may email CJ's own Gmail address (the profile's, read at send time)
without a click; every other recipient is refused before the send call; every other send still needs CJ's click.
Migration 49 (`auto_send` journal, no body). Audit: fresh Codex r1 **READY** at `86b7b25` (1 LOW, HYPOTHESIS: the
per-run count is read before the journal row, so two PARALLEL sends for the same task at the limit could both pass;
both still own-address only). Codex committed `ebcebde` on the audited HEAD in its own clone; main already had a later
builder-only logs commit (`cf1b889`), so the builder merged that commit unchanged (`253ad26`; no rewrite, no force).

## Gates
| Gate | Result | Evidence | Label |
|---|---|---|---|
| Phase 0: CJ's own real send in the journal | send card `bc045c5e` (task 262, own address only) confirmed by `cj_gui` 2026-11-26 02:26:21 UTC; re-checked before Phase D | `70_LOGS/v1136/v1136_phase0_read.txt`, `..._recheck.txt` | CONFIRMED |
| Audit READY at the audited HEAD | `audit_facts` = ('READY', `86b7b25`), last line `VERDICT: READY` | `60_AUDIT/AUDIT_20261203_v1136_r1.md`, `v1136_tag.txt` | CONFIRMED |

## Install (as D152; every step CONFIRMED, logs in 70_LOGS)
| Step | Result | Evidence |
|---|---|---|
| 3 closing commit | `28ceec4` docs only (`v1136_make_docs.py`: 20_SRC pin only, 30_SCRIPTS equal, db.py = migration 49 + GMAIL_OPS only; rollback target v1.1.35 / `33a6192` / manifest `8E201FF5...7536`; data-restoring rollback 49 -> 48; prose `v1136_playbook_edit.py`, dry-run first in `70_LOGS/v1136_scratch/docs_dry`) | git |
| 4-5 tag | `v1.1.36` object `f470568` on `28ceec4`; qualified locally before push; pushed; remote-check exit 0; `Tests: 2875`; message written by hand | `v1136_tag.txt` |
| 6 identity | manifest `CCFCA952...9B61`, 576 files, registry `4843272A...5BE1`, 0 reparse, 0 pyc; STEP10 / AUTO `$pin` -> `28ceec4` (`a54c624`) | `v1136_identity.txt` |
| 7 / 8a | preflight clone + check exit 0; clear + scan exit 0; dry run exit 0: `v1.1.36 qualifies (Tests: 2875)`, current v1.1.35 | `v1136_step7_8a.txt`, `v1136_dry_run.txt` |
| 8b | current v1.1.35 VERIFIED, manifest `8E201FF5` = target, schema ok 48, healthz 200, 0 pyc; Quadro, gpt-oss:20b 100% GPU; fingerprint `a897e410...`; route facts recorded | `v1136_step8b_reads.txt`, `..._gpu.txt`, `v1136_state_before.txt`, `v1136_route_facts_before.txt` |
| 8c | `jarvis-backup-20261203-123435.jvbk` (6,639,112 bytes) **RESTORE TEST PASSED** (585 hashes, ok 48; file unchanged); self-test 7/7 | `v1136_backup_*.txt` |
| 8d / 9 / 10a | doctor nothing wrong; request + P-10 + P-11 filled (0 placeholders), approved under D153; private access read as enabled / port only (off, 8766); **FINAL CHECK PASSED** | `v1136_step8d_doctor.txt`, `v1136/v1136_private_access_read.txt`, `v1136_step10a.txt` |
| 10b | ONE Apply, switch 18:12:36 UTC: **DEPLOYED v1.1.36** (previous v1.1.35; DB backed up `jarvis_20261203-123751_pre-v1.1.36.db`); **D4 Ran 2875, OK (skipped=18)** on the shipped code (Edge on the GPU, fallback=no); INSTALLED / STARTED / HEALTHY YES; exit 4 = acceptance pending; healthz **74 / 75 = 200**: all 74 polls in the D4 window 200; the one `no answer` (13:12:38) is inside the switch (Jarvis stopped and restarted at 13:12:36); worst beat 13.0 s | `v1136_apply.txt`, `v1136_d4_release_tests.txt`, `v1136_d4_healthz_poll.txt`, `v1136_d4_cpu.csv` |
| 11 | all rows pass: current v1.1.36, previous v1.1.35 VERIFIED, manifest / registry = step 6, 1 matched backup ok 48 + manager.zip, **live schema ok 49**, 8c backup unchanged, 1 switch entry, 0 mutation-gate assignments, 0 pyc, 270 / 270, failed_marks [], doctor nothing wrong; again after the live checks | `v1136_postinstall_state.txt`, `..._after_live.txt` |

## Step 11b: live proof (D153)
| # | Check | Result | Label |
|---|---|---|---|
| 1-3 | version, healthz, doctor | v1.1.36; 200; nothing wrong | CONFIRMED |
| 4 | settings unchanged | route facts identical before / after; fingerprint `a897e410...` unchanged; spam-move switch ON (CJ's); send cards 2 (expired, sent); "Auto-send to me" = `{enabled: true, per_run: 5}` (the default; not changed) | CONFIRMED |
| 5 | live refusal of a different recipient | installed `self_send.send(to=someone.else@example.com)` -> **refused `recipient_not_own`; Gmail service opened 0 times, profile reads 0**; no journal row; action log `auto_send_refused why=recipient_not_own,agent=live-check` (`v1136_live_5_refusal.txt`) | CONFIRMED |
| 6 | ONE real message to CJ's own address, no click | installed `self_send.send` (agent `live-check`, run by the builder's live-check script, no click): journal row 1 `sent`, 496 bytes, Gmail id **`1a23d1f515603ac5`**; action log `auto_sent`; Gmail read-back: **To = the account only, Cc empty, From = the account**, labels INBOX / SENT / UNREAD; **Message-Id (as Gmail sent it) `<...@mail.gmail.com>`** (`v1136_live_6_send.txt`, `v1136_live_6_gmail_check.txt`) | CONFIRMED |
| 7 | next inbox-watcher run | task 679 (schedule, 13:30) **done / ok** on v1.1.36; it read Jarvis's auto-sent message and made **no notice about it (no loop)**; of its 4 `notify_cj` steps (all pass), 3 were duplicates of earlier notices (email `none`, as designed) and 1 shows no outcome in its record view (not about the auto-sent message); 0 new notifications, so no notice email this run (`v1136_live_7_watcher.txt`) | CONFIRMED (a live notice EMAIL for a NEW important mail: UNVERIFIED, tests only) |
| 8 | dashboard and switch | `/api/send` lists the auto-send (time, agent, subject, size, status; no body key) and the setting; served `/settings.js` has "Auto-send to me", `/approvals.js` has "Sent to you automatically" (`v1136_live_8_9_dashboard.txt`) | CONFIRMED |
| 9 | schema and journal | live schema 49; `auto_send` columns id, ts, agent, task_id, kind, subject, size, status, gmail_id, message_id_header (no body); 1 row | CONFIRMED |
| 10 | nothing else sent, health | send cards unchanged; failed tasks 130 (no new failure); healthz 200; step 11 again all pass; **WORKFLOW ACCEPTED v1.1.36** (`v1136_acceptance.txt`, history.json 1 switch + 1 workflow_acceptance) | CONFIRMED |

## Files touched
RESUME.md, 10_DOCS/RELEASES.md, 10_DOCS/*v1136* (release docs), 60_AUDIT/AUDIT_20261203_v1136_r1.md (Codex's, merged
unchanged), 70_LOGS v1136_* and 70_LOGS/v1136/* (scripts and logs, force-added), this handoff.

## Known issues and limitations
- **The journal's Message-ID is Jarvis's own header, not Gmail's.** Gmail replaced it on send (the journal holds
  `<179632179182...@jarvis.local>`, Gmail sent `<...@mail.gmail.com>`). The Gmail id in the journal is right and
  is what the loop guard uses. Fix candidate: read the sent message's header after the send. LOW, logged.
- Audit r1 LOW: the per-run limit is not serialized against a parallel same-task send (HYPOTHESIS).
- The live "one real message" came from the builder's live-check script calling Jarvis's own send path (no click), not
  from an agent; inbox-watcher's important-mail EMAIL will first go out on its next run with a NEW notice (2-6 notices a
  day historically). Its outcome is then visible in the dashboard's "Sent to you automatically" and the journal.
- No agent holds the `send_to_me` op: CJ grants it per agent (Agents > grant > Gmail operations, add the line
  `send_to_me`) if he wants an agent to email him.
- Build known limitations (task-record args hold a planned send body; the notice body quotes the incoming sender /
  subject; first connected account; the stored account address must be present, else `account_unknown`; no daily cap).
- Rollback to v1.1.35 now restores the pre-install database (schema 49 -> 48): P-10 v1136.
- CJ's two optional grant changes from v1.1.34 (research-helper Use AI 45/h; revoke send-card-check's Gmail grant) are
  still not made.

## CONFIRMED vs UNVERIFIED
- CONFIRMED: every row above. v1.1.36 is live, healthy and WORKFLOW ACCEPTED.
- UNVERIFIED: a live inbox-watcher notice email for a new important mail; an agent using `send_to_me` live (no grant).

## Resume point
v1.1.36 is done. Next: CJ picks the next step (auto-send step 2 = allowlisted recipients with an undo delay, per D153).
Owner: CJ.
