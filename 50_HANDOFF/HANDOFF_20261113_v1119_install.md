# HANDOFF 2026-11-13 — v1.1.19 installed and healthy; step 11 checked; backup test-restore waits for CJ's key

Builder: Claude Code (Opus 5.5). Auditor: Codex. No subagents were used.

## Outcome

CJ signed (SIGN_v1119.ps1, 2026-11-13 09:13 -05:00) and ran `RELEASE_v1119_STEP10.ps1 -Apply` once. v1.1.19
is installed: `DEPLOYED v1.1.19`, `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`, `APPLY EXIT 0`, workflow
acceptance recorded. Install log `C:\Jarvis\logs\install_20261113-095707.txt`.

Step 11 passes on every row except one, and that row is a wording question for CJ (below). No rollback and no
second install happened. Rollback is CJ's call.

## What changed

| Commit | Change |
|---|---|
| 60cdf4f | The three files CJ signed (runbook request, P-10, P-11). Their SHA-256 values match CJ's table before commit. |
| (this commit) | `10_DOCS/BACKUP_TESTRESTORE_v1119.ps1` (5b, scratch-only test-restore, CJ runs it), this handoff, RESUME. |

No change to 20_SRC, 30_SCRIPTS or 40_TESTS (`git diff 1ada998 HEAD` empty). Tag v1.1.19 is still object
4c95682c on 1ada998, locally and on origin.

## Step 11 (read-only; tools clone `jx-recovery-tools-93ea29d743e4` at 1ada998, Clone and Check exit 0)

All CONFIRMED (I ran them). Logs: `70_LOGS/v1119_postinstall_state.txt`, `70_LOGS/v1119_postinstall_p03.txt`.

| Check | Result |
|---|---|
| `current` | `v1.1.19`; RELEASE.json tag v1.1.19, commit 1ada998f, audited ddf602fc, tests 1767 |
| Manifest | current `VERIFIED`; SHA-256 C2682A36...B4D8 = request; `manifest_problems` empty |
| Service pins | all 7 true; installed `registry.json` SHA-256 06829A2B...0CCFD = step 6 |
| `previous` | `v1.1.18`, `VERIFIED`, manifest A48F1332...55660D |
| Schema | live `ok 42`; matched backup `ok 41` |
| Matched backup | exactly one `jarvis_20261113-091639_pre-v1.1.19.db`, `.manager.zip` beside it (plus `-shm`/`-wal` side files, as for every earlier pre-install backup) |
| D4 | `Ran 1767 tests`, `OK (skipped=18)` (`C:\Jarvis\scratch\u4-v1.1.19-20261113-091639\release_tests.txt`) |
| Health | `core_start` running `release=v1.1.19` (14:35:58Z); JarvisEngine task Running; healthz 200 (state script and a direct request); integrity ok; `failed_marks` empty; pause `running` |
| Gates | installed code (C:\Jarvis\current, manifest-verified) reads both through `getattr(..., False)` and nothing assigns them, so they are OFF. These gates are code attributes, not settings: there is no settings value to read. |
| Private access | `false`, `8766` = request |
| `history.json` | **Wording question.** Two new entries for v1.1.19: one `switch` (14:35:55Z) and one `workflow_acceptance` (14:57:07Z). The runbook row says "exactly one new entry". |
| Schema-42 fit of the state scripts | Both `INSTALLED_STATE_CHECK_1-6.py` and `P03_POST_CHECKS.py` ran on schema 42, exit 0, and gave complete output; every section matches pre-install apart from expected changes (tag, schema, core_start). |

About `history.json` (CONFIRMED facts; the conclusion is a HYPOTHESIS): the second entry is written by
`jarvis_release.py record_workflow_acceptance` (line 759) when CJ types ACCEPTED at the prompt step 10
requires. The install log says "appended to release history". It is the first `workflow_acceptance` entry in
the whole file (25 `switch` entries otherwise), so earlier installs never produced it. The "exactly one new
entry" wording is copied from the v1.1.7 runbook, which predates the acceptance record. HYPOTHESIS: this is a
runbook wording gap, not a fault. Settling it: CJ rules on it, as CJ ruled on `history.json` itself on
2026-11-06. Runbook says any failure goes to P-10, which is why I stopped and asked rather than deciding.

