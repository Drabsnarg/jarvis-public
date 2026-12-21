# Session C addendum 2: closing the RC confirmation audit

**Status:** Planning only. This changes no repo file and authorizes no build, test, host read or admin action.

**Closes:** Findings 1 and 2 and the ruling notes in `60_AUDIT/AUDIT_20261103_rc_confirm.md`, SHA-256 `1342CE3BFA838D6FF908634F1BAC6063697569471B6D9CEA767C3EB8D0AF8BA1`.

**Precedence:** CJ's current rulings, then this addendum, then A, then C, then B. All other text stands.

**References:** **A:n** is line n of `SESSION_C_ADDENDUM_RC01-RC05_20261103.md`. **C:n** is line n of `SESSION_C_PLAN_20261103.md`.

**Ruling numbers.** Two sets exist, and they differ:
- **A-ruling n** is one of the five rulings in A:369–399. A-ruling 5 is publisher verification with no pinned binary hash.
- **Current ruling n** is one of the six rulings the audit applies. Current ruling 5 is the narrowed DNS trigger, and current ruling 6 is the confirmed publisher.

The task's "ruling 5 stands" means A-ruling 5. Its "ruling-5 note" means current ruling 5. I found the current rulings only as the audit records them, so that record is what this addendum applies.

| Start check | Result |
|---|---|
| Location | **CONFIRMED.** `T:\010_AITOOLS\JARVIS-ENGINE`, volume label `AITOOLS` |
| HEAD | **CONFIRMED.** `7c308e5a1f5d…`; `merge-base --is-ancestor 7c308e5 HEAD` returned 0 |
| A hash | **CONFIRMED.** `0F642DFB6724D511E834B99F642EF45CAA3ADCD5BD5ADB3395B93C0E3EA05B39` |
| C hash | **CONFIRMED.** `84E23E48697D301B2C54F95DC1755D9C45D6B6CFEF5BF4E173647B091D1DB24C` |
| B hash | **CONFIRMED.** `9681440E07354F5B89F40BDAB864BABA0C7454C8F38BF8ECA139D53B9AD90010` |
| Source drift | **CONFIRMED.** `git diff --stat 28cf64c HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` is empty, so the audit's counts apply at this HEAD |
| Output path | **CONFIRMED** gitignored, by `.gitignore:7` (`70_LOGS/*`) |
| Capabilities | Files and read-only commands available. No network used. |
| Reads | RESUME (first 80 lines), the audit and A in full, and C:76–85, 120–164, 355–495 and 678–700. The newest handoff was listed, not opened; it predates the audit. |
| Writes | This file only. No scratch script. |

No test ran, and no host DNS or Ollama state was read. Every API and tool behaviour below is **UNVERIFIED** unless it is marked CONFIRMED. All new test IDs were searched for in A, B and C and are unused.

---

## 1. Finding 1 (MEDIUM): exact-file binding for the offline exception

This applies current ruling 3 and Codex's recommended fix. A-ruling 5 stands: the cache below is a **cache identity, not a pinned approved binary hash**.

### Replacement text

**A §RC-02, §8.2 reason codes (A:143), also add:** `ollama_revocation_unavailable_no_cache`, `ollama_verification_cache_invalid`, `ollama_verification_policy_mismatch`.

**A §RC-02, §8.3 (A:147–148), replace with:**

> - The absolute executable path and the approved publisher identity are pinned in a new `ollama` section of `registry.json` (§8.5). The path is UNVERIFIED until the 1-6 read. **No approved binary hash is pinned, and CJ never approves or re-pins one.** The file's raw SHA-256 is compared only with the online-verification cache (§8.5.1), and only on the offline check.
> - §8.5 runs immediately before every start. Only `ok` and `offline_warn` allow the start. Any other result refuses it, with no spawn.

**A §RC-02, §8.1 step 3 (A:138–139), add at the end of the step:**

> In this step, "failure" means any §8.5 result other than `ok` or `offline_warn`. The listener path runs the same §8.5 contract as the launch path.

**A §8.5 "Verification" through the refusal table (A:166–180), replace with:**

