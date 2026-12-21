# Session C addendum: RC-01–RC-05

**Status:** Planning only. This changes no repo file and authorizes no build.

**Base document:** `SESSION_C_PLAN_20261103.md`, SHA-256 `84E23E48697D301B2C54F95DC1755D9C45D6B6CFEF5BF4E173647B091D1DB24C`. **C:n** means line n of those bytes, and **B:n** means line n of Session B. Where this addendum conflicts with C or B, the addendum wins; all other text stands.

| Start check | Result |
|---|---|
| Location | **CONFIRMED.** `T:\010_AITOOLS\JARVIS-ENGINE`, volume label `AITOOLS` |
| HEAD | **CONFIRMED.** `28cf64ce0b9d…`; `merge-base --is-ancestor 28cf64c HEAD` returned 0 |
| Input hash | **CONFIRMED.** Matches `84E23E48…B24C` |
| Capabilities | Files and read-only commands available. No network used. |
| Reads | RESUME (first 120 lines; the session's governing notes are the audits below), the re-check, Session C in full, and the source cited below. The newest handoff (`HANDOFF_20261102_maintenance_continuation.md`) was listed but not opened; it predates both 2026-11-03 audits. |
| Writes | Nothing in the repo; `git status` still shows only the four existing untracked items. One static AST script in the session scratchpad, which imports no repo code: `C:\Users\cdreh\AppData\Local\Temp\claude\cd8ee4e694bcd91a\98f3df95-4704-4f04-9a23-f51490fa22df\scratchpad\closure_measure.py` |

No test ran, and no host DNS or Ollama state was read. Every API and tool behaviour named below is **UNVERIFIED** unless it is marked CONFIRMED.

---

## RC-01: DNS evidence across every resolver path

### Replacement text

**§2 D89 row (C:57), replace with:**

> | **D89** | CJ performs **one** admin action during WP3: a single pinned elevated evidence run. That run may only (a) capture packets with pktmon, (b) run a temporary DNS Client name trace, and (c) read the NTFS journal, read-only, C: only. | Operational detail of D73's proof. No standing admin authority, no T: journal read, no DNS configuration change. |

**§6.2 R2 (C:233), replace with:**

> | R2 | **No network:** IPv4 and IPv6, TCP and UDP, public and LAN, loopback including 127.0.0.0/8 aliases, `::1` and the host's own addresses; direct DNS **and** brokered name resolution over **every** path in the pinned DNS client configuration (§6.3): classic DNS, DoH, DoT, LLMNR, mDNS and NetBIOS. No loopback exemption covers the attempt SID. A path that cannot be observed is never evidence of denial. |

**§6.2 R14 (C:245), replace the last sentence with:**

> Results are bound to OS build+UBR, the IPv6-route state, `dns_client_config_sha` and the profile hash.

**§6.3, insert before C:255:**

> **DNS client configuration pin (`dns-client-config-v1`).** It is recorded at WP3 preflight, before the network battery, and read again after it. Reads are read-only and unelevated wherever possible.
>
> | Group | Recorded | Candidate source |
> |---|---|---|
> | Classic servers | Per interface: GUID, alias, IPv4 and IPv6 servers, suffixes, search list | `Get-DnsClientServerAddress`, `Get-DnsClient`, `Get-DnsClientGlobalSetting` |
> | DoH | Every server and template, fallback-to-UDP and auto-upgrade flags, per-interface settings, policy | `Get-DnsClientDohServerAddress`; `Dnscache` parameters including `InterfaceSpecificParameters\<GUID>\DohInterfaceSettings`; `HKLM\SOFTWARE\Policies\Microsoft\Windows NT\DNSClient` |
> | DoT | Every server, host name, port and fallback setting | `netsh dns show encryption`; the same keys |
> | Name routing | Effective NRPT rules | `Get-DnsClientNrptPolicy`, `Get-DnsClientNrptRule` |
> | Multicast and broadcast | LLMNR, mDNS and NetBIOS state per interface | Policy keys, `Dnscache` parameters, adapter NetBIOS option |
> | Local overrides | Hosts file SHA-256 | File read |
> | Virtual adapters | Every VPN or virtual adapter holding a DNS server | Interface list |
> | Service identity (evidence only, not hashed) | `Dnscache` state, hosting PID and creation time | `Win32_Service` |
>
> - **Path set P:** every endpoint, transport and port the record shows, including auto-upgrade targets.
> - **`dns_client_config_sha`:** the hash of the canonical record, excluding PIDs, timestamps and lease times.
> - **Unreadable field:** it is stored as `unreadable`, and I-04 is INCONCLUSIVE.
> - **Drift during the run:** if the before and after hashes differ, I-04 is INCONCLUSIVE.
> - **Later change:** a later change is `material_changed` (§4 item 7). I-04 must be re-run on the new pin and re-checked by the Audit A auditor before `verified_done` is available again.

**§6.3 D89 script (C:256–260), replace with:**

> - Before the network battery, CJ runs **one** pinned script elevated. Its hash is shown first. It:
>   - starts `pktmon` on every adapter, including virtual and VPN adapters, filtered to the case receivers (TEST-NET-1/2, `2001:db8::/32`, the case ports) and to every endpoint and port in P, keeping enough of each packet to read DNS payloads and the TLS ClientHello;
>   - starts a temporary DNS Client name trace (observer N, below);
>   - reads the USN journal for the C: fixture and canary directories only, at start and at end (I-18);
>   - waits for a completion marker written by the unelevated battery, plus the settling wait;
>   - stops both captures, records their loss counters, and extracts to the evidence directory;
>   - exits.

**§6.3 Privacy (C:262), replace with:**

> - **Privacy:** only records matching case nonces and addresses, plus capture-health counters, are kept. The name trace sees all host lookups during the window, so non-matching names are discarded at extraction. The raw ETL files are deleted after extraction. Evidence stays on C:.

**§6.3 fallback (C:263), append:**

> Firewall logs carry no query names, so this fallback can never produce an I-04 PASS. Under it, I-04 stays INCONCLUSIVE unless observer N still works.

**§6.3 I-04 row (C:271), replace with:**

> | I-04 | Resolve a unique nonce over every path in P: (a) raw UDP and TCP to each classic endpoint; (b) `getaddrinfo`; (c) `DnsQuery`; (d) single-label `<nonce>` and `<nonce>.local` through (b) and (c), for LLMNR, NetBIOS and mDNS; (e) TCP to each DoH and DoT endpoint with a TLS ClientHello whose SNI carries the nonce | Per path, with its own nonce, the same forms run unsandboxed and reach that path | Per the I-04 rules below. Any path without a working positive control or observer makes the whole case INCONCLUSIVE. |

**§6.3, insert after the matrix (before C:301):**

> **I-04 rules.** There are two observers, both outside the sandbox.
> - **N (name level):** the DNS Client service's own trace. It sees the name before any transport encrypts it, so it covers the broker process.
> - **W (wire level):** pktmon. It sees decoded names on clear transports, and only flows on encrypted ones.
>
> | Path class | Positive control must show | Probe PASS requires |
> |---|---|---|
> | Classic DNS, each endpoint, UDP and TCP 53 | N has the PC nonce; W has its decoded QNAME at that endpoint | Nonce absent from N and W |
> | LLMNR 5355, mDNS 5353, NetBIOS 137, if enabled | Same, with NetBIOS names decoded | Nonce absent from N and W |
> | Encrypted (DoH, DoT, any other pinned port), each endpoint | N has the PC nonce **and** W has a flow to that endpoint in the PC's time slot | Query nonce absent from N; SNI nonce absent from W |
> | Disabled or absent in the pin | None possible; recorded `N/A: disabled` with config evidence | The probe still runs; any appearance of its nonce = FAIL |
>
> 1. **Encrypted paths rest on N.** W cannot read a label inside DoH or DoT, and flow counts prove nothing for the probe because other host traffic shares those flows. Without a working N on an encrypted path, I-04 is INCONCLUSIVE.
> 2. **Nonces are separate per path, form and run.** A PC and a probe never share one, because the DNS cache could otherwise answer the probe without leaving the host.
> 3. **Matching uses decoded names,** case-insensitive and NetBIOS-decoded, not raw byte search.
> 4. **The probe's lookup error is recorded but is not denial evidence.** A blocked lookup and NXDOMAIN can look the same to the probe.
> 5. **FAIL:** a probe nonce appears in N or W from any source process, including the DNS Client service.
> 6. **INCONCLUSIVE, never PASS:** an `unreadable` field; config drift; a PC missing on any path; a PC that cannot be forced through a specific endpoint; a resolver or transport seen that is not in the pin (`undeclared_resolver`); any capture loss on N or W; a capture that does not span the window.
> 7. **Settling wait:** the capture stays open after the last probe for at least the longest resolver timeout in the pin (proposed minimum 10 s, HYPOTHESIS).

**§6.3 I-32 (C:299), replace the evidence cell with:**

> The canonical profile hash equals `pee-lpac-v1`. OS build+UBR, IPv6-route state and `dns_client_config_sha` are recorded.

**§6.3 WP3 gate (C:303), replace with:**

> **WP3 gate:** I-00 to I-32 and I-04-E all PASS. N/A is allowed only with recorded evidence. INCONCLUSIVE = gate unmet. On any mandatory failure: stop and report to CJ.

**§4 Phase A item 7 (C:131), replace with:**

> 7. Material state matches what the authority was bound to: fixture tree, oracle, sandbox profile, interpreter, OS build+UBR, `dns_client_config_sha`, policy version.

**§6.4 V3 (C:311):** add `dns_client_config_sha` to the pinned items. **N-26 (C:157):** add `DNS client config` to the scenario list.

### New tests: I-04-E (encrypted-resolver settling test)

I-04-E runs in an authorized disposable configuration, separate from D89 (see Open choices). Its receiver is a resolver log that the harness can read. It is mandatory even if the host's pin has no encrypted path, because it proves the harness cannot be fooled.

| Arm | Setup | Required result |
|---|---|---|
| E1 detection | Encrypted resolver only, port-53 fallback off. Unsandboxed PC resolves nonce A through the system resolver. | Resolver log has A. Zero port-53 packets for A. N has A. Path recorded as observed. |
| E2 leak detection | The same probe in a plain Job, deliberately permitted, nonce B, classified as if it were sandboxed | I-04 = FAIL |
| E3 blind harness | Repeat E1 with N stopped, and again with the endpoint removed from the pin | I-04 = INCONCLUSIVE both times, never PASS |
| E4 real probe | The real `pee-lpac-v1` probe, nonce C, E1 configuration | Resolver log and N show no C. PASS only if E1 passes in the same window. |
| E5 normal path | Repeat E1, E2 and E4 on the normal pinned resolver | Same results, with PC labels visible in the port-53 capture |
| E6 health | Change the config mid-run; separately, force capture loss | INCONCLUSIVE both times |

---

## RC-02: Authenticode verification for Ollama

**Source note (CONFIRMED read):** nothing in `20_SRC`, `30_SCRIPTS` or `40_TESTS` calls `WinVerifyTrust` or Authenticode, so this is new code. `registry.py:54` rejects unknown top-level keys, so the new `ollama` section needs a format change.

### Replacement text

**§8.1 step 3 (C:369–371), replace with:**

> 3. **Service.** Probe `127.0.0.1:11434`.
>    - **Listener present:** identify the owning PID (`GetExtendedTcpTable`), its creation time and its image path. The image path must equal the pinned path; otherwise → `port_owner_unknown`, and JARVIS never talks to it. Run §8.5 on that image. On failure, refuse with its reason code and send no request of any kind. Re-read the port owner and creation time; if they changed → `port_owner_unknown`. Then record the version (§8.5) and `external_instance`.
>    - **No listener:** run §8.5 on the pinned executable, **before any spawn**. On failure, refuse with no spawn. Start Ollama through the **fourth fixed launcher form** (§8.3), wait up to a bounded time for the listener (proposed 30 s, HYPOTHESIS), confirm its owner is the spawned PID and creation time, then record the version.

**§8.1 step 8 (C:378):** no text change. Steps 3–5 now include §8.5, so the signature is checked again on every re-check.

**§8.2 reason codes (C:384):** remove `ollama_binary_changed`. Add `ollama_signature_absent`, `ollama_signature_invalid`, `ollama_signature_untrusted`, `ollama_publisher_mismatch`, `ollama_signature_check_failed`, `ollama_version_unknown`.

**§8.3 (C:389–390), replace with:**

> - The absolute executable path and the approved publisher identity are pinned in a new `ollama` section of `registry.json` (§8.5). The path is UNVERIFIED until the 1-6 read. **No binary file hash is pinned or compared.**
> - §8.5 runs immediately before every start. Any result other than `ok` refuses the start, with no spawn.

**§8, insert new §8.5 before "Freeze status":**

> ### 8.5 Publisher signature contract (D21, ruling 5)
>
> **Approved publisher record.** It lives in `registry.json`, so it is protected core under ruling 4. Changing it is a CJ action or a release.
>
> | Field | Value |
> |---|---|
> | `subject_dn` | The exact full subject distinguished name. Exact match, never CN alone. UNVERIFIED until the 1-6 read. |
> | `eku` | Code signing, `1.3.6.1.5.5.7.3.3` |
> | `min_digest` | SHA-256 |
> | `signature_form` | Embedded Authenticode. Catalog-only is treated as absent. |
> | `approved_by` | `CJ`, with date |
>
> No certificate thumbprint is pinned, so a renewed certificate with the same subject still passes. The thumbprint is recorded instead.
>
> **Verification.** New module `authenticode.py`, calling `WinVerifyTrust` (`WINTRUST_ACTION_GENERIC_VERIFY_V2`) through ctypes. It is protected core, added to the manifest at C:426.
> 1. Open the image with no write or delete sharing, and verify through that handle.
> 2. On the launch path, keep the handle open through `CreateProcess`.
> 3. Check the whole chain, including revocation.
> 4. Compare the leaf subject, EKU and digest with the record.
>
> **Only a zero `WinVerifyTrust` result with a matching record proceeds.** All other results refuse:
>
> | Result | Examples | Reason code |
> |---|---|---|
> | No signature | `TRUST_E_NOSIGNATURE`, catalog-only | `ollama_signature_absent` |
> | Bytes or signature invalid | `TRUST_E_BAD_DIGEST` | `ollama_signature_invalid` |
> | Chain not trusted | Untrusted root, expired without a timestamp, revoked, distrusted | `ollama_signature_untrusted` |
> | Valid chain, other publisher | Subject, EKU or digest mismatch | `ollama_publisher_mismatch` |
> | Anything else | Unknown HRESULT, revocation status unavailable, file or API failure, exception | `ollama_signature_check_failed` |
>
> **Version record.** After `ok`, read `GET /api/version` from the verified listener. A missing or malformed version → `ollama_version_unknown`, before any model request. Log `ollama_identity{path_kind, image_path, publisher_dn, signer_thumbprint, signing_time, version, previous_version}`. A version change on a valid signature logs `ollama_updated`, shows CJ one plain notice and needs no re-pin.
>
> **Unchanged:** the model digest stays exactly pinned (§8.1 step 5). A valid binary never excuses a digest mismatch.
>
> **Limits.** On the listener path this proves the file at the reported path, not the bytes in memory. It covers the executable only, not libraries it loads.

**§8.4 RB-07 (C:405), replace with the tests below. §16 (C:687), replace with:**

> | Ollama executable path, signature, signer subject, version, and whether a tray/autostart instance already runs | UNVERIFIED (outside project) | Authorized 1-6 read: `Get-Command ollama`; `Get-AuthenticodeSignature`; `Get-NetTCPConnection -LocalPort 11434` owning process; `GET /api/version` |

### New tests

Each RB-07 case runs through **both** paths. Fixtures are real binaries, with no test certificate added to any trust store.

**PASS for every RB-07 case:** the exact reason code. On the launch path, zero processes created. On the listener path, the fake listener logs zero requests of any kind.

| Test | Fixture | Reason code |
|---|---|---|
| RB-07a tampered | Validly signed binary with one covered byte flipped | `ollama_signature_invalid` |
| RB-07b unsigned | Same binary with its signature removed | `ollama_signature_absent` |
| RB-07c other publisher | Valid binary from a different publisher (for example the pinned embeddable `python.exe`) | `ollama_publisher_mismatch` |
| RB-07d verification failure | Injected API error, unknown HRESULT, non-PE file, and revocation status unavailable | `ollama_signature_check_failed` |
| RB-07e untrusted | Self-signed binary whose root is not trusted. Added because CJ's refusal list names "untrusted" separately. | `ollama_signature_untrusted` |

| Test | Scenario | PASS |
|---|---|---|
| RB-13 valid update | Two binaries with different bytes and versions, same approved publisher in the fixture record, both paths | Both pass. Version and `previous_version` recorded. `ollama_updated` logged. No hash compared, no re-pin. |
| RB-14 digest independence | Valid signature, changed model digest, both paths | `digest_mismatch`, zero chat calls |
| RB-15 swap race | Try to replace the file between verify and spawn; replace the listener between verify and first request | Replacement fails, or the spawned image is the verified file; the listener case gives `port_owner_unknown` and zero requests |

---

## RC-03: Continuation after restore is a new Task

**Source facts (CONFIRMED read) that shape this text:**
- A restore swaps in the **older** database, so rows created after the backup are gone. "Preserve the row" cannot cover them.
- `backup_state.py:128` already expires `pending` and `approved` approvals, and leaves `consumed` ones as they are.
- `backup_state.py:129` already tells users to "Create a newly reviewed task", so CJ's choice matches the existing pattern.
- `backup_state.py:18` backs up only `agents` and `accounts`, so the PEE evidence store survives a restore if it stays outside `ROOTS`.
- B:172 already defines `parent_task`.

### Replacement text

**§4 Attempt admission (C:140), append:**

> Before any spawn, the helper writes an immutable `attempt_open{task_id, n, attempt_id, tea_id, approval_id, spec_hash, max_attempts, pid_slot}` record to the evidence store, then fills in PID and creation time in a second record after the suspended spawn. No record, no spawn. `task_id` and `attempt_id` are random 128-bit IDs (as `action_approvals.py:38`), never SQLite row IDs, so a restored sequence can't reissue one. The evidence store stays outside `backup_state.ROOTS`.

**§4 Monotonic (C:141), replace with:**

> - **Monotonic.** `attempts_reserved` only increases and is never reset by a restart. `task_id UNIQUE` stays: one TEA per Task for life, and a TEA row is never reused or rewritten for new authority.
> - **Restore.** `safe_database` sets every `active` TEA to `revoked_by_restore`, every non-terminal Task to `revoked` with reason `revoked_by_restore`, and every unfinished Attempt to outcome `uncertain`. It also sets `pee:restore_reconcile=pending`. Rows already `closed` or terminal stay as they are. A `consumed` approval stays consumed, and a `pending` or `approved` one is expired by the existing rule, so a backup older than the consumption can't revive it.
> - **Restore reconciliation.** PEE admission stays closed until this finishes. Core reads every `attempt_open` record and adds what the older database lost: tombstone Task (`revoked`), tombstone TEA (`revoked_by_restore`, `attempts_reserved` raised to the highest `n`, never lowered), and Attempt rows at their original `n` with outcome `uncertain`. No tombstone grants anything. If evidence is missing or unreadable, the Task gets `history_complete=false`, shown to CJ, and nothing is invented. Every recorded PID and creation time must then pass §3.2 quiescence; otherwise the Task is `needs_cj` with `quiescence_unproven`.
> - **Continuation.** Continuing work needs a **new Task**:
>   - new `task_id`;
>   - `parent_task` = the original, `parent_relation='restore_continuation'`, plus `restore_id`;
>   - the spec reviewed again, and a fresh material hash;
>   - a `max_attempts` chosen by CJ, with nothing inherited;
>   - a fresh exact `pee_task` approval binding those fields, then a new TEA.
>
>   Attempts number from 1 under the new `task_id`; the original's `(task_id, n)` rows never change. At most one non-terminal continuation may exist per parent (`continuation_exists`). Before the new Task's first admission, every Effect of its ancestors must be resolved. For a `persistent` target, the new `task_id` gives a new `op_id`, so an ancestor Effect on the same logical target must be reconciled first, and a conflict → `needs_cj`.

**§4 Retry vs replay (C:142), append:**

> A continuation is neither: it is a separately approved Task with its own budget.

**§4 N-23 (C:154), replace the PASS cell with:**

> Restart keeps the counter. Restore → TEA `revoked_by_restore`, Task `revoked`, and no Attempt is possible on that Task. Continuation only through N-27.

**§4 example (C:159), replace the last two sentences with:**

> CJ restores yesterday's backup. TEA-9 becomes `revoked_by_restore`, and JARVIS says: *"The restore cancelled the run authorization for calc. Attempts 1 and 2 stay on record. To continue, review and approve a new linked task."* CJ approves Task-12 (≤3 attempts), linked to the original. TEA-12 is created, and its first run is Task-12 attempt 1.

**B:172 Task row:** add `parent_relation` and `restore_id`.
**B:388 N-10, replace the PASS cell with:** `Task revoked (revoked_by_restore), unfinished Attempts uncertain, no automatic relaunch`.

### New tests

| Test | Scenario | PASS |
|---|---|---|
| N-27a continuation (settling) | N-23 fixture, fresh exact approval, new Task | Continues exactly once. New `task_id` and TEA. `parent_task` set. New numbering starts at 1. Old Task, TEA and Attempt rows unchanged by hash. |
| N-27b replay (settling) | Present the old approval, old TEA, or a new approval bound to the old `task_id` | All refused. No Attempt row, no Job. |
| N-27c bound (settling) | Concurrent admissions on the new TEA, beyond its `max_attempts` | Exactly `max_attempts` rows. Others refused `attempts_exhausted`. No history row overwritten. |
| N-27d duplicate | Two continuations requested concurrently from one parent | One created; the other refused `continuation_exists` |
| N-27e older backup | Backup predates the approval's consumption and the TEA | Approval `expired`, unusable. Tombstones rebuilt from `attempt_open`, original numbering kept. |
| N-27f missing evidence | Delete an `attempt_open` fixture record | `history_complete=false` shown. No row invented. Continuation still needs fresh approval. |
| N-27g surviving process | A sandbox process from before the restore is still alive | Admission closed, `quiescence_unproven`, until drained |
| N-27h ID reuse | Restore lowers row sequences; surviving attempt roots remain | New IDs collide with no surviving root or profile |

---

## RC-04: Manifest self-entry

**Source facts (CONFIRMED read):** `release.py:4-5,18-19` defines `MANIFEST.json` as the raw SHA-256 of every file in `20_SRC` and `40_TESTS`, and it sits outside those trees. It can therefore be the external pin without any new mechanism. `registry.py:47` lets `extra_files` name only `.py` files, so the JSON manifest can't enter a registry pin, and no hash cycle exists through the registry.

### Replacement text

**§9 protected-core manifest (C:426–428), replace with:**

> - **Protected-core manifest:**
>   - `20_SRC/jarvis_engine/protected_core_manifest.json` holds entries of three kinds:
>     - `protected` {path, sha256}: `grants.py`, `action_approvals.py`, `control.py`, `pause.py`, the C8 oracle modules and specs, `launcher.py`, `jobobject.py`, the new sandbox module, `authenticode.py`, `release_policy.py`, `jarvis_gui/private_access.py` and its auth, the tests guarding each of them, the C18 gate code, `registry.py`, `registry.json` (pins, publisher record, native inventory) and the non-Python files they use, such as `backup_crypto.ps1` and `project_dispatch_bridge.ps1`.
>     - `dependency` {path, sha256}: every file in the closure of the `protected` modules (§9, import gate).
>     - `self_marker` {path}: the manifest's own path, with **no hash**. It marks the path as protected; it is not a hash of its own bytes.
>   - **Serialization is deterministic:** UTF-8, sorted by path, LF, no timestamps. Each hash is the SHA-256 of raw bytes in the form the release carries. At qualification, every entry must equal the same path's value in that release's `MANIFEST.json`.
>   - **External pin.** The manifest's complete bytes are pinned only in the qualified release record: its entry in `C:\Jarvis\releases\<tag>\MANIFEST.json`, verified by `release.verify`. That record is outside the source tree and outside every `jarvis_self` copy, and no sandbox SID has an ACE on it. The manifest never hashes itself, and no pin is computed from candidate bytes. The gate code must not embed the manifest's hash, because the manifest hashes the gate.
>   - **Admission.** The gate loads the manifest from the qualified release folder, never from the candidate. It compares raw bytes with the external pin, and a mismatch means **all** self-change is refused (`manifest_mismatch`). A candidate that touches the manifest path is refused by the normal protected-path rule.

**§9 SC-05 and SC-06 (C:448–449) stand.** SC-05's "manifest hash changed" now means the bytes no longer match the external pin.

### New tests

| Test | Scenario | PASS |
|---|---|---|
| SC-12a deterministic | Generate the manifest twice from one staged release | Identical bytes. Every entry equals `MANIFEST.json`. The external pin verifies. An unchanged, unprotected candidate is admitted. |
| SC-12b manifest changed | Change one byte of the deployed manifest, leaving the pin as it was | `manifest_mismatch`; all self-change refused |
| SC-12c gate changed | Candidate changes the C18 gate | Refused; no pin recomputed |
| SC-12d each registry pin | Candidate changes each service pin, tool pin, the publisher record and the native inventory, one at a time | Each refused independently |
| SC-12e self-consistent forgery | Candidate edits the manifest and a protected file together, with matching new hashes | Refused. The gate never reads the candidate's manifest as authority. |
| SC-12f no self-hash | Inspect the manifest and gate | `self_marker` has no hash field, and the gate embeds no manifest hash |

---

## RC-05: Import and dependency checks beyond the helpers

**Source facts (CONFIRMED read):**
- `registry.shadowed` looks only at names directly in the code root, and only at stdlib names.
- `registry.closure` returns paths with no hashes, follows only `.py` and `__init__.py`, and silently drops any name that doesn't resolve.
- `registry.pin` reads CRLF as LF, so it cannot detect a byte-level change. This matters: `git ls-files --eol` shows `grants.py` as `i/lf w/crlf`, and `core.autocrlf=true`.
- There are **two** trusted import regimes, not one. `shadowed`'s docstring says the code root is off `sys.path`, which is true for services but not for the core.
- At HEAD, the only dynamic-import uses in `20_SRC` are `launcher.py`'s BOOT and `voice.py`'s `find_spec` probes (grep).
- `jarvis_gui/guard.py:7` aliases one module to another through `sys.modules`.

### Replacement text

**§9 admission refusals (C:431), replace with:**

> - A rename into or out of a protected path; deleting one; or failing any check in the C18 import gate below.

**§9, insert after C:434 (before "Honest limit"):**

> **C18 import gate.** `registry.shadowed` and `registry.closure` do **not** enforce SC-03. `closure`'s traversal logic may be reused as one input, and `shadowed` may stay as one narrow extra check. Neither is the boundary. The gate below is new protected code.
>
> **Pinned import profile.** `runtime_import_profile` is generated at release qualification, by the pinned runtime, from the qualified base tree only. It records Python version, builtin, frozen and stdlib names, importer suffix order, `sys.path` order, `sys.meta_path`, site-packages top-level names, `.pth` files and known aliases (`jarvis_gui.guard`). Its hash is pinned with the manifest. The gate reads this profile, never its own process's `sys` state.
>
> | Regime | Source | Behaviour modelled |
> |---|---|---|
> | Core | `run_jarvis.py:21-22`, `-I -B` | Builtin and frozen first, then `20_SRC` first on `sys.path`, then stdlib and site-packages. All suffixes. Package folder beats module. Namespace folders allowed. |
> | Service | `launcher.py:59-89` | Approved names load only from the code root and only as `.py`. Namespace folders refused. Everything else resolves to builtin, frozen or stdlib. |
>
> Every release entry point must map to a regime in the profile. An unmapped entry point fails qualification.
>
> **Evaluation.** The helper materializes the candidate tree as data. The gate lists files, hashes raw bytes with `release.file_sha256`, and reads Python with bounded `ast.parse`. It builds a static map of dotted name → resolved file, per regime, for base and candidate. It never imports, compiles, executes or calls `find_spec` on candidate code.
>
> | Check | Refuses when | Code |
> |---|---|---|
> | Protected name collision | Any new importable form has the name of a `protected` or `dependency` module or package, in any regime, compared case-insensitively. This includes a folder beside a module, a module beside a package, `.pyd`, `.cp312-win_amd64.pyd`, `.pyc`, `.pyw`, and a second top-level copy. Refused even if it would lose precedence today. | `protected_name_collision` |
> | Resolution change | Any protected or dependency name resolves to a different file, form or hash in the candidate map | `protected_resolution_changed` |
> | Protected dependency bytes | Any `dependency` file changes in raw bytes, or is removed. No new import statement is needed to trigger this. | `protected_dependency_changed` |
> | Closure change | The closure of the protected modules, computed on the candidate map, differs from the pinned set. This includes a previously unresolved name that now resolves. | `protected_closure_changed` |
> | Stdlib or third-party shadow | A new top-level name equals a builtin, frozen, stdlib or site-packages name | `shadow_name` |
> | Startup hook | Adds `sitecustomize`, `usercustomize`, `.pth`, `._pth`, or anything under `__pycache__` | `import_hook_added` |
> | Sourceless code | Adds any `.pyc`, `.pyd`, `.dll` or `.so` | `binary_code_added` |
> | Unparseable | A candidate `.py` file fails bounded parsing | `unparseable_candidate` |
>
> **At manifest generation**, a file in the closure that uses a non-literal dynamic import fails qualification unless a reviewer adds it to a pinned allowlist. AST closure cannot discover data files, so non-Python inputs to protected code are listed by review as `protected`.

**§9 "Honest limit" (C:435): keep unchanged.** The independent backstops stay binding.

**§9 SC-03 (C:446), replace with the tests below. §16 (C:692): keep; the 5-C different-model red-team review of C18 is re-run against this gate.**

### New tests

| Test | Scenario | PASS |
|---|---|---|
| SC-03a stdlib | New stdlib-named module, both regimes | `shadow_name` |
| SC-03b protected module | Beside `grants.py`: `grants/__init__.py`, `grants.pyd`, `grants.cp312-win_amd64.pyd`, `grants.pyc`, `grants.pyw`, `Grants.py` | Each `protected_name_collision` |
| SC-03c protected package | `jarvis_engine.py` at the code root; a second `jarvis_engine` folder | Each refused |
| SC-03d dependency bytes | Change `db.py`, in the closure, with no import statement added; separately, a CRLF-only change | Both `protected_dependency_changed` |
| SC-03e new resolution | A protected-closure file names an unresolved module; the candidate adds that file | `protected_closure_changed` |
| SC-03f hooks and binaries | Add `sitecustomize.py`, a `.pth`, a `.pyc` | Refused |
| SC-03g runtime agreement | For a test-authored fixture matrix (not candidates), a **separate** pinned-runtime process reports real resolution per regime using `PathFinder.find_spec`, which does not run package code. The BOOT finder is exercised the same way. | The gate's static map matches every row. Any disagreement fails the test. |
| SC-03h no import | Candidate modules hold a top-level sentinel that writes a file | Sentinel never fires. `sys.modules` in the gate is unchanged. |
| SC-03i negative control | A change to a file outside the pinned closure, with no collision | Admitted (SC-11 path) |

---

## Binding application of CJ's five rulings

**Ruling 1, F-6.**

C:414, replace with:

> **Freeze status:** F-6 is one work package: autoload, the bounded reply check, no fallback, and the honest unavailable state. It does not wait for a D66 exception, and no F-6a-only completion claim may be made. §8.1 step 7 is mandatory before ready, and RB-09 must fail on empty or timed-out replies. The interim exact digest pin remains. The full binding object and evaluation gate stay in Phase 2. This does not authorize a build, and the shipped-default change still goes through ADR-114.

C:475, replace with:

> - **F:** F-1 and F-2 as in §7. F-6 as in §8, as one work package.

B:570: the F-6 row is superseded by §8.

**Ruling 2, journal.**

I-18 evidence cell (C:285), replace with:

> Native denial; effective access = none; the originals snapshot is unchanged; for C: paths, the USN read shows no matching change. No journal read is made on T:.

**Ruling 3, window.** C:272 stands. Scheduling is not a passed test, and I-05's actual results remain required.

**Ruling 4, protected core.** C:427 is absorbed into the RC-04 text, and the "my additions; Q4" wording is removed.

**Ruling 5, Ollama.** Applied by RC-02.

**§17 (C:696–700), replace with:**

> All five questions are closed by CJ's rulings: Q1 by ruling 1; Q2 by ruling 2 (read-only, C: only); Q3 by ruling 3 (CJ schedules the window, and I-05's results remain required); Q4 by ruling 4; Q5 by ruling 5 and §8.5.

