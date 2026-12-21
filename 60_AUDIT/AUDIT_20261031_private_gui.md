# Independent authenticated private GUI audit — 2026-10-31

## Verdict: NEEDS CORRECTIONS

The optional private GUI correctly refuses unauthenticated access in the tested normal routes, but large imports can execute after session revocation and incomplete requests can exhaust its request slots. Live Tailscale TLS and physical phone acceptance remain unverified; this is not remote deployment approval.

## Scope and identity

Independently inspected and tested **9053eabf42f24ac51b9daa03c990b87f40ba8494**. Configured reviewer: gpt-6.1-sol; the exposed runtime identifies Codex based on GPT-6 without finer independent SKU attestation. Builder exposed identity likewise gives no finer runtime SKU. Read RESUME first, newest private-GUI handoff, AGENTS, capability map and both 20261030/20261031 prior audits. Confirmed project location T:\010_AITOOLS\JARVIS-ENGINE and exact T: volume label AITOOLS. File access, command execution and network tools were available. No live network/proxy/account/certificate/deployed-instance action was performed. Reviewer writes are limited to this report and 70_LOGS; checked disposable test fixtures were authorized by CJ through the coordinating parent.

## Findings

### HIGH — Large request bodies bypass session revocation during the body wait

**Confidence: CONFIRMED.** `20_SRC/jarvis_gui/server.py:371` checks `_token_ok`, which checks the private session, before `server.py:382` reads a body larger than64KiB. There is no subsequent private-session check before dispatch to `runtime.memory_write`. The small-body branch reads before authorization and is covered by the builder's pending-approval test; the large-body branch differs.

Independent actual-HTTP probe `70_LOGS/independent_private_persistence.py` signed in, submitted headers for a valid large `/api/memory/write` import, waited until the session/token check succeeded, saved private settings on another connection to revoke that session, then transmitted the body. The unmodified runtime mutation returned200 and persisted one original row with exactly the99000fixture bytes. The same cookie immediately received401 on `/api/runtime`. Only the authorization method was wrapped to signal synchronization; the mutation and persistence were real. Output: `70_LOGS/independent_private_persistence.txt`. An earlier probe using a patched mutation sentinel independently reached that routine after revocation; preserved in `independent_private_probes.txt`.

Expected: revocation winning while a body is still waiting prevents its later mutation. Recommended fix: revalidate current private Host/Origin/session/token after **every** potentially blocking body read, including the large-import branch, before admitting the operation. Add a valid large-import revocation test that requires refusal and zero persisted rows; include disable/logout/expiry cases as appropriate. This is not proof that an operation already admitted can be interrupted safely.

### MEDIUM — Sixteen incomplete requests can indefinitely occupy all private request slots

**Confidence: CONFIRMED** for direct loopback behavior; **UNVERIFIED** for how an installed Tailscale proxy buffers incomplete client headers. `20_SRC/jarvis_gui/private_access.py:165–177` bounds active handlers to16, but does not set a timeout on accepted sockets before HTTP header parsing. The timeout at `private_access.py:145` applies only after complete login headers. Normal small-body reads at `server.py:358` likewise have no deadline. The cap bounds thread count but provides no eventual release for a stalled initial request.

Independent probe opened16unauthenticated loopback connections and sent only a partial GET header block. After6seconds every semaphore slot remained held; the next otherwise legitimate request failed with ConnectionResetError. Reading the exact handler setup confirms no initial socket deadline, so6seconds is an observation interval rather than the configured timeout. Closing the probe sockets released them. Probe and cleanup traces are preserved in `70_LOGS/independent_private_probes.py` and `.txt`; cleanup caused expected socket-abort traces when incomplete requests met closed peers.

Expected: stalled requests eventually release bounded private capacity. Recommended fix: give accepted private connections bounded header/body/read/write lifetimes, including normal small POST bodies, with reliable slot cleanup. Add deterministic saturation-and-recovery coverage. To settle proxy exposure specifically, use an authorized deployed Tailscale fixture and verify its buffering/timeouts; none was configured here. No claim is made that this disables the separate ordinary local dashboard.

## What works

