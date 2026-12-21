# Private-access security, maintenance and readiness audit — 2026-11-01

## Verdict: NEEDS CORRECTIONS

Repository corrections close confirmed remote-authorization, HTTP ambiguity, browser-monitor and sign-out defects while keeping production access disabled. Future activation remains blocked by missing enforceable proxy provenance; neither synthetic tests nor password authentication prove that a request passed through Serve. Installed/live acceptance is unverified and was prohibited.

Baseline: `main`, `b867798`; v1.1.2 tag peels to `64720e3`, while later repository work includes installation records and Holosphere/System Monitor changes. CJ supplied installed version v1.1.2; no installed files/hashes or service state were read. Verified project path and exact AITOOLS volume label. File, shell and network tools available. CJ's explicit authorization supersedes audit-only source/RESUME restrictions for this task. Existing Aider artifacts and `da` preserved. No Protocol, orchestration, execution-engine, deployment, dependency or schema changes.

The coordinator audited and implemented the scoped corrections. Separate Codex agent `/root/private_review` independently reproduced defects and rechecked changes; same inherited model configuration, no independently attested SKU or different-model claim. Its report is `60_AUDIT/AUDIT_20261101_private_access_independent.md`. Neither review is an immutable clean-clone or installed release qualification.

## Findings, highest severity first

### F1 — HIGH: proxy provenance is not established; activation blocked

**CONFIRMED.** `20_SRC/jarvis_gui/private_access.py:151` accepts a configured Host and HTTPS forwarding header over ordinary loopback TCP. Any local client can send these headers, omit the Funnel marker and, with a valid JARVIS password/session, access permitted remote routes without traversing Serve. Forged headers alone do **not** bypass JARVIS authentication. Loopback prevents direct LAN exposure but does not identify the forwarding process. Severity applies to future qualification, not an exposed production service: production startup is disabled.

Evidence: exact `_host_ok` path, independent actual HTTP probes, and `test_direct_headers_never_authenticate_but_do_not_prove_proxy`. Expected: remote authority requires an enforceable proxy boundary in addition to application login. Resolution in this task: retain disabled startup/configuration and document the blocker. Minimum future correction: an OS-isolated forwarding broker plus protected backend authentication, with direct requests refused before login. A backend capability prefix is a possible smaller transport only after configuration/status/argument/log disclosure and local-principal isolation are proven. No new remote framework was built. Exact future negative acceptance and minimal release path: `10_DOCS/PRIVATE_ACCESS_QUALIFICATION.md`.

### F2 — HIGH: authenticated private clients inherited local administration; resolved

**CONFIRMED.** Baseline private POST blocked only terminal/About then delegated to the local dispatcher, whose runtime uses `cj_gui`. A synthetic `/api/local` toggle returned 200 even with integration previews false. Exact source also exposed nondeferred grants, agent/task controls, brain settings, approvals and worker/control operations. This violated the required separate remote authorization scope.

Correction: `private_access.py:25`, `private_access.py:171`, `private_access.py:211` allow only Chat send/cancel, sphere layout and Monitor preferences, plus session endpoints. All other POST paths, including query variants, return 403. Chat confirmations cannot create agents or queue tasks remotely. Tests enumerate every local POST route and check persisted pending approvals/no imported memory. Independent `/api/local` reproduction now returns 403. Existing local dispatcher/runtime code is unchanged. Future additions must explicitly justify any new remote allowlist member.

### F3 — MEDIUM: duplicate critical headers/framing accepted; resolved

**CONFIRMED.** Baseline actual HTTP accepted a valid first token and length followed by a forged duplicate token and conflicting Content-Length, returning 200 on a synthetic settings mutation. This is demonstrated ambiguity acceptance, not a demonstrated proxy request-smuggling exploit.

Correction: `private_access.py:127` rejects duplicate Host, Origin, forwarding protocol/host, Content-Length, Content-Type, application token and Cookie, any Transfer-Encoding, and noncanonical/overlong length before dispatch/body read. Absolute/backslash/fragment targets are refused. Tests send exact duplicate headers, negative/plus/comma/overlong lengths and chunked framing; independent original probe now returns 400. No global local GUI restriction was relaxed.

### F4 — MEDIUM: browser Monitor GET rejected without Origin; resolved

**CONFIRMED.** `server.py:226` checks Origin/token for Monitor GET; `static/system-monitor.js` sends a same-origin fetch that normally omits Origin. Baseline private `_origin_ok` required an explicit Origin and refused this request with 403 despite valid cookie/token. Independent exact-Origin request returned 200.

