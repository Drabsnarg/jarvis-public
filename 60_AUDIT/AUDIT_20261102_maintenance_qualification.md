# Maintenance qualification — 2026-11-02

## Verdict

**READY** for repository maintenance and isolated package preparation. Exact-source
clean-copy and staged D4 regressions, mandatory disposable Windows/PowerShell
safety gates, post-test manifest/runtime/service-pin verification and owned cleanup
pass. Source and qualification evidence have separate-agent independent review;
no official tag, production preflight, installation or Tailscale change occurred.

Audited HEAD: `ef5e82a4ba83213c46befc5d4b982d4ef51cfafa`.

This supersedes the pending-fixture-authorization disposition in
[the original maintenance checkpoint](AUDIT_20261102_maintenance.md).
Its findings, earlier failed T: fixture attempt and evidence remain preserved.
Source fixes are unchanged from `9fcfc92`; later commits contain only the
qualifier-allowed documentation/evidence paths. Core LF-normalized SHA-256:
`62806fb683761ef5c863647095a739c0a5533fec02d307bbd611e5cfb2741219`.

## Findings

No unresolved CRITICAL/HIGH maintenance-source finding is established.

- **MEDIUM — CONFIRMED, corrected:** unlimited duplicate volatile event history
  is bounded to 1,024 diagnostics while all tested durable records/callbacks
  remain intact (`20_SRC/jarvis_engine/core.py:53,73,112,124`).
- **MEDIUM — CONFIRMED, corrected:** partial startup no longer accesses an absent
  supervisor during cleanup; covered shutdown bookkeeping failures close/reset
  the owned SQLite connection (`core.py:391–401`). Five new regressions fail
  baseline and pass candidate; no arbitrary exception-suppression claim.
- **MEDIUM — CONFIRMED, corrected documentation:** README/operational references
  now distinguish v1.1.6 installed evidence, private capability/default/host state,
  deferred integrations and future architecture. Dated corrections preserve
  historical audits/decisions. No live host fact was silently inferred.
- **LOW — CONFIRMED, retained debt:** early GUI/runtime module introductions and
  large route facades remain; the engineering source map explains current
  boundaries. No broad refactor or security/integrity-check removal was justified.

## What works — executed evidence

| Gate | Result |
|---|---|
| Existing full clean-copy runner, frozen HEAD | **1,448 total; 1,430 passed; 18 skipped; zero failures/errors; 912.002 s; exit 0** |
| Actual candidate staged D4 | **1,448 total; 1,430 passed; 18 skipped; zero failures/errors; 909.528 s; exit 0**; same test inventory, not additional unique coverage |
| Cleanup | Shared path guard accepted the owned base removal; fresh check confirms base absent |
| Prior builder focused coverage | 119 total, 118 passed, one privilege skip; overlaps full run |
| Independent C: safety recheck | 66 total, 65 passed, one privilege skip, 140.705 s, exit 0 |
| Independent unique executed coverage | 164 total, 162 passed, two distinct privilege skips across focused/C runs; do not add overlapping counts |
| Windows PowerShell 5.1 and PowerShell 7 | Each: deploy 40, recovery 26, installer 96, encrypted backup/restore 42 and suite-runner guard 23 native checks; these are contained in the Python totals |
| Source integrity | All seven service hashes independently recompute; registry excluding hash values is identical to baseline; no source/test change after review |

The full run used unchanged `30_SCRIPTS/run-test-suite.ps1 -CopyName
maintenance-20261102 -Log 70_LOGS/maintenance_full_clean.txt`, non-live, from
committed `ef5e82a`. Before creation, existing suite path guards verified ordinary
`C:\Users\cdreh\AppData\Local\Temp`, outside `C:\Jarvis`, with owned base absent.
The runner cloned without hard links, used synthetic runtime data and removed
only its newly created verified base. No unowned process was terminated.

The separate reviewer used a unique checked C: TEMP parent, separate from the
full runner's base, and independently executed database/data-root protections,
manager-file/schema recovery/matched rollback, new core regressions and native
PowerShell safety fixtures. Its parent/base cleanup is recorded complete. See
[independent final-review record](AUDIT_20261102_maintenance_independent.md).
This is independent separate-agent Codex work, not a Claude/different-model claim.

