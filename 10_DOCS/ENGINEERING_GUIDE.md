# Engineering and operations guide

Status reconciled **2026-11-02**, starting repository `2f57ebc`. This guide's
release and installed-version statements below are a historical snapshot, not
current host instructions. Current installed evidence is in
[RELEASES.md](RELEASES.md); current qualification gates are in the
[D92 risk-based policy](EXPEDITED_LOCAL_RELEASE_POLICY.md). Historical source
analysis and operational decisions remain unchanged.

## Release identity and scope

Version identity is the immutable release tag, not `jarvis_gui.__version__` (an
older GUI alpha identifier). The release core logs its tag. `RELEASE.json` names
the release; `MANIFEST.json` covers release files under `20_SRC` and `40_TESTS`.
`release.runtime_check()` verifies those files before core startup. Registry
service SHA-256 values independently approve executable package closures.

Latest tag: **v1.1.6 → 4e1a2d7**, audited executable source `f7c96bd`.
Repository evidence baseline `2f57ebc` has no Python/test difference from the tag.
The [installed independent check](../60_AUDIT/AUDIT_20261102_remote_gui_installed.md)
records manifest/seven service pins, schema 22/integrity, health and retained
v1.1.5 rollback material. The [release report](../60_AUDIT/AUDIT_20261101_remote_gui_repair.md)
adds completed soak and morning verification. These are historical observations;
fresh host verification is a separate authorized operation. This maintenance
checkout is not installed and does not establish a new release version.

The [maintenance qualification](../60_AUDIT/AUDIT_20261102_maintenance_qualification.md)
now records READY source and isolated packaging: clean-copy and staged D4 each
ran 1,448 tests, with 1,430 passed and 18 disclosed skips, plus independent
Windows safety review. The proposed [v1.1.7 plan](RELEASE_PLAN_20261102_maintenance.md)
is preparation only; its test tag existed solely in the disposable clone.
No official tag or production installer preflight/Apply has occurred.

Source `release_policy.py` sets `PRIVATE_ACCESS=True` and
`INTEGRATION_PREVIEWS=False`. Accounts/Google, voice, pilot and project dispatch
remain gated. Private settings default disabled; that differs from the enabled
configuration recorded for the installed host. No current provider account,
selected model, alert delivery or offsite backup setup is inferred from defaults.
Fuller Google connector work is separately preserved on
`preserved/google-connections-20261031` at `ecfbe02`; current account setup uses
injected test boundaries and is not a wired production OAuth/Drive integration.

## Architecture and code map

| Component | Code and relationships |
|---|---|
| Installed entry | `jarvis_engine/run_jarvis.py` → `cli.py` → release checks → `Core`; isolated interpreter, verified release, explicit home |
| Core lifecycle | `core.py`, `supervisor.py`, `scheduler.py`, `worker.py`, `launcher.py`, `jobobject.py`; approved registry services, inherited pause/caps and owned process cleanup |
| Persistent state | `db.py`, `dataroot.py`; guarded SQLite WAL/FULL, integrity check on open (v1.1.32, D146: the first open of the file in each process, again when the file changes on disk and at least every 30 min; a failure refuses), ordered transactional migrations (the write lock only when one is due), refusal of newer schemas; per-thread connections closed by their owner |
| Dashboard service | `jarvis_services/dashboard.py`; owns local `GuiServer`, self-check/heartbeat and optional `private_access.ListenerOwner`; core supervision restarts failed services within existing limits |
| HTTP/GUI | `jarvis_gui/server.py` fixed routes → `runtime.py` runtime facade → guarded store/control modules; static shared controllers for sphere, Board, Chat and consoles |
| Projects | Watcher service and `jarvis_gui/collect.py`; read-only Git metadata and guarded project documents. `jarvis_engine/project_guard.py` is shared; GUI `guard.py` preserves module identity rather than duplicating protection |
| Models/Chat/jobs | `production.py` wires real transports; `wrapper.py` applies class/cap/spend policy; `chat.py`, `agent_work.py`, grants and checkpoint modules execute on workers rather than inline HTTP generation |
| Memory/skills | Imports are data. Memory originals retained; derived text reviewed/edited. Skills quarantine plus exact-content activation; imported embedded code is not executed |
| Backup/recovery | `backup.py`, `backup_state.py`, pinned cipher tool; PowerShell restore/deploy libraries and `manager-recovery.py` preserve matching DB and manager file snapshots |
| Legacy | `20_SRC/main.py`, `core/`, `skills/`, root audio/tracker requirements and old helper scripts are retained prototypes, not the installed manager |