Independently ran `python -m unittest test_private_access test_dashboard_service test_project_changes` with `PYTHONPATH=20_SRC;40_TESTS` and `PYTHONDONTWRITEBYTECODE=1`: **69tests passed in34.791seconds**. Full output is `70_LOGS/independent_private_baseline.txt`. Passing tests did not cover either failure above.

Verified actual HTTP sign-in, secure HttpOnly SameSiteStrict host-only cookie attributes, protected main page/assets/data, identity-header refusal, wrong Host/proxy/Funnel refusal, exact phone-path project approval and replay refusal, Origin/token refusal, terminal query-variant refusal, small-body revocation, expiry/logout/password-save/restart/disable revocation, password throttling and no plaintext/hash retrieval through settings view. Related tests cover local dashboard behavior and bounded project-write approvals/admission. These are disposable/fake-proxy tests, not real TLS.

Read the private factory and owned dashboard wiring: disabled configuration returns no private server; enabled factory binds through the normal server's127.0.0.1constant. The private listener shares the RuntimeView but has its own random application token and in-memory sessions; private listener startup failure is logged while local dashboard service continues. Its normal owned shutdown closes both listeners. No Tailscale/certificate/proxy setup command is present in this implementation. Configuration revision invalidates previous sessions. Scrypt stores salted hashes and the session map caps retained sessions at four.

## What could not be checked

No installed Tailscale proxy, genuine HTTPS, certificate compatibility, physical phone browser/UX, or live remote approval acceptance was checked. Exact installed proxy header compatibility remains unverified. No real accounts, providers, models, sending, backup or deployment were accessed. The implementation's status text and handoff correctly distinguish local fake-proxy tests from live acceptance.

This was a focused checkpoint review; no full clean-copy suite was run because the coordinating builder may use its fixed temporary location. The overall manager scope is still under implementation. Audit commit/push are coordinated by the parent to avoid shared-index races; no implementation edits were made by this reviewer.

## Independent fix recheck — e5ad3c8, 2026-10-31

**Both original confirmed findings are resolved at the tested boundaries.** Tested SHA: **e5ad3c8d030f6c1f42a856510063f42bc9dfe717**. The initial NEEDS CORRECTIONS verdict above describes9053eab; this recheck clears these two implementation findings, not live remote acceptance or overall manager completion.

The original unmodified-runtime persistence probe now returns403, persists **zero original rows**, and subsequently returns401 for the revoked cookie. The sentinel variant likewise records no mutation invocation. Read the correction at `server.py:380`: Host, Origin and token/session are rechecked after the final body read on both branches before JSON parsing/routing. Evidence: `70_LOGS/independent_private_persistence_recheck.txt` and `independent_private_probes_recheck.txt`. The added regression also checks zero original/derived rows for the large-body revocation case. This resolves the observed pending-body window; it does not promise interruption after a mutation has already been admitted.

The original16-incomplete-connections probe now observes freed capacity after6seconds and successful200 from a legitimate login-page request while the original peer sockets remain open. The accepted private handler sets an idle timeout and separate total deadlines:5seconds through request-line/headers,10seconds through the subsequent body/handler stage. Deadlines shut down that request socket and cancel on normal handler completion; the16slot cap remains.

An additional independent dribble probe sent bytes often enough to avoid an ordinary idle timeout: incomplete headers were disconnected after **5.06seconds**, and an authenticated small POST body after **10.12seconds**. After each, all16slots were available; a subsequent login-page request returned200. Script/output: `70_LOGS/independent_private_dribble.py` and `.txt`. Total deadlines therefore address slow dribbling as well as idle sockets at these tested points. Forced disconnect currently emits Windows socket-abort tracebacks in the console; these are noisy cleanup diagnostics, and the observed cleanup still released capacity. This is a minor polish limitation, not a reproduced authorization or slot leak.

Independently reran `python -m unittest test_private_access test_dashboard_service test_project_changes`: **71tests passed in42.588seconds**, log `70_LOGS/independent_private_fix_recheck.txt`. No implementation edits or live network/proxy changes were made. Live Tailscale buffering, genuine TLS, actual phone usability, real payload timing and operational remote approvals remain unverified and require separately authorized acceptance. Parent coordinates this audit-only update commit/push.
