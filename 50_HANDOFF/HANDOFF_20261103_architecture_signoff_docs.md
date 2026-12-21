# Handoff: Milestone C architecture sign-off documentation

**Date:** session started 2026-11-03, finished 2026-11-04. **Builder:** Claude Code (Opus 5.5). **Scope:** documentation only.

CJ signed off the Milestone C planning set on 2026-11-03. This work stores the set in the repo, brings `RESUME.md` up to date, and records the K6 result. It authorizes **no build, fix or release**, and D66 stays in force.

## What changed and why

1. **Planning set stored.** The 11 documents from `70_LOGS/ARCH_PACKAGE_20261103/` (gitignored) are now tracked in `10_DOCS/ARCHITECTURE_20261103/`, with `INDEX.md` giving each file's hash, role and reading order, plus CJ's sign-off verbatim.
2. **`RESUME.md` current again.** A new status section at the top covers v1.1.6, v1.1.7, K6, the host and the Ollama signature. It also adds D68-D89, a supersession table for 16 entries, and inline notes on seven existing RESUME lines.
3. **K6 recorded** in `10_DOCS/PRIVATE_ACCESS_QUALIFICATION.md`.

### Decisions CJ made during this work

| Question | CJ's answer |
|---|---|
| Session B gives D80 to two rulings | One D80 with parts (a) fix rule and (b) Phase 2 lift gate. Nothing renumbered. |
| The brief had the placeholder `<phone model>` | Samsung Galaxy S25 FE. |
| The ratified baseline's doubled name made a 182-character repo path | Rename its subfolder to `RATIFIED/`. File bytes and filename unchanged. |

### Builder choices for the auditor to check

- **Status section at the top of RESUME.** The dashboard's `parse_resume` takes the first match, so a section lower down would not have replaced the old stage and next action. This shifts RESUME's line numbers, so `RESUME:n` citations in the planning documents refer to the earlier file.
- **Annotations for D1-D49 are in RESUME, not the parity map.** `10_DOCS/OPENJARVIS_PARITY_MAP.md`'s header makes RESUME the current list of supersessions, and the plans cite the map by line number. It is unchanged.
- **Annotations go beyond the seven CJ named.** Also added: D21, D25 #4, D25 #7, D30, D34, D49, D54, D55 and D66, each taken from the documents' own "effect" text.
- **Wording changes to D-entries, none to their numbers:**
  - The "(PROPOSED)" labels were dropped.
  - D87's "(D1)" became "(Session C decision 1)", because Session C's D1-D5 are not repository D1-D5.
  - D89 uses addendum 1's replacement row. D73 also carries Session B's two accepted defaults (per-Task exact approval; LPAC as primary candidate). D81 is written out as a sentence from Session B's question 3 and its answer.
- **`.gitattributes` in the new folder** sets `* -text`. Without it, `core.autocrlf=true` would turn the LF files into CRLF on a Windows checkout and change their hashes.

## Files touched

- `10_DOCS/ARCHITECTURE_20261103/`: new (11 documents, `INDEX.md`, `.gitattributes`)
- `10_DOCS/PRIVATE_ACCESS_QUALIFICATION.md`: 10 lines added
- `RESUME.md`: 91 lines added; 7 existing lines gain an appended annotation; nothing removed
- `50_HANDOFF/HANDOFF_20261103_architecture_signoff_docs.md`: this file

No change to `20_SRC`, `30_SCRIPTS`, `40_TESTS`, config, tags or `C:\Jarvis`.

## Hashes

Full paths, sizes and roles are in `INDEX.md`.

| File | SHA-256 |
|---|---|
| `JARVIS_00_Baseline_Review.md` | `2427051D14FABE4E95F5C3466045AECFC608AC12CCDCC5146828C869A89FD6DD` |
| `JARVIS_01_ADR_Register_011-121.md` | `B61423E7E8E225A1E7691A5B74427897A259F6D0D0C0CECBD2527A71B0E0C6B9` |
| `JARVIS_02_Audit_Clarifications.md` | `60507E96D964DA3AFBE6B1A9F5C150FF39BBD67787DCC28456154AE283B5A962` |
| `JARVIS_03_Claude_Planning_Only.md` | `B703E5E027C448B59B8493C40A27401C5E4D18AED70E5A8B2477BEAE800D0587` |
| `JARVIS_PACKAGE_MANIFEST.txt` | `B8406C8824E8EF5090954C7181899432032324662F59E2138B842F8FC615D340` |
| `SESSION_A_PLAN_20261103.md` | `4D8301ACAA32189BD70FB2763B850B1692BF7C5CCFDBC8B61A0941675D5E6E8D` |
| `RATIFIED/JARVIS_MILESTONE_C_..._2026-11-03.md` | `F87EBE30891920A46292E3767308A08350F6A8326F9EA13D24F0CA093C5E1BEE` |
| `SESSION_B_PLAN_20261103.md` | `9681440E07354F5B89F40BDAB864BABA0C7454C8F38BF8ECA139D53B9AD90010` |
| `SESSION_C_PLAN_20261103.md` | `84E23E48697D301B2C54F95DC1755D9C45D6B6CFEF5BF4E173647B091D1DB24C` |
| `SESSION_C_ADDENDUM_RC01-RC05_20261103.md` | `0F642DFB6724D511E834B99F642EF45CAA3ADCD5BD5ADB3395B93C0E3EA05B39` |
| `SESSION_C_ADDENDUM2_20261103.md` | `3B3BE1889F073815FB34944C46541DD6E6EE9A9957F4C3BB74C60F8451F43DE9` |

