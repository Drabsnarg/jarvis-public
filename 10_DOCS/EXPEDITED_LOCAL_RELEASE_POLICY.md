# Risk-based local release policy

## D92 — active release classes, 2026-11-10

D92 supersedes any rule that every feature, patch, or local release automatically
requires the complete suite and an independent audit. It extends the existing
expedited local release path; it does not create a route around installation,
integrity, backup, rollback, containment, credential, Gmail-preview, or recovery
protections. It also supersedes D91's automatic full-suite and different-model
review requirement for every combined local candidate. D91's authorization,
installation approval, privacy, and security limits remain active. Version
numbers do not determine risk.

### Release classes

| Class | Use | Required evidence |
|---|---|---|
| **Rapid** | An isolated, reversible change with a confidently mapped impact surface. In the current classifier, this is a single `jarvis_gui/static/` component or documentation-only change. | Focused tests for changed components and directly affected interfaces; relevant persistence/migration and packaging/pin checks if affected; installer dry run; verified current rollback target and database integrity; backup and install health; post-install workflow acceptance. The complete suite and independent audit are deferred and recorded. |
| **Standard** | A bounded feature change using mapped components. Current source mappings are the explicit `situation.py`, `useful_now.py`, and `watcher_state.py` modules, up to three mapped components. | Changed-component and affected integration tests (at least two distinct focused modules); relevant browser, persistence, migration, packaging, dependency-pin, and recovery checks; installer dry run; verified rollback target and database integrity; backup and install health; post-install workflow acceptance. Limitations and deferred evidence are recorded; the complete suite and independent audit are not an automatic precondition. |
| **Full** | Major/public releases; authentication, OAuth, credentials, permission boundaries; destructive data operations; installer/release/qualification/backup/restore/rollback machinery; remote listeners/public exposure; core transaction/data-integrity guarantees; arbitrary-command/agent-execution boundaries; system dependencies; broad, unmapped, uncertain, or unexpectedly wide impact; unexplained cross-component behavior; and cumulative checkpoints. | Complete clean-candidate suite, applicable independent audit, packaging qualification, installer gates, rollback evidence, and installed verification. The existing qualified-tag path remains the Full path. |

The path classifier is deliberately conservative. Protected paths, release,
installer, qualification, backup, restore, rollback, suite-runner, database,
permission, private-access, Gmail mutation, agent-execution, service-pin, and
unmapped test-file changes require Full. Only the explicitly mapped
`situation_browser` and `useful_now` tests can be Standard; unknown test paths
default to Full. Invalid policy maps fail closed. Explicit and automatic rollback
history entries do not reset the cumulative Full window.
More than three mapped component buckets requires Full. Missing or invalid class values resolve
to Full; invalid policy/history or unavailable rollback/database evidence blocks
the expedited path. The selected and effective class, mapped reason, impact paths,
focused test modules, required checks, and policy version are shown before Apply.
An escalation from the requested class is printed; no class is silently lowered.

### Installer behavior and evidence

The qualified-tag installer path remains Full for compatibility with existing
annotated tags. Missing class metadata in an older tag means Full. The local
expedited path is only for Rapid or Standard; it refuses a Full result and directs
the operator to the qualified Full path. It requires an exact committed HEAD,
the existing recorded CJ authorization, a nonempty bounded justification, and
the focused test modules. Rapid needs at least one distinct `test_*.py` module;
Standard needs at least two. The installer runs these sequentially against the
staged candidate, validates unittest summaries, logs the full output, and stops
before promotion on any failure. It does not call focused tests a full suite.

Run the installer dry run first. It prints a `Plan ID` bound to the candidate,
current tag and rollback commit, DB integrity/schema, class, impact paths,
identity, justification, and focused test selection. Apply requires that exact
Plan ID and recalculates it. Before staging, the installer rechecks the current
release manifest and database integrity/schema. Existing deployment logic then
creates the matched database and manager-file backup before switching `current`,
and checks startup/health. A failed required check blocks promotion or reports
the installed-but-incomplete outcome; no automated rollback is initiated just
to convert a missing acceptance record into a pass.

`MANIFEST.json` and `RELEASE.json` retain the release class, requested class,
justification, reason, policy version, impact paths, required checks, focused
test selection, Plan ID, and explicit full-suite/audit disposition. The install
log records the class decision and complete focused test output. `history.json`
records the installed class, justification, reason and Plan ID. After the
installed workflow is exercised, the installer asks for an `ACCEPTED: ...`
summary for every newly installed class. It appends that acceptance to release
history. If acceptance is left pending, the installation remains reported
healthy but incomplete. A pending Rapid/Standard acceptance forces the next
release to Full.

The default cumulative threshold is three accepted Rapid/Standard installations
after the most recent Full release. It is configurable as
`max_nonfull_installs` in `30_SCRIPTS/release-class-policy.json` (valid range
1–10). The next release is Full when the threshold is reached, when the prior
Rapid/Standard workflow acceptance is pending, or when the operator marks a
major/public release or unexplained cross-component behavior. Changing release
machinery or the mapping itself is protected and therefore Full.

### Full triggers and protected checks

The implementation treats all `30_SCRIPTS/` changes, DB/release/backup and
recovery modules, credentials/OAuth/integration boundaries, private access,
service registry, command/agent execution, filesystem guards, dependencies,
and vendored system-level packages as Full. The explicit `-MajorRelease`,
`-PublicRelease`, and `-UnexplainedCrossComponentBehavior` switches force Full.
The normal qualified-tag route requires its READY audit and complete staged D4
suite. D92 does not weaken existing data-integrity, backup, recovery, rollback,
containment, or Gmail preview gates, and adds no retry, sleep, skip, or assertion
changes.

## D67 — historical standing authorization recorded 2026-10-31

The D67 text below is retained as decision history. D92 now controls release
classification and qualification breadth; D91 lifted the product feature freeze.

**Standing authorization recorded 2026-10-31.** CJ authorizes routine packaging and local installation of narrowly scoped development releases without repeated approval, when the current request also authorizes deployment. This policy applies to local development releases; it does not authorize remote publishing or account actions beyond the specific release authorization in force.

## Qualification

- For narrowly scoped changes, targeted tests may replace the full regression suite. Target tests must cover changed components, adjacent interfaces, permissions, persistence and directly affected dependencies.
- Full regression and separate Claude/Codex cross-audit may be deferred. Record the exact skipped tests and deferred reviews; do not describe focused checks as full regression or independent audit.
- Existing mandatory integrity, security, data preservation, backup, migration, installer and rollback gates remain mandatory. Do not bypass or weaken them to create a pass.
- Stop for an unresolved critical/high issue affecting existing Jarvis operation, data integrity, security boundaries, installation or recovery, or for an unavailable recovery path.
- Keep unfinished integrations disabled and preserve any product feature freeze unless CJ specifically changes its scope.
- Record noncritical issues, unverified areas and the follow-up audit backlog with each local release.

## Deployment

When the applicable authorization includes deployment, proceed through the established package, integrity verification, installer preflight, backup, install, start and health checks. Preserve the current qualified version until the new version is verified. Never perform destructive recovery without specific approval.

This exception changes test breadth and independent-review timing only. It does not lower safety or release-integrity requirements, and does not permit a claim of comprehensive audit before the deferred review is completed.
