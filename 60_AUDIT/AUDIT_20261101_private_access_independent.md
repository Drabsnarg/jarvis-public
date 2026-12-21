# Private access — independent review

## Verdict: NEEDS CORRECTIONS for deployment

The source corrections close the reproduced remote-authority, request-framing and monitor compatibility defects. The listener remains unsuitable for activation until an enforceable proxy provenance boundary is qualified: loopback Host/forwarding headers do not prove that a request traversed Tailscale Serve. This review grants no installed/live acceptance.

## Scope and reviewer

Separate Codex agent from the implementing coordinator, same inherited model configuration; no independently attested model SKU or different-model review. Read RESUME, latest handoff and AGENTS; verified `T:\010_AITOOLS\JARVIS-ENGINE` and volume label `AITOOLS`. File, command and network tools were available. Reviewed repository source and disposable fixtures only. No installed application, live processes, Tailscale state, personal files or credentials were inspected. The parent coordinates commit/push to avoid shared-index races.

Baseline was `b867798`. Correction rechecks use the shared working tree, not an immutable clean clone. Only this report and named scratch evidence were written by this reviewer; no production implementation was written by this reviewer.

## Findings, highest severity first

### HIGH — Proxy provenance remains an activation blocker

**Confidence: CONFIRMED** from `20_SRC/jarvis_gui/private_access.py:151` and actual direct HTTP fixtures. `_host_ok` validates configured Host, HTTPS forwarding header and absence of a Funnel marker, but any local client can supply those bytes. A local client with a valid JARVIS password can authenticate without traversing Serve. Forged headers alone do **not** bypass JARVIS authentication. Loopback binding prevents direct LAN requests; it does not authenticate the local forwarding process.

Expected: requests must traverse an enforceable forwarding boundary before receiving remote authority. Resolution: keep production startup/configuration disabled and document this blocker. Recommended minimum future solution: qualify an OS-isolated forwarding boundary that disallowed local principals cannot reach or impersonate. A backend-only random capability prefix could reduce code changes, but is only credible if Serve configuration/status, process arguments and request logs cannot expose it to those principals. Do not substitute a new header-name convention for authentication. Acceptance must demonstrate refusal of direct listener requests with valid application credentials and forged headers under the chosen local threat model.

