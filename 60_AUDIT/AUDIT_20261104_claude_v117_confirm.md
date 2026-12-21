# Audit: v1.1.7 release-gate confirmation, different-model (rule A8)

Auditor: Claude Code, Opus (role swap under D35; Codex built v1.1.7). Date: 2026-11-04.
Follows `60_AUDIT/AUDIT_20261104_claude_v117_release_gate.md`, which stays the full evidence record. This report closes M1 and records CJ's rulings. It is not an install approval.

## 1. Verdict

**READY**

Audited HEAD: 2b4f0a8f582b17761b3a2c3492403c5068c43117

The three symlink security tests that kept the first audit from READY have now run and passed, and CJ has accepted the two LOW code defects for this release. This verdict covers 2b4f0a8's code, tests and gate inheritance only. The pre-install prerequisites and remaining §10.2 steps in the first audit still apply.

## 2. Findings

No new findings.

### Closed

**M1, file-symlink security tests: CLOSED. CONFIRMED.** CJ turned Developer Mode on temporarily for this rerun (`AllowDevelopmentWithoutDevLicense` read as 1 before the run). All three tests ran and passed:

| Test | Log line | Result |
|---|---|---|
| `test_engine_db.FinalFile.test_final_file_symlink` | 1266 | ok |
| `test_gui_guard.ResumeSymlink.test_resume_symlink_refused_by_collection_and_serving` | 1559 | ok |
| `test_project_document_security.Documents.test_file_symlink_refused_where_supported` | 2752 | ok |

### Accepted known defects for v1.1.7

CJ accepted both on 2026-11-04, to be fixed in the next candidate. They are accepted, not fixed. §10.2 says every finding is fixed and rechecked at the final SHA, so this acceptance is CJ's explicit ruling on that item, recorded here rather than treated as a fix.

| ID | Severity | Defect | Accepted by | Date | Fix in |
|---|---|---|---|---|---|
| L1 | LOW | `shutdown()` can leave the DB open, and remaining services unstopped, if `sup.stop_all` or `project_dispatcher.close` raises (`20_SRC/jarvis_engine/core.py:385-390`). If startup and bookkeeping both fail, the startup error shows only as chained context. | CJ | 2026-11-04 | Next candidate |
| L2 | LOW | Reading `recorded` while another thread appends can raise `RuntimeError` (`core.py:73`). Tests only; production has no reader. | CJ | 2026-11-04 | Next candidate |

### Other rulings

- **L3, release plan predates D68/D69:** OPEN. CJ ruled it is fixed in a separate docs-only pass before install. `10_DOCS/` is on the qualifier's allowlist, so that pass does not change the candidate.
- **L4/K3, wording fix in `20_SRC/jarvis_gui/README.md:150`:** HELD until after v1.1.7, by CJ's ruling. Editing it earlier would void this candidate.

## 3. What works

### Rerun, CONFIRMED

Run with `30_SCRIPTS/run-test-suite.ps1 -CopyName audit-v117-symlink` in the guarded disposable C: clone.

| Commit | Total | Passed | Skipped | Failed | Duration | Exit | Cleanup |
|---|---|---|---|---|---|---|---|
| `5b85817` | 1,448 | 1,433 | 15 | 0 | 870.183 s | 0 | Removed |

- **Log path:** `70_LOGS/audit_v117_symlink_rerun.txt`
- **Log SHA-256:** `0700e5845553e3c2b3cf5ead0a9e7fb6b2f6d31af81be3b25e80ca0c0297fafe`

The log is gitignored and stays on this machine, so it is not in the pushed commit.

**Candidate identity.** `git diff 2b4f0a8 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` was empty before the run, so the release trees at `5b85817` are identical to the candidate and this run tests the candidate's code. The only commit added since the first audit is that audit's report.

**Skips.** The 15 remaining are the first audit's 18 minus exactly these three symlink tests, confirmed by comparing the two logs. No other symlink-gated test exists in `40_TESTS`. The 15 are: 9 live tests, opt-in and excluded from D4 by design; the real installer dry run, covered by the host dry run; and 5 legacy tests not in the release path.

## 4. What could not be checked

- **Tag qualification:** still untested, because no tag exists. Settling test, once a real tag exists: `python -I -B 30_SCRIPTS\jarvis_release.py qualify --repo . --tag v1.1.7 --remote-check`. The tag must point at a commit that contains this file, so not 2b4f0a8 itself, and name this audit with `Tests: 1448`.
- **Installed state, the real host dry run and the live tests:** unchanged from the first audit, and outside this session.
- **The symlink tests under the normal host setting:** they pass only with Developer Mode on, and CJ is turning it off after this run. They will skip again in later runs, including D4 during Apply. The tag's count stays 1,448 because skipped tests are still counted.

## 5. Still required before CJ can approve the install

This verdict does not clear these. Details are in sections 5 and 6 of the first audit.

- L3 docs-only pass.
- 1-1, recovery playbook register, and 1-6, installed-state read (pre-install prerequisites for CJ).
- Immutable v1.1.7 tag and `qualify --remote-check`.
- Hashes for the tagged commit, host dry run, target and material state, verified rollback target, verified backup, and risk statement.
- CJ's exact approval, immediately before install.
- Post-release verification.
