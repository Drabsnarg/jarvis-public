# Code health, documentation and performance maintenance — 2026-11-02

**Dated qualification follow-up:** CJ subsequently authorized guarded C: test
fixtures. The full clean-copy and independent safety gates now pass; current
disposition is [the qualification audit](AUDIT_20261102_maintenance_qualification.md).
The original pending-authority checkpoint below is preserved as history.

## Verdict

**NOT READY for release qualification.** Two scoped corrections and the current
documentation have independent source approval and passing focused regressions.
The mandatory supported full clean-copy/C: safety fixture gate is not run: its
required outside-project fixture area conflicts with AGENTS.md until CJ grants
the requested narrow exception. No gate is waived, no new tag exists, and no
production change is authorized or claimed.

Frozen maintenance candidate commit: `9fcfc9257910249cc30ede3352d1411022a8a024`.
The source hash reviewed independently matches this commit. Later disposition
documentation does not turn the pending full-copy gate into a pass.

This is builder verification plus the separately authored
[independent review](AUDIT_20261102_maintenance_independent.md), not a claim that
the builder independently audited its own changes. The separate reviewer used
the same inherited Codex configuration; no Claude/different-model cross-audit is
claimed. The current task explicitly authorizes scoped source/tests/docs changes,
overriding the usual auditor write restriction; RESUME remains untouched.

## Project state and evidence boundary

- **CONFIRMED:** read RESUME, AGENTS, newest handoff
  `HANDOFF_20261101_activation_recovery.md`, current README, release/security
  audits, registry/release/configuration source and script workflow. Project is
  `T:\010_AITOOLS\JARVIS-ENGINE`; T: label is exactly `AITOOLS`. Files, commands
  and Git network access work. Starting branch main/HEAD
  `2f57ebcb77a586b3e7ebd3e31a0c3f045add311b` matched origin/main.
- **CONFIRMED:** annotated local v1.1.6 peels to
  `4e1a2d78e8c6036f81fb8ac24373e1ca76f34cf5`; GitHub's tag object/peeled refs
  match. Baseline vs v1.1.6 has no `20_SRC`/`40_TESTS` diff. Audited release
  executable source is `f7c96bd`. v1.1.1–v1.1.6 peeled identities were enumerated;
  v1.1.3 still peels to immutable `3bec88a`. Tags were not changed.
- **CONFIRMED repository records, UNVERIFIED current host:** the installed audit
  and final owner/soak report record v1.1.6 healthy, manifest/seven pins verified,
  DB schema22/integrity, retained v1.1.5 recovery target, exact enabled private
  HTTPS origin on 9443, original Serve routes preserved and diagnostic endpoint
  removed. This pass read those reports, not C:\Jarvis, private settings, secrets,
  actual Tailscale state or another project's contents. A fresh authorized
  read-only manifest/runtime/DB/recovery/HTTPS inspection would settle current
  host identity and health; it is outside this project-only pass.
- **CONFIRMED source:** private capability true/persistent default off; previews
  false; accounts/voice/pilot/project dispatch gated; native telemetry unselected.
  Free-cloud/Claude defaults disabled, zero lane cloud caps, Claude provider cap20;
  Ollama config eligible but global switch initially off. No live model/account/
  channel setup is inferred. Fuller Google implementation is separately preserved.

## Findings, highest severity first

### F1 — MEDIUM, CONFIRMED, corrected: unlimited duplicate event retention

**Location:** baseline `20_SRC/jarvis_engine/core.py:69,107–121`; corrected
`core.py:53,73,112,124`; recurring job events at `scheduler.py:133`.

Every core and worker logger appended an event dictionary to an unlimited list,
in addition to the durable SQLite action log. No production consumer/drain exists
for this diagnostic list. Continuous operation retained increasing duplicate data.
Expected: bounded volatile diagnostics without losing historical audit records.

