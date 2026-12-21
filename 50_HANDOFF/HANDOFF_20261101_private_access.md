# Private-access stabilization — 2026-11-01

Baseline `b867798`, `main`. CJ authorized scoped source/test/documentation/RESUME corrections and normal commit/push. Installed v1.1.2 is user-supplied context; no installed application, credentials, actual Tailscale state, processes or personal files were inspected or changed. Project/volume verified. Existing Aider artifacts and `da` preserved.

## Delivered and confirmed

- `20_SRC/jarvis_gui/private_access.py`: explicit remote POST allowlist (Chat send/cancel, sphere layout, Monitor preferences); administrative/approval/security mutations remain local-only. Chat confirmation cannot create agents/tasks remotely.
- Reject duplicate critical headers, Transfer-Encoding, ambiguous Content-Length and unsupported request-target forms before body dispatch. Existing session/Origin/token/body-revocation protections retained.
- Permit omitted Origin for authenticated safe GET/HEAD while validating any present Origin; restores ordinary Monitor fetch. POST still requires exact Origin. No local Handler guard changed.
- Authenticated private scope notice/sign-out independent of disabled configuration; 401 fetch redirects to sign-in. Expired tokens are pruned; session count remains bounded at four.
- Share private settings within each admission phase, reloading on every Host admission check including the parent post-body check. 100-request profile: 300→200 settings reads, median 17.331→12.240ms, p95 23.635→18.852ms. Single synthetic run, no CPU/hardware claim.
- Tests expand all read/static route authentication, every local POST refusal, session lifecycle/concurrency, framing, proxy forgery, slow/dribbling requests, slot/timer cleanup, production startup refusal and selected-route no-outbound/spawn. Actual Edge uses a synthetic loopback proxy: sphere, Monitor disabled, Chat, administrative refusal, 496 CSS px layout, refresh, expiry redirect/re-login and logout.
- Only watcher/dashboard service hashes regenerated. Release policy, default disabled setting and production startup/configuration gates unchanged. No dependency/schema change, packaging, deployment, Protocol/orchestration or execution-engine work.

## Evidence and reproduction

Use `PYTHONDONTWRITEBYTECODE=1`, `TEMP=TMP=<project>\70_LOGS`, `PYTHONPATH=<project>\40_TESTS` and `python -B -m unittest` from project root. Exact commands and count/skip/failure detail: `60_AUDIT/AUDIT_20261101_private_access.md`.

- Directly affected broad regression: **223 total, 222 passed, one existing Windows symlink-privilege skip**, 102.742s, exit0, `70_LOGS/private_access_regression.txt`.
- Final private/browser/production-gate recheck after additional tests: **23/23 passed**, 39.290s, `70_LOGS/private_access_final_focused.txt`.
- Delivery browser/served-script/registry recheck after avoiding duplicate imported-TestCase discovery: **14/14 passed**, 8.190s, `70_LOGS/private_access_delivery_recheck.txt`.
- Independent same-model separate-agent focused correction review: **32/32 passed**, 35.681s, `70_LOGS/private_independent_final_20261101.txt`. Independent report `60_AUDIT/AUDIT_20261101_private_access_independent.md`; no different-model/SKU attestation.
- Independent extra service regression: **75 total, 71 passed, four owned-child startup failures**, 133.939s. Cause unverified; synthetic T:-home/native-child resolver mismatch strongly indicated, not established. See audit for exact settling test. No claim of successful child-service acceptance.
- Original failed intermediate tests and baseline probes retained. Profile code/output `70_LOGS/private_access_profile.py`, `private_access_profile_before.txt`, `private_access_profile_after.txt`. Broad tests regenerated an existing Monitor screenshot; the new output was copied to `private_access_local_monitor_recheck.png` and original committed screenshot restored.

Counts overlap; do not add them as unique coverage. Final delivery records commit/push outcome after Git confirms it.

## Remaining blocker and next owner

Verdict **NEEDS CORRECTIONS before remote activation**. Host/Origin/forwarded headers cannot authenticate tailscaled. A direct local client still needs JARVIS credentials but can bypass the intended Serve/tailnet path with them. Keep production access disabled. Future builder must qualify an OS-protected forwarding boundary and backend proof, then separately release/enable only private access without globally enabling integration previews. A secret URL prefix is merely a possible future transport; leakage/isolation must be proven.

Future setup/identity restriction/revocation/shutdown/browser and live-acceptance plan: `10_DOCS/PRIVATE_ACCESS_QUALIFICATION.md`. No unsafe Serve activation command is supplied while the protected backend contract is unresolved. No genuine HTTPS, selected-version deployment, physical phone, native telemetry or installed/live acceptance occurred. CJ has no setup action now.

## Changed scope

Source: `private_access.py`, two hashes in `jarvis_engine/registry.json`. Tests: `test_private_access.py`, new `test_private_access_browser.py`. Documentation: README, RESUME, GUI README, capability inventory, qualification plan, this handoff and both audit reports. Selected synthetic raw evidence under `70_LOGS` is preserved with the commit. No other production source was edited.