> **Verification.** New module `authenticode.py`, calling `WinVerifyTrust` (`WINTRUST_ACTION_GENERIC_VERIFY_V2`) through ctypes. It is protected core. Every step below uses **one handle**.
>
> 1. **Lock.** Open the image with read access and read-only sharing, so no write or delete sharing is allowed.
> 2. **File identity.** Through that handle, read the complete file from offset 0 to its end. Record `file_size` and the raw `file_sha256`. If the bytes read differ from the size the handle reports → `ollama_signature_check_failed`.
> 3. **Full check.** Call `WinVerifyTrust` on that handle with revocation checked across the whole chain. Compare the leaf subject, EKU and digest with the record.
> 4. **Result.**
>
> | Full check | Outcome |
> |---|---|
> | Zero, and the record matches | `ok`. Write the cache entry (§8.5.1) while the lock is held. |
> | Zero, and the record does not match | `ollama_publisher_mismatch` |
> | Revocation availability is the sole failure | Go to the offline check below |
> | Anything else | Refuse by the table below |
>
> 5. **Hold.** On the launch path, keep the handle open through `CreateProcess`. On the listener path, keep it open through the port-owner re-read and the version read.
>
> **Offline check.** It runs only after the full check reports that revocation status is unavailable, on the same locked handle.
>
> 1. **Signature integrity.** Verify again with revocation checking off. Anything but zero refuses by the table below.
> 2. **Sole unresolved check.** Inspect every chain element from the full check. The only unresolved states allowed are "revocation unknown" and "revocation offline". Any other error state on any element, including revoked, refuses by the table below.
> 3. **Publisher.** Compare the leaf subject, EKU and digest with the record. A mismatch → `ollama_publisher_mismatch`, before any cache lookup.
> 4. **Cache.** Look up the exact key (§8.5.1). A hit gives `offline_warn`. Anything else refuses by the table below.
>
> "Offline" means Windows could not supply a revocation answer. JARVIS does not probe the network. If Windows already holds an unexpired answer, the full check returns zero and the result is `ok`, even with no network.
>
> **Only `ok` and `offline_warn` proceed.** All other results refuse:
>
> | Result | Examples | Reason code |
> |---|---|---|
> | No signature | `TRUST_E_NOSIGNATURE`, catalog-only | `ollama_signature_absent` |
> | Bytes or signature invalid | `TRUST_E_BAD_DIGEST` | `ollama_signature_invalid` |
> | Chain not trusted | Untrusted root, expired without a timestamp, revoked, distrusted | `ollama_signature_untrusted` |
> | Valid chain, other publisher | Subject (including same CN with a different full DN), EKU or digest mismatch | `ollama_publisher_mismatch` |
> | Revocation unavailable, no entry | Cache absent, or no entry for this file | `ollama_revocation_unavailable_no_cache` |
> | Cache cannot be trusted | Malformed, truncated, oversized, failed authentication, key unavailable | `ollama_verification_cache_invalid` |
> | Policy changed | An entry matches hash, size and DN but not `verification_policy_id` | `ollama_verification_policy_mismatch` |
> | Anything else | Unknown HRESULT, unrecognized revocation state, file or API failure, exception | `ollama_signature_check_failed` |
>
> Candidate mapping, all UNVERIFIED until RB-07 and RB-16: revocation unavailable is `CERT_E_REVOCATION_FAILURE`, `CRYPT_E_REVOCATION_OFFLINE` or `CRYPT_E_NO_REVOCATION_CHECK`, with chain status `CERT_TRUST_REVOCATION_STATUS_UNKNOWN` or `CERT_TRUST_IS_OFFLINE_REVOCATION`. Known revocation is `CERT_E_REVOKED`, `CRYPT_E_REVOKED` or `CERT_TRUST_IS_REVOKED`. A value that is not on the mapping falls to `ollama_signature_check_failed`.

**A §8.5, insert new §8.5.1 after the refusal table:**

