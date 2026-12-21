# Independent correction recheck — Board document boundary — 2026-11-01

## Verdict: READY (scoped source correction)

Original audit F1 is remediated in the reviewed source. No unresolved defect was confirmed in this correction path. This verdict covers the focused correction, not production deployment, live installation acceptance or a new full-system audit.

## Review identity and evidence boundary

Separate reviewer agent, distinct from the implementing agent, independently read the changed source and executed the checks below. The reviewer shares the builder's model family and inherited task context; this is not a Claude cross-audit, different-model approval or independent runtime attestation.

Read RESUME first, then newest handoff `50_HANDOFF/HANDOFF_20261031_holosphere_v111.md`; checked the original `60_AUDIT/AUDIT_20261101_v111_full_system.md`. Confirmed project location `T:\010_AITOOLS\JARVIS-ENGINE`, drive label exactly `AITOOLS`; file access and command execution available, network enabled but not needed by this focused review. Initial HEAD `fad492380d08ca983c47b019c2aeb5c724d31631`; initially reviewed the builder's uncommitted correction. Final reviewed source/tests commit: `97d69b7ad43f077b3e13155e0156ad94777de73b`. Final reviewed `project_guard.py` SHA256: `D9D518063BE5498C8F2D427F39113F7C23A3703D09D8CBEF0EA53F7B3B041C46`. Expanded document suite rerun at that HEAD passed; `git diff --exit-code 97d69b7ad43f077b3e13155e0156ad94777de73b -- 20_SRC 40_TESTS` was empty.

Only this report and `70_LOGS/recheck_20261101_*` evidence were written by the reviewer. Builder source/tests, original audit, Aider artifacts, `da`, live installation and archive remain untouched by this reviewer. New mutation fixtures live under project `70_LOGS` and clean themselves; existing suites use their established disposable temp roots.

## Findings and original-finding disposition

### F1 — MEDIUM — corrected — CONFIRMED

Locations: `20_SRC/jarvis_engine/project_guard.py:144`, `:163`, `:255`; GUI consumption `20_SRC/jarvis_gui/server.py:356`.

Read exact code path: `_doc_path` now refuses non-single-link documents and unavailable file identity before `_open`. `_read_checked` retains the pre-open file identity and checks both opened descriptor and current allowed path before reading and after reading; link count, file type/reparse status, device/inode, size, mtime and each stat source's own ctime are revalidated. Windows handle-path establishment remains mandatory. Full project/folder checks and canonical containment run again at each path recheck. A descriptor identity failure refuses the read. Bytes from detected mutation/new links are not returned. The ordinary-content boundary is unchanged.

Independent execution confirms real hard-linked README and RESUME documents refuse at guard, HTTP (404), and collection; legitimate documents still return HTTP 200. Opening replacement, a new hard link at opening, wrong opened identity despite a mocked matching path, a new link while reading, unavailable identity and missing handle location refuse. Existing real-junction tests passed; file symlinks could not be created with this account and explicitly skipped.

Recommended fix: none remaining for the demonstrated F1. Retain tests and the original historical audit. Qualification/deployment remains separate.

### Intermediate ctime compatibility failure — corrected — CONFIRMED

An independent additional probe changed synthetic content while a read handle was open: refusal succeeded, but a subsequent legitimate read failed in the first patch. The builder independently reported broader-suite failures from Windows lstat/fstat ctime semantics. The final patch compares common identity/size/mtime across stat sources and ctime within each source over time. Rerunning the probe confirms mutation still refuses, failed fstat still refuses, and the later legitimate read succeeds. Initial failure output remains `70_LOGS/recheck_20261101_extra_probe.txt`; final output is `70_LOGS/recheck_20261101_extra_probe_final.txt`.

### F2 — documentation corrections retained — CONFIRMED

Read current README, RELEASES opening evidence, Jarvis PROJECT_ABOUT entry and release-plan historical banner. They distinguish recorded v1.1.1 deployment from current unverified host state and excluded project/integration features from delivered manager behavior. Historical preparation details remain explicitly historical. No F2 regression found in these locations.

### F3 — deferred process-versus-task distinction retained — CONFIRMED

`project_dispatch.py:189` still maps exit zero to draft `done`, without validating requested task acceptance. `release_policy.py:6` is false; core dispatcher construction is gated by it at `core.py:207`. Production GET/POST gates refuse deferred dispatch and the served browser asset sets `JarvisProjectDispatch = null`. Independent `test_manager_release.py` execution verifies blocked GET/POST and no runtime invocation; no enabled current dispatch feature presents this draft result as verified task completion. The roadmap's future verifier/acceptance requirements remain necessary; no dispatcher enablement or execution-engine implementation is warranted by this recheck.

## What works: independently executed checks

All commands ran from the project root. Output redirection is to the named `70_LOGS` file.