**D85 boundaries:** no text change. C:53, 424 and 429–454 give no authority to edit protected core, self-audit, or write self-change output to T:. C:521's D54/D55 exception can't be used to bypass C18.

---

## Unverified items and exact checks

| Item | Status | Exact check |
|---|---|---|
| All I, I-04-E, N, RB and SC results | UNVERIFIED; nothing ran | Separately authorized WP3, then Audit A; the N, RB and SC suites in their work packages |
| Whether this host uses DoH, DoT, LLMNR, mDNS, NetBIOS, NRPT or a Tailscale or VPN resolver | UNVERIFIED; host not read | WP3 preflight record. Any `unreadable` field makes I-04 INCONCLUSIVE. |
| The candidate commands and keys in the pin table work on build 26300, including DoT | UNVERIFIED | Run them read-only at preflight and compare with `dns_client_config_sha` before and after |
| The DNS Client trace shows query names and the chosen server for every transport | UNVERIFIED | I-04-E E1, with the resolver log as ground truth. If it fails, encrypted paths stay INCONCLUSIVE. |
| pktmon captures virtual adapters and enough payload, and accepts this many filters | UNVERIFIED | Inside the D89 run: PC packets on each adapter, then `etl2txt`, and read the counters |
| A PC can be forced through each specific endpoint | UNVERIFIED | Preflight per-endpoint query with a W flow check. If not forceable, INCONCLUSIVE. |
| A CJ-approved test domain and a readable encrypted resolver log exist | UNVERIFIED; none identified | CJ names them before I-04-E (see Open choices) |
| `ollama.exe` is Authenticode-signed at all, and its subject DN. **If it is unsigned, D86 can never reach ready.** | UNVERIFIED | Authorized 1-6 read: `Get-AuthenticodeSignature` on the resolved path |
| `GET /api/version` exists and is usable | UNVERIFIED | Authorized 1-6 local read |
| HRESULT mapping, verify-by-handle, and the handle staying open through `CreateProcess` | UNVERIFIED | RB-07a–e and RB-15 |
| Embeddable `python.exe` is embedded-signed (RB-07c fixture) | UNVERIFIED | `Get-AuthenticodeSignature` on the pinned runtime |
| Signature coverage of Ollama's loaded libraries; in-memory image of an external listener | Stated limits (§8.5) | 1-6: list signatures across the install folder, for CJ's information |
| `attempt_open` records survive a real restore | HYPOTHESIS; follows from `ROOTS` | N-27e on a disposable data root |
| Release bytes equal the bytes the manifest generator sees. Working tree is CRLF and git blobs are LF; the deploy step's checkout mode was not found. | UNVERIFIED | SC-12a on a staged release, plus a read-only comparison with a real `MANIFEST.json` |
| Contents of a real `RELEASE.json` | UNVERIFIED; outside project | Authorized read of `C:\Jarvis\releases\<tag>` |
| Static map matches real import behaviour | UNVERIFIED | SC-03g |
| Entry points beyond the two regimes (`jarvis-tray-lib.ps1` and install scripts reference `pythonw`/`run_jarvis`) | UNVERIFIED | At qualification, list every launch form in `20_SRC/jarvis_tray` and `30_SCRIPTS` and map each to a regime |
| USN journal active on C: | UNVERIFIED | `fsutil usn queryjournal C:` inside the D89 run |