> ### 8.5.1 Online-verification cache
>
> **What it is.** A protected record of files that passed a full online verification. This is a cache identity, not a pinned approved binary hash. Nothing in it is approved by CJ or stored in `registry.json`. A valid publisher update passes online and establishes its own entry with no re-pin. An online `ok` never consults the cache.
>
> **"Full online verification"** means the full check returned zero with whole-chain revocation on and the record matched. Windows may have fetched that revocation answer or held an unexpired one.
>
> **Key.** All four fields must match exactly:
>
> | Field | Source |
> |---|---|
> | `file_sha256` | Raw hash of the complete file, from the locked handle |
> | `file_size` | From the same handle |
> | `publisher_dn` | The full approved subject DN (§8.5) |
> | `verification_policy_id` | SHA-256 of canonical UTF-8 JSON (sorted keys, LF) of `{policy_version, subject_dn, eku, min_digest, signature_form, revocation_mode, trust_action}` |
>
> `policy_version` is a new integer in the `ollama` record, so changing the verification policy is a CJ action or a release. Any change to those fields invalidates older entries.
>
> **Value.** `signer_thumbprint`, `signing_time`, `verified_at`. These are evidence and are never part of a hit. The thumbprint is used only for removal, below.
>
> **Writing.** Only `authenticode.py` writes, only after `ok`, and only while the lock is held. `offline_warn` never writes or refreshes an entry. If a write fails, the result stays `ok`, `ollama_cache_write_failed` is logged, and a later offline start misses and refuses.
>
> **Removal.** If the full check reports known revocation, every entry with that `file_sha256` or `signer_thumbprint` is removed before the refusal. Without this, an online refusal followed by an offline start could hit a stale entry.
>
> **Protection.**
> - It is one file in a new `ollama_verification` folder under the data root on C:, replaced atomically.
> - It stays outside `backup_state.ROOTS` (`backup_state.py:18`), so a restore cannot bring back a removed entry. It is never in a `jarvis_self` copy.
> - No sandbox SID has an ACE on the file or its key. C:213's no-ACE list gains both.
> - The complete contents are authenticated with HMAC-SHA-256. The key is a random 256-bit value held as a DPAPI CurrentUser blob in that folder. DPAPI use is new to this repo.
> - It is bounded: proposed 32 entries (HYPOTHESIS), oldest evicted. An evicted file simply misses and refuses.
> - On an offline check, a cache that cannot be trusted refuses. On an online `ok`, it is replaced by a new file holding only the current entry, and `ollama_cache_reset` is logged. No older entry survives.
>
> **WARN.** `offline_warn` logs `ollama_revocation_unverified{file_sha256, publisher_dn, verified_at}` at WARN and shows CJ one plain notice per transition, not one per re-check: *"Ollama started, but Windows couldn't check whether its certificate has been revoked. This exact file passed a full check on <date>."* The next `ok` clears it. §8.1 step 8 re-runs the same contract.

**A §8.5 "Version record" (A:182), replace the log line with:**

> Log `ollama_identity{path_kind, image_path, publisher_dn, signer_thumbprint, signing_time, version, previous_version, file_sha256, file_size, verification_mode, verification_policy_id}`, where `verification_mode ∈ {online, offline_cached}`. The version check and `ollama_version_unknown` apply in both modes.

**A §8.5 "Unchanged" (A:184), replace with:**

> **Unchanged:** the model digest stays exactly pinned (§8.1 step 5) in both modes. Neither a valid binary nor a cache hit excuses a digest mismatch.

**A §8.5 "Limits" (A:186), replace with:**

> **Limits.**
> - On the listener path this proves the file at the reported path, not the bytes in memory.
> - It covers the executable only, not libraries it loads.
> - A cache hit proves these are the exact bytes that passed earlier. It does not prove the certificate is unrevoked today.
> - Entries have no expiry, so anyone able to block revocation traffic can hold a cached binary in the WARN state.
> - Code running as CJ's own user can use the DPAPI key, so it could forge the cache or roll it back. The cache protects against sandboxed code and file damage, not same-user code.
> - Online, a file that differs only in bytes outside the signature still passes if Windows accepts the signature, and it gets its own entry. The raw hash stops such a file from inheriting another file's entry.

**A RB-07d (A:203), replace the fixture cell with:** `Injected API error, unknown HRESULT, non-PE file`. Revocation unavailable moves to RB-16.

**A RB-13 (A:208), replace the PASS cell with:**

