# Documentation and decision reconciliation — 2026-10-30

ROLE: BUILDER / DOCUMENTATION MAINTAINER. Codex, explicitly authorized by CJ while Claude Code is unavailable until Monday at 6 pm. This is builder work, **not an independent audit or READY approval**. Documentation and project-description changes only.

Jarvis's README now describes the implemented helper, dashboard, chat, agents, grants, alerts and backups, with disabled features and unwired capabilities called out. RESUME owns the single current decision register and dashboard fields. Old audit dispatches and duplicate/completed requests are removed from current actions; dated handoffs and audit verdicts retain their original claims. The old RESUME remains in Git at `9b85adf:RESUME.md`.

## Verified starting state and provenance

- Read RESUME first, then newest A109 handoff including A109E, and AGENTS. Verified exact working path `T:\010_AITOOLS\JARVIS-ENGINE` and volume label `AITOOLS`. File reads/writes, commands and Git network access available. Initial tree clean on main; `git pull --ff-only` succeeded, already up to date at `9b85adf5a3bb07cac68bad6f788613fb6f1e44d0`.
- Read the parity map, PROJECT_ABOUT, root and relevant nested READMEs, fullrun/sphere/installer/release/go-live and Step 3/4/5 design records; A109, sphere/corrections, UI, fullrun, Step 5, S4B and A106 on-track handoffs; A109E READY and relevant prior audit evidence. Traced `jarvis_gui/about.py`, `plainfields.py`, `collect.py`, `plain.py`, `guard.py`, watcher summarization, and relevant config/profile/chat/grant/tool paths. No external-reference web research was needed to reconcile these repository records.
- A109E READY is in `60_AUDIT/AUDIT_20261029_a109e.md`, committed `6ce393c`; `9b85adf` fixes its qualifier header and records CJ's 2026-10-30 one-time same-model review exception. The saved non-live/live logs identify code `87600ad`, each 1216 tests OK, 17/7 skipped respectively, exit 0, both PowerShell shells 60 checks each. Read these actual log endings and Git history; did not rerun full suites.
- `git show v1.0.6` and `git ls-remote --tags origin refs/tags/v1.0.6 refs/tags/v1.0.6^{}` agree: tag object `64f6e228c1fb86f4bd9e7d31add4084dcc605c28`, target `9b85adf`, audit A109E, Tests 1216. No later implementation at session start. Tag presence does not prove installation or a new qualification execution.
- Installed state was not checked: this task prohibits operating on the installed tree. A109's v1.0.5 statement remains a dated report, not today's installed-release claim.

## Files and reconciliation

| File | Result |
|---|---|
| `README.md` | Explains implemented features, safe operating limits, shipped versus configured capabilities, status and setup/use links. |
| `RESUME.md` | Current evidence, truthful About/summary, four decision-summary bullets, 11 current request bullets, provenance/status table, deferred table, one next action. Removes competing audit requests and stale test/release claims. |
| `10_DOCS/PROJECT_ABOUT.json` | Only JARVIS-ENGINE text/source changed; original Claude draft attribution retained with Codex revision date; confirmed remains false. Other entries and top-level fields preserved. |
| `10_DOCS/OPENJARVIS_PARITY_MAP.md` | Current-status notice and section 6 cross-reference statuses reflect supersessions. Historical decision bodies and IDs remain; D35/D36 and D50 provenance linked, no new CJ decisions invented. |
| `10_DOCS/FULLRUN_DESIGN.md`, `SPHERE_DESIGN.md` | Dated clarification notices point to current register; retain original design content and identify replaced views/setup, current notification behavior and A109 changes. |
| `10_DOCS/RELEASES.md`, `GOLIVE_CHECKLIST.md` | Separate actual v1.0.6 code tag from D40's older docs-only plan; remove obsolete audit/tag instructions from current steps; later A109 v1.0.7 -> v1.0.6 rollback proposal remains explicitly a proposal. Physical completion not invented. |
| `20_SRC/jarvis_gui/README.md` | Corrects obsolete alpha-only/not-deployable statement; documents actual precedence, display caps, draft metadata, fallback and committed-turn rules. Documentation only, no module edits. |
| `30_SCRIPTS/README.md` | Corrects blanket script/preflight wording, directs current setup to named guides, removes obsolete v1.0.1 rollback target. No script edited or operated for installation. |
| This handoff | Builder provenance, validation and remaining uncertainties. |

UI agent-run/schedule/font requests are superseded by CJ's D46/D48. Sphere 1-8, UI colours, D50 approval and remaining unapproved operational defaults remain visible. Guard-package extraction and deploy/rollback-holder review are engineering follow-ups. Local-pool reconsideration is already settled by D34 unless a separate AI helper process is introduced. Team choices wait until enablement under D32; connector sign-in, memory sources/retrieval, skill sources/execution, optimizer, research budgets, benchmarks, free cloud/demotion and voice/Twilio/remote controls wait for their named features.

D50 is explicitly called a decision in A109C and old RESUME but the searched records do not explicitly attribute approval to CJ. Its ID is preserved and uncertainty is stated. Existing code, READY, elapsed time and silence were not used as approval. D30's backup retention/key custody and D31's approved defaults are no longer requested again. Other projects' About drafts are outside scope.