**Correction:** a named 1,024-event deque replaces only the diagnostic list. The
two logging methods, durable validation/writes and callback behavior are unchanged.
The sole test slicing this collection now converts it to a list, preserving all
original assertions. Seven service hashes were regenerated through the existing
tool; independent recomputation and JSON comparison confirm all non-hash registry
policy identical to baseline. No schema, capability or dependency change.

**Evidence:** real SQLite regressions verify every 3,072 durable records on each
logging path, complete core callback delivery, exact recent diagnostic order,
actual worker-thread-owned SQLite and shutdown. Both new tests fail against the
baseline. Independently reproduced allocation probe, also rerun by builder:
100,000 actual `Core.log` calls retain **22,392,704 → 230,400 traced bytes**, and
100,000 →1,024 diagnostic records (~98.97% reduction in this synthetic retained
allocation). This is not a production RSS, throughput or fixed leak-rate claim.

**Recommended fix:** implemented; retain full clean-copy/release gates before use.

### F2 — MEDIUM, CONFIRMED, corrected: partial startup/shutdown connection cleanup

**Location:** baseline `core.py:366–396`; corrected `core.py:391–401`.

Startup opened SQLite before agent setup and supervisor construction. `run()`'s
finally always shut down, but shutdown called `self.sup.status()` whenever a DB
connection existed, even if supervisor creation had not occurred. An injected
setup failure therefore became `AttributeError` and left the connection usable.
Status/log bookkeeping failures also bypassed connection close. Expected: clean
up the owned DB during covered failures and propagate a useful failure.

**Correction:** guard the supervisor status loop and close/reset the core
connection in `finally` around shutdown bookkeeping. Successful lifecycle and
durable stop-log behavior are unchanged. It does not claim to repair every
possible earlier worker/stop_all exception or forcibly cancel running Python work.

**Evidence:** independent baseline probe reproduces wrong error/open connection;
candidate preserves the original setup `RuntimeError` and closes the real
in-memory DB. Three tests inject setup-before-supervisor, status and stop-log
failures, require actual SQLite closed-state and error propagation, and verify
repeat partial cleanup. All three fail baseline and pass corrected source.

**Recommended fix:** implemented; broad lifecycle regression remains mandatory.

### F3 — MEDIUM, CONFIRMED, corrected: contradictory current operational guidance

**Location:** baseline `README.md:3–39`, `10_DOCS/RELEASES.md:3–7`,
`10_DOCS/PRIVATE_ACCESS_QUALIFICATION.md:15–17`; current entry points
`README.md:10`, `RELEASES.md:3`, `PRIVATE_ACCESS_QUALIFICATION.md:3`.

The README mixed an activation candidate with v1.1.1 installation and production
private-access-disabled claims. The release guide's "current" baseline was
v1.1.1/v1.0.6; historical private setup assumed empty Serve and port443. Newer
tag/source and release evidence instead record v1.1.6 and dedicated9443 while
443/8443 host other services. Expected: dated, attributed current guidance with
history distinguished from operator instructions.

**Correction:** concise root README plus `10_DOCS/ENGINEERING_GUIDE.md` covering
architecture/source map, configuration, security/authority, supported Windows
commands, private access, tests/release gates, backup/recovery/rollback,
troubleshooting, limitations and document hierarchy. Dated superseding prefixes
added to releases/private qualification/GUI README/scripts README; original
history and decisions retained. Python3.12 release support distinguished from
standalone GUI3.10 acceptance; legacy root dependencies/.env distinguished from
manager setup. Implemented/configuration-dependent/deferred/future work separated.

**Evidence:** source defaults/gates, actual route tables and scripts checked;
release/installed reports read with explicit historical attribution. Independent
documentation review confirms command parameters and status nuance. Local-link
validation covers current entry points/corrections; no external-link availability
or every historical free-text reference is claimed.

Final checks: builder75 current/linked local references and independent64
current-prefix references resolve, zero missing targets. Source/documentation
Git whitespace check passes; raw failing-run evidence retains unittest's original
trailing space on one subtest-output line rather than altering historical output.

