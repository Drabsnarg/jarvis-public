# RC-01–RC-05 confirmation — 2026-11-03

## Verdict

**NEEDS CORRECTIONS.** Four RCs are resolved in the plan. RC-02 remains partially resolved because CJ's newly permitted offline start lacks a contract binding the prior successful online check to the exact current binary; this needs a small, explicit specification and test addition.

**Repo HEAD:** `28cf64ce0b9d027c62385f3206148b978948f162` (reviewed baseline, before this report's commit).

Scope: only RC-01–RC-05 from `60_AUDIT/AUDIT_20261103_plan_recheck_F01-F08.md`, the addendum's new source claims, and CJ's six current rulings. RESOLVED means resolved in the proposed plan, not implemented or tested. Dispositions below are **CONFIRMED by reading**.

Read RESUME first, newest handoff `50_HANDOFF/HANDOFF_20261102_maintenance_continuation.md`, and newest audit, the re-check above. Confirmed working folder `T:\010_AITOOLS\JARVIS-ENGINE`, under `T:\010_AITOOLS`, T: volume label exactly `AITOOLS`. Project reads and command execution work; network is available for the authorized Git push. Only this report is written, apart from Git metadata required to commit/push it. No tests, application execution, installs, fetches, production access, archive access or outside-project data access. Static AST inspection read project files as data and imported no project code. Existing untracked Aider files and `da` are excluded.

## Audited inputs:

Raw-file SHA-256s independently computed. A = addendum, C = Session C, B = Session B; all three are under `70_LOGS/ARCH_PACKAGE_20261103/`. A overrides conflicting C/B text; CJ's current rulings override A. References use these exact files' line numbers.

| Input | SHA-256 |
|---|---|
| A: `SESSION_C_ADDENDUM_RC01-RC05_20261103.md` | `0F642DFB6724D511E834B99F642EF45CAA3ADCD5BD5ADB3395B93C0E3EA05B39` |
| C: `SESSION_C_PLAN_20261103.md` | `84E23E48697D301B2C54F95DC1755D9C45D6B6CFEF5BF4E173647B091D1DB24C` |
| B: `SESSION_B_PLAN_20261103.md` | `9681440E07354F5B89F40BDAB864BABA0C7454C8F38BF8ECA139D53B9AD90010` |
| `60_AUDIT/AUDIT_20261103_plan_recheck_F01-F08.md` | `D215C6C9946EF292E045475566CB1028DBBD7FB5B88B963020CA4BCC27C70134` |
| `RESUME.md` | `58BD1EABFA28264EEAEE39B536B5A72924551392A67BEA72DB6DD448E6F568D6` |
| Newest handoff named above | `C5291FF7074591C7C25AFF059594F9673214065DA110483E65292EDBE527CD81` |

C matches the required hash exactly. B matches the full hash in the prior re-check.

## RC dispositions

| RC | Status | Addendum evidence and prior settling-test coverage |
|---|---|---|
| RC-01 — DNS evidence | **RESOLVED** | A §RC-01:26–125 pins all resolver paths, observes brokered names before encryption, requires positive controls and capture health, and makes blind/unknown paths INCONCLUSIVE. I-04-E E1–E6 covers encrypted resolution without port 53, deliberate permitted leakage, blind observers, the real isolated probe, normal resolution and drift/loss. **Prior settling test covered in the plan.** CJ now places the trace inside D89 and I-04-E on this host during WP3 under separate authorization, with before/after hashes and a pinned restore script; domain `drabsnarg.com`, resolver/log choice at WP3. These supersede A:116,413,432–433 where needed. No run is claimed. |
| RC-02 — Ollama signatures | **PARTIALLY RESOLVED** | A §RC-02:137–210 covers launch and listener reuse, full-subject matching, handle-based verification, trust/revocation failures, version recording, valid publisher updates and independent model-digest refusal. RB-07a–e, RB-13–15 cover **all original settling cases**. CJ's new offline exception requires additional exact-file binding/tests absent from A; see finding 1. CJ's confirmed publisher supplies A:158's previously unknown value. |
| RC-03 — restore/reapproval | **RESOLVED** | A §RC-03:227–269 retains one TEA per original Task and requires a freshly reviewed, linked new Task/approval/TEA with its own budget. Durable attempt records, restore reconciliation, quiescence and ancestor-effect reconciliation preserve the boundary. N-27a–c directly cover continuation once, old-authority replay refusal and concurrent bounds/history; N-27d–h add duplicate continuation and older-backup cases. **Prior settling test covered.** B:172 really has `parent_task`; B:388 is the old restore case being replaced. |
| RC-04 — manifest self-hash | **RESOLVED** | A §RC-04:281–301 uses a hashless `self_marker`, deterministic serialization and an external qualified-release manifest entry; candidate bytes never create trusted pins. SC-12a–f cover unchanged generation/admission, manifest tampering, gate edits, each registry pin and self-consistent forgery. **Prior settling test covered.** Release verification remains conditional on the external record being protected as specified. |
| RC-05 — import protection | **RESOLVED** | A §RC-05:323–365 explicitly replaces the inadequate helper boundary with pinned import profiles, protected-name collision/resolution checks and raw dependency hashes. SC-03b–e covers protected JARVIS collisions and changed dependencies without new imports, including CRLF changes. SC-03g/h requires runtime agreement on separate trusted fixtures and no candidate imports; A:351 retains the different-model red-team review. **Prior settling test covered in the plan; none executed.** |

## Findings — highest severity first

### 1. MEDIUM — RC-02 offline exception has no exact-file cache binding

**Location:** A §RC-02:147–182,203,208; open choice 3 at A:434, as modified by current CJ ruling 3.

**What happens:** CJ permits offline start only for a binary that previously passed a recorded full online check. A records path, publisher, thumbprint, signing time and API version, but no exact-content identity or protected online-verification cache. It also says no binary hash is compared. Those metadata cannot establish that today's bytes are the previously checked bytes. The original flat refusal is safe but no longer satisfies the decided offline behavior; simply bypassing revocation errors based on path/version would be insufficient.

**What should happen / recommended fix:** Specify a protected cache of successful full online verification keyed by the complete file's raw SHA-256 and size, approved full publisher DN and verification-policy identity. Compute the current identity from the same write/delete-locked handle used for verification and retain the lock through spawn. This is a cache identity, not a fixed approved binary-hash pin: a valid publisher update may pass online and establish its own record without CJ re-pinning. Apply the same checks on listener reuse. Offline WARN is allowed only for an exact cache hit when revocation availability is the sole unresolved check. Still verify current signature integrity and publisher; known revocation, invalid signatures, cache miss/corruption or policy mismatch refuse. Keep the existing in-memory/listener limits explicit.

**Evidence/confidence:** **CONFIRMED specification gap**, by reading the complete identity record and exception rules. No actual executable swap or running bypass is claimed.

**Settling addition:** Through both paths: first-seen binary offline refuses; fully online-verified unchanged binary offline starts with WARN; tampered bytes and a different valid same-publisher/version binary at the same path refuse offline; missing/forged cache refuses; swap attempts remain blocked; a new valid publisher update passes online and then qualifies offline. Assert zero spawn/requests on refusals and continued model-digest enforcement.

### 2. LOW — Closure total needs an explicit counting scope

**Location:** A:426,435.

**What happens/evidence:** Independent read-only AST traversal reproduced the 87-file closure, including `private_access` alone, and 38 for the named existing protected roots without it. Both filesystem enumeration and `git ls-files -- '20_SRC/*.py'` report **122** Python files. The **121** package-file total excludes top-level `20_SRC/main.py`. Thus 34 is the remainder of that narrower inventory, not the whole source tree. Being outside this closure also does not automatically satisfy all C18 admission rules.

**Confidence:** **CONFIRMED** counts and scope discrepancy; no security failure established.

**Recommended fix:** Label the accepted 34/121 figure as the package-file inventory, explicitly account for `main.py`, and regenerate the exact allowlist at qualification. CJ's acceptance of limited self-change remains decided; this count clarification does not reverse it.

## What works and ruling checks

**The addendum's “Binding application of CJ's five rulings” matches the prior re-check** (A:369–399): mandatory whole F-6 with bounded reply/no fallback; C:-only read-only journal evidence; CJ-scheduled stopped-service window with actual I-05 results still required; protection of gate/registry/native inventory; publisher verification plus recorded version while retaining the exact model digest. The six current rulings are additional decisions, not a renumbering of those five.

- **Current ruling 3:** cannot yet certify an exact-file offline boundary; finding 1 is the remaining correction.
- **Current ruling 5:** narrows A:55/436's later-change trigger to effective transport/policy or resolver-set changes. It preserves coverage if the comparison includes every IPv4/IPv6 resolver across interfaces/VPNs, classic/DoH/DoT, enforcement/fallback and NRPT. DHCP renewal with identical resolvers does not invalidate authority. Unknown paths still make I-04 INCONCLUSIVE (A:97); before/after evidence remains required. At implementation acceptance, test identical-resolver DHCP renewal (no trigger), changed IPv4/IPv6/VPN resolver, transport/fallback and NRPT changes (trigger, block verification pending requalification). These explicit narrowed-trigger cases supplement A:112/125.
- **Current ruling 6:** A:158 already requires exact full DN, never CN alone. Use CJ's confirmed value: `CN=Ollama Inc., O=Ollama Inc., L=Toronto, S=Ontario, C=CA, SERIALNUMBER=2713355, OID.2.5.4.15=Private Organization, OID.1.3.6.1.4.1.311.60.2.1.2=Ontario, OID.1.3.6.1.4.1.311.60.2.1.3=CA`. CJ reports Status Valid on 2026-11-03, issuer `DigiCert G5 CS ECC SHA384 2021 CA1`; thumbprint `716CD3BC8C02361431A18F56F98C72DE88066103` is recorded, not pinned. Add an RB-07c case with the same CN but a different full DN: it must refuse. This preserves certificate renewal without a CN-only bypass. CJ's observation is accepted as supplied evidence, not independently repeated here.

**Future WP required by current ruling 4:** reduce `jarvis_gui.private_access`'s import closure. Acceptance: regenerate the closure inventory and protected manifest, demonstrate a smaller dependency footprint, and retain the protected-core tests and independent review. No reduction target or source change is authorized by this report.

Source-anchor re-verification, all **CONFIRMED by exact reading**:

| Addendum claim | Result |
|---|---|
| `backup_state.py:18,128–129` | ROOTS is only agents/accounts; pending/approved approvals expire, consumed approvals are untouched; queued/running agent tasks are cancelled with the newly reviewed task message. Lines 151–170 swap only ROOTS. Evidence survival is still a future fixture result. |
| `release.py:4–5,18–19` | Layout/trees/manifest anchor is accurate. Raw hashing is implemented at :28–33,59–79; `__pycache__` is excluded at :21,49–50. |
| `registry.py:47,54` | Extra files must be top-level `.py`; unknown top-level keys are rejected at :422. New `ollama` needs the stated schema change. |
| `run_jarvis.py:21–22`; `launcher.py:59–89` | Full path is `20_SRC/jarvis_engine/run_jarvis.py`. It inserts the source root; service BOOT removes that root from normal search and uses the approved `.py` finder. They require distinct import models. |
| `registry.shadowed`, `closure`, `pin` | :236–251 checks top-level stdlib collisions only; :160–196 returns static `.py` paths and skips unresolved names; :146–156 normalizes CRLF. These are accurately described as insufficient for the proposed new gate. |
| `jarvis_gui/guard.py:7`; dynamic-import inventory | The `sys.modules` alias is exact. Search of `20_SRC` found the importlib/finder sites in launcher BOOT and voice probes as claimed; textual search is not proof against arbitrary computed loading. No WinVerifyTrust/Authenticode calls found in source/scripts/tests. |
| CRLF/autocrlf | `git ls-files --eol -- 20_SRC/jarvis_engine/grants.py` reports `i/lf w/crlf`; `git config --get core.autocrlf` is `true`. Raw release hashes must use staged release bytes, not silently substitute normalized service pins. |

## What could not be checked

All I/N/RB/SC execution, actual DNS transports/trace visibility, resolver-log availability, restore survival, signature APIs, process races and import-model agreement remain **UNVERIFIED**: tests and host inspection were prohibited and the new implementation is absent. Settle them with the exact named settling cases above in separately authorized work; WP3 includes I-04-E and before/after config hashes plus pinned restoration. Production state, loaded-library/in-memory identity and actual release manifest bytes were not accessed. No deployment readiness or fresh test pass is claimed.
