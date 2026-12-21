# Handoff A107: v1.0.3 go-live fixes, the unified installer and the dashboard as a service

Date: 2026-10-27. Builder: Claude Code. Auditor: Codex. Range: `4a6d4cf..HEAD`.

## 0. Plain summary

**The watchdog fix.**
- Every watchdog ping from the running v1.0.2 failed. The cause was not the network. Jarvis checked the watchdog's certificate against two Windows certificate lists. One of them is only a cache Windows fills as it goes, and it held a second "USERTrust ECC" certificate that leads to a root this PC does not have.
- Which of the two certificates Jarvis picked depended on how those lists happened to be ordered that day. That is why it worked in the morning and failed after a PowerShell web request.
- Now Jarvis trusts only Windows' real root list, so the answer no longer depends on the cache. Certificate and name checks are still fully on.
- A new read-only script, `check-tls.ps1`, shows OK or the reason for Gmail, ntfy and the watchdog.

**Two wording fixes.**
- A wrong Gmail password now says `auth_error`, not "failed".
- A certificate problem now says `certificate_error` with a plain explanation, not `network_error`.

**The dashboard and the installer.**
- The dashboard is now part of Jarvis itself. It starts with Jarvis, is restarted if it stops or hangs, and only ever raises a warning. Jarvis runs the same without it.
- A tray icon (green, amber or red) can open the dashboard, stop or start it, and pause or resume Jarvis (after asking you).
- A "Jarvis" shortcut opens the dashboard in its own Edge window.
- One installer, `install-jarvis.ps1`, does the install or upgrade, repair and uninstall. It only shows its plan unless you add `-Apply`. It sees your v1.0.2 and treats it as an upgrade.

**Nothing real was installed, deployed, registered, sent or changed on this PC.**

**Your move:** send Codex to audit (section 9). On a plain READY, follow section 8.

## 1. Root cause A107-01 (CONFIRMED, with evidence)

Full write-up: `10_DOCS/TLS_TRUST_NOTE.md`. Logs are in `70_LOGS/a107_tls/` (git-ignored, on this PC).

| Step | Evidence | Result |
|---|---|---|
| Chain hc-ping.com serves (`openssl s_client -showcerts`, all 4 A records) | session output, `TLS_TRUST_NOTE.md` 1 | leaf ← Sectigo DV E36 ← **Sectigo Root E46 cross-signed by USERTrust ECC** |
| Windows stores as Python loads them | `stores_before.txt` | ROOT: self-signed USERTrust ECC; **no AAA Certificate Services**. CA store: **USERTrust ECC issued by AAA Certificate Services** (trust ALL, sha256 a6cf64db…) |
| Windows' own chain, downloads disabled (`windows_chain.ps1`, pwsh) | `windows_chain.txt` | builds OK to the self-signed USERTrust ECC |
| Contexts compared, live handshakes only | `probe_before.txt` | default (ROOT+CA): 4/4 FAILED "unable to get issuer certificate"; ROOT only: 4/4 OK; Gmail, ntfy OK either way |
| One cert removed / alone | `prove_cause.txt` | ROOT+CA without that cross-cert: 4/4 OK; ROOT+CA: 4/4 FAILED |
| Order decides | `prove_order.txt` | the two USERTrust ECC certs alone fail in one load order and pass in the other; 15 of 20 random CA-store subsets fail |

**Mechanism (CONFIRMED):**
- OpenSSL treats every certificate `load_default_certs` loads, CA store included, as trusted.
- Two trusted certificates share the name "USERTrust ECC Certification Authority". Which one ends the chain depends on the store's order.
- When the AAA cross-cert wins, the chain needs AAA, which is absent, and the check fails with code 2. The chain came from trusted certificates only, so OpenSSL tries no alternative.

**HYPOTHESIS (not proven, because proving it means changing a store):**
- SChannel's fetch during `Invoke-WebRequest` added to or re-sorted the CA cache, which flipped the order.
- The exact ordering rule inside OpenSSL 3.0's store was not traced.

**Fix (`outbound.client_context`, 4e3b1b7):**
- Trust is the Windows ROOT store's self-issued server-auth roots, read at each call. The CA store is never loaded.
- `CERT_REQUIRED` and `check_hostname` stay on. No partial chains, no `SSL_CERT_FILE`, no bundle, stdlib only.
- Options weighed and trade-offs: `TLS_TRUST_NOTE.md`.
- Live after the fix: all 4 hc-ping addresses, Gmail and ntfy OK (`probe_after_fix.txt`, `check_tls_repo_ps51.txt`, `check_tls_repo_ps7.txt`).
- The deployed v1.0.2 code, imported read-only with `-I -B`, still fails on all 4 (`check_tls_deployed_v102.txt`).

## 2. Parts and SHAs