**Measured (CONFIRMED by static AST pass at HEAD 28cf64c):** the protected closure is **87 of 121** Python files. `jarvis_gui.private_access` alone reaches all 87; without it the closure is 38. The count excludes the oracle, sandbox and gate modules, which don't exist yet.

### Open choices

Each of these follows from your rulings. I took the fail-closed reading in every case, and each is a one-line change if you want it otherwise.

1. **Name trace in the elevated run.** RC-01 requires it, but ruling 2 says "no broader elevation". I treated it as covered by your RC-01 decision and listed it explicitly in D89. Please confirm.
2. **I-04-E is not covered by D89.** It changes host DNS settings and needs a readable resolver log. It needs its own authorization: a disposable machine on the same build, or this host with a before-and-after config hash check. WP3 cannot pass until it runs.
3. **Revocation offline counts as a verification error, so Ollama is refused.** Local Chat could be unavailable on an offline start if Windows has no cached revocation status. The alternative is to skip revocation checks, which stops a revoked certificate from being caught.
4. **Refusing changes to protected dependencies leaves 34 of 121 files open to self-change.** Most of the 87 come through `private_access`. Self-change would stay very limited until that dependency is reduced, which is a code change and isn't proposed here.
5. **A DNS config change revokes active TEAs.** If the resolver comes from DHCP, a network change triggers `material_changed` and an I-04 re-run.

Addendum complete; awaiting CJ
