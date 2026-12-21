# v1.1.1 audit corrections and regression verification

## Verdict: READY — scoped repository correction

F1's demonstrated hard-link disclosure is corrected in committed repository source `36ede4f9dfd6c2f9448896d0474ae05bb39f7459`. Final full discovery passed 1,390 total tests: 1,372 passed, 18 skipped, no failures/errors, exit 0. This verdict closes the scoped source correction; it does not approve deployment, qualify installed v1.1.1 as remediated or replace the original full-system audit.

## Authority, identity and scope

CJ explicitly authorized builder source/tests/documentation/RESUME edits, commits and normal push, overriding the normal auditor-only restriction. Read RESUME, AGENTS, CLAUDE, newest Holosphere handoff, original independent audit and master capability report before implementation. Confirmed project `T:\010_AITOOLS\JARVIS-ENGINE`, volume label exactly `AITOOLS`, initial HEAD and remote main `fad492380d08ca983c47b019c2aeb5c724d31631`. File access, command execution and GitHub connectivity available. Existing untracked Aider files/cache and `da` remain untouched. Original audit `AUDIT_20261101_v111_full_system.md` remains intact.

No production installation was changed; no credentials, other projects or `999_PCARCHIVE` were accessed. The second full-suite attempt unintentionally included the existing actual-host installer **read-only dry run**, which passed without Apply or installation changes. The checkout runner's non-live mode does not skip this case. That run was stopped, and final discovery explicitly skips this optional host-only test before class setup. This was a verification-scope lapse, not a product defect or deployment. It is not represented as disposable-only evidence or current host acceptance.

New probe fixtures are synthetic and self-cleaning under `70_LOGS`. Existing regression harnesses also create their own disposable OS temp fixtures, including staging copies, Edge profiles and recovery roots; no live recovery was attempted. Final full discovery uses the checkout and a throwaway `JARVIS_HOME` under `70_LOGS`, with live mode off; it is not a clean-clone run. All mandatory disposable installer/deployment/backup/recovery tests remain unchanged and included. Source/tests/registry were committed and frozen before its final start. Subsequent changes are documentation/evidence only.

## Findings and dispositions

### F1 — MEDIUM — CONFIRMED corrected in repository source

Locations in corrected source: `20_SRC/jarvis_engine/project_guard.py:144` (`_doc_path`), `:163` (`_document_identity`) and `:255` (`_read_checked`); Board consumption `20_SRC/jarvis_gui/server.py:355`. The original reader returned synthetic private text through a multiply linked README and RESUME. The ordinary-content reader refused the same fixtures. No real confidential content was used.

Correction: `_doc_path` now requires an identifiable regular single-link file. `_read_checked` captures the validated identity before opening, then rechecks descriptor link count/file ID, canonical handle location, ancestor/file reparse/containment, size and timestamps before and after reading. It refuses detected replacement/mutation/new links before returning bytes. Windows handle-location failure and missing identity fail closed. Windows ctime comparisons are within each stat source because lstat/fstat have different semantics on this host. Existing allowlists, limits, ordinary-content policy and GUI error handling remain intact. Internal About reads share the stronger guard. No permissions or mandatory checks were weakened.

Evidence: `70_LOGS/correction_20261101_probe.py` loads the original guard directly from `fad4923` without changing checkout source. Its output confirms original acceptance of README/RESUME aliases and corrected/ordinary-content refusal. Automated `40_TESTS/test_project_document_security.py` covers normal reads and HTTP, hard-linked README/RESUME guard/HTTP/collection refusal, missing documents, traversal/allowlist refusal, symlink refusal where available, ordinary-content behavior, same-path replacement, hard links created during opening/reading, wrong opened identity despite a matching path string, normal in-place editing, mutation during reading and failed/unavailable identity checks. Existing guard suite exercises real junctions and linked ancestors.

Recommended disposition: close F1 for corrected source. Installed v1.1.1 retains the original implementation until separately authorized patch deployment; do not mark the installation remediated. Stat revalidation is not an atomic content snapshot or sandbox against a hostile same-user process restoring metadata between checks.

