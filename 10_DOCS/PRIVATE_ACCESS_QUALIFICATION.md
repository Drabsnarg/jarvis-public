# Private access: qualification and future deployment plan

## K6 physical acceptance — 2026-11-03

**CONFIRMED by CJ's physical acceptance** on 2026-11-03, on a Samsung Galaxy S25 FE: login was
required, read-only views and Chat worked, local-only controls refused, sign-out cleared the
session, and an untrusted device could not connect. This closes K6 and replaces the physical
phone, denied-device and CJ-session gaps stated in the sections below.

CJ ran and reported this test; the builder did not observe it. The other items under
"Remaining mandatory acceptance" below were not part of it and keep their existing status.

## Operational correction — 2026-11-02

This document preserves the activation candidate and earlier blocked design below.
Latest evidence is [v1.1.6 installed verification](../60_AUDIT/AUDIT_20261102_remote_gui_installed.md)
and the [release/soak report](../60_AUDIT/AUDIT_20261101_remote_gui_repair.md).
They record private access enabled, exact origin
`https://jarvis-host.example.ts.net:9443`, backend `127.0.0.1:8766`, and
preserved unrelated Serve 443→8888 / 8443→3000 mappings. The actual JARVIS mapping
is 9443→8766; no Funnel or temporary diagnostic mapping remained at final checks.
The old empty-Serve/443 examples below are historical, **not current commands**.
Do not apply them or reset Serve. This maintenance pass inspected repository
evidence and source only; it did not reconfigure or query production.