The core's `recorded` collection is diagnostic, separate from SQLite's append-only
action log. This maintenance limits it to the most recent 1,024 events; durable
event retention, validation, callback delivery and worker logging remain intact.
No production caller consumes the diagnostic collection; test slicing converts
it to a list. No data migration or new dependency is involved.

Shutdown now also handles startup failure before supervisor creation, and closes
the core SQLite connection in a `finally` block if status/log bookkeeping raises.
This preserves the original setup failure in the tested path instead of masking
it with an access to a missing supervisor; injected-failure tests cover both paths.

Large HTTP/runtime modules remain. Prefer tracing `POST_ROUTES`, the actual
dispatcher and release gates over their early alpha-era module introductions.
Those introductions describe earlier scope and are not an exhaustive present
authorization contract. Broad module splitting, exception rewriting and removal
of old code were rejected here without a demonstrated behavioral benefit.

## Configuration and security

- `default_config.json` is the validated shipped baseline. `config.load()` fails
  closed on invalid policy. Free-cloud providers and Claude default disabled;
  free-cloud caps and lane cloud caps are zero (Claude's provider cap is 20).
  Ollama is eligible in config, but the global local-AI switch is off initially.
  Chat/agent lanes exist without enabling a model. Local use requires explicit
  setup/enablement. No silent fallback from a forced brain choice; sensitive
  data cannot fall through to free cloud. Existing zero-price/spend checks remain.
- `registry.json` commits permitted services, tools, fixed arguments, package
  hashes and lifecycle/permission limits. Never hand-edit hashes to bypass a
  refusal. After reviewed Python changes, `python -I -B
  30_SCRIPTS/repin_services.py` previews hashes; `--write` regenerates only hashes.
  Review the normalized policy diff and independently requalify the result.
- Persistent user settings, requests, queues, grants and histories live in the
  guarded runtime store under the installed `C:\Jarvis\home`, not in the source
  checkout. Ordinary runtime code does not rewrite its registry/source/defaults.
  `JARVIS_HOME` is explicit; never point development or fixture code at live data.
- Provider, alert and backup key helpers use Windows Credential Manager and
  concealed input. Do not dump secret values, database settings, cookies or
  authentication headers into evidence. Legacy `.env.example` is not setup for
  the manager's Claude subscription wrapper. External credential stores and model
  caches are excluded from application backups; retain the recovery key separately.
- Project reads verify exact AITOOLS label, ordinary direct-child membership,
  archive exclusion, file/link/hardlink/path identity and bounded content. Same-user
  Windows software is an accepted local trust boundary, not an OS sandbox.
  About editing is a narrow development-checkout exception; installed releases
  refuse it. General cross-project writing/CLI dispatch is disabled in production.
- Local HTTP checks loopback Host/Origin and per-start application token for
  mutations. Private HTTP adds session authentication and an explicit remote POST
  allowlist. Existing approval/grant validation, expiry, replay checks, restored-job
  review and uncertain-side-effect handling must survive maintenance changes.

## Local and private access

Local administration normally uses `http://127.0.0.1:8765/`. The dashboard service
is optional to core operation. A development GUI launched without `JARVIS_HOME`
shows disconnected runtime state; it does not start a production core. The GUI
launcher still accepts Python 3.10+, but supported installer/release tooling
requires **Python 3.12**; use 3.12 for engineering and qualification.

Private route: approved tailnet device → Tailscale Serve HTTPS → dedicated
`127.0.0.1:8766` backend → independent JARVIS sign-in → restricted shared GUI.
The recorded host origin is **`https://jarvis-host.example.ts.net:9443/`**.
Port 9443 belongs in the browser URL and configured origin; 8766 is the backend,
not a remote browser URL. Earlier 443 examples in historical documents are not
current instructions. Existing 443→8888 and 8443→3000 Serve mappings belong to
other services. Never reset Serve or expose local administration through it.
No Funnel/public exposure is authorized. Network/certificate/ACL configuration
is an explicit operator task, never automatic JARVIS behavior.

Private setup is local-only (Settings or Jarvis workspace → AI & model → Private
access). Supported operations are authenticated views, Chat send/cancel and
layout/monitor preferences. Confirmations, approvals, grants, settings, credentials,
worker administration and shell launch remain local-only even if shared controls
are visible. View permission can expose project/chat content; it is not a separate
read-redacted user role. Authentication is a shared passphrase, not per-user RBAC.

The passphrase is 16–128 characters, independently salted scrypt; cookies are
Secure/HttpOnly/SameSite=Strict. Sessions expire after one hour without sliding,
are volatile, and are invalidated by saved configuration revisions or restart.
The fifth session evicts the oldest of four; login attempts share a five/minute
quota. Saving/disabling revalidates new admission; already admitted work is not
retroactively cancelled. POST requires exact Origin, current session and token,
including revalidation after reading the body, for authenticated mutations.
Sign-in instead uses its bounded form, exact Origin and login rate limit; it does
not require an existing session or application token.

Forwarded Host/HTTPS values are required request metadata, not cryptographic
authentication of tailscaled. CJ explicitly accepted same-user local software
within the boundary; no bypass for unauthenticated remote clients follows from
that decision. Phone/device/ACL and physical GPU/power acceptance remain open.
Use the [private contract and historical qualification](PRIVATE_ACCESS_QUALIFICATION.md)
for exact invariants and earlier findings; its old activation blockers are dated.

## Testing and release workflow

> Historical workflow snapshot recorded 2026-11-02. D92 supersedes the
> automatic full-suite and independent-review gates below for every change.
> Use [RELEASES.md](RELEASES.md) for current installed evidence and [the
> risk-based release policy](EXPEDITED_LOCAL_RELEASE_POLICY.md) for active
> class requirements. Protected release-tool, security, integrity and recovery
> changes still require Full.

1. Read RESUME, AGENTS and the newest handoff, verify project path/volume label,
   inspect Git status and source, and establish the authorization in force.
   Preserve unrelated untracked work. This task's maintenance-builder authority
   overrides auditor-only source write limits, not release/security gates.
2. Implement minimal behavior-preserving changes and meaningful edge regressions.
   Python 3.12 runs the suite using unittest. Most fixtures inject models/network,
   volumes and registry services; passing them is not live-account acceptance.
3. Use an independent reviewer for source changes. A separate agent's own code
   tracing/tests count as independent work; inherited same-model review must not
   be labeled Claude/different-model cross-audit. Record any remaining required
   different-model review explicitly.
4. Commit the frozen candidate before clean-copy qualification. The supported
   `run-test-suite.ps1 -CopyName <unique-name> -Log 70_LOGS\<log>.txt` clones HEAD,
   creates synthetic `JARVIS_HOME` under its guarded C: TEMP base, runs discovery
   and removes only its verified owned base. TEMP must be an existing plain C:
   folder outside `C:\Jarvis`; the fixed `jarvis-suite-copy` base must not already
   exist. Do not run two full-copy runners concurrently or weaken cleanup guards.
   Project-only authorization requires a specific exception before C: fixture use.
5. The default is non-live; `-Live` opts into additional host/project reads and is
   outside this maintenance scope. Unrestricted checkout discovery also contains
   an intentional read-only real-installer test. Prefer focused modules or the
   clean clone when production must remain untouched. Report total/pass/skip/
   failure counts separately, with exit code and cleanup result. Skips are gaps.
6. Keep Git tags immutable. A future release must qualify the exact candidate
   using `jarvis_release.py` and the installer's manifest/audit/test-count gates.
   Audit inheritance has a narrow documentation allowlist: root README, nested
   README, source/test changes must not be assumed to inherit v1.1.6 qualification.
   This task requires the full gate and independent review despite D67's
   conditional expedited exception.
7. Before an approved production operation: unchanged installer dry run, staged
   D4 and applicable integrity/security/migration/backup/recovery/rollback checks;
   retain and verify the previous release plus matching DB/files. Stop on an
   unresolved critical/high safety blocker. Production Apply requires CJ approval
   under this request. No deployment is necessary to deliver repository docs.

Common supported commands from the checkout (spare GUI port):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\30_SCRIPTS\run-gui-alpha.ps1 -Port 8875 -NoBrowser
python -B -m unittest discover -s 40_TESTS -p test_core_event_retention.py -v
python -I -B 30_SCRIPTS\repin_services.py
powershell -NoProfile -ExecutionPolicy Bypass -File .\30_SCRIPTS\run-test-suite.ps1 -Log 70_LOGS\maintenance_full_clean.txt -CopyName maintenance-20261102
```

Use a fresh shell with `JARVIS_HOME` unset for the development GUI. No model,
account, alert-send or production-core launch is part of those instructions.
The optional `setup-dev-venv.ps1` targets guarded `C:\JarvisDev\venv` with its
own pinned requirements; do not run it under project-only write authority.

## Operations and diagnostics

| Symptom / operation | Supported reference or diagnostic |
|---|---|
| Stop Jarvis cleanly | `stop` command (D176, `jarvis_engine/stopping.py`): asks the running core, waits for its process to end, never forces it. Its answers and exit codes are listed at the top of that file; the last `core_stop` row says `requested` and counts what did not end cleanly |
| GUI port busy | Launcher refuses sharing; choose a spare development port. Do not stop unrelated processes |
| Red AITOOLS label / missing projects | Verify actual mount and exact label; linked/archive/outside-root documents intentionally refuse. Do not relax the guard |
| Runtime disconnected | Development view has no `JARVIS_HOME`; installed state needs verified release/data root and running core. Avoid setting home merely to connect a dev GUI |
| Private sign-in / blank or stale view | Use exact 9443 HTTPS URL, tailnet connectivity and valid session; refresh after expiry/restart. Check local private-listener status through authorized local UI; don't log passphrase/cookie/token |
| 401 / 403 | Missing/expired private session → 401; local-only controls, incorrect origin/token or proxy metadata → intended refusal. Tokenless monitor 403 is not proof of a failed collector |
| Disabled System Monitor readings | Expected: no qualified native collector selected in production. Synthetic fixtures are not host telemetry |
| Slow Board / startup | Collection performs guarded filesystem and read-only Git work; authenticated private workspace budget is 30 s. Socket closure does not cancel arbitrary Python/Git collection |
| AI unavailable | Verify chosen provider, switch, caps, data class and credential *presence* via UI; no model is enabled automatically and forced choices do not silently fall back |
| Refused DB/startup | Data-root/path/sidecar/integrity/newer-schema refusal is fail-closed. Interrupted `home/manager-restore.json` requires recovery, not deleting the marker |
| Install / upgrade / repair | [Installer design](INSTALLER_DESIGN.md), [script guide](../30_SCRIPTS/README.md), [release history](RELEASES.md). `install-jarvis.ps1 -Tag <qualified-tag>` defaults to dry run; `-Apply` mutates production and needs approval |
| Rollback | `rollback-jarvis.ps1` and matched-snapshot recovery libraries; verify previous release and compatible DB plus manager files first. Never copy only an older DB over newer manager files |
| Encrypted restore | `restore-jarvis.ps1 -File <archive>`; `-UseRecoveryKey` when appropriate. Verify/archive-authenticate first, retain old files, pause restored jobs/grants. See [Step 4 backup contract](STEP4_DESIGN.md) and later manager release audit corrections |

Installed diagnostic locations (references only; not read during this pass):
`C:\Jarvis\logs\install_<time>.txt`, staged
`C:\Jarvis\scratch\u4-<tag>-<time>\release_tests.txt`, release manifests under
`C:\Jarvis\releases\<tag>`, guarded runtime under `C:\Jarvis\home`, and encrypted
backups normally under `C:\JarvisBackup`. Metadata/action/call/health history is
exposed through local GUI/Doctor. CLI read commands use the verified installed
entry with explicit `--home`; even diagnostic DB opens perform guard/integrity/
migration checks, so do not describe every CLI read as filesystem-write-free.
Never collect raw credential or conversation content merely to troubleshoot health.

Repository diagnostics and regression evidence belong in `70_LOGS`. It is ignored
by default; add only sanitized evidence intentionally. Audits and handoffs link
to retained evidence rather than asserting that an ignored scratch file is shared.
Choose fresh log filenames for later reruns; never overwrite retained failed or
qualified-run evidence merely to reuse an example command.

## Performance and remaining debt

Current mechanisms preserve bounded worker ownership, per-thread DB cleanup,
telemetry demand caching, sixteen private active handlers, a 64-connection backlog
and one-second admission wait. Existing immutable Git batching avoids repeated
blob subprocesses; unchanged visual-model polls do not rebuild the Holosphere.
None is permission to bypass post-body session revocation, file guards or DB
integrity checks for speed.

The maintenance event-history profile compares actual baseline/candidate logging
under synthetic load; see [maintenance audit](../60_AUDIT/AUDIT_20261102_maintenance.md).
It measures retained diagnostic allocations, not production RSS, frame rate or
model latency. Earlier v1.1.6 Git/browser improvements are attributed to that
release in its [measured report](../60_AUDIT/AUDIT_20261101_remote_gui_repair.md),
not new improvements from this documentation pass.

Remaining priorities: finish device/ACL acceptance (security assurance), measure
large-project cold Board tail latency and grown-database open cost (responsiveness),
then profile real AI load/core tick gaps when separately authorized. Sustained
HTTPS overload may still refuse requests; 30 s collection budgets can still expire.
There is no production native telemetry backend, per-user private role model or
guarantee of constant low GPU/CPU use. Do not introduce persistent file caches,
remove integrity checks, rewrite frameworks, delete compatibility modules or
change worker/security policy without evidence and a separate scoped review.

## Documentation map

| Authority / reference | Read for |
|---|---|
| [README](../README.md) | Concise current entry point |
| [RESUME](../RESUME.md) | CJ decisions/current development next actions; newest handoff alone may lag release audits |
| [AGENTS](../AGENTS.md), [builder rules](../CLAUDE.md) | Project access, role, evidence and commit/push rules; task-specific authorization takes precedence |
| [Releases](RELEASES.md), [expedited policy](EXPEDITED_LOCAL_RELEASE_POLICY.md) | Current installed evidence and the D92 Rapid/Standard/Full release policy |
| [Private qualification](PRIVATE_ACCESS_QUALIFICATION.md) | Security invariants, accepted local trust boundary and dated supersessions |
| [Holosphere workspaces](HOLOSPHERE_WORKSPACES_20261031.md), [Monitor](HOLOSPHERE_SYSTEM_MONITOR.md), [sphere design](SPHERE_DESIGN.md) | UI/node/controller details and disabled telemetry limits |
| [Capabilities/roadmap](JARVIS_MASTER_CAPABILITIES_AND_ROADMAP_20261101.md), [manager inventory](MANAGER_CAPABILITIES_20261030.md) | Dated implemented-versus-future inventories; reconcile private access against newer release evidence |
| [Step 2](STEP2_DESIGN.md), [Step 3](STEP3_DESIGN.md), [Step 4](STEP4_DESIGN.md), [Step 5](STEP5_DESIGN.md) | Original engine, supervisor, backup, service and prospecting contracts; later audits/decisions can supersede operational status |
| [Outbound inventory](OUTBOUND_INVENTORY.md), [TLS trust](TLS_TRUST_NOTE.md), [third-party notices](THIRD_PARTY.md) | Transport sites/negative gates, TLS policy and vendored licenses |
| [Installed audit](../60_AUDIT/AUDIT_20261102_remote_gui_installed.md), [release/soak report](../60_AUDIT/AUDIT_20261101_remote_gui_repair.md) | Latest recorded installed evidence and explicit acceptance gaps |
| `50_HANDOFF`, `60_AUDIT`, `70_LOGS` | Historical work transfer, findings/verdicts and supporting evidence. Preserve originals; dated corrections supersede rather than erase |

Older release plans, go-live worked examples and legacy architecture records are
historical, not current commands or authorization to enable integrations. Broken
external sibling-project references in older decision records are not authority
to inspect outside this project. RESUME remains builder-owned and was not edited.
