# Handoff: post-install runbook corrections — 2026-11-06

Builder: Claude Code (Opus 5.5), docs only, under CJ's decisions of 2026-11-06. Nothing was run against `C:\Jarvis`. No installer, rollback, suite, tag or Codex.

## What changed and why

| CJ decision | Done |
|---|---|
| `releases\history.json` is an expected effect of the `current` switch, not a stop | Recorded as CJ's ruling in `RESUME.md`, and removed from its open assumptions |
| Step 5 block prints its values before the delete | Prints the file count and `core.py` hash, re-checks reparse points, then deletes only if all three pass |
| Step 5 stale UNVERIFIED line | Now CONFIRMED 2026-11-06, citing `70_LOGS/v117_identity.txt` |
| Step 11 effects list | Adds `releases\history.json`, exactly one new entry for the installed tag |
| Steps 7a and 11 | Note that the `brain:models` refresh time moves on its own and is not a difference |
| Window closed, Codex may be reopened | Recorded in `RESUME.md` |

The runbook carries these as inline changes plus a dated "Post-install corrections (2026-11-06)" section, placed before the approval request. That request and CJ's signature lines are unchanged.

**One builder choice:** CJ asked for the prints before `Remove-Item`. The block also makes the delete conditional on them, because a pasted block cannot pause for someone to read the values.

## Files touched

`10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md`, `RESUME.md` and this handoff.

## How to test

No run is needed. To check the record:

```powershell
git diff 654dc41 HEAD -- 10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md
git rev-parse HEAD:10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md HEAD:10_DOCS/RECOVERY_PLAYBOOK_P07_FAILED_APPLY.md
```

## CONFIRMED and UNVERIFIED

- **CONFIRMED:** the new manifest lines, run under PowerShell 5.1 against the saved `70_LOGS/v117_manifest.json`, gave 356 files and `62806fb6…`.
- **CONFIRMED:** `70_LOGS/v117_identity.txt` still hashes to the value cited.
- **UNVERIFIED:** the new step 5 block as a whole, including the conditional delete. It was not run, because a stage was out of scope and v1.1.7's identity is already recorded. Settling test: run the block in a disposable stage, once to `REMOVED`, and once with a wrong expected value to `STOP: stage kept`.

## Known issues

- **A write outside the limits, by the builder.** The manifest test used a throwaway script, `%TEMP%\claude-mtest.ps1`, deleted in the same command. The limits named only `10_DOCS/`, `50_HANDOFF/`, `70_LOGS/` and `RESUME.md`. It held no data and left nothing behind.
- The runbook's header still says "PREPARED ONLY", and its "State on 2026-11-05" line still says v1.1.7 is not installed. CJ's list did not cover them, so they stay.

## Next single action

CJ authorizes the v1.1.8 build (`10_DOCS/NEXT_CANDIDATE_PLAN_v118.md`).
