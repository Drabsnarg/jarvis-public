# Maintenance candidate handoff — 2026-11-02

**Qualification follow-up:** CJ explicitly authorized guarded C: fixtures. Full
clean copy at `ef5e82a`: 1,448 total, 1,430 passed, 18 skipped, zero failures/errors,
exit 0, owned cleanup confirmed. Independent C: safety: 66 total, 65 passed, one
privilege skip; both PowerShell versions pass the selected native gates.
See [current qualification](../60_AUDIT/AUDIT_20261102_maintenance_qualification.md).
The earlier pending-authority checkpoint below is preserved; production remains
untouched and packaging verification is recorded separately.

**Final isolated package result:** candidate `0262384` passed unchanged
qualify/stage/manifest checks and staged D4: 1,448 total, 1,430 passed, 18 skipped,
zero failures/errors, 909.528 s, exit 0. Post-test manifest/runtime/seven service
pins verify; ownership marker/shared cleanup guard passed and the base is absent.
The v1.1.7 tag was fixture-only and was removed with its disposable clone.
No official project/GitHub tag or production operation was performed. Recommended
next step is the separate production preflight/release review described in the
[v1.1.7 plan](../10_DOCS/RELEASE_PLAN_20261102_maintenance.md), without new features.

## Scope and status

CJ authorizes scoped maintenance-builder source/tests/documentation work and
independent review under a strict feature freeze. Baseline `2f57ebc`, latest
published tag v1.1.6→`4e1a2d7`. No installed release, credentials, actual Tailscale
state or archive was accessed/changed; RESUME remains builder-owned/unmodified.

Frozen candidate commit: `9fcfc9257910249cc30ede3352d1411022a8a024`.
Source matches the reviewed LF hash below; subsequent audit/handoff disposition
edits do not constitute full regression or release qualification.

**Candidate is not release-qualified.** Supported full clean-copy/C: safety
fixtures await CJ's narrow exception to AGENTS.md project-only scope. No gate
was waived, release tag created, production installer preflight/Apply performed
or deployment proposed as ready.

## Changes and rationale

- `20_SRC/jarvis_engine/core.py`: limit duplicate diagnostic events to1,024;
  preserve all durable SQLite events/callbacks. Handle missing supervisor during
  partial-startup cleanup and close DB after shutdown bookkeeping exceptions.
- `registry.json`: regenerate seven service hashes using existing repinner;
  independent normalized JSON comparison proves every non-hash policy unchanged.
- New `test_core_event_retention.py` and `test_core_cleanup.py`: five regressions
  use real migrated in-memory SQLite, actual Worker thread and injected failures.
  `test_tasks.py` converts diagnostic deque to list for its existing slice.
- Rewrite root README as current entry point; add `10_DOCS/ENGINEERING_GUIDE.md`
  for architecture, config/security, commands, release/test workflow, access,
  recovery/troubleshooting and documentation map. Add dated superseding prefixes
  to releases/private qualification/GUI README/scripts README. Preserve history.
- Audits/evidence in `60_AUDIT`/`70_LOGS`; unrelated Aider artifacts/`da` unchanged.

## Verification

**CONFIRMED:** builder119total/118passed/1privilege skip, exit0; independent103
distinct/102passed/1skip, scoped source READY conditional on mandatory gates.
All five new tests fail baseline. No counts are added across overlapping runs.
Final reviewed core LF SHA256
`62806fb683761ef5c863647095a739c0a5533fec02d307bbd611e5cfb2741219`.
Separate reviewer is same-model Codex, not a Claude/different-model attestation.

Synthetic100,000log-event retained allocation22,392,704→230,400bytes, not production
RSS. Fresh synthetic backend60/60reads200; fixture cleanup leaves one Python
thread and empty scratch. Existing Edge tests cover sphere refresh/private UI
behavior; no physical-phone/TLS/GPU/model-workload performance claim.

First T:-TEMP157test attempt reported5failure records/1error/2skips from existing
C:-fixture preconditions. Preserve `70_LOGS/maintenance_builder_focused.txt`;
don't "fix" security guards/tests for T: or count the selected119run as full gate.

Details, evidence files and remaining risks:
[maintenance audit](../60_AUDIT/AUDIT_20261102_maintenance.md),
[independent report](../60_AUDIT/AUDIT_20261102_maintenance_independent.md).

## Reproduce / next action

Within project-only scope: `python -B -m unittest discover -s 40_TESTS -p
test_core_event_retention.py -v` and equivalent `test_core_cleanup.py`; no runtime
folders or providers. Supported full gate needs guarded C: TEMP authorization:
`powershell -NoProfile -ExecutionPolicy Bypass -File 30_SCRIPTS/run-test-suite.ps1
-CopyName maintenance-20261102 -Log 70_LOGS/maintenance_full_clean.txt`.

CJ's one pending action: authorize disposable C: test fixtures; then the builder
runs exact frozen source through full clean-copy and applicable mandatory safety
gates, records actual results/cleanup, and resolves any failures before release
qualification. Do not change production or Serve to complete repository maintenance.