| Part | SHA | What |
|---|---|---|
| A1 | 4e3b1b7 | TLS trust from ROOT only; `check-tls.ps1` + `check_tls.py`; test PKI built at run time (`tls_support.py`), `test_tls_trust.py` (19); registry re-pinned |
| A2 | d0d9522 | (a) `_OneLogin`: one AUTH method, so a 535 is `auth_error`; (b) `certificate_error`, plain lines in test-alert, doctor and dashboard (`channels.PLAIN`, `runtime.heartbeat_text`); **migration 12** rebuilds `alert_delivery` once (rows kept); `test_a107_wording.py` (14) |
| B1 | 094d8eb | `10_DOCS/INSTALLER_DESIGN.md`; D37 in the parity map (D17 now points to it) |
| B2 | 4737581 | registry `dashboard` (pinned, autostart, `optional`); `jarvis_services/dashboard.py`; `jarvis_engine/dashboard.py` (hang watch); `GET /healthz`; "not mounted here"; CLI `tray-status`; tile colour rules moved to `selfcheck`; demos/soaks pause the dashboard; `test_dashboard_service.py` (17) |
| B3 | 1154e03 | `20_SRC/jarvis_tray/` (tray script + lib); shortcut specs in `30_SCRIPTS/jarvis-install-lib.ps1`; `test_tray_scripts.ps1` + `test_tray_ps.py` |
| B4 | aa10f0b, 2accca6 | `30_SCRIPTS/install-jarvis.ps1` + installer logic in `jarvis-install-lib.ps1`; `test_install_scripts.ps1` + `test_install_ps.py`; README |
| B4 fix | 2b03d21 | HEALTHY NO names the full doctor command |
| C | 8a490a0, then this commit | the task-script test fix (section 4); full runs, proofs, this handoff, RESUME |

**Files touched:**
- `20_SRC/jarvis_engine/`: `outbound.py`, `channels.py`, `db.py`, `cli.py`, `core.py`, `registry.py`, `registry.json`, `selfcheck.py`, new `dashboard.py`.
- `20_SRC/jarvis_gui/`: `runtime.py`, `server.py`, `plain.py`.
- `20_SRC/jarvis_services/dashboard.py` (new); `20_SRC/jarvis_tray/*` (new).
- `30_SCRIPTS/`: `check-tls.ps1`, `check_tls.py`, `install-jarvis.ps1`, `jarvis-install-lib.ps1` (all new), `README.md`.
- `40_TESTS/`: new `tls_support.py`, `test_tls_trust.py`, `test_a107_wording.py`, `test_dashboard_service.py`, `test_tray_scripts.ps1`, `test_tray_ps.py`, `test_install_scripts.ps1`, `test_install_ps.py`.
- Existing tests updated on purpose:
  - `test_gui_plain.py`: the unplugged banner wording.
  - `test_runtime_registry.py`: dashboard listed, autostart, optional.
  - `test_outbound_inventory.py`: the new loopback site.
  - `engine_support.py` (`keep_dashboard_off`) and the four demo/soak scripts that use the shipped registry.
- `10_DOCS/`: `TLS_TRUST_NOTE.md`, `INSTALLER_DESIGN.md`, `OUTBOUND_INVENTORY.md`, `OPENJARVIS_PARITY_MAP.md`.

**Not changed:** `jarvis_release.py`, `jarvis-deploy-lib.ps1`, `deploy-jarvis.ps1` (`git diff --exit-code 96ec8b1 HEAD` on the three: exit 0). The installer calls `Invoke-JarvisDeploy` as it is.

## 3. Design choices worth a look

- **Migration 12.** `certificate_error` needed a new allowed value in `alert_delivery`'s CHECK, so the table is rebuilt once:
  - rows and ids are kept, and the index and append-only triggers re-created (test: `Migration12`);
  - the drop fires no delete trigger (SQLite).
  - Consequence: v1.0.2 refuses a database at schema 12, so a rollback from v1.0.3 to v1.0.2 restores the pre-deploy backup through the existing R3 path. Sends recorded after the upgrade are lost in that case.
  - Provider calls keep `network_error` for a certificate failure: `call_log`'s CHECK was not widened.
- **Optional services.** A new registry key, `optional`. An optional service's failure after too many restarts is a WARN, never a CRITICAL (`core._on_failed`). Only `dashboard` has it. The self-check never looked at services, so a dead dashboard never withholds the heartbeat.
- **Hang watch.**
  - The service writes `engine_state` `dashboard:beat` only after its own loopback `GET /healthz` answers 200, every 15 s.
  - The core ends a dashboard that has run for more than 90 s without a beat newer than its start. The supervisor then restarts it like any crash: backoff, WARN, limit 5 per hour.
