# HANDOFF 2026-11-30 — v1.1.30 INSTALLED and ACCEPTED (D145, Phase C)

Builder: Claude Code (Opus 5.5), unattended under **D145** (CJ via chat 2026-11-30 11:16 EST). Build and audit:
`50_HANDOFF/HANDOFF_20261130_v1130_build.md`. Labels: CONFIRMED (run and seen), UNVERIFIED, HYPOTHESIS.

## Result in one line
v1.1.30 is live, healthy and **WORKFLOW ACCEPTED** (history.json: 1 switch, 1 workflow_acceptance). Rollback target
v1.1.28 (code-only; not needed). Phase D (v1.1.31, Claude main brain) is now unblocked.

## Steps (all CONFIRMED; logs in 70_LOGS)
| Step | Result | Evidence |
|---|---|---|
| audit_facts at the tag | `('READY', 'ba2c2e0...')`, last line `VERDICT: READY`; no code after `ba2c2e0` | `v1130_tag.txt` |
| 3 closing commit | `7fe9369` docs only: release docs from the v1.1.29 set (`v1130_make_docs.py`, prose by `v1130_runbook_edit.py`, `v1130_playbook_edit.py`) | git |
| 4-5 tag | `v1.1.30` object `c206f65` on `7fe9369`; local qualify BEFORE push; pushed; `--remote-check` exit 0 | `v1130_tag.txt` |
| 6 identity | manifest `C66A1A6C...C75D`, 558 files, registry `0D3AC05F...2E74`, 0 reparse, 0 pyc. A first try staged inside 70_LOGS and was refused by the release tool (`aitools_volume`); the stage then went to %TEMP% as in every release and was removed after the values were saved | `v1130_identity.txt`, `v1130_identity_try1_refused.txt` |
| re-pin | STEP10 / AUTO `$pin` -> `7fe9369` (`558e98a`, docs only) | git |
| 7 / 8a | tools clone + preflight exit 0; T: caches cleared, scan exit 0; dry run exit 0: `v1.1.30 qualifies (Tests: 2667)`, `Found: current release v1.1.28`. **`.staging-v1.1.29` did NOT block: nothing moved** (D145's move rule not needed) | `v1130_step7_8a.txt`, `v1130_dry_run.txt` |
| 8b | current v1.1.28 / `7c425c0` VERIFIED, manifest `F54EDD15...5D88`, schema ok 47, healthz 200, 0 pyc; GPU Quadro RTX 5000, gpt-oss:20b 100 % GPU | `v1130_step8b_reads.txt`, `v1130_step8b_gpu.txt`, `v1130_preinstall_state.txt` |
| 8c | `jarvis-backup-20261130-125534.jvbk` **RESTORE TEST PASSED** (key opens it, 410 hashes, ok 47, file unchanged); self-test 7/7 | `v1130_backup_*.txt` |
| 8d | doctor: nothing wrong; backup key stored | `v1130_step8d_doctor.txt` |
| 9 | request + P-10 + P-11 filled from real reads, 0 placeholders, "Approved under D145" | `v1130_fill_step9_run.txt` |
| 10a | **FINAL CHECK PASSED** | `v1130_step10a.txt` |
| 10b | ONE Apply 12:59:10-13:29:22 EST: **DEPLOYED v1.1.30** (previous v1.1.28; DB backed up `jarvis_20261130-125948_pre-v1.1.30.db`); D4 **Ran 2667, OK (skipped=18)** (both 1280 overlay probes passed; Quadro D3D11); INSTALLED / STARTED / HEALTHY YES; exit 4 = acceptance pending (unattended, expected). healthz poll **61/61 = 200**, worst beat 21.0 s | `v1130_apply.txt`, `v1130_d4_release_tests.txt` (SHA-256 `bd1882c7...3c59`), `v1130_d4_healthz_poll.txt`, `v1130_d4_cpu.csv`, `v1130_install_log.txt` |
| 11 | all rows pass: current v1.1.30, previous v1.1.28 VERIFIED; manifest / registry = step 6; 1 matched backup ok 47 + manager.zip; live ok 47; 8c backup unchanged; 1 switch entry; 0 mutation-gate assignments; 0 pyc; 20_SRC 269/269 (0 extra / missing / changed); healthz 200; doctor nothing wrong. Again after the live checks: same | `v1130_postinstall_state.txt`, `v1130_postinstall_state_after_live.txt` |
| acceptance | `WORKFLOW ACCEPTED v1.1.30` (release tool `acceptance`, record 439 chars) | `v1130_acceptance.txt` |

## Live checks (D145 Phase C; read-only except the two research tasks queued on CJ's dashboard path)
| # | Check | Result | Label |
|---|---|---|---|
| 1-3 | version, healthz, doctor | v1.1.30, 200, nothing wrong | CONFIRMED |
| 4 | Gmail works | doctor line + both scheduled runs searched Gmail on v1.1.30 (25 messages each) | CONFIRMED |
| 5 | public research Quick (task 507) | done/ok in 83 s; route record absent (public); answered by local gpt-oss:20b (Claude / Codex refused, cap 0); 4 public sources. **0 claims kept** (both removed: quote not found on its page) | CONFIRMED (pass on the runbook criteria; quality note) |
| 6 | private research (task 508, synthetic "Is 123 Main Street ...") | route `private`, reason `address`, allowed claude/groq/ollama; **only ollama called** (Cerebras / Codex / OpenRouter `refused_class`, Claude / Groq disabled); address in no sub-query, URL or job-source row; route record codes only. Task ended `refused_sources`: both sub-queries refused by the private-run check, nothing searched, no answer | CONFIRMED (routing pass; fail-closed) |
| 7 | settings | route facts identical before / after (Claude 0, Codex 0, brain modes, private access off / 8766) | CONFIRMED |
| 8-9 | send cards, spam switch | `/api/send` 200, no new card, nothing sent; switch ON unchanged; fingerprint `5da86aaa...` unchanged | CONFIRMED |
| 10 | spam-filter (task 506, schedule 13:30, after core_start 13:28:47) | done/ok, 25 classified, 0 unjudged, no tool_error, breaker not tripped; Groq `refused_cap`, local gpt-oss answered 25/25; queue_wait 0/16/31 ms | CONFIRMED |
| 11 | inbox-watcher (task 505, schedule 13:30) | done/ok, 0 blank, lane local gpt-oss; queue_wait 0/7.5/15 ms; **0 gmail steps with op null, 0 bad_op / no_valid_op since the install** | CONFIRMED |
| 12 | failed tasks since install | none (failed total 128, unchanged) | CONFIRMED |
| 13 | health at the end | healthz 200, dashboard 200, failed_marks [], 0 open alerts; tree re-verify VERIFIED, 0 pyc | CONFIRMED |

## UNVERIFIED / known issues
- One scheduled run each of spam-filter and inbox-watcher was observed; the op-check's effect over days (the live
  failure rate was 3 of 206) is UNVERIFIED until more runs pass.
- Research quality: the public Quick run kept 0 claims; the private Quick run could not search (its generic queries
  were refused). Neither is a privacy or safety failure; both are quality limits for v1.1.31 / CJ.
- Audit LOW (not fixed) and the HYPOTHESIS UI race: see the build handoff.
- Left untouched on C: `releases\.staging-v1.1.23`, `.staging-v1.1.29`, `scratch\u4-v1.1.23-*`, `scratch\u4-v1.1.29-*`.

## Next single action
Phase D: build v1.1.31 (Claude subscription lane as main brain) under D145, gate met (v1.1.30 ACCEPTED). Owner: builder.
