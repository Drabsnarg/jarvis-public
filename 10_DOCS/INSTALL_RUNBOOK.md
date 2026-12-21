# Install runbook, every version

One runbook, from v1.1.40 on. It replaces a new `RELEASE_vNNNN_INSTALL_RUNBOOK.md` per release; `RELEASE_v1139_INSTALL_RUNBOOK.md`
stays as the long explanation of why each step exists. `vNNNN` below is the tag without dots (`v1140`).

**Stop at the first thing that is not as expected. Never Apply twice. Never move or delete a tag. Never `--force`.** Every output is
saved in `70_LOGS` and never overwritten. Every Python run on `C:\Jarvis` uses `-B`. Installing needs CJ's approval for that release.

| # | Do | Expected |
|---|---|---|
| 1 | PC check, then ONE Full suite on a clean clone: `80_GUARDRAILS\pc-preflight.ps1 -Run 30_SCRIPTS\run-test-suite.ps1 -Log 70_LOGS\vNNNN_full.txt -CopyName vNNNN-full` | `READY`, then `OK` and exit 0. Note the test count |
| 2 | Independent audit of that commit, saved in `60_AUDIT` | Verdict exactly `READY` |
| 3 | Copy `80_GUARDRAILS/release_facts_example.json` to `70_LOGS/vNNNN/release_facts.json`, fill it, then `python -B 80_GUARDRAILS\make_release.py <it>` | 13 files written; read every `REVIEW` line and fix the prose |
| 4 | Write what is new, what a rollback would lose and the live checks in `10_DOCS/RELEASE_vNNNN_NOTES.md`. Commit: docs only. Fast-forward `main` | `git diff <audited> HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` is empty |
| 5 | `70_LOGS\vNNNN_tag.ps1` (its header lists the parameters) | `qualify exit 0`, `remote-check exit 0` |
| 6 | `70_LOGS\vNNNN_identity.ps1` | `VERIFIED`. Note the manifest and registry hashes |
| 7 | Put the tag commit in `pin`, run `make_release.py <facts> --repin`, commit, push | 2 files written |
| 8 | `70_LOGS\vNNNN_prep.ps1 -Attempt 1 -Pin <tag commit>` | Clone, check, scan and dry run exit 0; the live version is the one in `prev` |
| 9 | `70_LOGS\vNNNN_backup.ps1 -Attempt 1` | `RESTORE TEST PASSED`. Note the file name, size and hash |
| 10 | Fill both playbooks (P10, P11) from steps 6 to 9; commit; push | No blank left |
| 11 | `10_DOCS\RELEASE_vNNNN_STEP10.ps1` (no `-Apply`) | `FINAL CHECK PASSED` |
| 12 | `80_GUARDRAILS\pc-preflight.ps1 -Run 70_LOGS\vNNNN_apply.ps1 -Attempt 1`. **Once** | `DEPLOYED`, `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`. Exit 4 only means acceptance is still to come |
| 13 | `70_LOGS\vNNNN_step11.ps1` (its header lists the parameters) | Every row as the script says it should be |
| 14 | The live checks from step 4, one at a time; then step 13 again with a new file name | All pass; nothing sent; CJ's switches untouched |
| 15 | `70_LOGS\vNNNN_acceptance.ps1 -Base <tools clone> -Record "ACCEPTED: ..."` (500 characters at most) | `WORKFLOW ACCEPTED` |
| 16 | Handoff, `RELEASES.md`, `RESUME.md`; commit; push | |

If step 12 fails at D6, D7 or D8: playbook P-11. If it installs but is unhealthy, or step 13 fails: playbook P-10. Anything else: stop and
report. A feature that misbehaves in step 14 is not a reason to roll back.

If the session drops: read the newest `70_LOGS/vNNNN_*` files first. A running suite or Apply normally finishes by itself;
`vNNNN_apply.started` means the Apply was used up.
