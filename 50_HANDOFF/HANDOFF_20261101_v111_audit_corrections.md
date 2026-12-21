# F1 document-read correction and F2/F3 regression handoff

Source: `36ede4f9dfd6c2f9448896d0474ae05bb39f7459`, following focused guard/tests `97d69b7`. CJ explicitly authorized builder modifications for the confirmed audit findings. No release tag, installation or deployment performed; installed v1.1.1 remains unchanged.

## What changed and why

CONFIRMED F1 remediation: document reads now reject hard links before opening, compare opened-file identity/link count/path and entry/ancestor containment before reading, and recheck after reading before returning bytes. Required identity/location failures refuse. Windows lstat/fstat ctime is compared within each source to avoid false refusal of legitimate edits. Ordinary-content boundary and permissions are unchanged. The registry's seven service hashes were regenerated with the existing tool so security pins continue to enforce committed source.

Changed production files: `20_SRC/jarvis_engine/project_guard.py` and `registry.json`. New tests: `40_TESTS/test_project_document_security.py`. Documentation/evidence inventory and exact commands/results are in `60_AUDIT/AUDIT_20261101_v111_corrections.md`; independent recheck is `60_AUDIT/AUDIT_20261101_document_security_recheck.md`. Master capabilities, RESUME and the separate v1.1.2 qualification/deployment plan contain current factual status. Original audit and historical decisions are intact.

## How to run and verify

From root: `python -B -m unittest discover -s 40_TESTS -p test_project_document_security.py -v`. This tests disposable synthetic README/RESUME hard links, actual Board HTTP refusal, collection, normal edited files, missing/traversal/symlink behavior, identity failures and opening/read races. No real confidential fixtures. Before/after reproduction: `python -B 70_LOGS/correction_20261101_probe.py` compares the original committed module to current source without altering checkout files. Full commands and failed attempts remain in the correction report and raw logs.

CONFIRMED focused regression: 173 total, 171 passed, 2 privilege skips. Independent separate-agent coverage: 46 unique tests, 44 passed, 2 privilege skips, scoped READY on final source and pins. Broader final suite result belongs to the correction report, not to independent review.

CONFIRMED final full discovery: 1,390 total, 1,372 passed, 18 skipped, zero failures/errors, exit 0, 751.962s; runtime cleanup confirmed. Command: `python -B 70_LOGS/correction_20261101_run_disposable.py`. All mandatory disposable checks remain included. This is checkout-based discovery with the optional actual-host installer class explicitly skipped before setup; helper exclusion was independently inspected and sentinel-tested. An earlier interrupted normal checkout run included that host read-only dry run, which passed without Apply; this scope lapse and both interruptions are recorded honestly in the correction report. No completed qualification claim for either interruption.

## F2, F3 and limits

F2's accurate README/release/About corrections remain unchanged. F3's disabled dispatcher still records draft `done` for exit zero; a fresh fake-process/no-change probe confirms it. Core, HTTP and served-asset production gates remain disabled. The roadmap requires separate process completion, validation success and verified task completion; no execution engine implemented.

Different-model/Claude review is deferred. Symlink privilege is unavailable; actual junction cases run. No atomic file snapshot/OS sandbox claim, live installation verification, real provider acceptance or destructive recovery drill. Original v1.1.1 remains vulnerable until a separately authorized corrected release is deployed.

Next: qualify the proposed narrow v1.1.2 security patch; deployment is excluded from this request. Afterward, agree with Claude on the existing fixture-only execution-engine proposal. Preserve unrelated Aider files and `da`.