Evidence: `70_LOGS/maintenance_c_preflight.txt`, `maintenance_full_clean.txt`,
`maintenance_qualification_summary.json`, `maintenance_independent_c_safety.txt`,
`maintenance_independent_c_safety_meta.json`, earlier regression/profile logs.
All failed evidence is retained: original T: fixture-precondition failures and
the independent reviewer's two wrapper-only launch/redirection failures. Only
actual successful executions count as passing evidence. No test/guard was changed
or mandatory disposable safety case silently skipped.

The earlier T: fixture-precondition failures are settled by the unchanged test
cases passing on authorized C: fixtures, including independent real-resolver and
database cases. Their failed evidence was retained; no guard/test workaround
was introduced.

## Actual candidate packaging and staged D4

**CONFIRMED:** candidate documentation/evidence commit
`0262384afce6a423f66632a30874715630c246f8` has no source/test difference from the
audited HEAD. The reviewed harness required prior full-pass/cleanup evidence and
created a fresh base through the existing shared guards, outside `C:\Jarvis`,
with a unique ownership marker. It cloned that exact commit and created a
**test-only** v1.1.7 annotated tag solely inside the disposable clone. Unchanged
`jarvis_release.qualify` accepted READY audit/ancestry/test-count facts, and
`stage` checked every tagged file and wrote actual manifests. No official
project/GitHub tag or remote-release qualification is claimed.

The independent reviewer directly inspected the live staged fixture before D4
completion: actual source import/hash, manifest bytes/hashes, all seven pins and
unchanged qualifier facts matched. The parent's actual staged D4 then completed
with the counts above. Post-D4 `verify`, fixture-only `promote`, fresh-process
`release.runtime_check` and all seven service-pin recomputations passed. This
promotion is a rename inside the owned fixture; no production/current junction
was switched and no core or service was started as an installation.

Retained manifest SHA-256:
`641e2577aac5cca58bbec9224c3bf445be3682685e09fcd01c3dc6e6957acadf`.
Retained RELEASE.json SHA-256:
`99d35c6a052a340c33fd87d43bfef2ea9898524a481138d449822e1c8a658e36`.
The package wrapper returned exit0, checked the same ownership marker and shared
path guard before deletion, and removed only its owned base. A fresh read-only
check confirms the base absent; no unknown artifacts or unowned processes were
removed to obtain the result.

Evidence: `70_LOGS/maintenance_package_preflight.txt`,
`maintenance_package_stage.txt`, `maintenance_package_state.json`,
`maintenance_staged_MANIFEST.json`, `maintenance_staged_RELEASE.json`,
`maintenance_staged_d4.txt`, `maintenance_package_verified.json`,
`maintenance_package_cleanup.txt`, `maintenance_final_base_check.txt`,
`maintenance_independent_stage_probe.py`/`.json`, and the final independent report.
Full/staged raw-log SHA-256 and exact skip lists are in the qualification summary.

## Explicit skips and limits

The **18 existing skips in each full run** are enumerated verbatim, with log SHA-256,
in `70_LOGS/maintenance_qualification_summary.json`:

- Five legacy network/audio/spreadsheet dependency or hardware cases.
- Three Windows file-symlink cases requiring unavailable privilege.
- Eight opt-in live GUI checks against the real AITOOLS root and one opt-in live
  watcher check; no live-root access was enabled.
- One actual-host installer dry-run case, unavailable inside the C: clone because
  its preflight requires an AITOOLS checkout. Disposable installer preflight,
  deployment, backup, migration, restore and rollback cases execute and pass.

Skipped cases are not passed coverage. To settle symlink cases, rerun the existing
tests in an authorized Windows environment with file-symlink privileges. Live-root,
real-host installer, physical-phone, denied-device/ACL, production-session,
hardware GPU/power and real-model-load acceptance remain separately scoped work.
No dependency installation or privilege change was made to inflate coverage.

Current production identity/health and retained recovery material were not read
during this qualification. Earlier v1.1.6 installed evidence remains dated; no
current actual-host installer preflight, destructive restore/rollback drill or
deployment readiness is inferred from synthetic/fixture success.

## Release disposition

The proposed v1.1.7 scope and future host/rollback sequence are in
[the maintenance release plan](../10_DOCS/RELEASE_PLAN_20261102_maintenance.md).
The isolated clone's test-only tag exercised unchanged qualify/stage/manifest
and staged D4 with this READY source audit. That does not publish an official
release or authorize production Apply. A separately authorized release operation
must qualify its official immutable tag, run actual host preflight/recovery
checks and obtain CJ's approval before installation. No new feature is included.