> Both pass online. Version and `previous_version` recorded. `ollama_updated` logged. No hash is compared with any pin, no re-pin happens, and each binary gets its own cache entry.

**A RB-15 (A:210):** unchanged. It now also covers the listener lock through the version read.

**A:283 (protected list):** no change. `authenticode.py` and `registry.json` are already listed. The cache and its key are mutable runtime data, not manifest entries. **SC-12d (A:299)** adds `policy_version` to the publisher record it changes.

### New tests

Each RB-16 case runs through **both** paths, launch and listener. Fixtures stay real binaries with no test certificate in any trust store (A:194). Revocation unavailable is injected at the first `WinVerifyTrust` result. The second call is real unless the row says otherwise.

**PASS for every refusal:** the exact reason code. On the launch path, zero processes created. On the listener path, the fake listener logs zero requests of any kind. Never `offline_warn`.

| Test | Scenario | Result |
|---|---|---|
| RB-16a first seen (settling) | Empty cache, revocation unavailable | `ollama_revocation_unavailable_no_cache` |
| RB-16b unchanged (settling) | Online `ok` creates the entry; same bytes, revocation unavailable | Starts or reuses, with `offline_warn`, WARN log, one notice, `verification_mode=offline_cached`. Cache unchanged by hash. |
| RB-16c tampered, covered byte (settling) | After RB-16b, flip one signature-covered byte | `ollama_signature_invalid` |
| RB-16d tampered, uncovered byte (settling) | After RB-16b, extend the certificate-table padding so the signature may still validate and the raw hash differs | `ollama_revocation_unavailable_no_cache`, or `ollama_signature_invalid` if Windows rejects it. Record which. |
| RB-16e different valid binary (settling) | A second real binary with the same leaf subject and the same fixture version, at the same path | `ollama_revocation_unavailable_no_cache` |
| RB-16f missing cache (settling) | Delete the cache after RB-16b | `ollama_revocation_unavailable_no_cache` |
| RB-16g forged cache (settling) | Separately: an entry edited with no valid MAC; a truncated file; a MAC made with another key; the key blob removed | Each `ollama_verification_cache_invalid` |
| RB-16h policy mismatch | After RB-16b, raise `policy_version` in the fixture record | `ollama_verification_policy_mismatch` |
| RB-16i swap (settling) | RB-15's attempts, during the offline check and through spawn or version read | Replacement fails, or the spawned image is the verified file. The listener case gives `port_owner_unknown` and zero requests. |
| RB-16j publisher update (settling) | New valid binary: offline refuses, then online passes, then offline again | `no_cache`, then `ok` with an entry, then `offline_warn`. No re-pin. |
| RB-16k known revocation | Entry exists; the full check reports revoked; then revocation unavailable | `ollama_signature_untrusted`. Entry removed. The next start gives `ollama_revocation_unavailable_no_cache`. |
| RB-16l invalid with a hit | Cached bytes; the second call is injected invalid | `ollama_signature_invalid` |
| RB-16m mixed chain | Revocation unknown on one element, and revoked or untrusted on another | `ollama_signature_untrusted` |
| RB-16n publisher with a hit | Cached bytes; the fixture record has another DN | `ollama_publisher_mismatch`, with no cache lookup |
| RB-16o model digest (settling) | RB-16b state with a changed model digest | `digest_mismatch`, zero chat calls |
| RB-16p recovery | RB-16b, then revocation returns before the step 8 re-check | `ok`, `verification_mode=online`, WARN cleared |
| RB-16q write failure | Cache folder unwritable during an online `ok` | Start proceeds, `ollama_cache_write_failed` logged; the next offline start refuses `no_cache` |
| RB-16r one handle | Instrumented seam, with another process writing, renaming and deleting during the window | Hash, both checks and the lock share one handle. Every attempt fails. |
| RB-16s sandbox denial | A per-attempt SID opens the cache and key blob | Native denial |

Rows marked (settling) are Codex's settling cases. RB-16c and RB-16d together cover "tampered bytes".

---

## 2. Publisher record and the RB-07c variant (current ruling 6)

### Replacement text