### F2 — LOW — CONFIRMED prior documentation corrections retained

Read current README, RELEASES, Jarvis PROJECT_ABOUT entry and historical release plan header. They still distinguish recorded v1.1.1 installation from fresh live acceptance and excluded integrations from enabled functionality. `confirmed:false` remains in About. No rewrite of those accurate records was needed; historical decisions/handoffs remain. Master inventory receives only F1 status and explicit F3 acceptance clarification.

### F3 — LOW — CONFIRMED, deferred requirement retained

`20_SRC/jarvis_engine/project_dispatch.py:189` still records `done` from exit zero without validating task outcome. A fresh disposable fake-process probe completed with zero exit and unchanged project bytes, reproducing that distinction. Production core creation is gated by `release_policy.INTEGRATION_PREVIEWS=False`; HTTP deferred routes and served static assets prevent exposing this draft result as current project task completion. Manager release tests verify route refusal and disabled assets. Workspace copy explicitly says dispatch is disabled. No dispatch code or gate was changed or enabled.

The master Project Execution Engine requirements now explicitly distinguish process completion, validation success and verified task completion. Immutable validation, failing-before/passing-after evidence, wrong/no-edit refusal and verifier-owned completion remain required for the future fixture slice. This correction pass does not implement that engine.

## Commands and evidence

All commands are from repository root except the focused multi-module command, run from `40_TESTS`. Redirection targets `70_LOGS`; full output is retained unchanged.

| Command | Result / log |
|---|---|
| `python -B 70_LOGS/correction_20261101_probe.py` | Original vulnerable reader accepts both synthetic aliases; corrected and ordinary reader refuse. `correction_20261101_probe.txt` |
| `python -B -m unittest discover -s 40_TESTS -p test_project_document_security.py -v` | 14 total: 13 passed, 1 privilege skip. `correction_20261101_documents_final.txt` |
| `python -B -m unittest test_project_document_security test_gui_guard test_project_content test_gui_collect test_gui_v02 test_gui_step4 test_manager_release test_runtime_pin test_runtime_registry test_a106_release_names -v` | 173 total: 171 passed, 2 privilege skips, 58.102s, exit 0. `correction_20261101_focused_pinned.txt` |
| `python -I -B 30_SCRIPTS/repin_services.py --write` | Refreshed exactly seven required service hashes; no policy changes. Commit `36ede4f` |
| `$env:JARVIS_HOME = 'T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\correction_20261101_disposable_home'; powershell -NoProfile -ExecutionPolicy Bypass -File 30_SCRIPTS/run-test-suite.ps1 -Log 70_LOGS/correction_20261101_full_final.txt` | Stopped before completion after discovering optional real-host read-only dry run; no full qualification claim |
| `python -B 70_LOGS/correction_20261101_run_disposable.py` | Final full non-live discovery: 1,390 total, 1,372 passed, 18 skipped, 0 failures/errors; 751.962s tests, 754.282s harness; exit 0, throwaway runtime cleanup confirmed. `correction_20261101_full_disposable.txt` |
| `python -B 70_LOGS/correction_20261101_dispatch_probe.py` | Exit zero produces draft `done` with unchanged fixture; production previews false. `correction_20261101_dispatch_probe.txt` |
| `git diff --check` | Source/docs whitespace verification; raw evidence logs may retain unittest trailing spaces |

Full-suite skips: five optional legacy dependency/hardware/network cases; three file-symlink privilege cases; nine opt-in real AITOOLS-root cases (eight GUI, one watcher); one explicitly excluded actual-host installer dry run. Mandatory disposable deployment, installer, encrypted backup, recovery, database, rollback, Board, content, GUI/API, runtime-pin and release/security suites ran and passed. Existing Edge browser regressions ran with disposable profiles. This does not establish real provider/device acceptance or a clean-clone/full staged release qualification.