- **The kill switch stops the dashboard too**, like every helper. Resume Jarvis (tray or CLI) brings it back.
- **Terminal button limit.** A shell opened with "Open in terminal" from the deployed dashboard sits in the dashboard's Job Object (kill-on-close, no breakaway, kept), so it **closes when the dashboard stops or restarts**.
- **The tray lives in `20_SRC/jarvis_tray/`**, so it ships in the release, is covered by the release MANIFEST, and starts at logon with AITOOLS unplugged. It runs only `tray-status` (read-only), `pause|resume --service dashboard` and `pause|resume`. Those CLI writes are logged as `cj_cli`.
- **Uninstall** removes a shortcut only if it is one the installer makes: an Edge `--app=http://127.0.0.1:8765/` link, the dashboard .url, or the tray script link. A same-named shortcut of yours is left and reported.
- **The demos and soaks** that start a core on the shipped registry now pause the dashboard on their throwaway data root first, so they never take a deployed Jarvis's port 8765.

## 4. Tests (CONFIRMED unless marked)

**Full suite, twice, on the final code (HEAD 8a490a0), via `30_SCRIPTS/run-test-suite.ps1`:**

| Run | Result | Log |
|---|---|---|
| `-CopyName .staging-v1.0.3` (non-live, disposable clone, like deploy D4) | `Ran 987 tests`, `OK (skipped=16)`, EXIT CODE 0, clone removed | `70_LOGS/a107_nonlive.txt` |
| `-Live` (JARVIS_GUI_LIVE=1, checkout) | `Ran 987 tests`, `OK (skipped=7)`, EXIT CODE 0 | `70_LOGS/a107_live.txt` |

- 933 before plus 54 new: `test_tls_trust` 19, `test_a107_wording` 14, `test_dashboard_service` 17, `test_tray_ps` 2, `test_install_ps` 2.
- **The PowerShell tests ran in powershell.exe AND pwsh.exe, every one PASS in both runs.** The 16 lines are 8 test files × 2 shells:
  - backup 30, deploy 40, deploy recovery 26, install 48, secrets 43, suite runner 23, task 20, tray 42.
- No soak was run (as instructed).

**Failed first** (each new test run on the code before its fix):
- `test_tls_trust` on the old `client_context`: the seeded store layouts fail with "unable to get issuer certificate" (`70_LOGS/a107_01_before.txt`); 19 OK after (`a107_01_after.txt`).
- `test_a107_wording` on the A1 code: a refused login gave `'failed' != 'auth_error'`, plus 20 more failures and errors (`a107_02_before.txt`); 14 OK after (`a107_02_after.txt`).

**A failure found and fixed in part C (8a490a0, test-only).**
- The first full copy run failed one check in `test_task_scripts.ps1` in both shells: "no Jarvis task exists before or after" (`70_LOGS/a107_nonlive_run0_taskcheck.txt`).
- The test assumed this PC has no Jarvis task. Since go-live CJ's real JarvisEngine task exists.
- This was not caused by A107 code. It **would have failed deploy step D4** (the release's own tests run on CJ's PC) for v1.0.3 and every later release.
- The check now proves what it is for: the Jarvis tasks' names and full definitions are identical before and after the test. 20/20 in both shells.

**Live, read-only handshakes** (investigation and check-tls only; no test touches the network beyond loopback): section 1.

## 5. Proofs

A read-only snapshot was taken before part C's runs and after both (`70_LOGS/a107_proof.ps1`; `a107_proof_before.txt` 22:53, `a107_proof_after.txt` 23:17):