Production capability is enabled independently of integration previews; persistent
defaults remain off. Same-user local proxy-provenance risk was explicitly accepted
by CJ; it was not technically eliminated. Physical phone, denied-device/ACL and
CJ's existing authenticated session remain separate acceptance gaps. Authenticated
installed-code HTTPS fixtures and completed soak do not substitute for those tests.
Current setup, revocation, role boundaries and diagnostics are summarized in the
[engineering guide](ENGINEERING_GUIDE.md#local-and-private-access).

v1.1.6 retains sixteen active private handlers, backlog 64 and a maximum one-second
admission wait. Only an authenticated body-free `/api/workspaces` read gets a
thirty-second work deadline; initial parsing and ordinary/POST deadlines remain
five/ten seconds. Socket expiry does not cancel arbitrary Python collection.
Read the following sections as dated security/design history where they conflict
with these later release facts; the authentication/authorization invariants remain.

## Current decision and activation candidate — 2026-11-01

CJ's explicit Tailscale activation request supersedes this document's earlier requirement to isolate against trusted same-user local programs. The historical finding remains **CONFIRMED**: loopback Host/Origin/forwarding headers do not identify tailscaled, and a local process with JARVIS credentials can use the private listener without traversing Serve. CJ accepts software running as his trusted Windows account within the local execution boundary. This is a deployment-risk decision, not a technical elimination of provenance risk, and does not authorize a remote authentication or administrative bypass.

The required path remains authorized tailnet device → Serve HTTPS → dedicated `127.0.0.1` listener → independent JARVIS passphrase/session → restricted GUI. Other tailnet clients remain governed by existing network permissions and JARVIS authentication. A shared passphrase cannot enforce separate remote-user roles. Views expose permitted project/conversation information. Same-user software may already reach localhost services, read same-user configuration or interfere with execution; this release does not sandbox that account or authenticate the forwarding process cryptographically. No new ACL, firewall, identity, public exposure or Funnel configuration is authorized.

Production now has `release_policy.PRIVATE_ACCESS=True`, independent of `INTEGRATION_PREVIEWS=False`. Persistent `enabled=False` is unchanged. Only `/api/private-access` becomes locally configurable through the existing Host/Origin/token guarded API. The private POST allowlist still refuses that route. Google, voice, pilot and project dispatch remain deferred. The dashboard owns a serialized listener lifecycle using existing settings: startup from saved configuration, immediate apply after commit, conflict visibility, retry on save, port rebind, disable and shutdown. No background settings poll or alternate configuration store was added. Disabling rejects admission by stored enabled/revision checks and closes the listener; every save invalidates older sessions. Requests already admitted are not retrospectively undone.

Pre-activation host inspection confirmed Tailscale 1.104.4 connected, exact origin `https://jarvis-host.example.ts.net`, certificate domain available and Serve configuration `{}`. This inspection is not proof of routing or network-policy enforcement. After a qualified healthy installation and local passphrase setup, the installed CLI supports a persistent mapping with `tailscale serve --bg --https=443 http://127.0.0.1:8766`. That command is conditional on rechecking the empty/nonconflicting mapping and a healthy loopback-only backend. Never target local administrative port 8765. Capture Serve status before and after; reject any Funnel/public configuration. Do not reset unrelated services.

Disable using local Settings or central Jarvis → AI & model → Private phone access: uncheck enable and save. Saving a new passphrase revokes all sessions. Remove only this mapping using the installed CLI's HTTPS off form after confirming the endpoint remains dedicated; preserve unrelated mappings. The initial Serve configuration is empty. Restoring the previous application release follows the established installer rollback, retaining its matched DB/manager snapshot; do not restore an old settings database merely to revoke access.

Current test counts, exact source/tag, actual Serve state, installation outcome and device acceptance belong to `60_AUDIT/AUDIT_20261101_activation_release.md`. Physical phone and denied-device/ACL acceptance remain **UNVERIFIED** until exercised on those devices. Exact phone acceptance: connect the authorized phone to Tailscale, open the origin, verify sign-in is required, sign in, open sphere/Board/agents/Monitor/Chat, verify local-only controls refuse, sign out, then confirm refresh requires sign-in. Session expiry and disable/revoke have separate synthetic tests and must not be represented as phone results.

The remaining sections are preserved historical qualification evidence. Their demand for stronger same-user proxy provenance and their prior production-disabled status are superseded only by the current decision and candidate described above.

2026-11-01, repository baseline `b867798`; installed baseline supplied by CJ: v1.1.2. No installed files, processes, credentials, Tailscale state or personal data were inspected. This is a future plan, not an executed installation.

**Verdict: NEEDS CORRECTIONS before activation.** The dormant implementation has scoped authentication, HTTP and authorization corrections and synthetic regression evidence. The proxy provenance boundary remains unresolved. Keep production remote access disabled. This document supersedes the earlier private-GUI handoff's remote-approval behavior; historical evidence remains unchanged.

## Implemented contract and authority

Intended route: authorized remote device → private tailnet → Tailscale Serve HTTPS → JARVIS HTTP listener at `127.0.0.1:8766` (configured port may differ) → separate JARVIS sign-in → permitted GUI/API. The normal local GUI remains at its own loopback listener, normally port 8765. Neither listener is a LAN endpoint. No router forwarding, public Funnel, wildcard bind or automatic network configuration is permitted.

The optional listener shares the existing RuntimeView and guarded SQLite store. A private listener has its own random application token and in-memory session map. Passwords use independent 20-byte salts and scrypt N=16384, r=8, p=1, 32-byte digest; passphrases must contain 16–128 characters. Verification compares digests with `hmac.compare_digest`. Tokens are random 32-byte URL-safe values; only their SHA-256 digests are retained. Sessions expire after one hour, never slide, and are not persisted across listener restart. At most four sessions remain; a fifth successful login evicts the oldest retained session. The global quota is five login attempts per minute, including successful attempts; do not use forwarded client addresses to evade the quota. This bounds scrypt admission but permits deliberate temporary lockout by anyone reaching the endpoint.

Cookies use `__Host-jarvis_session`, Secure, HttpOnly, SameSite=Strict, Path=/ and no Domain. Logout revokes the server token and clears the browser cookie. Saving settings increments revision and invalidates older sessions, including password changes; disabling is checked on new admission. Requests already admitted to a mutation are not retrospectively cancelled. Settings snapshots are shared only within an admission phase and reloaded after an allowed POST body finishes. Socket time budgets do not cancel arbitrary already-running Python or SQLite work.

Every asset and read API requires a session except the sign-in page. Host must equal the configured lowercase HTTPS `.ts.net` hostname, forwarded protocol must be exactly HTTPS, a supplied forwarded host must match, and a Funnel marker is rejected. Tailscale identity headers never grant authority. POST requires one exact Origin, a live session and current application token; login uses an exact-Origin bounded form. Safe GET/HEAD allows an omitted browser Origin, but rejects an incorrect supplied Origin. The monitor also requires the application token. Duplicate critical headers, transfer encoding, ambiguous length and absolute/backslash/fragment request targets are refused. Encoded/dot paths are not decoded into privileged routes by this fixed dispatcher. There are no WebSocket routes.

Private authority is an explicit allowlist:

| Operation | Remote behavior |
|---|---|
| Holosphere, project Board/documents, agent/worker views, dashboard, status, Chat history | Authenticated views using existing guarded reads; no arbitrary filesystem path input |
| Shared Chat | Send a message or cancel an answer; existing AI/offline/data-class/provider policy still applies |
| Chat draft confirmation, agent/task creation and queueing | Refused; local GUI required |
| Sphere layout and System Monitor preferences | Allowed with session/Origin/token; preferences cannot enable a collector |
| System Monitor host metrics | Disabled/unavailable by default; no native telemetry enabled here |
| Approvals, grants, permissions, settings, worker/agent mutation, memory/skill mutation, PowerShell, About editing, backup/control, dispatch | Refused remotely, including query variants |
| Accounts, voice, pilot, project dispatch, private configuration | Existing release gates retained; private POST also refuses them independently |

Sending Chat can enqueue a question that an independently running core later answers under existing policy. It is not a promise of zero later AI traffic. Generated agent/task drafts remain inert without local confirmation. There is no general command-execution or filesystem API added by this work. Views can contain project content, conversations and operational information; only CJ-authorized devices/users should receive read access. This is a single passphrase/single remote capability model, not separate user roles.

## Blocking proxy provenance requirement

**CONFIRMED:** Host, Origin and `X-Forwarded-*` values are request bytes, not authentication of tailscaled. Any program able to reach the loopback backend can construct them. It still needs a valid JARVIS password/session; forged headers alone do not sign in. Even so, a direct local request with valid JARVIS credentials can reach the same remote view/chat authority without passing tailnet policy. An omitted Funnel marker also cannot prove that Funnel is absent.

Do not declare the intended proxy path secure from header tests. The minimum enforceable future change is a protected forwarding boundary: isolate access to the backend to an authorized broker principal, have that broker authenticate to the backend with a protected credential, and reject every request lacking that proof before sign-in. Keep Serve and the existing JARVIS authentication and route allowlist. Determine whether the target Windows environment can enforce this without a new general framework; implementation and OS qualification are deferred.

A backend URL capability prefix is a smaller possible transport for proof because Serve can forward a configured target path. It is **not qualified**: configuration/status, command arguments, request logs, disclosure to local principals and same-user access can defeat secrecy. Do not implement a magic header or accept identity headers as a substitute. Acceptance must include valid-password direct requests from disallowed principals, forged/replayed headers and credential/config/log disclosure probes. If the permitted threat model cannot enforce the boundary, keep access disabled and explicitly revise the design with CJ before deployment.

## Release and activation boundaries

`release_policy.INTEGRATION_PREVIEWS` remains False. `jarvis_services/dashboard.py` never calls the private factory under that gate; `server.py` refuses private configuration through its deferred route policy. Stored enabled settings cannot override those production entry points. Tests directly construct a PrivateGuiServer on an ephemeral port with synthetic state. That constructor is testable code, not production activation.

A future narrowly reviewed release should introduce a **separate private-access qualification gate**, replace only the dashboard's private-listener gate, and remove only `/api/private-access` from deferred local configuration after the boundary is qualified. Do not broadly enable INTEGRATION_PREVIEWS or expose other deferred integrations. Leave enabled=False until CJ separately authorizes local setup and deployment. Retain private remote refusal of `/api/private-access` even after local setup becomes available. Re-pin affected service closures and qualify packaging, recovery and installed behavior separately.

## Future operator sequence

1. Resolve and negatively test the protected proxy boundary. Select a currently supported Tailscale version for Windows and verify that exact version's CLI/help and proxy behavior in an authorized disposable deployment. No installed version was queried here.
2. Review tailnet grants/ACLs: permit only CJ-approved identities/devices to this server's HTTPS port; remove broad allow rules that would also match. Require appropriate device approval/key expiry and, where available, device posture. Add positive and negative policy tests, including other tailnet users/devices and revoked devices. A shared passphrase does not narrow a broad network policy.
3. Separately authorize the qualified JARVIS release and local configuration: exact lowercase `https://<node>.<tailnet>.ts.net` origin, dedicated loopback port, unique strong passphrase, protected proxy credential and disabled-by-default setting. Configure Serve HTTPS to that protected forwarding endpoint. Never target the normal local GUI or expose backend ports directly.
4. Verify HTTPS certificate/name, Serve-only private routing, no public Funnel, no LAN/port-forwarding access, and backend provenance refusal before enabling normal use. HTTPS requires the tailnet's certificate capability and MagicDNS configuration. No credential, certificate or policy setup occurred here.
5. Validate the acceptance checklist below with physical devices; retain evidence without passwords, cookies or proxy secrets. Enable only after CJ accepts the concrete results.

No activation command is supplied: there is no qualified protected backend contract yet, and the installed CLI version is intentionally unknown. Publishing a working Serve-to-unprotected-listener command would skip the blocker. Official syntax changed at Tailscale 1.52; use the selected version's documentation rather than historic pre-1.52 commands. Future emergency Serve-only shutdown syntax documented by Tailscale is `tailscale serve --https=443 off`; verify the selected version and any other services sharing that endpoint before use. This task executed no Tailscale command.

For immediate future revocation, first disable the qualified JARVIS private setting locally (revision invalidation and admission refusal), then stop its owned private listener and remove the dedicated Serve mapping. Revoke lost devices/users in tailnet policy and change the JARVIS passphrase to invalidate all sessions. Stopping/restarting the listener also clears all sessions. Today production is already disabled; there is no newly enabled access to turn off.

## Browser expectations and remaining acceptance

Open the exact HTTPS root on an approved tailnet-connected device. Unauthenticated root redirects to sign-in. Navigation/assets/read APIs require the session. The page includes a private-scope notice and Sign out independent of disabled setup. Expired fetch requests send the browser back to sign-in; refreshing a valid session retains access. A disconnected network shows existing request errors; reconnect may require sign-in after one hour or revocation. Local-only buttons can still appear in shared controllers but the server returns a clear refusal. Touch/keyboard ergonomics and physical 390px layouts require device acceptance; headless Edge's approximately 500px minimum window produced an actual 496 CSS px viewport in this fixture.

Remaining mandatory acceptance: protected direct-listener refusal with valid credentials; denied tailnet identity/device; genuine HTTPS/certificates and exact version headers; Funnel/public/LAN negatives; phone and laptop login/logout/expiry/reconnect; approved read views and local-only refusals; HTTP/2 asset bursts and 16-request saturation/recovery; slow-client behavior through Serve; host CPU/memory/latency under representative load; protected credential/log/config permissions; immediate disable/revoke; production local GUI regression; installer/service pins/recovery. No real phone or installed/live acceptance is claimed.

## Primary references checked, not executed

- [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve): private routing, HTTPS and identity-header trust caveats.
- [Serve CLI](https://tailscale.com/docs/reference/tailscale-cli/serve): post-1.52 syntax, HTTPS and off form.
- [Versioned v1.90.9 proxy source](https://raw.githubusercontent.com/tailscale/tailscale/v1.90.9/ipn/ipnlocal/serve.go): forwarded HTTPS/host rewriting and identity-header handling. Inspection is compatibility evidence only, not a supported-version or installed qualification claim.
- [Tailnet grants](https://tailscale.com/docs/features/access-control/grants) and [policy syntax](https://tailscale.com/docs/reference/syntax/grants): future network authorization policy, to be tested against the selected deployment.