Official implementation inspected, not executed: [Tailscale Serve reverse proxy](https://raw.githubusercontent.com/tailscale/tailscale/main/ipn/ipnlocal/serve.go), rewrite around lines 923–940 preserves a configured backend path prefix through `SetURL`; this is compatibility evidence for a possible future capability transport, not proof of a protected secret or support in an installed version.

### HIGH — Successful login formerly inherited local administrative authority; corrected

**Confidence: CONFIRMED.** At baseline, `PrivateHandler.do_POST` blocked terminal/About writes then delegated every other POST to the local handler. `/api/local` returned 200 and changed a synthetic local-AI setting even with `integration_preview=False`. Exact runtime dispatch also exposed agent grants/task execution, brain configuration, approval decisions, worker changes and private-access configuration in preview mode, all as `cj_gui`.

Correction: `private_access.py:25,171,211` explicitly allow only shared Chat send/cancel and display preferences, besides login/logout. All other POST paths are refused. Chat confirm cannot create agents or queue tasks remotely. Actual `/api/local` recheck returns 403 for both fixture preview states. Expected local-only authority is retained; local server implementation is untouched.

### MEDIUM — Ambiguous private framing/security headers formerly accepted; corrected

**Confidence: CONFIRMED.** Baseline accepted a valid first token and body length followed by a forged duplicate token and conflicting second `Content-Length`, returning 200 on a synthetic `/api/local` mutation. Parent local parsing used the first header value. Correction at `private_access.py:127` rejects duplicate critical headers and Transfer-Encoding before body dispatch. The same actual HTTP request now returns 400. This is confirmed ambiguity acceptance, not proof of cross-proxy request smuggling; responses close their connection.

### MEDIUM — Private System Monitor GET formerly failed without Origin; corrected

**Confidence: CONFIRMED.** `server.py:226` requires Origin/token checks for monitor GET. Baseline private `_origin_ok` required an explicit Origin, whereas the shipped same-origin `system-monitor.js` GET does not supply one. Actual token/session-bearing fixture GET returned 403 without Origin and 200 with the configured Origin. Correction at `private_access.py:160` permits absent Origin for GET/HEAD and rejects incorrect present Origin; POST remains exact-Origin. Recheck returns 200 with or without exact Origin. This does not enable host telemetry: the normal provider remains disabled.

### LOW — Sign-out was coupled to disabled setup UI; corrected source, browser acceptance pending

**Confidence: CONFIRMED** by `static/settings.js` privateAccess flow: `release_disabled` returns before the original sign-out button is constructed. Correction injects authenticated `/private-session.js` independently of configuration availability, with a sign-out button and fetch-401 redirect. Source and HTTP serving are reviewed; browser usability acceptance is owned by the coordinator's separate browser checks, not implied by this reviewer.

## What works and evidence

- Baseline `python -B -m unittest test_private_access test_manager_release -v`: **18 tests passed in 14.730s**, `70_LOGS/private_independent_baseline_20261101.txt`.
- Disposable independent HTTP reproduction: `70_LOGS/private_independent_probe_20261101.py` and `.txt`. Same unmodified probe against corrected source: `70_LOGS/private_independent_probe_recheck_20261101.txt`. Monitor changes 403→200, remote administrative POST 200→403, duplicate framing/token 200→400.
- In-progress combined recheck `python -B -m unittest test_private_access test_manager_release test_runtime_registry -v`: **37 tests in 22.267s, 3 failed assertions and 1 error**, `70_LOGS/private_independent_recheck_20261101.txt`. Three assertions were unrefreshed watcher/dashboard service pins while implementation was changing; the error was a new test incorrectly reading the root monitor `enabled` field. Both were reported to the coordinator; this failed run is retained as original evidence.
- Read salted scrypt password storage, constant-time digest comparison, random hashed in-memory session tokens, one-hour expiry, four-session cap, global login quota, secure HttpOnly SameSite Strict cookies, revision-based revocation, loopback bind and explicit production startup gate. These controls remain implemented; tests prove exercised cases, not all possible races.
- Read changed settings snapshot logic: each `_host_ok` clears its snapshot; the parent calls it again after blocking allowed-body reads. Origin/session checks within one admission phase share a snapshot. Pending-body revocation must remain covered by focused tests.

All Python commands used `PYTHONDONTWRITEBYTECODE=1`, `TEMP=TMP=<project>\70_LOGS` and `PYTHONPATH=<project>\40_TESTS`. Fixtures are disposable synthetic engine state. No real Tailscale commands ran.

## What could not be checked

Real HTTPS/certificates, installed proxy behavior/version, tailnet grants/device restrictions, live Windows service, real phone behavior, physical touch and native telemetry were prohibited or unavailable. No release/install qualification is asserted. Future acceptance must prove backend provenance isolation and negative bypass cases before enabling access.

Socket deadlines terminate stalled transport reads; they cannot interrupt an arbitrary runtime operation already admitted. Likewise, a thread-local network audit hook does not constrain other HTTP worker threads automatically. Do not derive a process-wide no-outbound guarantee from that helper alone. Private source routes make no direct outbound requests; shared Chat can queue work that a separately running core later processes under existing AI policies.

## Final focused correction recheck

After correcting the monitor assertion and regenerating only the watcher/dashboard pins, independently ran `python -B -m unittest test_private_access test_manager_release.Candidate test_runtime_registry -v`: **32 tests passed in 35.681s, zero skips/failures/errors**, `70_LOGS/private_independent_final_20261101.txt`. This includes actual HTTP admission/refusal, session lifecycle, body deadlines, concurrent request-slot recovery, current service hash verification and production deferred-route refusal. The added no-outbound/spawn test patches sockets/process creation across worker threads for its selected routes; it does not exercise a real core, model or external service. Read-only project collection can legitimately invoke bounded Git subprocesses and is not covered by that selected-route no-spawn assertion.

The coordinator separately reports an actual Edge browser fixture covering login, sphere, disabled monitor, Chat, narrow layout, administrative refusal and sign-out. This reviewer did not execute that browser test and does not independently attest it. Deployment blocker and installed/live limits above remain unchanged.

An additional already-started disposable run, `python -B -m unittest test_private_access test_dashboard_service test_gui_v02 -v`, completed **75 tests in 133.939s: 71 passed, four failed, zero errors/skips** (`70_LOGS/private_independent_corrected_20261101.txt`). All four failures belong to `test_dashboard_service.UnderTheCore`: its owned dashboard child did not produce the expected startup/heartbeat/port-busy outcome. No installed service was involved. **Cause UNVERIFIED**: these tests use the native child resolver while TEMP/TMP place their disposable homes on T:; a native data-root refusal is strongly indicated because production data roots require the OS volume, whereas the parent fixture injects FakeVolumes. Child stderr is discarded, so this is not established from a captured refusal. No further child-service probe was run under the coordinator's scope direction. The exact settling test is to capture only that disposable child stderr with an injected resolver or separately authorized OS-volume fixture and verify its startup outcome. This failed run is not counted as a passing local service qualification. The 32-test focused correction recheck above passed after the final pin refresh; its test counts overlap this run and must not be added as unique coverage.