## 5b backup test-restore (UNVERIFIED on a real backup: needs CJ's key)

No scratch-only restore existed: `restore-jarvis.ps1` always moves the live database aside and puts the copy
in, so it must not be used for a test. `10_DOCS/BACKUP_TESTRESTORE_v1119.ps1` runs only the read-side steps:
1. Tag check with the key before writing anything.
2. Decrypt into a new `C:\Jarvis\scratch\testrestore-v1119-<time>`.
3. Every SHA-256 in BACKUP.json checked against the bundle.
4. `jarvis.db` taken out and checked with `jarvis_release.py schema`, which must equal BACKUP.json's schema.
5. Scratch folder deleted; `.jvbk` re-hashed unchanged.

It asks for the recovery key with no echo and never touches `C:\Jarvis\home`, `C:\JarvisBackup` or T:.

Builder tests on synthetic backups with a throwaway key (PS 5.1 unless noted; all CONFIRMED):

| Test | Result |
|---|---|
| Good backup | PASSED, `ok 42`, scratch deleted, exit 0 (also PS 7) |
| Wrong key | REFUSED at tag, nothing written, exit 1 |
| One flipped byte | REFUSED at tag, nothing written, exit 1 |
| Wrong hash in BACKUP.json | FAILED at file hashes, scratch deleted, exit 1 |
| `-TestKeyBase64` on the real backup | REFUSED |
| Missing file | REFUSED |

`C:\Jarvis\scratch` holds no `testrestore-*` folder afterwards.

The newest backup is `jarvis-backup-20261113-020000.jvbk` (before the install, so schema 41). The first
schema-42 `.jvbk` is the 02:00 run on 2026-11-14.

Bug found during testing: dot-sourcing `backup_crypto.ps1` leaves its `[string]$Out` parameter in the
caller's scope, so a caller's `$out = @(...)` becomes a string. Fixed by renaming the variable. Also worth
knowing for any future script that dot-sources it.

## v1.1.17 / v1.1.18 preflight trace (5c)

Already CONFIRMED last session (`HANDOFF_20261112_v1119_gate2_ready.md`): neither ran the recovery-tools
preflight. Nothing new.

## UNVERIFIED

- 5b on the real backup with CJ's recovery key (CJ runs the script; send the table back).
- The script's elevated-refusal branch (I cannot run elevated).
- The `-Apply` path of `RELEASE_v1119_STEP10.ps1` is now CONFIRMED by CJ's run (exit 0, all four lines YES).

## Not done (waiting on CJ)

- `10_DOCS/RELEASES.md` v1.1.19 entry (runbook step 12): held until CJ rules on the history row and 5b is run.

## Known issues (carry-forward)

Intermittent `test_private_access_browser` (UNRESOLVED); audit LOW 1 and LOW 2; `pilot.py:80,104,126` upward
import; v1.1.20 = chat grounding / claims gate, with scripted signing by default (CJ). Leftover TEMP tools
clones (mine, harmless), now including `jx-recovery-tools-93ea29d743e4`.

## Close-out (2026-11-13 10:40 EST)

- CJ ruled the `history.json` row PASS. The step 11 row now reads "exactly one new `switch` entry, plus one
  `workflow_acceptance` entry when ACCEPTED was typed" (37eab80).
- 5b PASSED with CJ's recovery key on `jarvis-backup-20261113-020000.jvbk` (CONFIRMED from CJ's table).
  Results: format 2, release v1.1.18, 11 hashes ok, `ok 41`, cleanup ok, backup unchanged. I re-hashed the
  file: 7d76a251...345a, matching the table. `C:\Jarvis\scratch` holds no `testrestore-*` folder. CJ then sent
  the verdict line: `RESTORE TEST PASSED: the recovery key opens this backup and its database is intact.
  Live data was not touched.`
- Step 12: v1.1.19 entry added to `10_DOCS/RELEASES.md`. v1.1.18 never got an entry there (noted in it).
- Carry-forward (CJ): re-run the test-restore on the first schema-42 backup (2026-11-14 02:00, expect `ok 42`).
