# JARVIS Milestone C architecture baseline: index

**Status:** signed off by CJ on 2026-11-03 as the architecture baseline for future work. This is a planning baseline. It authorizes no build, fix or release, and D66 stays in force.

Every file below is a byte-for-byte copy from `70_LOGS/ARCH_PACKAGE_20261103/` (gitignored), with the same filenames and subfolders. The one exception is the ratified baseline's subfolder, shortened to `RATIFIED/` with CJ's approval: the original `JARVIS_MILESTONE_C_ARCHITECTURE_BASELINE_RATIFIED_RECONSTRUCTED_2026-11-03/` folder made a 182-character repo path, which broke a fresh clone into a long root. Do not edit these files: the audits and addenda cite exact line numbers (`C:n`, `B:n`, `A:n`) and exact SHA-256 values. `.gitattributes` in this folder turns off line-ending conversion. All 11 files use LF, and with `core.autocrlf=true` a Windows checkout would otherwise convert them to CRLF and change their hashes.

## CJ sign-off (verbatim)

> CJ SIGN-OFF (2026-11-03): I approve the JARVIS Milestone C planning set as the architecture
> baseline for future work: the ratified baseline, Session A, Session B, Session C, addendum 1 and
> addendum 2, as confirmed by Codex in 60_AUDIT/AUDIT_20261103_final_plan_confirm.md. I also rule
> on Codex's final minor fix: for RB-16's model-digest case, startup, version and tag checks are
> permitted before refusal, with zero chat/generate requests; all other refusal cases keep zero
> spawn / zero requests. This sign-off authorizes NO build, fix or release; D66 stays in force.

## Reading order

Read from the top. **Where documents conflict, the later one overrides the earlier one.** CJ's sign-off above overrides all of them.

| Order | Document | Role | Status |
|---|---|---|---|
| 1 | `JARVIS_00_Baseline_Review.md` | Original package: baseline review | Draft, historical input |
| 2 | `JARVIS_01_ADR_Register_011-121.md` | Original package: 111 reconstructed ADR summaries | Draft, historical input |
| 3 | `JARVIS_02_Audit_Clarifications.md` | Original package: AC-01 to AC-14 | Draft, historical input |
| 4 | `JARVIS_03_Claude_Planning_Only.md` | Original package: planning assignment | Draft, historical input |
| 5 | `JARVIS_PACKAGE_MANIFEST.txt` | Original package: manifest for items 1 to 4 | Draft, historical input |
| 6 | `SESSION_A_PLAN_20261103.md` | Session A: consolidated baseline and material issues, written before ratification | Signed off; its open questions were answered by item 7 |
| 7 | `RATIFIED/JARVIS_MILESTONE_C_..._RATIFIED_RECONSTRUCTED_2026-11-03.md` | Ratified baseline: CJ's binding rulings, the full ADR register, K1 to K17, and proposed D68 to D76 | Signed off; governs items 1 to 6 |
| 8 | `SESSION_B_PLAN_20261103.md` | Session B: component contracts, PEE spec, roadmap, proposed D77 to D84 | Signed off |
| 9 | `SESSION_C_PLAN_20261103.md` | Session C: response to audit findings F01 to F08, proposed D85 to D89 | Signed off |
| 10 | `SESSION_C_ADDENDUM_RC01-RC05_20261103.md` | Addendum 1: RC-01 to RC-05 and CJ's five A-rulings | Signed off |
| 11 | `SESSION_C_ADDENDUM2_20261103.md` | Addendum 2: closes the RC confirmation audit | Signed off, with the sign-off's RB-16 correction |

The order comes from each document's stated authority and from its file time in the package. Addendum 2 states its own precedence as "CJ's current rulings, then this addendum, then A, then C, then B", which matches items 8 to 11.

## Files and hashes

Paths are relative to this folder. Sizes are in bytes.