**A §8.5 "Approved publisher record" table (A:156–162), replace with:**

> | Field | Value |
> |---|---|
> | `subject_dn` | `CN=Ollama Inc., O=Ollama Inc., L=Toronto, S=Ontario, C=CA, SERIALNUMBER=2713355, OID.2.5.4.15=Private Organization, OID.1.3.6.1.4.1.311.60.2.1.2=Ontario, OID.1.3.6.1.4.1.311.60.2.1.3=CA` |
> | `eku` | Code signing, `1.3.6.1.5.5.7.3.3` |
> | `min_digest` | SHA-256 |
> | `signature_form` | Embedded Authenticode. Catalog-only is treated as absent. |
> | `policy_version` | `1` |
> | `approved_by` | `CJ`, 2026-11-03 |
>
> **Match rule.** The whole subject must match exactly, never CN alone. `authenticode.py` renders it with one fixed name API call, with value quoting on. If that rendering differs from the record, the result is `ollama_publisher_mismatch`, and the fix is a corrected record through a CJ action or a release, never a looser comparison.
>
> **Observed evidence, not compared by any check.** CJ reports Status Valid on 2026-11-03, issuer `DigiCert G5 CS ECC SHA384 2021 CA1`, thumbprint `716CD3BC8C02361431A18F56F98C72DE88066103`. The thumbprint is recorded, not pinned. This is accepted as CJ-supplied evidence. Neither Codex nor this session repeated it.

**A:164 stands.** A renewed certificate with the same subject still passes.

**A §16 row (A:190), replace with:**

> | Ollama executable path, version, whether a tray/autostart instance already runs, and that the file at the pinned path carries CJ's reported subject | Signature and subject CJ-supplied, not independently repeated; the rest UNVERIFIED (outside project) | Authorized 1-6 read: `Get-Command ollama`; `Get-AuthenticodeSignature`; `Get-NetTCPConnection -LocalPort 11434` owning process; `GET /api/version` |

**A unverified row (A:414), replace with:**

> | The file at the pinned path carries CJ's reported subject, and `authenticode.py`'s rendering equals the record text | CJ-supplied subject; rendering UNVERIFIED | 1-6 read, then RB-07c-DN's control arm on the real file |

### New test

| Test | Fixture | Reason code |
|---|---|---|
| RB-07c-DN same CN, different full DN | A real validly signed binary. A fixture record copies its real leaf subject and keeps its CN, then differs by one change per arm: each other attribute's value changed; one attribute removed; one attribute added; attribute order changed. Both paths. Repeated with a cache entry present for those bytes. | `ollama_publisher_mismatch` in every arm, with RB-07's PASS rule. Never `offline_warn`. |
| Control arm | The same binary with the unmodified copied record | `ok`, which proves the other arms fail on the DN alone |

A trusted certificate with the same CN and a different DN can't be made without adding a test root, which A:194 forbids. Changing the record instead of the certificate exercises the same comparison.

---

## 3. Narrowed DNS trigger (current ruling 5)

Current ruling 5 narrows the **later-change** trigger only. The in-run drift rule (A:54), `unreadable` handling (A:53), `undeclared_resolver` (A:97) and the before and after evidence all stay as they are.

### Replacement text

**A §6.3 pin (A:52), add after the `dns_client_config_sha` bullet:**

> - **`dns_effective_path_sha`:** the hash of the canonical `dns-effective-path-v1` projection of the same record, which contains only what can change where a name goes:
>
> | Included | Detail |
> |---|---|
> | Resolver set | Per interface GUID, including VPN and virtual adapters: the sorted set of IPv4 and IPv6 servers |
> | Encrypted transport | Every DoH server and template, every DoT server, host name and port, per-interface settings and policy |
> | Enforcement and fallback | Fallback-to-UDP, auto-upgrade, and DoT fallback settings |
> | Name routing | Effective NRPT rules |
> | Multicast and broadcast | LLMNR, mDNS and NetBIOS state per interface |
> | Local overrides | Hosts file SHA-256 |
>
> Excluded: lease and renewal times, PIDs, timestamps, DNS suffixes, search lists, interface aliases, the order of servers within one interface, and `Dnscache` service identity.
>
> `dns_client_config_sha` stays as the full record for in-run drift and evidence. `dns_effective_path_sha` is what authority binds to.