Correction: `private_access.py:160` allows missing Origin only for GET/HEAD; any supplied Origin must match exactly, and POST remains exact-Origin. GET still requires Host and session; Monitor still requires the application token. Corrected direct HTTP and actual Edge synthetic-proxy Monitor GET return 200 with a disabled provider. No host collection was enabled. The local Handler's security methods are unchanged.

### F5 — LOW: sign-out depended on disabled configuration UI; resolved

**CONFIRMED.** `static/settings.js:242` exits for release-disabled private configuration before rendering its original sign-out control at line 253. A future selectively enabled private listener would lack that UI.

Correction: `private_access.py:214` injects an authenticated external script independently of setup. `private_access.py:221` adds scope notice, Sign out and fetch-401 sign-in navigation. Backend logout still requires exact Origin/session/token, revokes its token and clears the Secure/HttpOnly/Strict host-only cookie. Real Edge exercised sign-out, refresh and expiry redirect/re-login with disabled configuration. Shared controllers may still show local-only buttons; the server refuses them with an explicit message. Complete per-control hiding is deferred polish.

## What works

**CONFIRMED at fixture/source boundaries:** salted scrypt and timing-safe digest comparison; random hashed sessions; one-hour non-sliding expiration, logout, revision revocation, restart invalidation and four-session cap; five login attempts/minute; secure host-only cookies; every static/read route family gated before dispatch; exact POST Origin and token; post-body revocation; local-only administrative refusal; disabled integration gates; fixed-path assets and existing guarded project documents; unsupported-method refusal; oversized/slow requests; request-slot saturation/recovery; concurrent requests and cancelled timer cleanup. No WebSocket implementation exists.