Failures retained: initial new 11-test suite had two HTTP subtest failures because the synthetic project lacked a `.git` entry; fixture corrected without weakening expectations (`documents_initial`). Initial broad 158-test run had five failures caused by cross-source Windows ctime comparison (`focused`); corrected and covered by legitimate-edit regression. Next 158-test run had one top-level failure from nested release checks refusing stale registry hashes (`focused_final`); seven hashes regenerated with the existing builder tool and committed. Initial full run `correction_20261101_full.txt` at `97d69b7` was stopped using only its identified owned process tree after that known pin omission; it has no passing or completed qualification claim. The second full attempt (`full_final`) at `36ede4f` had no reported failure at interruption, but included the unintended read-only host test noted above. Final disposable discovery supersedes both interrupted attempts without removing evidence. Only the optional actual-host class is skipped by the recorded harness; mandatory security/database/backup/release/rollback cases are unchanged.

## Independent recheck

Separate agent reviewed final source and executed 46 unique tests: 44 passed, two symlink-privilege skips. It independently checked mutation/identity-error refusal, normal edited-document acceptance, GUI guards, ordinary content, disabled release gates/recovery, runtime pins and the exact guard/test equality between `97d69b7` and `36ede4f`. Its scoped verdict is READY: `AUDIT_20261101_document_security_recheck.md`. This is same-model separate-agent review, not Claude/different-model attestation. Different-model review remains deferred; full suite here is builder evidence.

The reviewer also independently inspected the final discovery helper and ran a sentinel probe proving the optional host class skips before setup, while all other discovery remains intact (`recheck_20261101_harness_scope.py/.txt`). Final builder review found no source/scripts/tests difference from `36ede4f`, every service hash current, and no change to the original audit or accurate F2 release/About records. F3 production gates and process-only semantics remain as reproduced.

## What works and remaining limitations

Confirmed: demonstrated hard-link aliases are refused, legitimate documents still serve, ordinary-content refusal remains, junction protections and production dispatch gates remain. No dependency/schema/release-policy changes. Required registry hashes match changed source rather than bypassing checks.

Unverified/deferred: file-symlink cases need privilege on this host; rerun the same suites under an authorized symlink-capable account to settle. Current installed bytes/health/backup key, real providers, external dispatch and host recovery are outside this task. Settle installed remediation only through the separately authorized final artifact/preflight/manifest/health/Board checks in `10_DOCS/RELEASE_PLAN_20261101_v112_security_patch.md`. No formal proof of all race schedules or same-user adversarial mutation is claimed.

Recommend a narrow v1.1.2 security patch after qualification. Deployment plan is separate and unexecuted. Next feature milestone remains Claude collaboration on the fixture-only Project Execution Engine contract, isolation and verifier; existing autonomy decisions are unchanged.

## Exact changed-file inventory and commits

Implementation: `20_SRC/jarvis_engine/project_guard.py`, `40_TESTS/test_project_document_security.py` (`97d69b7`); mandatory pins: `20_SRC/jarvis_engine/registry.json` (`36ede4f`). Exact documentation paths:

- `RESUME.md`
- `10_DOCS/JARVIS_MASTER_CAPABILITIES_AND_ROADMAP_20261101.md`
- `10_DOCS/RELEASE_PLAN_20261101_v112_security_patch.md`
- `50_HANDOFF/HANDOFF_20261101_v111_audit_corrections.md`
- `60_AUDIT/AUDIT_20261101_document_security_recheck.md`
- `60_AUDIT/AUDIT_20261101_v111_corrections.md`

Evidence files are explicitly staged from `70_LOGS`; final Git commit inventory is authoritative for individual raw logs/probes. Original independent full-system report is unchanged.

Whitespace: source/document checks pass. Staged raw logs contain trailing spaces emitted by unittest, including interrupted progress lines; these are retained unchanged as evidence, not represented as a clean raw-log whitespace check. `correction_20261101_staged_whitespace.txt` records that check.

Normal push and final remote identity verification are recorded in the completion response; no tag, new installation or deployment is authorized or performed.