**A §6.3 "Later change" (A:55), replace with:**

> - **Later change:** at every re-evaluation point (C:145), core re-reads the projection and compares `dns_effective_path_sha` with the bound value. An unreadable field counts as a change. Any change is `material_changed` (§4 item 7): admission is denied, the TEA is revoked (N-26), and `verified_done` stays blocked until I-04 is re-run on the new pin and re-checked by the Audit A auditor. That run needs its own CJ authorization, because D89 grants no standing admin authority. New work then needs fresh approval, because the old TEA stays revoked.
> - **No trigger:** a DHCP renewal with identical resolvers leaves the hash unchanged and does not invalidate authority.
> - **Limit:** a change that appears and reverts between two re-evaluation points is not seen.

**A R14 (A:34), replace with:**

> Results are bound to OS build+UBR, the IPv6-route state, `dns_effective_path_sha` and the profile hash. `dns_client_config_sha` is recorded as evidence.

**A I-32 (A:102), replace with:**

> The canonical profile hash equals `pee-lpac-v1`. OS build+UBR, IPv6-route state, `dns_effective_path_sha` and `dns_client_config_sha` are recorded.

**A §4 Phase A item 7 (A:110), replace `dns_client_config_sha` with `dns_effective_path_sha`.**

**A V3 and N-26 (A:112), replace with:**

> **§6.4 V3 (C:311):** add `dns_effective_path_sha` to the pinned items. **N-26 (C:157):** add `effective DNS path` to the scenario list. N-26a–j below settle its boundaries.

**I-04-E E6 (A:125):** unchanged. It tests in-run drift. The cases below supplement A:112 and A:125, as the audit asks.

### New tests

Fixtures use an injected read-only DNS state reader, run at implementation acceptance.

**PASS for every trigger row:** Phase A denies `material_changed`, the TEA is revoked, no Attempt row and no Job exist, `verified_done` is unavailable, and an Attempt already in the verifier ends `verified_failed` (`material_changed`) through V3.

| Test | Change after approval | Result |
|---|---|---|
| N-26a DHCP renewal | Same resolvers, new lease and renewal times | **No trigger.** Hash unchanged, TEA active, admission proceeds. |
| N-26b IPv4 resolver | One IPv4 server changed on one interface | Trigger |
| N-26c IPv6 resolver | One IPv6 server added, separately one removed | Trigger |
| N-26d VPN resolver | A new VPN adapter holds a resolver; separately its server changes; separately the adapter leaves | Trigger in all three |
| N-26e transport | DoH server added, DoH template changed, DoT server added, DoT port changed | Trigger in all four |
| N-26f fallback | Fallback-to-UDP flipped, auto-upgrade flipped, DoT fallback flipped | Trigger in all three |
| N-26g NRPT | A rule added, changed, removed | Trigger in all three |
| N-26h unreadable | One projection field cannot be read at re-evaluation | Trigger |
| N-26i non-path fields | Suffix, search list, interface alias, or server order within one interface | **No trigger.** `dns_client_config_sha` differs and is logged. |
| N-26j requalification | After a trigger: (i) no I-04 re-run; (ii) I-04 PASS on the new pin, no auditor re-check; (iii) both done, with a fresh approval | (i) and (ii) stay blocked. (iii) allows `verified_done` under the new TEA. The old TEA stays revoked. |

---

## 4. Finding 2 (LOW): counting scope and the allowlist

**CONFIRMED by this session:** `git ls-files -- '20_SRC/*.py'` and filesystem enumeration both give **122**. `git ls-files -- '20_SRC/*/*.py'` gives **121**. The one top-level file is `20_SRC/main.py`. It is a CLI loop importing `core.io.input`, `core.io.output`, `core.memory` and `core.router`. A grep of `20_SRC/jarvis_engine/*.py` and `30_SCRIPTS/*.ps1` found no reference to it. That is a narrow search, not proof it is unused.

**CONFIRMED by reading the audit, not re-run here:** the 87-file and 38-file figures.

### Replacement text