| Order | File | Bytes | SHA-256 |
|---|---|---|---|
| 1 | `JARVIS_ARCHITECTURE_BASELINE_RECREATED_2026-11-03/JARVIS_00_Baseline_Review.md` | 9862 | `2427051D14FABE4E95F5C3466045AECFC608AC12CCDCC5146828C869A89FD6DD` |
| 2 | `JARVIS_ARCHITECTURE_BASELINE_RECREATED_2026-11-03/JARVIS_01_ADR_Register_011-121.md` | 15901 | `B61423E7E8E225A1E7691A5B74427897A259F6D0D0C0CECBD2527A71B0E0C6B9` |
| 3 | `JARVIS_ARCHITECTURE_BASELINE_RECREATED_2026-11-03/JARVIS_02_Audit_Clarifications.md` | 6425 | `60507E96D964DA3AFBE6B1A9F5C150FF39BBD67787DCC28456154AE283B5A962` |
| 4 | `JARVIS_ARCHITECTURE_BASELINE_RECREATED_2026-11-03/JARVIS_03_Claude_Planning_Only.md` | 13871 | `B703E5E027C448B59B8493C40A27401C5E4D18AED70E5A8B2477BEAE800D0587` |
| 5 | `JARVIS_ARCHITECTURE_BASELINE_RECREATED_2026-11-03/JARVIS_PACKAGE_MANIFEST.txt` | 867 | `B8406C8824E8EF5090954C7181899432032324662F59E2138B842F8FC615D340` |
| 6 | `SESSION_A_PLAN_20261103.md` | 35998 | `4D8301ACAA32189BD70FB2763B850B1692BF7C5CCFDBC8B61A0941675D5E6E8D` |
| 7 | `RATIFIED/JARVIS_MILESTONE_C_ARCHITECTURE_BASELINE_RATIFIED_RECONSTRUCTED_2026-11-03.md` | 61997 | `F87EBE30891920A46292E3767308A08350F6A8326F9EA13D24F0CA093C5E1BEE` |
| 8 | `SESSION_B_PLAN_20261103.md` | 71217 | `9681440E07354F5B89F40BDAB864BABA0C7454C8F38BF8ECA139D53B9AD90010` |
| 9 | `SESSION_C_PLAN_20261103.md` | 80772 | `84E23E48697D301B2C54F95DC1755D9C45D6B6CFEF5BF4E173647B091D1DB24C` |
| 10 | `SESSION_C_ADDENDUM_RC01-RC05_20261103.md` | 38814 | `0F642DFB6724D511E834B99F642EF45CAA3ADCD5BD5ADB3395B93C0E3EA05B39` |
| 11 | `SESSION_C_ADDENDUM2_20261103.md` | 33466 | `3B3BE1889F073815FB34944C46541DD6E6EE9A9957F4C3BB74C60F8451F43DE9` |

Items 7 to 11 match the values Codex computed in `60_AUDIT/AUDIT_20261103_final_plan_confirm.md`.

## Notes for readers

- **RB-16 wording.** Addendum 2 says every refusal has zero spawn and zero requests (its line 160). The sign-off narrows this for RB-16o, the model-digest case: startup, version and tag checks may run before refusal, with zero chat/generate requests. All other refusal cases keep zero spawn and zero requests. The addendum's bytes are not changed, so the sign-off is the governing text.
- **Session C "D1" to "D5" are not repository D1 to D5.** Session C uses those labels for CJ's five decisions of 2026-11-03. "CJ D4" there became D86 and "CJ D5" became D85. The D-series in `RESUME.md` is the only register.
- **Session A's "D68" is not the final D68.** Session A (lines 323 and 325) suggests D68 for the overnight ruling. The ratified baseline numbers that ruling D70 and uses D68 for release policy. The ratified numbering wins.
- **Two sets of ruling numbers.** Addendum 2 separates "A-ruling n" (addendum 1) from "current ruling n" (as the audit records them). Check which set is meant.
- **ADRs and D-entries are separate series.** Never renumber one as the other.
- **Line numbers in `RESUME.md` citations** in these documents refer to `RESUME.md` as it stood when each was written. Use Git history to follow them.