**Recommended fix:** implemented; future releases should update these entry
points with current evidence instead of adding more conflicting status paragraphs.

### F4 — LOW, CONFIRMED, deferred: old source introductions describe earlier scope

**Location:** `20_SRC/jarvis_gui/server.py:1–17`, `runtime.py:1–26`.

The introductions still describe an early small POST inventory/no GUI messages;
actual handlers include current Chat and manager operations. This is misleading
prose, not an observed authorization bypass. The new engineering guide explicitly
maps current composition/routes and warns that old intros are not authority.
Recommended: correct those introductions on the next justified touch; no broad
HTTP/runtime reorganization is needed. Independent reviewer confirms this debt.

## Verification and measurements

| Execution | Result / evidence |
|---|---|
| Builder, final project-compatible suite | **119 total, 118 passed, 1 privilege skip**, zero failures/errors, 37.719s, exit0; `70_LOGS/maintenance_builder_project_compatible.txt` |
| Independent private/collector/monitor/document suite | 68 total, 67 passed, 1 privilege skip, 101.464s; `maintenance_independent_focused.txt` |
| Independent final cleanup/retention/core/scheduler/SQL/registry/source suite | 35 passed, 4.088s; `maintenance_independent_core_final.txt` |
| Independent unique passing-run coverage | **103 distinct total, 102 passed, 1 skipped**; overlaps builder coverage, never add these totals together |
| Negative controls | Five new tests all fail exact baseline; unchanged production source loaded from Git in isolated modules, only retention test constant injected. See independent baseline/cleanup logs |
| Hash/policy checks | Seven pins independently correct; hash-normalized registry unchanged. Reviewed core LF SHA256 `62806fb683761ef5c863647095a739c0a5533fec02d307bbd611e5cfb2741219` |
| Full supported clean-copy / mandatory C: safety fixtures | **NOT RUN, pending fixture-scope authorization**; no substitute PASS, waiver, qualification or deployment |

Builder's first project-local 157-test attempt is preserved in
`70_LOGS/maintenance_builder_focused.txt`: unittest reports five failure records,
one error and two skips, exit1. Four failure records are subtests of the same
fake-T redirect case; another failure and the error are real-resolver checks
requiring TEMP off AITOOLS. Constraining TEMP to T: violated their C: fixture
preconditions. Guards correctly refused AITOOLS. No assertion/guard was changed
or mandatory case skipped to claim a pass. Final 119-test run selects modules
compatible with project-only fixtures; it does not replace those missing cases.
The independent reviewer independently uses existing injected-volume test paths.

Fresh synthetic profile (`70_LOGS/maintenance_profile.py`, `.json`): twenty reads
each of authenticated private `/healthz`, `/api/runtime`, `/api/system-monitor`
all returned200. Medians were **11.926 /19.694 /21.852ms**; corresponding guarded
DB opens were40/60/80. After cleanup one Python thread remained and scratch was
empty. Own-project committed-owner history: five reads, median134.802ms, three
Git processes each. This uses actual current code, synthetic small DB/fake proxy
metadata and only this project's Git; no Tailscale TLS, production workload or
before/after latency improvement is claimed. Small samples do not establish tail
latency or grown-database behavior. Repeated guard/integrity opens remain a
documented invariant, not a defect to remove for benchmark speed.

Existing Edge regressions in the builder run verify calm unchanged-model polls,
changed-label rendering, fresh graph delivery, private login/refresh/expiry/logout,
Monitor, synthetic Chat and local-only refusal, with zero captured browser
exceptions. This is synthetic loopback browser evidence, not physical-phone or
real HTTPS acceptance. No new frame-rate/GPU/power claim. Prior v1.1.6 measured
Git/render/HTTPS fixes remain attributed to that release.

## What works and intentional nonchanges

