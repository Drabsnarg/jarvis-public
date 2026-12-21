# Maintenance release preparation — 2026-11-02

> **Status update, 2026-11-04.** This plan was written before D68/D69 (2026-11-03). The section
> [Governing release sequence](#governing-release-sequence--2026-11-04) below now controls every
> v1.1.7 release step. Older text stays as history, and where it differs the governing section
> wins. Nothing here authorizes a tag or an install.

Proposed version: **v1.1.7**. No official tag, GitHub release, production
installation or Tailscale change is authorized/performed by this qualification.
A v1.1.7 tag used in packaging tests belongs only to an isolated disposable clone.

## Governing release sequence — 2026-11-04

Authority: D68, D69, C1/ADR-114, C2/ADR-113, A8, and the release checklist in
`10_DOCS/ARCHITECTURE_20261103/SESSION_B_PLAN_20261103.md` section 10.2, as amended by
`SESSION_C_PLAN_20261103.md:357`. Any missing, failed or unverified gate blocks the release.
D67's advance install authorization and its test and audit deferrals do not apply.

**Candidate:** `2b4f0a8f582b17761b3a2c3492403c5068c43117`. Any later commit must stay inside
the qualifier's documentation allowlist (`10_DOCS/`, `50_HANDOFF/`, `60_AUDIT/`, `70_LOGS/`,
`RESUME.md`), or the candidate and its audits are void.

### Gates already met

| Gate | Evidence |
|---|---|
| Full clean-copy suite | 1,448 total, 1,430 passed, 18 skipped, 0 failed, exit 0: `60_AUDIT/AUDIT_20261104_claude_v117_release_gate.md` |
| Staged D4 suite at the exact SHA | 1,448 total, 1,430 passed, 18 skipped, 0 failed, exit 0, same audit. Tag qualification was not part of this run. |
| Symlink tests | Passed with Developer Mode on temporarily: 1,448 total, 1,433 passed, 15 skipped, 0 failed: `60_AUDIT/AUDIT_20261104_claude_v117_confirm.md`. Developer Mode is off again, so a normal run shows 18 skips. |
| Different-model audit | Exact READY for the candidate: the two audits above. Same-model reviews from 2026-11-02 are supplemental only (D69). |

CJ's rulings of 2026-11-04: L1 and L2 accepted as known defects for v1.1.7, to be fixed in the
next candidate. L3 fixed by this update. L4/K3 held until after v1.1.7. F-1 and F-2 apply only
before a cloud lane is enabled, which v1.1.7 does not do, so they are not a v1.1.7 gate.

### Steps still required, in order

| # | Step | Owner | Done when |
|---|---|---|---|
| 1 | Installed-state read, item 1-6 | CJ authorizes; builder runs | `10_DOCS/INSTALLED_STATE_CHECKS_1-6.md` is run and its results recorded |
| 2 | Recovery playbook P-03, item 1-1 | Different-model review, then CJ signs | `10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md` is no longer a draft |
| 3 | Immutable annotated v1.1.7 tag | CJ authorizes; release owner creates | The tag message has `Audit: 60_AUDIT/AUDIT_20261104_claude_v117_confirm.md` and `Tests: 1448`. It must point at a commit that contains that audit, so not `2b4f0a8` itself. Never move or reuse a tag. |
| 4 | Remote qualification | Release owner | `jarvis_release.py qualify --repo . --tag v1.1.7 --remote-check` passes |
| 5 | Record candidate identity | Release owner | Commit, tag, package hash, manifest hash and seven pins for the tagged commit |
| 6 | Host dry run, no Apply | CJ authorizes; builder runs | `install-jarvis.ps1 -Tag v1.1.7` shows a complete plan with no STOP |
| 7 | Verify target and recovery | Builder, read-only | Installed v1.1.6, service health, DB integrity and schema, no interrupted-restore marker, v1.1.6 confirmed as rollback target, backup and recovery key available. Secrets never printed. |
| 8 | Record material state and risk | Builder | Schema 22 to 22, configuration and switches, enabled integrations, OS build, a plain-English risk statement, and the evidence bundle hash |
| 9 | **Exact CJ approval** | CJ | Given immediately before install, on the local PC, bound to the candidate hashes, target, material state, evidence bundle hash and recovery plan. It expires, and any material change voids it. |
| 10 | Installer Apply | CJ runs | The unchanged installer runs its own staged D4, makes a fresh matched pre-v1.1.7 backup, then installs and starts. D4 must report 1,448 tests. |
| 11 | Post-release verification | Builder, read-only | Installed manifest, seven pins, DB integrity, health, effects reconciled, journal entry written. Failure goes to P-03 only. |

