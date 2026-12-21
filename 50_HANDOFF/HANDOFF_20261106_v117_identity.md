# Handoff: runbook steps 4 and 5 done, v1.1.7 identity recorded — 2026-11-06

Builder: Claude Code (Opus 5.5), with CJ's authorization of steps 4 and 5 on 2026-11-06.

`C:\Jarvis` was not accessed. No installer, dry run, Apply, rollback, drill or suite ran. No tag was created, moved or deleted. Codex was not invoked. Steps 6 to 11 are not authorized.

## Results (all CONFIRMED)

| Step | Result |
|---|---|
| Prechecks | Volume `AITOOLS`. HEAD and `origin/main` at `d15d06f`. Tag object `0b8e0c87b78b126aa22713ac90b12ebfeda74199`, locally and on origin, peeling to `562a62c`. Frozen diff empty, pin helpers unchanged, ScanT passed. |
| Tools clone | Fresh: `C:\Users\cdreh\AppData\Local\Temp\jx-recovery-tools-6a925ed411c8`, at the pin, `-Mode Check` exit 0. Left in place, and `jx-recovery-tools-f90adb643627` is untouched. |
| Step 4 | `qualify --remote-check`: exit 0, the runbook's expected line, commit `562a62c15b376543211185c55317de1ec206fb97`. |
| Step 5 identity | Tag `0b8e0c87b78b126aa22713ac90b12ebfeda74199`, commit `562a62c15b376543211185c55317de1ec206fb97`, tree `75d73ef6457d48a3b77a4a896b8b84e7e5731246`. |
| Step 5 stage | `STAGED`, then `VERIFIED`, both exit 0. |
| `<MANIFEST_SHA256>` | `2b519935e6e65e5c14c00438e51b16f3e8b0c5319b5f51588851a07a8421bac9` |
| File set | 356 files, under `20_SRC` and `40_TESTS` only. |
| Against `978db67d…` | Putting the audited commit into this manifest, in the form `stage()` writes, hashes to exactly `978db67d527528365f9974944f0ec51c9deb189a0ef3b9988872062945c0d50c`. So only `commit` differs, and `tag` was already `v1.1.7` in the audited stage. The same method on this manifest's own values reproduced its hash, as a control. |
| `core.py` | `62806fb683761ef5c863647095a739c0a5533fec02d307bbd611e5cfb2741219` |
| Pins | All seven match: two `3034ced4…`, five `332ffc05…`. |
| Reparse listing | Empty, read twice. The disposable folder `jx-v117-id-95b306aa` was then removed, and its removal confirmed. |

## Evidence

In `70_LOGS`, which is gitignored.

| File | SHA-256 |
|---|---|
| `v117_qualify_remote.txt` | `0ffbffc0af719e2464eca94a0ce07d3818af9f36ac58195dd75f086e892d33d3` |
| `v117_identity.txt` | `0220d77b8d3c835f1f01cd8831fb6fea5d94d9921844f106b6329b7062988214` |
| `v117_manifest.json` | `2b519935e6e65e5c14c00438e51b16f3e8b0c5319b5f51588851a07a8421bac9` |

`v117_qualify_remote.txt` has the same hash as `v117_3b_qualify_local.txt`, because `qualify` prints the same line with and without the remote check.

## Files touched

`10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md`, placeholders only: lines 86, 470, 518 to 522 and 561. `RESUME.md` and this handoff.

## Deviations from the runbook block

- **The delete ran after the manifest checks.** The block as written deletes the stage without printing the file count or `core.py`, so those expected values could not be checked from its output. I paused before `Remove-Item` to read `MANIFEST.json`, and re-read the reparse listing.
- **I kept a copy of the manifest** as `70_LOGS/v117_manifest.json`. The block does not ask for it.

## Known issues

- Runbook step 5's line "UNVERIFIED: this exact `stage` CLI form, and running it from a clone" is now out of date: it ran. Left alone, because this session allowed placeholder fills only.
- The stage ran at `562a62c` from the tag, so the docs commits after the tag do not affect the manifest.
- The D8 case stays uncovered until item 9 of the next-candidate plan exists.

## UNVERIFIED

Steps 6 to 11, and everything still open in `60_AUDIT/AUDIT_20261105_n1-n8_confirm.md` section 6. The next settling test is step 6, the host dry run.

## Next single action

CJ schedules the steps 6 to 11 maintenance window. Owner: CJ.