- **CONFIRMED inspected/tested:** current access/release gates and remote
  allowlist remain unchanged; no provider/network operation added. Real durable
  rows and append-only SQL protections remain covered. Project reader hardlink/
  open-handle refusal, monitor settings/disabled collector and release/account
  boundaries have focused coverage. Tests exercise fixture recovery/checkpoints,
  not a current production restore.
- **CONFIRMED code path:** Store.connect/failure paths close SQLite and file
  handles; Worker closes its own thread-owned DB. Existing private settings
  snapshot/post-body revalidation and bounded sixteen-handler admission are
  preserved. The GUI guard is intentionally a compatibility alias to the shared
  engine guard, not duplicated validation to delete.
- Source inventory:122 Python modules/1,444 functions before adding new tests;
  largest reviewed functions include runtime.graph166lines, wrapper._call152,
  HTTP GET136, agents.run134, collect_project128. AST counted138 broad exception
  sites as review candidates, **not138 defects**. Inspected provider failures are
  logged/fail-closed; telemetry suppresses exception text to avoid leaking paths.
- Rejected: cosmetic function splitting/import sweeps, deleting legacy/prototype
  evidence or compatibility aliases, persistent project-content caching, removing
  DB integrity/path checks, framework/dependency replacement, broader worker/
  network policy changes. No demonstrated benefit justified those diffs.
- RESUME, prior audits/handoffs, default policy, installed release, actual
  Tailscale configuration, credentials, archive and unrelated Aider/`da` files
  remain untouched. Git writes are normal scoped commits/push only.

## Remaining debt, ranked by practical risk

1. **MEDIUM qualification gap, CONFIRMED:** run exact committed source through
   supported C: clean-copy/full disposable integrity/backup/migration/installer/
   rollback fixtures. Existing tests expect non-AITOOLS fixture volumes; settle
   with authorized guarded C: execution, not a T: workaround. No production
   preflight/Apply/tag until applicable qualification and CJ approval.
2. **MEDIUM acceptance gap, UNVERIFIED:** physical phone, denied/revoked tailnet
   device/ACL, actual CJ9443session and device GPU/power. Settle with explicitly
   authorized device positive/negative access and login/view/refusal/reconnect/
   logout checks. No source policy change inferred from missing device evidence.
3. **MEDIUM performance uncertainty, UNVERIFIED:** large-project cold Board tail
   latency, DB-size scaling and core tick responsiveness during real AI loads.
   Settle with separately scoped representative-workload profiles retaining
   file/session/integrity checks. Current synthetic profile doesn't prove scaling.
4. **LOW maintainability, CONFIRMED:** stale alpha introductions/large route
   facades and growing dated status history. Current source map and superseding
   entry points mitigate navigation; refactor only with measured/reviewable need.
5. **LOW privilege/review coverage gap, CONFIRMED:** one symlink case skipped;
   rerun existing case in a permitted Windows symlink environment. Independent
   review is separate-agent/same-model; any applicable different-model/Claude
   release cross-audit remains explicit pending work, not falsely satisfied.

## What could not be checked / next gate

AGENTS.md says "Never touch ... anything outside this project folder." The
supported `run-test-suite.ps1 -CopyName` and `jarvis-suite-lib.ps1` require an
ordinary C: TEMP, verified before creating their owned `jarvis-suite-copy` base.
The environment TEMP is `C:\Users\cdreh\AppData\Local\Temp`. The requested
exception covers only guarded disposable C: test fixtures, leaving logs here;
it does not cover C:\Jarvis, real credentials, settings, network configuration,
live-root tests or deployment. CJ's answer was pending at this checkpoint.

The concrete next gate is frozen committed HEAD through
`30_SCRIPTS/run-test-suite.ps1 -CopyName maintenance-20261102 -Log
70_LOGS/maintenance_full_clean.txt`, with default non-live mode and guarded
cleanup. Its installer safety fixtures exercise disposable roots; the real-host
installer dry-run is intentionally unavailable inside the C: clone. Record actual
counts/exit/cleanup before revising this verdict. This audit is not inherited
v1.1.6 release qualification and proposes no production deployment yet.