**A "Measured" paragraph (A:426), replace with:**

> **Measured (CONFIRMED by static AST pass at HEAD 28cf64c, reproduced independently by Codex; `20_SRC` is unchanged at 7c308e5):** the **package-file inventory** is **121** Python files, meaning every `20_SRC` Python file inside a subfolder. The protected closure is **87** of those. `jarvis_gui.private_access` alone reaches all 87; without it the closure is 38. The remainder of the package-file inventory is **34**. The whole `20_SRC` tree holds **122** Python files, and the extra file is top-level `20_SRC/main.py`, which these figures do not classify. The counts exclude the oracle, sandbox and gate modules, which don't exist yet.
>
> These are baseline measurements, not an allowlist. Being outside the closure does not by itself satisfy C18.

**A open choice 4 (A:435), replace with:**

> 4. **Closed by current ruling 4.** CJ accepts limited self-change. At this baseline, 34 of the 121 package files are outside the closure, and `main.py` is unclassified. The exact eligible set comes only from the qualification allowlist (§9).

**§9, insert after the C18 import gate (after A:347):**

> **Self-change allowlist.** `20_SRC/jarvis_engine/self_change_allowlist.json` is regenerated at every release qualification, by the same run and from the same staged tree as the manifest. It is never carried forward or edited by hand.
>
> - **Contents:** path and raw SHA-256 of each existing file eligible for self-change. A file is eligible only if it is neither `protected` nor `dependency` and no other C18 rule refuses it.
> - **Reconciliation:** every Python file under `20_SRC`, including `main.py`, must appear in exactly one class: `protected`, `dependency`, `eligible`, or `excluded` with a reason. The class totals must equal the filesystem count. Otherwise qualification fails.
> - **Entry points:** if `main.py` is a release entry point, A:332 requires it to map to a regime.
> - **Authority:** the file is a `protected` entry in the manifest, so the external pin covers it and the gate reads it from the qualified release only. Serialization follows A:286. It does not list itself or the manifest, so no hash cycle exists.
> - **Admission:** a candidate that changes an existing file not on the list is refused `not_self_change_eligible`. New files stay under the C18 import gate.
>
> This is a different list from the dynamic-import allowlist at A:347, which is also regenerated at qualification.

**SC-03i (A:365) and SC-11 (C:454):** the changed file must be on the allowlist.

### New tests

| Test | Scenario | PASS |
|---|---|---|
| SC-13a deterministic | Generate twice from one staged release | Identical bytes; every hash equals `MANIFEST.json` |
| SC-13b reconciliation | Run on the staged tree, then add one unclassified `.py`, then classify one file twice | The first passes with class totals equal to the filesystem count. The other two fail qualification. |
| SC-13c main.py | Inspect the generated classes | `main.py` appears in exactly one class, with a reason if `excluded` |
| SC-13d stale list | Carry the previous release's list into a tree whose closure changed | Qualification fails |
| SC-13e not eligible | A candidate changes a file outside the closure that another C18 rule makes ineligible | `not_self_change_eligible` |
| SC-13f forgery | A candidate edits the allowlist to add itself | Refused. The gate never reads the candidate's list. |

---

## 5. Future work package: reduce `jarvis_gui.private_access`'s import closure (current ruling 4)

**§11, C:482–486, add under phase 5:**