| What | Before → after |
|---|---|
| Scheduled tasks *Jarvis* | only `\JarvisEngine`, definition sha256 ACC4CBE0… → **identical**. No task registered or changed (tests use recorders; real `Register-ScheduledTask` appears only in `install-jarvis.ps1` and `install-jarvis-task.ps1`, never run) |
| `C:\Jarvis` outside `home\` | 1994 files, listing sha256 81D85934…, `current -> releases\v1.0.2` → **identical**. `home\` is the running v1.0.2's own data and was not compared. The only access to `C:\Jarvis` in this run was reading: these listings and one `-I -B` import of `C:\Jarvis\current\20_SRC` by `check-tls.ps1` (nothing written) |
| `C:\JarvisBackup` | absent → absent |
| Jarvis items in Start menu, Desktop, Startup | none → none; no tray process before or after |
| Certificate stores (ROOT, CA, Disallowed) | see below |

**Certificate stores.**
- This run never writes a store. No store-writing API is in any file of the range (grep for certutil, Import-Certificate, X509Store, `Cert:\`, -addstore: none). The engine and `check_tls.py` only call `ssl.enum_certificates`, and the tests use fake stores.
- The stores still changed by themselves during the day:
  - 5c46e02c… this morning, before and after the Windows-chain dump;
  - 02bb9808… at 22:53;
  - 5c46e02c… again at 23:17.
- The server-auth ROOT set and the Sectigo/USERTrust/AAA entries were the same throughout (`a107_tls/store_change.txt`, `stores_now.txt`).
- HYPOTHESIS: Windows' own caching, triggered by other programs. This is the same volatility behind A107-01, and the new trust no longer depends on it.

**No real sends.**
- Every send in the tests goes to injected fakes or loopback servers.
- The only real network in this run was read-only: TLS handshakes in the investigation and in `check-tls.ps1` (nothing sent after the handshake), `openssl s_client`, and `git push`.

**Credential Manager.** Not touched: no read or write was added; the tests use `FakeSecretBackend`.

**Gate files.** `git diff --exit-code 96ec8b1 HEAD -- 30_SCRIPTS/jarvis_release.py 30_SCRIPTS/jarvis-deploy-lib.ps1 30_SCRIPTS/deploy-jarvis.ps1`: exit 0.

**Clean-up.** Leftovers from one full run I stopped to include a last fix were removed by hand: the throwaway clone `%TEMP%\jarvis-suite-copy\.staging-v1.0.3` (checked: this repo's clone at 2accca6, no junctions), the folders `jx-engine-*` and `jx-rel-*`, and my debug folder `jx-dbg-*`. Three test files my own manual tray run wrote into `%TEMP%` were also removed.

## 6. CONFIRMED vs UNVERIFIED

**CONFIRMED:**
- the root cause and the fix's effect on live handshakes (section 1);
- every test result in section 4;
- the proofs in section 5;
- a 535 surfacing as `SMTPServerDisconnected` with stdlib `login()` against a Gmail-like loopback fake, and as `auth_error` with the fix.

**UNVERIFIED**, with the test that settles each:
- **Real Gmail 535 → `auth_error`.** Settle: CJ runs `send-test-alert.ps1` once with a deliberately wrong app password (then puts the right one back), expecting `email: auth_error - the server refused the login`.
- **The real install and upgrade on this PC:** deploy, task, shortcuts, tray, HEALTHY. Settle: section 8 steps 2-3.
- **The tray icon as seen:** colours, menu, balloon, double-click, one instance. Settle: section 8 step 4.
- **Edge app mode opening the page,** and the default-browser fallback on a PC without Edge.
- **The deployed dashboard reachable from an alert email's link** on this PC.
- **The terminal button's shell closing** when the dashboard restarts (expected from the Job Object; not exercised).
- **Windows filling ROOT lazily:** a host whose root Windows has not fetched yet fails `certificate_error` until it does.
- **What changed the certificate stores during the day.** The store hash this morning was `5c46e02c…`. At 22:53 it was `02bb9808…`. The server-auth ROOT set was identical (58, 56 unique), as were the Sectigo/USERTrust/AAA entries (`store_change.txt`, `stores_now.txt`). This run only reads stores. HYPOTHESIS: Windows' own caching or auto-update, triggered by another program. Settle: compare `certutil -store CA` / `-store Root` listings over time; not needed for the fix.

## 7. Known issues and limits

- Rollback v1.0.3 → v1.0.2 restores the pre-upgrade database backup (migration 12).
- The terminal-button shell closes with the dashboard (section 3).
- Provider certificate failures still read `network_error`.
- The installer's HEALTHY wait can take up to 7 minutes: the first self-check runs within 5 minutes of the start.
- A HEALTHY NO does not undo the install; the doctor says why.
- `install-jarvis.ps1` uses `-RemoteCheck`, like deploy, so it needs GitHub reachable for the tag check.

## 8. CJ STEPS AFTER READY

1. Tag v1.0.3 on the audited HEAD with the audit file and Codex's count:

   ```
   git tag -a v1.0.3 -m "Release v1.0.3`n`nAudit: 60_AUDIT/<Codex's file>.md`nTests: <Codex's count>"
   git push origin v1.0.3
   ```
2. Dry run, then look at the plan. Expect "Plan (upgrade): ... Upgrade v1.0.2 -> v1.0.3" and "DRY RUN: nothing was changed":

   ```
   powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.0.3
   ```
3. Apply. Expect `INSTALLED: YES`, `STARTED: YES` and `HEALTHY: YES`; this takes about 10-15 minutes, because the release's own tests run first. The log is `C:\Jarvis\logs\install_<time>.txt`:

   ```
   powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.0.3 -Apply
   ```
4. Check TLS with the deployed code. Expect every line `OK` and "Result: every address verified":

   ```
   powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\check-tls.ps1
   ```
5. Run the doctor. Expect "the last watchdog heartbeat went out (sent_ok)" within 5 minutes of the start, and "Result: nothing wrong":

   ```
   jarvis doctor
   ```
   That is `python -I -B C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py --home C:\Jarvis\home doctor`.
6. Look at the tray dot (green), double-click it (the dashboard opens), and try Stop dashboard / Start dashboard.

## 9. AUDIT SCOPE FOR CODEX

- **Range:** `4a6d4cf..HEAD`.
- **Part A, TLS and wording:**
  - `outbound.client_context` / `trust_anchors` / `self_issued`, `channels._category` / `_OneLogin` / `PLAIN`, `db` migration 12, `cli` test-alert and doctor lines, `runtime.heartbeat_text`;
  - `check-tls.ps1`, `check_tls.py`;
  - `TLS_TRUST_NOTE.md`;
  - tests: `test_tls_trust`, `test_a107_wording`.
- **Part B, installer, dashboard service, tray:**
  - the registry entry and the `optional` key, `jarvis_services/dashboard.py`, `jarvis_engine/dashboard.py`, `core` (WARN level, tick hook), `cli tray-status`, the `selfcheck` tile move, `/healthz`, the banner;
  - `20_SRC/jarvis_tray/*`, `30_SCRIPTS/install-jarvis.ps1`, `jarvis-install-lib.ps1`;
  - `INSTALLER_DESIGN.md`, D37;
  - tests: `test_dashboard_service`, `test_tray_ps`, `test_install_ps`.
- **Please check in particular:**
  - that the trust change cannot widen trust;
  - that the installer cannot bypass `qualify` or deploy's D4;
  - that uninstall cannot delete data;
  - that the dashboard's failure can never page CJ or withhold the heartbeat.
- **A plain READY clears tag v1.0.3.**

## 10. A107-C01, A107-C02 and D39 (2026-10-28, after Codex's NEEDS CORRECTIONS)

Audit: `60_AUDIT/AUDIT_20261028_a107-installer.md` (two MEDIUM findings, both fixed), plus CJ's decision D39 (10.3). Range `11b7feb..HEAD`.

| Commit | What |
|---|---|
| 0084766 | A107-C01: a chain ends only at a genuinely self-signed ROOT certificate |
| 6ba4c7b | A107-C02: tray CLI calls have one deadline, drain both pipes at once, keep the UI live |
| 153fd03 | the services that approve `jarvis_engine` re-pinned (`outbound.py` changed) |
| a880623 | `INSTALLER_DESIGN.md` notes the bounded tray calls |
| a199fea | D39: a new project with no description is normal; the live test, a new unit test, the HEAD-TAIL draft |
| final commit | this section, `RESUME.md`, D39 in the parity map |

### 10.1 A107-C01: self-issued is not self-signed

**Cause (CONFIRMED by Codex's probe, reproduced by a new test that failed first).**
- `trust_anchors()` keeps ROOT certificates whose issuer and subject names are the same bytes. A CA key-rollover certificate has that shape, but it is signed by the CA's *other* key.
- OpenSSL does not check the signature of the self-signed-looking certificate that ends a chain, unless `X509_V_FLAG_CHECK_SS_SIGNATURE` is set. So such a certificate in ROOT was accepted as an anchor.
- The earlier claim in `TLS_TRUST_NOTE.md` ("OpenSSL still checks the signature") was wrong. It is now corrected.

**Fix (`20_SRC/jarvis_engine/outbound.py`).**
- `client_context()` sets `ctx.verify_flags |= VERIFY_CHECK_SS_SIGNATURE` (`0x4000`, the same value in OpenSSL 1.0.2 to 3.x; the `ssl` module has no name for it).
- It reads the flag back. If it did not stick, no root is loaded and every check fails (`certificate_error`).
- Everything else is unchanged: `CERT_REQUIRED`, `check_hostname`, no `VERIFY_X509_PARTIAL_CHAIN`, ROOT only (the CA store is never read), the self-issued and server-auth filter, no environment or file bundle, stdlib only.

**Why the OpenSSL flag rather than a stdlib check of our own.**
- A stdlib-only check at load time would mean hand-written RSA and ECDSA (P-256/P-384) verification in Python, on the trust path.
- The flag makes OpenSSL's own verification code check the signature at the moment the chain is built, which is the decision that matters. It is one line, and it can only refuse more.
- The rollover certificate *with* key identifiers (SKID of key B, AKID of key A) was already refused on the old code: OpenSSL does not consider it self-signed, and partial chains are off. A new test pins this down.

**Known limit (CONFIRMED by test, documented).**
- Suppose ROOT held both a genuine self-signed root and a rollover certificate with the same name and the same key, signed by another key. OpenSSL picks one of the two as the leaf's issuer by load order, and tries no other.
- Picking the rollover certificate is refused ("certificate signature failure"). So that host fails closed, depending on order. It is never accepted through the rollover certificate.
- Measured on the fixture: `[INTER, SELF]` verifies; `[SELF, INTER]` is refused.
- Removing that order dependence would need our own signature check at load time (above). Not built; suggested only.
- Windows' root program ships self-signed roots. None of the three alert servers is affected.

**Tests (`40_TESTS/test_tls_trust.py`, class `SelfSignedAnchorsOnly`; fixture `tls_support.Rollover`, built at run time, leaf served alone).**
- `test_a_same_name_intermediate_in_root_is_refused`: Codex's case (same name, key B, issued by key A, alone in ROOT). FAILED on the old code (`70_LOGS/a107_c01_before.txt`), passes now.
- `test_a_same_name_intermediate_with_key_ids_in_root_is_refused`, `test_its_parent_alone_is_not_the_leafs_root`.
- `test_the_genuine_self_signed_root_still_verifies` (key B self-signed, same name).
- `test_beside_the_genuine_root_it_fails_closed_or_verifies`: the known limit above.
- `test_the_self_signature_check_is_on`, `test_no_anchors_when_the_check_cannot_be_set` (ROOT is not even read).
- All 19 earlier cases pass unchanged: 27 tests, OK (`70_LOGS/a107_c01_after.txt`).

**Live handshakes (CONFIRMED).** `30_SCRIPTS\check-tls.ps1 -CodeRoot T:\010_AITOOLS\JARVIS-ENGINE\20_SRC`, in powershell.exe and pwsh.exe: smtp.gmail.com OK (WE2), ntfy.sh OK (YE1), hc-ping.com OK on all 4 addresses (159.69.66.229, 176.9.71.146, 178.63.26.145, 188.40.122.95; Sectigo DV E36), "Result: every address verified", exit 0 in both (`70_LOGS/a107_c01_check_tls.txt`). These were handshakes only; nothing was sent.

**Re-pin.** `outbound.py` is inside `jarvis_engine`, which seven services approve as a package tree. Their `sha256` pins in `registry.json` were recomputed with `registry.tree_pin` (two distinct values: `b43ddc41...` to `6a95767f...`, `5abd663f...` to `bcd1542c...`). Before the re-pin, `test_dashboard_service.UnderTheCore` failed 4 tests with the node `held` (a changed program refused), which is the pin doing its job. Only the hash values changed.

### 10.2 A107-C02: the tray's CLI call was not bounded

**Cause (CONFIRMED).**
- `Invoke-JarvisTrayCli` called `StandardOutput.ReadToEnd()`, then `StandardError.ReadToEnd()`, and only then `WaitForExit(30000)`.
- A child that kept a pipe open blocked before the deadline was ever reached. Codex: 33.3 s, `RESULT 0 finished`.
- Reading the two pipes one after the other also deadlocks when the child fills stderr while stdout is still open. New evidence: still blocked after 45 s on the old library in both shells.
- These calls ran on the tray's UI thread (setup, the 15 s timer, menu clicks).

**Fix.**
- `20_SRC/jarvis_tray/jarvis-tray-lib.ps1`, `Invoke-JarvisTrayCli`:
  - Both pipes are drained at once (`ReadToEndAsync` on each).
  - One stopwatch deadline (`-TimeoutMs`, default 30000) covers the child and both pipes. No single wait is longer than `-StepMs` (50 ms), and `-Idle` runs between waits.
  - On expiry the child is killed, reaped (`WaitForExit(5000)`), and Code -1 is returned, which `Get-JarvisTrayState` shows as grey.
  - A failed read also gives -1. The process object is disposed in `finally`.
- New `New-JarvisTrayGate` / `Invoke-JarvisTrayGated`: one CLI call at a time. A call that arrives while one is running is skipped, and the gate is freed even on an error.
- `20_SRC/jarvis_tray/jarvis-tray.ps1`:
  - `-Idle { [System.Windows.Forms.Application]::DoEvents() }`, so the icon and menu keep being served while a call waits.
  - Setup and timer refreshes (`Update-Tray`) and menu actions go through the gate. A click during a call shows "Jarvis is busy; try again in a moment."
  - The icon starts grey ("reading status...") until the first answer.

**Tests (`40_TESTS/test_tray_scripts.ps1`, run by `test_tray_ps` in powershell.exe and pwsh.exe; 59 checks per shell, was 42; `70_LOGS/a107_c02_tray_checks.txt`).**
- Codex's stalled child (sleeps with both pipes open), deadline 3000 ms:
  - The timeout result after 3014 ms (5.1) and 3012 ms (7). The check requires 2900 to 5000 ms.
  - 48 and 49 idle calls during the wait.
  - The child is gone afterwards; the tray state is grey, with only Open and Quit enabled.
- Pipes held by a grandchild after the child exits, deadline 2000 ms: timeout result after 2013 ms and 2007 ms.
- 4 MB on stderr before stdout: Code 0, last line `done`, in 134 ms and 92 ms.
- A normal exit code and its output come back. The default deadline is 30000. No `ReadToEnd()` or argument-less `WaitForExit()` is left in the library.
- The gate: a call inside a call is skipped; the gate is free after an error.
- `jarvis-tray.ps1`: the DoEvents idle, the gated refresh and menu action, a single status read, grey first.

**Before/after with the real default deadline (`70_LOGS/a107_c02_before_after.py` / `.txt`; the old library is taken from 11b7feb).**

| Shell | Library | 33 s stalled child | 4 MB stderr first |
|---|---|---|---|
| powershell.exe | old | 33.27 s, `RESULT 0 finished` | still blocked after 45 s |
| powershell.exe | new | 30.23 s, `RESULT -1` | 0.36 s, `RESULT 0 done` |
| pwsh.exe | old | 33.36 s, `RESULT 0 finished` | still blocked after 45 s |
| pwsh.exe | new | 30.33 s, `RESULT -1` | 0.42 s, `RESULT 0 done` |

### 10.3 D39: a new project with no description is normal (CJ, 2026-10-28)

**What happened.** CJ created a new AITOOLS project, `T:\010_AITOOLS\HEAD-TAIL` (2026-10-28 15:43). It has no `ABOUT:` line and was not in `10_DOCS/PROJECT_ABOUT.json`. The first live run of this round (at a880623) failed one test for it: `test_gui_live.test_7_v02_text_has_no_jargon`, "no description for HEAD-TAIL". The cause was the test, not A107-C: it demanded a description from every project, so any new project failed it.

**CJ decision D39.** A real AITOOLS project with no entry in `PROJECT_ABOUT.json` is NORMAL (a new project). Recorded in `10_DOCS/OPENJARVIS_PARITY_MAP.md`.

**The dashboard (no code change needed; CONFIRMED by the new test).** `about.resolve` already gives such a project the plain line "No description yet." (`source` `none`, no draft tag, no error, no alert). `app.js` shows it muted and in italics (`.about-empty`).

**The live test (`40_TESTS/test_gui_live.py`).**
- New `about_problem(pid, view, drafted)`:
  - a project in the drafts file, or one with its own RESUME `ABOUT:`, must show a description ("no description for <id>" otherwise);
  - a project absent from the drafts file must show exactly "No description yet." (text and card), with no draft tag.
- `test_7` loads the real drafts file, applies `about_problem` to every project, and adds each "No description yet." line to the jargon check. The described projects' texts are checked as before (this builder's drafts and JARVIS-ENGINE's own words).
- It prints `live About: <n> drafted, <n> with no description yet (D39): [...]`.

**New unit test (`40_TESTS/test_d39_new_project.py`, 7 tests).** A fixture root on C: with two git projects: DESCRIBED (in a fixture drafts file) and BRAND-NEW (missing from it).
- BRAND-NEW shows "No description yet." on the card and the page, `empty`, not a draft.
- It has no project error, no snapshot error, and no alert about its description.
- The plain line passes `plain.banned_words` and the `None / not found / undefined` check.
- `about_problem` accepts BRAND-NEW and DESCRIBED, still refuses an empty About for a drafted project, refuses anything but the plain line for an absent project, and counts an own RESUME `ABOUT:` as described.

**HEAD-TAIL draft (`10_DOCS/PROJECT_ABOUT.json`, `"confirmed": false`, so the dashboard shows the "draft" tag).**
- Read read-only: `T:\010_AITOOLS\HEAD-TAIL\README.md` (only the template line "What this project is, in one or two sentences.") and `RESUME.md` (GOAL empty, STAGE PLANNING, "Project scaffolded"). Nothing was written there; the live run's read-only proof covers it (IDENTICAL).
- Draft text: "A new AITOOLS project, set up on 2026-10-28. Its README and RESUME do not say yet what it is for." Nothing about its purpose is made up, because neither file states one.
- **For CJ:** confirm it, replace it with the dashboard's Edit (dev checkout), or write an `ABOUT:` line in HEAD-TAIL's RESUME (which then wins).
- The file now has 15 entries, so the count pins moved: `test_gui_v02.test_real_drafts_file_covers_fifteen_projects` (was `..._fourteen_...`); `test_a106_release_names` now compares with the file's own entry count instead of a literal 14.

Commit: a199fea.

### 10.4 Results

- Targeted (`70_LOGS/a107d39_targeted.txt`, HEAD a199fea, `JARVIS_GUI_LIVE=1`): `test_gui_live`, `test_gui_v02`, `test_d39_new_project`, `test_tls_trust`, `test_tray_ps`. `Ran 84 tests`, `OK`, `EXIT CODE: 0`. Tray: PASS (59 checks) in powershell.exe and pwsh.exe. Live: "15 drafted, 0 with no description yet".
- Earlier targeted run for C01/C02 (`70_LOGS/a107b_targeted.txt`, 153fd03): `test_tls_trust`, `test_a107_wording`, `test_dashboard_service`, `test_tray_ps`, `test_install_ps`, `test_runtime_registry`. `Ran 74 tests`, OK, exit 0; installer PASS (48 checks) in both shells.
- **Full suite, non-live:** `30_SCRIPTS\run-test-suite.ps1 -CopyName .staging-v1.0.3`, a disposable clone of **a199fea**. `Ran 1002 tests in 576.190s`, `OK (skipped=16)`, `EXIT CODE: 0`, clone removed (`70_LOGS/a107b_nonlive.txt`, overwritten).
- **Full suite, live:** `-Live` from the checkout at **a199fea** (clean tree). `Ran 1002 tests in 564.685s`, `OK (skipped=7)`, `EXIT CODE: 0` (`70_LOGS/a107b_live.txt`, overwritten). Read-only proof: IDENTICAL across 15 repos, HEAD-TAIL included.
- 1002 = 987 (A107) + 8 (`test_tls_trust`, C01) + 7 (`test_d39_new_project`). The C02 tray checks are nested inside the existing `test_tray_ps` cases.
- The earlier live run at a880623 (one failure, HEAD-TAIL) is replaced by these logs. No soak was run (not asked).
- The handoff commit after a199fea changes docs only (`RESUME.md`, this handoff, the parity map). Its `RESUME.md` was checked by `test_gui_live` alone (`JARVIS_GUI_LIVE=1`): `Ran 8 tests`, OK, read-only proof IDENTICAL (console only, not logged). Its first draft failed that check: the project name "HEAD-TAIL" contains the banned word "head", so RESUME's summary and CJ's list now say "the project you made on the drive today" instead.

### 10.5 CONFIRMED vs UNVERIFIED

- **CONFIRMED:** everything in 10.1 to 10.4 above, from the named logs.
- **CONFIRMED unchanged:**
  - `jarvis_release.py`, `jarvis-deploy-lib.ps1` and `deploy-jarvis.ps1` (`git diff 11b7feb -- <those>` is empty).
  - Nothing was installed or deployed, no tray was launched, no task was changed, and no tag was made.
  - `C:\Jarvis`, Credential Manager and the certificate stores were not touched. The HEAD-TAIL folder was only read.
- **UNVERIFIED:**
  - On the real root, no project is absent from the drafts file now (HEAD-TAIL has its draft), so the live "No description yet." path ran only through the fixture. Settle: the next new project on T: shows "No description yet." and the live run stays OK.
  - The real tray staying responsive with a stuck CLI. No tray may be launched now. Settle after READY with section 8 step 6, or a one-off run with a fake `-Python` that sleeps: the menu must still open, and the dot must go grey within about 30 s.
  - A grandchild of the CLI is not killed on timeout. `Kill()` ends the direct child only, and the call still returns at the deadline. The real `tray-status` starts no child (not traced line by line).
  - A ROOT certificate with a digest OpenSSL 3 rejects for its own signature (for example MD5) now fails as an anchor (HYPOTHESIS). None of the engine's servers uses one.

### 10.6 AUDIT SCOPE FOR CODEX

- **Range:** `11b7feb..HEAD`. **Only A107-C01, A107-C02 and D39.**
- **C01:**
  - `outbound.client_context` / `VERIFY_CHECK_SS_SIGNATURE` / the fail-closed read-back;
  - `tls_support.Rollover`, `test_tls_trust.SelfSignedAnchorsOnly`;
  - `TLS_TRUST_NOTE.md`;
  - the `registry.json` re-pin (hash values only).
- **C02:**
  - `Invoke-JarvisTrayCli`, `New-JarvisTrayGate`, `Invoke-JarvisTrayGated`;
  - the `jarvis-tray.ps1` callers;
  - the new checks in `test_tray_scripts.ps1`;
  - `INSTALLER_DESIGN.md` section 3.
- **D39:**
  - `test_gui_live.about_problem` and `test_7_v02_text_has_no_jargon`;
  - `test_d39_new_project.py`;
  - the HEAD-TAIL draft in `PROJECT_ABOUT.json` (`confirmed: false`);
  - the count pins in `test_gui_v02` and `test_a106_release_names`;
  - D39 in `OPENJARVIS_PARITY_MAP.md`.
- **Evidence. Reuse the two full-suite logs** (both at a199fea, 1002 tests, OK): `70_LOGS/a107b_nonlive.txt` and `70_LOGS/a107b_live.txt`. Also:
  - `a107d39_targeted.txt`, `a107b_targeted.txt`;
  - `a107_c01_before.txt`, `a107_c01_after.txt`, `a107_c01_check_tls.txt`;
  - `a107_c02_before_after.py` / `.txt`, `a107_c02_tray_checks.py` / `.txt`.
- **Please check in particular:**
  - that the flag cannot loosen any other check;
  - that the fail-closed path really loads no root;
  - that no tray wait can exceed the deadline plus the 5 s reap;
  - that the gate cannot stay stuck busy;
  - that the live rule still fails a drafted project that shows no description.
- **A plain READY clears tag v1.0.3.** Section 8 then applies unchanged, with Codex's test count.
