# v1.1.2 security patch qualification

## Verdict

**READY** for the established, gated local release procedure under CJ's current release-engineer request and D67. This admits the candidate to immutable tagging and the installer; it does not assert that staged D4, installation or post-install acceptance has already completed. D4, preflight, backup, startup and rollback gates remain unchanged and mandatory. The final installation result belongs to `AUDIT_20261101_v112_postinstall.md`.

Audited HEAD: `6f2b31a70333f73043cd875003ad44c98f7a20ec`

## Findings

No confirmed critical/high security, data-integrity or recovery blocker was found in this scoped review. No production code, release scripts or tests were edited during qualification.

### MEDIUM F1 — CONFIRMED corrected in candidate, pending installed acceptance

- Locations: `20_SRC/jarvis_engine/project_guard.py:144`, `:163`, `:255`; HTTP consumer `20_SRC/jarvis_gui/server.py:355`; regression `40_TESTS/test_project_document_security.py:1`.
- Original v1.1.1 accepts multiply linked documents. The candidate requires a regular single-link identifiable file and revalidates descriptor identity, location and entry metadata before and after reading. Detected replacement, mutation, identity failure and new hard links refuse before returning bytes.
- Fresh candidate probe verifies ordinary README/RESUME guard reads and HTTP 200, then synthetic hard-link refusal and HTTP 404 without private fixture text. Focused tests cover opening/reading races and adjacent Board/content/API/runtime boundaries.
- Recommended disposition: close installed F1 only after promotion, manifest/health acceptance and the installed-artifact/running-Board probes. This is metadata revalidation, not an atomic snapshot or a sandbox against hostile same-user processes.

## Scope and identity

Confirmed workspace `T:\010_AITOOLS\JARVIS-ENGINE`, drive label exactly `AITOOLS`; file/command/network access available and GitHub remote main equals the audited HEAD. Initial tracked state clean; pre-existing untracked Aider artifacts/cache and `da` preserved. CJ's newer request explicitly authorizes the installed-system access and local deployment required here, superseding conflicting historical no-deployment scope. No archive access or other-project changes.

Exact executable diff from v1.1.1 (`541d746fbad9eda721d25d8564832d980211337e`): only `project_guard.py`, seven hash values in `registry.json`, and new `test_project_document_security.py`. Registry normalization confirms no non-hash policy change. All hashes recompute as current. No scripts/dependency/schema/integration changes. All source/scripts/tests equal corrected `36ede4f9dfd6c2f9448896d0474ae05bb39f7459`. The additional repository changes are audit/documentation/evidence, including F2's factual README/About corrections; the full inventory and executable diff are retained in `70_LOGS/release_20261101_v112_*diff*.txt`.

## What works

- Fresh clean focused invocation: 164 total, 162 passed, two Windows symlink-privilege skips, exit 0, 38.711 seconds. `release_20261101_v112_focused_final.txt`.
- Additional backup failure/snapshot/restore fixtures: 25 passed, no skips, exit 0, 19.609 seconds. `release_20261101_v112_recovery_fixtures.txt`.
- The initial broader invocation also executes database, backup, release-name and PowerShell deploy/recovery/installer/encrypted-recovery fixtures. Its command mistakenly included nonexistent `test_manager_recovery`; this loader error is operator error and the overall invocation must not be called passing. Actual manager recovery cases reside in `test_manager_release` and pass in the clean focused invocation. Full initial output is preserved as `release_20261101_v112_targeted.txt`; final D4 must independently pass all actual discovered tests.
- Exact initial result: 221 total, 217 passed, three privilege skips, one nonexistent-module loader error, 226.571 seconds, exit 1. Both PowerShell 5.1 and 7 explicitly report PASS: deploy 40 checks, recovery 26, installer 96, encrypted backup/restore 42. These per-fixture passes do not change the initial command's failed status.
- Fresh discovery: 1,390 tests, no loader errors. Immutable tag must declare `Tests: 1390`, including skips, and unchanged D4 must enforce exactly that count.
- Installed baseline v1.1.1 manifest VERIFIED, commit matches its published peeled tag; prior v1.1.0 manifest VERIFIED. Current database `ok`, schema 22; core/dashboard running, green, unpaused.
- Credential Manager recovery key available and valid; never printed or persisted. Latest nightly archive `C:\JarvisBackup\jarvis-backup-20261101-020000.jvbk` authenticates with that key, 416,424 bytes, SHA256 `012864eaef208f5e856c436ba56213c87a0ea91378c51ee5f9cbecb78ce2a02a`.
- Existing pre-v1.1.1 database integrity `ok`, schema 22; companion manager ZIP CRC valid. No incomplete restore marker. Installer must create a fresh matched pre-v1.1.2 backup while stopped and preserve v1.1.1 as the immediate previous release.

Recovery helper initial assertion used the first migration row rather than MAX(version); corrected helper follows the release tool's schema query and passes. Initial output and corrected result are both retained. This was an evidence-helper error, not corrupt data or a product change.

## What could not be checked / deferred review

Different-model/Claude independent review remains explicitly deferred under D67. Existing same-model separate-agent F1 review is historical evidence, not a new independent review for this release. Full staged D4 is still mandatory; no historical test pass substitutes for it. File-symlink privilege remains unavailable: rerun skipped tests under an authorized symlink-capable account. No destructive recovery drill on the installed home, real provider/device acceptance, integration enablement or new feature development is included.

## Required deployment and acceptance

Use an unused annotated `v1.1.2` tag naming this report and `Tests: 1390`; push normally and verify remote peeled identity with the existing qualifier. Run `install-jarvis.ps1 -Tag v1.1.2` without Apply, then its unchanged `-Apply` procedure. It stages/verifies the immutable source, runs D4 on disposable state before promotion, stops the engine, takes matched DB/manager backups, switches and checks startup. Stop on mandatory gate failures; never move a tag or overwrite a release folder.

After success verify installed identity/manifests, previous v1.1.1, health, live/predeploy database integrity/schema, manager snapshot hashes and the exact installed document guard/HTTP behavior. Confirm disabled integration routes. Record concrete install log, backup paths and tested rollback procedure in the post-install report. Until those results exist, this file makes no completed-deployment claim.
