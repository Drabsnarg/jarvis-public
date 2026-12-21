# A1-06 Manual Verification Report

**Date:** 2026-10-25
**Reviewer:** Manual review assisted by ChatGPT; not a Codex audit
**Repository:** `T:\010_AITOOLS\JARVIS-ENGINE`
**Reviewed HEAD:** `dd87c3a` (`Handoff: A1-06`)
**Baseline release:** `v1.0.0` at `96ec8b1`
**Prior Codex audit:** `60_AUDIT/AUDIT_20261022_a1-reaudit.md`, audited HEAD `406272b61c8b2396eb06a90e8b15347cc3f6084c`
**Verdict: MANUAL VERIFICATION PASSED FOR EXERCISED CASES; INDEPENDENT RELEASE AUDIT PENDING.**

## 1. Purpose and scope

Document the A1-06 staged-release path failure, the subsequent source fix, and observed testing. This is an evidence handoff, **not** a READY Codex audit or permission to bypass the release qualification gate.

Production-code review covers `20_SRC/jarvis_gui/about.py`, `20_SRC/jarvis_gui/guard.py`, and the changed tree-pin in `20_SRC/jarvis_engine/registry.json`. A new test runner (`30_SCRIPTS/run-test-suite.ps1`) and regression tests (`40_TESTS/test_a106_release_names.py`) were exercised, but this report is not a complete independent audit of every line of those files.

## 2. Failure reproduced in the existing release

Deployment command: `./30_SCRIPTS/deploy-jarvis.ps1 -Tag v1.0.0`.

The release failed at **D4 tests**: `the release's tests exited 1`. Evidence log: `C:\Jarvis\scratch\u4-v1.0.0-20261025-160317\release_tests.txt`.

The log reported **922 tests in 368.190 seconds; one failure, 16 skipped**. The failed test was `test_gui_v02.AboutPriority.test_real_drafts_file_covers_fourteen_projects`, with:

```text
AssertionError: 'the descriptions file was not read: project name not allowed' != ''
```

The tagged `v1.0.0` guard treated `.staging-v1.0.0` as if it were an ordinary AITOOLS project name. Comparing the staged release to current source showed that the release lacked the later `_engine_dir` logic.

## 3. Change assessment

- `about.py`: defines a resolved `CODE_ROOT` and locates the internal `10_DOCS/PROJECT_ABOUT.json` relative to it. The path is fixed by the module, not an API-selected project path.
- `guard.py`: introduces `_engine_dir` and `_top_dir`, passing the internal-directory checker via the `top` argument through `_doc_path` and `_folder_dir`. Ordinary project reads still use `project_dir` and its `plain_name(pid)` rule. The internal read still follows checked-file access and post-open path verification.
- `registry.json`: updates the pinned SHA-256 for `aitools-watcher` because its approved package tree includes `jarvis_gui`.

**Review interpretation:** The observed change addresses release directory naming without intentionally broadening the externally exposed project document allowlist. A source diff review is not a proof of absence of all path or race vulnerabilities.

## 4. Evidence collected on 2026-10-25

| Check | Observed result |
|---|---|
| Release ancestry | `git merge-base --is-ancestor 96ec8b1 dd87c3a` returned success |
| Git HEAD and remote tracking | `dd87c3a (HEAD -> main, origin/main, origin/HEAD)` as observed locally; no fresh remote fetch verified |
| Targeted GUI regression | `test_gui_v02.py`: 40 tests, `OK`, 2.960 seconds |
| A1-06 targeted regression | `test_a106_release_names.py`: 9 tests, `OK`, 26.788 seconds |
| Full disposable staging-named clone | `run-test-suite.ps1 -Log 70_LOGS\v101_staging_tests.txt -CopyName .staging-v1.0.1` |
| Full suite result | 931 tests in 362.264 seconds, `OK (skipped=16)`, exit code 0; **915 passed and 16 skipped** |
| Staging cleanup | Runner logged successful removal of `%TEMP%\jarvis-suite-copy` |
| Registry tree pin | Calculated `tree_pin(root, packages)` matched registry SHA-256 exactly: `cbe6c7953ed37bbcaee62651384f7f1eed882eea975fa111b931b04267784f12` |

The A1-06 regressions include staging folder names, junction rejection, attempted post-check file swapping, ordinary project-name validation, and refusal to write drafts from a deployed-release layout. These are reported passing test cases, not independently reproduced attacks against a live deployment.

## 5. Release gate and remaining work

`30_SCRIPTS/jarvis_release.py` `qualify()` requires an annotated version tag carrying `Audit: 60_AUDIT/<file>.md` and `Tests: <N>`, a committed report whose parsed verdict is `READY`, an audited commit in the tag's ancestry, no changed code after that audited commit, and (when requested) agreement with GitHub's tag target.

The older Codex report has `READY` for audited HEAD `406272b...` and explicitly covers A1-01 through A1-05, **not A1-06**. The later release fixes include code and tests; the previous audit must not be presented as approval of `dd87c3a`.

**Pending before deployment:**

1. Independent Codex review of A1-06, including complete new test-runner and regression-test source, filesystem safeguards, and the registry change; record an authentic verdict tied to an exact commit SHA.
2. Confirm the intended release commit, Git working-tree state, and any changes since this manual review; rerun tests if source changes.
3. Create a new annotated release tag only after its applicable audit requirements are met, with the verified test count; publish and independently confirm the corresponding remote tag.
4. Qualify and deploy using the existing protected workflow; perform actual operational acceptance checks after deployment.

**Unverified:** Live engine startup; complete deployed go-live checks; GitHub release tag `v1.0.1`; full independent security audit; behavior outside the tested cases.

## 6. Final disposition

**MANUAL VERIFICATION: PASS for the supplied diff and executed test cases.**
**RELEASE QUALIFICATION: PENDING.**
**CODEX AUDIT: NOT PERFORMED FOR A1-06.**
**DEPLOYMENT: NOT AUTHORIZED BY THIS REPORT.**