Autonomous preparation is never approval. Passing steps 1 to 8 does not authorize step 10.

## Candidate and scope

Frozen maintenance source/tests: `ef5e82a4ba83213c46befc5d4b982d4ef51cfafa`
(same executable/test changes as `9fcfc92`). Later audit/handoff/release-plan
commits must remain within the qualifier's documentation allowlist. Latest
published release is v1.1.6; its installed state is supported by dated repository
evidence, not a fresh production inspection during this maintenance task.

- Bound duplicate volatile core diagnostic history to 1,024 events, retaining
  every durable SQLite action record and existing callbacks.
- Close the core DB after covered partial-startup/shutdown bookkeeping failures,
  guarding the absent supervisor and preserving the tested original setup error.
- Five new real-SQLite failure/retention regressions; existing task behavior
  assertions retained. Seven service package hashes regenerated, no policy edits.
- README/current operations references corrected without rewriting historical
  audits. No capability, provider, schema, dependency or network policy change.

Independent code review and negative controls are in
[the independent maintenance audit](../60_AUDIT/AUDIT_20261102_maintenance_independent.md).
The [original checkpoint](../60_AUDIT/AUDIT_20261102_maintenance.md) records the
then-pending C: fixture authorization and preserves the earlier T: fixture failure.

## Qualification gates

> **Partly superseded, 2026-11-04.** This table is the 2026-11-02 record. Its "independent"
> rows were same-model reviews, which are supplemental only under D69. The last three rows are
> replaced by the governing sequence above.

CJ subsequently explicitly authorized isolated guarded C: regression fixtures,
including existing creation/cleanup guards and positive run ownership checks.
This overrides project-only scope for test fixtures alone. It does not authorize
production installation, real credentials, host/network changes or unowned cleanup.

| Gate | Current evidence / disposition |
|---|---|
| Scoped source/README review | Independent source READY; all five new tests fail baseline; reviewed core LF SHA256 `62806fb683761ef5c863647095a739c0a5533fec02d307bbd611e5cfb2741219` |
| Independent C: database/recovery/PowerShell safety | 66 tests, 65 passed, one file-symlink privilege skip; PowerShell 5.1/7: deploy 40, recovery 26, installer 96, encrypted backup/restore 42, runner 23 checks each; owned cleanup confirmed |
| Exact frozen-HEAD full clean copy | 1,448 total, 1,430 passed, 18 skipped; zero failures/errors, 912.002 s, exit 0; owned cleanup confirmed |
| Actual candidate qualify/stage/manifest/pins in isolated clone | PASS at candidate `0262384`; test-only clone tag, exact source/manifest and seven pins independently checked; no official tag |
| Staged D4 full regression and post-test manifest | PASS: 1,448 total, 1,430 passed, 18 skipped, zero failures/errors, 909.528 s, exit 0; post-test runtime/manifest/seven pins verified and guarded owned cleanup confirmed |
| Independent final result/skip/packaging review | Separate reviewer confirms exact-source full logs, disclosed skip set, C: safety and actual staged identity; final disposition is linked in the qualification audit |
| Official release tag and remote qualification | Not performed; test-only tag is not a published release |
| Real-host installer preflight and recovery-material check | Not performed; production is outside fixture authorization |
| Production Apply / installed acceptance | Not authorized; requires a separate CJ deployment approval |