## Actual read contract and validation

`ABOUT:` in RESUME wins over the fixed JSON fallback (400-character text cap). JSON stays a draft; the RESUME display labels its own source without a draft badge, which is not CJ confirmation. README is not a description source. `PLAIN SUMMARY:` wins (800-character cap). RESUME decision/needs fields win; only an absent needs field falls back to the newest handoff's first exact recognized heading. Lists are capped at 20 items/400 characters each. Current fields fit, with no overflow or truncated items. Tables are human documentation; the parser does not follow their links.

The dashboard/inbox reads all 11 outstanding requests. Watcher snapshots intentionally keep only the first five at 200 characters each plus total 11, and summary at 300 characters. The first request points to RESUME for all choices. This existing digest limit is documented rather than changed or mistaken for complete ingestion. No installed dashboard refresh is claimed: an installed release has its own JSON, while its watched RESUME is collected read-only.

Evidence stays in ignored `70_LOGS/docs_reconciliation_*`:

- `docs_reconciliation_validate.py` / `docs_reconciliation_validation.txt` / `docs_reconciliation_readpaths.json`: execute actual guarded JSON/About and `collect_project` for **JARVIS-ENGINE only**, summary, fields, rendered dropdowns and inbox; assert all 11 requests and four decision summaries, no truncation/jargon, same About text from both sources, draft false-confirmation metadata, other-project JSON equality against baseline, watcher caps/count and relative links. No whole-drive snapshot or other-project collection.
- `docs_reconciliation_pins.txt`: `python -I -B 30_SCRIPTS/repin_services.py` without `--write`, exit 0, every service pin current. No repinning performed.
- Focused existing tests use process-local TEMP/TMP under `70_LOGS/docs_reconciliation_temp`, `-B`, fake services/transports and loopback fixtures. Initial 135-test selection is preserved in `docs_reconciliation_focused.txt`: four failures and one live test skipped. One failure was the descriptions test requiring the historical `drafted by Claude Code from ` prefix; source now retains that true original attribution and appends Codex's revision instead of erasing it.
- The other three failures follow fixture assumptions incompatible with this task's project-only boundary: D20's broken `.git` directory is inside the real repository, so Git can discover its parent; watcher summary hard-codes `letter=C`; watcher process expects TEMP on C: and its audit shim rejects T: writes. Exact tests: `test_gui_d20.InboxEmptyState.test_real_collection_counts_a_broken_project`, `test_runtime_watcher.Summary.test_change_only_watch_rows_and_a_text_free_summary`, `test_runtime_watcher.WatcherProcess.test_real_process_writes_only_to_the_temp_data_root`. They are not claimed to pass. No code/test was changed and no outside-project TEMP was used to force a pass.
- `docs_reconciliation_focused_final.txt`: reruns the seven selected modules with only those three incompatible cases not selected; preserves normal live-test skip. Final result: **132 tests, OK (skipped=1), 11.959 s, exit 0**. Existing assertions are unchanged. Actual project read-path/watcher summarization assertions above cover the documentation's effects directly. No full-suite rerun is justified by these fixture-location failures; the process test cannot be validated under the current boundary.
- A validation-draft run initially reported the not-yet-created handoff link; creating this handoff resolves it. An intermediate shared-string edit touched another JSON entry's source; baseline comparison/diff caught it, it was restored before commit, and only this project's entry differs in the final file.

## Remaining uncertainty and one next action

No unresolved choice prevented an honest documentation edit. No new policy was approved here. CJ's one next action is to answer **Sphere section 7 item 1**: keep the chat and both agent lanes enabled for local AI, or ship them disabled? Recommendation: **keep**; local AI's own switch still ships off. Reply with that choice; the register then records the explicit answer before any later behavioral change.

Real models, installed UI, current installation/settings and physical (d)-(g) acceptance remain unverified; later authorized doctor/status, real-model/UI checks and the physical checklist would settle them. The existing checklist records (a)-(c) passed on v1.0.3; no later completion record was found. No cross-project changes or cleanup requests are generated from old notes.

Release constraint: root/nested README edits are outside the existing qualifier's post-audit documentation allowlist. Do not assume this commit inherits A109E qualification for a future tag. This session creates no tags and changes no qualifier logic.

## Session boundaries

All task writes are inside this project: documentation/description files above, Git bookkeeping for the authorized commit/push, and scratch scripts, logs and disposable test fixtures under `70_LOGS`. Tests use fake credentials and local fixture databases/loopback servers. No application code or tests, AGENTS.md, CLAUDE.md, jarvis_release.py or audit verdicts changed. No tags, deployment, installation, restore, rollback, tray launch, soak, real Ollama/provider/send calls, installed-tree operations, task/Credential Manager/certificate changes, archive access, force-push or other-project edits.

Guarded read-path validation passed with **56 relative links**, all **11** dashboard/inbox requests and **four** decision summaries intact. `git diff --check` passed. The read-only service pin check passed. The validation script is rerun after commit to check the committed owner resolves to CJ under the same-commit rule. Commit/push identity and confirmation are reported with the delivered change; the handoff does not certify independent approval.