Private browser fixture runs real Edge against a test-only HTTP reverse proxy that supplies synthetic HTTPS metadata. It exercised Holosphere canvas, authenticated asset loading, Board/project and agent-list reads, disabled Monitor, Chat send, administrative 403, refresh, expiry-to-login/re-login and logout. Actual fixture viewport was **496 CSS px** (Edge's headless minimum), not a physical phone. The directly affected local Monitor browser suite also exercised all 28 fixture node identities and shared Monitor teardown/error states. No browser-reported errors occurred. No claim of genuine TLS or physical mobile acceptance.

A process-wide socket/process mock verifies selected permitted HTTP routes make no external connection or spawn; broader static outbound inventory passed. Project collection can legitimately run bounded local Git commands; this is not arbitrary remote shell authority. Shared Chat can queue a later AI answer in an independently running core under existing policies; no core/model/provider was run for private browser/HTTP tests. No unconditional zero-outbound guarantee is inferred from these selected cases.

Production release policy, dashboard startup gate and deferred-route table are unchanged. New fixture explicitly stores enabled private settings then verifies production dashboard startup never calls the private factory. No automatic activation was added. Only watcher/dashboard package closure hashes changed; their registry policy stayed byte-for-byte unchanged apart from hashes. Final `repin_services.py` reports every pin current; registry tests pass.

## Regression and performance evidence

All commands from project root, with fixture paths inside `70_LOGS`:

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
$env:TEMP=Join-Path $PWD '70_LOGS'
$env:TMP=$env:TEMP
$env:PYTHONPATH=Join-Path $PWD '40_TESTS'
```

| Evidence | Exact command / result |
|---|---|
| Parent baseline | `python -B -m unittest test_private_access test_manager_release.Candidate -v`: 9 passed, 13.450s; `70_LOGS/private_access_baseline.txt` |
| Initial new tests | `python -B -m unittest test_private_access -v`: 15 total, 14 passed, one test assertion error (incorrect monitor JSON field), 18.026s; original `private_access_corrections_first.txt` retained, assertion corrected |
| Corrected focused | Same command: 17 passed, 19.697s; `private_access_focused.txt` |
| Directly affected broad regression | Command below: **223 total, 222 passed, one skipped, zero failures/errors, 102.742s**, exit 0; `private_access_regression.txt` |
| Final focused after added read-family/startup/expiry coverage | `python -B -m unittest test_private_access test_private_access_browser.PrivateBrowser test_manager_release.Candidate -v`: **23 passed, zero skips/failures/errors, 39.290s**, exit 0; `private_access_final_focused.txt` |
| Independent final focused | `python -B -m unittest test_private_access test_manager_release.Candidate test_runtime_registry -v`: **32 passed**, zero skips/failures/errors, 35.681s; `private_independent_final_20261101.txt` |
| Delivery recheck after preventing imported TestCase duplication in browser discovery | `python -B -m unittest test_private_access_browser.PrivateBrowser test_gui_v02.ServedScriptSyntax test_runtime_registry -v`: **14 passed**, zero skips/failures/errors, 8.190s; `private_access_delivery_recheck.txt` |
| Independent extra service regression | `python -B -m unittest test_private_access test_dashboard_service test_gui_v02 -v`: **75 total, 71 passed, four failed**, 133.939s; `private_independent_corrected_20261101.txt`; limitations below |
| Pins | `python -I -B 30_SCRIPTS/repin_services.py --write` changed watcher/dashboard only; final no-write invocation: every service pin current |
| Whitespace/scope | Source/docs `git diff --check` and staged check excluding raw logs passed; original raw independent log retains one terminal-output trailing space at line229. Selected changed-file review; preserved original Monitor screenshot after test-generated copy saved separately |

Broad command:

```powershell
python -B -m unittest test_private_access test_private_access_browser.PrivateBrowser test_manager_release test_runtime_registry test_runtime_pin test_gui_v02 test_sphere test_sphere_controls test_sphere_corrections test_sphere_grants test_sphere_chat test_gui_runtime test_gui_approvals test_system_monitor test_system_monitor_browser test_outbound_inventory test_project_document_security -v
```

The skip is the existing Windows symlink-privilege case; hard-link/refusal/identity/race tests ran. Counts overlap and are not additive. Independent intermediate failures are retained in its report: 37 tests, three stale-pin assertions and one incorrect test field during edits; final focused recheck passed after correction.

Synthetic profile command before and after: `python -B 70_LOGS/private_access_profile.py`; 100 authenticated `/healthz` requests per run, same disposable server/store and no installed service. Results:

| Metric | Before | After |
|---|---:|---:|
| Private-settings reads/guarded database opens | 300 (3/request) | 200 (2/request) |
| Median total request time | 17.331 ms | 12.240 ms |
| p95 total request time | 23.635 ms | 18.852 ms |

**CONFIRMED:** one-third fewer settings reads; approximately 29% lower observed median and 20% lower p95 in this run. Files: `private_access_profile_before.txt`, `private_access_profile_after.txt`. Only per-admission snapshots changed; no cross-request TTL cache or persistent database connection was introduced. Host reload after body read is preserved. Sessions remain capped at four and expired entries are pruned during valid-token lookup. Request capacity remains 16, header total deadline five seconds, body/handler transport deadline ten seconds, idle timeout five seconds. Timer cancellation and slot recovery were exercised. These are single-run fixture timings, not CPU/memory benchmarks or a guarantee for hardware, real proxy or sustained load.

## What could not be checked and remaining risks

- **CONFIRMED blocker:** protected proxy provenance is absent; F1 needs future implementation/qualification. Production is disabled, not declared secure for activation.
- **UNVERIFIED extra regression cause:** four independent `test_dashboard_service.UnderTheCore` owned-child startup/heartbeat/port-busy cases failed. All four use disposable fixture services, not the installed service. Native children use a real volume resolver while their parent injects FakeVolumes and TEMP is on AITOOLS/T:. That suggests a data-root rejection, but stderr was discarded. Settle by capturing only synthetic child stderr with an injected resolver, or by a separately authorized OS-volume fixture, then rerunning those four cases. No passing child-service qualification is claimed, and no host probes were added to diagnose it.
- **UNVERIFIED:** installed/live v1.1.2 hashes, service/process state, tailnet rules/devices, genuine TLS/certificates, selected supported Tailscale version, production reverse-proxy headers, physical phone UX and HTTP/2 asset bursts. All were excluded. Future plan lists exact acceptance outcomes and refuses to publish an unprotected activation command.
- **CONFIRMED limits:** closing a socket cannot cancel a DB/runtime operation already admitted. SQLite's guarded open can wait beyond the transport deadline; total handler-work cancellation is not proven. Global login throttling can deny legitimate sign-in temporarily; sessions are a single shared capability, not per-user roles. Remote views expose authorized project/conversation data. The protected broker must be qualified before activation.
- No full clean-clone, installer/package, backup/rollback release run or native telemetry/per-process CPU/memory measurement was done; there is no release/install change. Existing security, integrity and recovery gates were not weakened. Original historical audit/probe evidence remains available.

Repository corrections are reviewable and scoped. Future deployment remains **NEEDS CORRECTIONS**, with no installed/live acceptance claim and no CJ setup action requested now.