| Exact command | Final result | Evidence |
|---|---|---|
| `python -B -m unittest discover -s 40_TESTS -p test_project_document_security.py -v` | 14 total, 13 passed, 1 skipped at committed HEAD | `recheck_20261101_documents_committed.txt` |
| `python -B -m unittest discover -s 40_TESTS -p test_gui_guard.py -v` | 10 total, 9 passed, 1 skipped | `recheck_20261101_guard_final.txt` |
| `python -B -m unittest discover -s 40_TESTS -p test_project_content.py -v` | 2 passed | `recheck_20261101_content.txt` |
| `python -B -m unittest discover -s 40_TESTS -p test_manager_release.py -v` | 10 passed | `recheck_20261101_release.txt` |
| `python -B 70_LOGS/recheck_20261101_extra_probe.py` | Mutation/failed identity refused, normal reread succeeded, fixture cleaned | `recheck_20261101_extra_probe_final.txt` |
| `git diff --check -- 20_SRC/jarvis_engine/project_guard.py 40_TESTS/test_project_document_security.py` | Passed | Terminal output, exit 0 |

The focused suite and guard suite were run before and after the ctime adjustment; final counts above supersede initial runs without discarding them. The expanded committed suite additionally tests normal in-place edits, mutation during read and fstat failure. These are 36 unique test cases, 34 passed and 2 privilege skips, plus the separate mutation probe. The full suite is the builder's separate evidence, not independently rerun by this reviewer.

## What could not be checked

- File-symlink privilege is unavailable (`WinError 1314`). Settle with the same guard and document suites on an account authorized to create file symlinks; junctions were exercised here.
- No live installation, confidential files, other AITOOLS project, deployment, release tag, live restoration or provider account was accessed. Installed v1.1.1 remains historically vulnerable until a separately authorized corrected release is deployed.
- Stat/path revalidation is not an atomic content snapshot or an OS sandbox against a malicious same-user process that can modify files and restore metadata between observations. No such stronger guarantee is claimed; the demonstrated hard-link alias and tested replacement races are refused.
- Different-model/Claude review remains deferred; this is a separate-agent focused recheck using the available inherited model.

## Final source/pin addendum — `36ede4f`

Final source HEAD independently checked: `36ede4f9dfd6c2f9448896d0474ae05bb39f7459`. Its sole difference from `97d69b7` is seven service SHA256 values in `20_SRC/jarvis_engine/registry.json`. `git diff --exit-code 97d69b7 36ede4f -- 20_SRC/jarvis_engine/project_guard.py 40_TESTS/test_project_document_security.py` is empty: reviewed correction and regression tests are unchanged.

Independently ran `python -I -B 30_SCRIPTS/repin_services.py` without `--write`: **every service pin is current**, recorded in `70_LOGS/recheck_20261101_pins.txt`. Also ran `python -B -m unittest discover -s 40_TESTS -p test_runtime_pin.py -v`: **10 tests passed**, recorded in `70_LOGS/recheck_20261101_runtime_pin.txt`. Diff inspection confirms only hashes changed, with no pin-policy or permission relaxation. Including this suite, independent unique coverage is 46 tests: 44 passed, 2 privilege skips.

The builder reported its broader focused check detected stale service pins after the source edit and that its initial full run at `97d69b7` was stopped before completion, then restarted at `36ede4f`. Those interrupted/full-suite outcomes belong to builder evidence and are not independently claimed here. This addendum verifies the mandatory pin refresh with the existing guard intact; no bypass was introduced. Scoped READY applies to this final source HEAD, without claiming a fresh independent full suite.

## Disposable full-discovery harness scope recheck

The builder subsequently reported that running the existing full runner directly from this AITOOLS checkout activated the optional `test_install_real_dryrun.RealInstallerDryRun`, including its actual-host read-only setup and no-apply installer checks. The builder reports that case passed without installation changes, then stopped that full run and replaced it with a disposable non-live harness. This is builder-reported host access, not independent verification of host state; this reviewer's own no-live-installation-access claim remains unchanged.

Independently inspected `70_LOGS/correction_20261101_run_disposable.py` and `40_TESTS/test_install_real_dryrun.py`. The helper sets a throwaway `JARVIS_HOME`, clears GUI live mode, applies `unittest.skip` to exactly the optional `RealInstallerDryRun` class, then uses ordinary full unittest discovery without filtering other tests. The target module's host operations are in setup/test methods rather than its module-level definitions. No mandatory disposable installer, deployment, recovery, encrypted-backup, database or rollback gate is excluded or modified by this helper. `git diff --exit-code 36ede4f -- 20_SRC 30_SCRIPTS 40_TESTS` is empty.

Ran `python -B 70_LOGS/recheck_20261101_harness_scope.py`, which applies the same class skip and replaces `setUpClass` with a sentinel that raises if invoked. Result: the one optional case is explicitly skipped, `setUpClass` is never called, and no actual-host setup/full suite executes. Evidence: `70_LOGS/recheck_20261101_harness_scope.txt`. This verifies exclusion before host setup, not merely skipping inside the test method. The helper does not weaken a production release gate; its explicit optional host exclusion must remain visible in the builder's full-suite result and future release qualification must follow its own authorized host/installer requirements.