> - **5-E** reduce the import closure of `jarvis_gui.private_access`. Why: it alone reaches all 87 closure files (38 without it), so it largely decides how little self-change is possible.
>   - **Acceptance (Codex's):**
>     1. The closure inventory is regenerated.
>     2. The protected manifest is regenerated.
>     3. A smaller dependency footprint is demonstrated, by the same counting method before and after.
>     4. The protected-core tests are retained.
>     5. Independent review is retained.
>   - **No reduction target is set, and no source change is authorized by this entry.** It needs its own authorization, and CJ sets its timing.
>   - `private_access` is protected core, so this work goes through the normal builder and ADR-114/§10.2 path, never through C18.

---

## 6. A's open choices after the current rulings (replaces A:432–436)

| A's choice | Status |
|---|---|
| 1. Name trace (A:432) | Closed. The trace is inside D89, per the audit's RC-01 row. |
| 2. I-04-E (A:433) | Closed. It runs on this host during WP3 under separate authorization, with before and after hashes and a pinned restore script. The domain is `drabsnarg.com`. The resolver and log are chosen at WP3. |
| 3. Revocation offline (A:434) | Closed by current ruling 3 and §1. |
| 4. Self-change scope (A:435) | Closed. Replaced in §4. |
| 5. DNS change (A:436) | Closed by current ruling 5 and §3. Only an effective-path change revokes active TEAs, and a DHCP renewal with identical resolvers does not. |

**A:116, replace the first sentence with:**

> I-04-E runs on this host during WP3 under separate authorization, with before and after config hashes and a pinned restore script.

**A row at A:413, replace with:**

> | A readable encrypted resolver log for `drabsnarg.com` | UNVERIFIED; resolver and log not chosen | CJ's choice at WP3, before I-04-E |

---

## 7. Unverified items and exact checks

| Item | Status | Exact check |
|---|---|---|
| All RB-07c-DN, RB-16, N-26a–j and SC-13 results | UNVERIFIED; nothing ran | Their work packages, separately authorized |
| Windows reports real offline revocation in the classes mapped in §1 | UNVERIFIED. RB-16's injected first call can't prove this. If the real value is unmapped, offline start refuses, which is safe but defeats current ruling 3. | Authorized disposable arm: network blocked and Windows URL cache cleared, real API, record HRESULT and chain status |
| A second verification call with revocation off works on the same handle | UNVERIFIED | RB-16b, RB-16r |
| `CreateProcess` succeeds while the read-only-sharing handle is open | UNVERIFIED | RB-15, RB-16i |
| The running image can be opened with read-only sharing on the listener path | UNVERIFIED | RB-16r, listener arm |
| Delay of the full check when revocation endpoints are unreachable | UNVERIFIED | Measure in the disposable arm; compare with the startup bound |
| Two real validly signed binaries share a leaf subject (RB-13, RB-16e) | UNVERIFIED | `Get-AuthenticodeSignature` on candidates at fixture setup |
| A padding-extended fixture for RB-16d can be built | UNVERIFIED | Build it at fixture setup; if Windows rejects it, RB-16d records `ollama_signature_invalid` |
| DPAPI through ctypes works from the core's process and the blob is unreadable to a sandbox SID | UNVERIFIED | RB-16g, RB-16s |
| A real DHCP renewal leaves the projection unchanged | UNVERIFIED; N-26a uses an injected reader | Read-only projection before and after a renewal, with any forced renewal separately authorized |
| Eligible file count | Not known until generated | SC-13 on a staged release |

---

## 8. Readings for Codex to check, and suggestions not adopted

**Readings I had to choose to make the fix specific.** Each takes the fail-closed side.

1. **"Full online verification"** includes a zero result that used a revocation answer Windows already held. I know of no cheap way to tell the two apart.
2. **Removing entries on known revocation** is not in Codex's text. I added it because "known revocation refuses" fails without it: JARVIS could refuse online, then start the same file offline.
3. **"Protected"** is read as restricted ACLs plus HMAC with a DPAPI key, because "forged cache refuses" needs a real integrity check. It doesn't stop same-user code (§1 Limits).
4. **The effective-path projection** keeps LLMNR, mDNS, NetBIOS and the hosts hash, which go beyond the audit's minimum list. It excludes suffixes, search lists, aliases and server order within one interface.
5. **An unreadable field at re-evaluation** counts as a change. A brief read failure would therefore revoke the TEA and require requalification, which is costly but safe.
6. **The allowlist is enforced** with `not_self_change_eligible`, not just generated. Otherwise regenerating it would change nothing.

**Suggestions not adopted, because they go beyond the audit's fix.**

1. **Cache entry expiry.** The fix sets none, so a revoked certificate can stay in the WARN state for as long as revocation stays unreachable. A maximum age would shorten that, but CJ's ruling and Codex's fix don't include one.
2. **5-E review scope.** A file that leaves the closure becomes open to self-change, so the independent review could check each file that leaves.

Addendum 2 complete; awaiting CJ and Codex.