See [final qualification](../60_AUDIT/AUDIT_20261102_maintenance_qualification.md)
for READY source/package disposition and exact evidence. No pending row can be
inferred passed from prior v1.1.6 logs or builder focused
tests. Existing optional/platform skips must be enumerated accurately; no test
or guard may be changed to turn a missing qualification into a pass.

## Reproduction and ownership

The existing clean-copy gate is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\30_SCRIPTS\run-test-suite.ps1 -Log 70_LOGS\maintenance_full_clean.txt -CopyName maintenance-20261102
```

It runs committed HEAD with non-live discovery and synthetic `JARVIS_HOME`,
outside `C:\Jarvis`. TEMP and every ancestor must pass `Test-JarvisSuitePath`;
the fixed `jarvis-suite-copy` base must be absent. `New-JarvisSuiteBase` and
`Remove-JarvisSuiteBase` retain their existing checks. Do not delete a preexisting
base or stop processes merely to make room.

For any later reproduction, choose a fresh log filename and CopyName rather
than overwriting the retained evidence from this qualification.

The retained `70_LOGS/maintenance_package.ps1` / `.py` harness, reviewed separately,
uses the same base guard after clean-copy cleanup, records a fresh ownership
marker, clones the exact committed candidate, creates a local test-only annotated
tag and calls unchanged `jarvis_release.qualify`, `stage` and `verify`. It runs
the actual staged unittest discovery, validates its count, then promotes inside
the disposable fixture only and verifies runtime identity and all seven pins.
It never switches a production junction, starts the core, pushes the fixture tag
or runs installer Apply. Guard/marker failure refuses deletion. Logs/manifests
are preserved in the project before owned fixture cleanup.

## Future production sequence — SUPERSEDED 2026-11-04, not executed or authorized

> **Superseded by the [governing sequence](#governing-release-sequence--2026-11-04).** Kept as
> history. It predates D68/D69: it leaves out the different-model audit, approval bound to exact
> hashes and state, playbook IDs and the journal entry. Its technical notes on the dry run,
> matched backup and v1.1.6 rollback target remain useful background.

After all repository/package gates pass, a separately authorized release owner
can create an immutable annotated official v1.1.7 tag naming the final READY
audit and actual discovered test count, push that exact tag and verify remote
qualification. Never reuse/move an existing tag. The fixture's tag must not be
mistaken for this official step.

Before requesting approval to Apply, prepare the concrete host dry run:
`powershell -NoProfile -ExecutionPolicy Bypass -File
30_SCRIPTS/install-jarvis.ps1 -Tag v1.1.7` (default dry run, after the tag exists
and qualifies). Recheck current release manifest/service pins, healthy services,
DB integrity/schema, absence of an interrupted-restore marker, verified previous
release and backup/recovery-key availability without exposing secrets. Inspect
the complete plan and report any STOP. No permission to change an external
provider, selected model, grants or network configuration follows from this work.

Once CJ approves the reviewed concrete plan, unchanged installer Apply must
perform its own staged D4, fresh matched predeploy DB/manager-file backup,
installation/start/health checks and preserve the existing release until verified.
Even with schema 22 unchanged, retain matched snapshot/recovery material. Confirm
the installed tag/manifests/seven pins, schema/integrity and local/private health
without resetting the existing passphrase or modifying Serve.

If v1.1.7 is later installed over a freshly verified v1.1.6, the immediate
rollback target should be that retained **v1.1.6**, not the older v1.1.5 target
recorded for the previous deployment. Use the existing rollback/recovery scripts
and installer failure path; do not hand-copy a database or restore mismatched
manager files. Revalidate the actual rollback target and matched predeploy files
at that time. Fixture rollback evidence does not claim a destructive live drill.

Physical phone/denied-device ACL acceptance, GPU/power and real AI workload
latency remain separately scoped limitations. None requires a new capability or
Tailscale change to finish repository maintenance qualification.