## How to check it

From the repo root, in PowerShell:

```powershell
Get-ChildItem 10_DOCS\ARCHITECTURE_20261103 -Recurse -File | Get-FileHash -Algorithm SHA256
git diff --name-only 2ca113c HEAD
```

Compare the hashes with `INDEX.md`. The second command must list only `10_DOCS/`, `50_HANDOFF/` and `RESUME.md` paths.

## CONFIRMED and UNVERIFIED

**CONFIRMED (run and seen this session):**

- Volume label `AITOOLS`; `git pull --ff-only` up to date at start, HEAD `2ca113c`.
- All 11 copies match their sources by SHA-256 on disk and in the committed blobs. A fresh clone with `autocrlf=true`, into a long root and with default path settings, also matches after the rename.
- Longest tracked path is now 116 characters.
- D68-D89 each appear exactly once in RESUME's table, in order. Every earlier nonblank RESUME line is still present.
- `collect.parse_resume` returns the new stage and next action, with owner CJ. `plainfields.parse_list_field` returns the three new CJ items.
- Host reads Windows 11 Home, version 10.0.26300 (`Win32_OperatingSystem`).
- No v1.1.7 tag locally or on GitHub; GitHub v1.1.6 tag `7e551aa` peels to `4e1a2d7`; `2b4f0a8` is in main's history.
- No diff in `20_SRC`, `30_SCRIPTS` or `40_TESTS`. `jarvis_release.py` lists `10_DOCS/`, `50_HANDOFF/` and `RESUME.md` as documentation paths.

**CONFIRMED by CJ's report; the builder did not observe it:**

- K6 physical acceptance on 2026-11-03 (Samsung Galaxy S25 FE).

**Reported by CJ, not independently checked:**

- Preview builds are turned off. Session B section 9.1 notes that build 26300 may remain a preview build until the next public release (K20).
- Ollama signature Valid on 2026-11-03.

**UNVERIFIED:**

- Current installed state of v1.1.6. Settling check: an authorized read-only check of the installed manifest, pins and database.
- Whether the version installed during the K6 test was v1.1.6. CJ's report did not state it.
- Everything in D68-D89 as running software. These are policies, and none is implemented by this work.
- The full test suite was not run; this is a docs-only change. Settling check: `30_SCRIPTS\run-test-suite.ps1` with `-CopyName`, which would also prove the clone step at its real path.

## Known issues and limitations

- **Commit `1106d6e`'s message says "CRLF".** That is wrong: the files are LF. A `grep` count gave false results in this shell. `INDEX.md` is corrected in `f0535d2`; the commit message stays, because rewriting history needs CJ's approval.
- **`70_LOGS` still holds the package** under the original long folder name. It is gitignored and was left in place.
- **Older citations use the old path.** Audits and addenda name the ratified file by its package path. `INDEX.md` records the rename.
- **Addendum 2 line 160 still has the blanket refusal wording,** because the file must stay byte-exact. The sign-off overrides it, and the note is in `INDEX.md` and RESUME. A future builder of RB-16o must follow the sign-off.
- **K6 does not cover everything** under "Remaining mandatory acceptance" in the private-access doc. Those items keep their status.
- **D80(b) is still gated.** K6 closes item 1-5 only. Items 1-2, 1-3 and 1-4 and CJ's explicit lift remain.
- **The edit script ran from the scratchpad,** not `30_SCRIPTS`, which was out of scope. It was a one-off and is not kept.

## Follow-ups for CJ

1. **Next action:** authorize the Claude (different-model) audit of v1.1.7 plus the v1.1.x cross-audit backlog.
2. **K21:** change "Windows 11 Pro" to "Home" in `T:\010_AITOOLS\00_SHARED\AITOOLS_SYSTEM.md:22`. It is outside this project, so it was not touched.
3. **K3:** approve or decline fixing the stale hard-link line in `20_SRC/jarvis_gui/README.md:150`. It was not touched, per the default. The fix changes a file under `20_SRC`, so check how that interacts with release qualification.
