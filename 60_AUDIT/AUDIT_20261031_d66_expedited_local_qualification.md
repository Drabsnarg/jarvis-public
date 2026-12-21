# D66 expedited local qualification — 2026-10-31

Audited HEAD: `1f8defc4863797ef28ad60c56d4a2ab97d6fc17c`

## Verdict

**READY** for CJ's expedited local-install approval, limited to candidate `1f8defc4863797ef28ad60c56d4a2ab97d6fc17c` and the frozen sphere/agent-manager scope. The exact-HEAD clean-copy regression, recovery fixtures, manager workflows, and read-only installer checks passed. No installation, deployment, push, or tag was performed.

This is the builder's qualification record under CJ's explicit waiver of an additional independent-model audit. It is not an independent audit. The installer still requires a tagged, remotely qualified release with an in-tree READY audit record; the candidate is currently untagged and must not be installed through that path until CJ separately authorizes release packaging.

## Findings

No confirmed critical or high-severity candidate defects found in the required qualification gates.

### MEDIUM — Candidate release packaging remains an approval prerequisite

**CONFIRMED.** `30_SCRIPTS/jarvis_release.py:143-162`, `30_SCRIPTS/install-jarvis.ps1:1-8,106`.

The production installer accepts only a qualified annotated tag. Its qualifier requires the tag on the remote and a READY audit report present in the tagged commit. Candidate `1f8defc4863797ef28ad60c56d4a2ab97d6fc17c` is untagged; no candidate-specific production release plan can run until packaging is authorized. No gate was bypassed.

Evidence: the existing real host dry-run for `v1.0.6` passed and made no changes; the direct read-only preflight reported `v1.0.6` already installed and stopped with exit 2. The tag `v1.1.0` does not exist. CJ explicitly prohibited creating or pushing a tag in this qualification.

Recommended next action: after CJ's final approval, authorize the release packaging/tag/push step required by the installer, then run its no-`-Apply` plan for the exact candidate tag and review it before applying.

## Evidence

- Git HEAD before and after qualification: `1f8defc4863797ef28ad60c56d4a2ab97d6fc17c`. Candidate source is unchanged. The pre-existing `RESUME.md` modification and unrelated untracked Aider artifacts/`da` were preserved.
- Full exact-HEAD disposable clean-copy regression: **1,376 tests passed; 17 skipped; exit 0; 793 seconds including cleanup**. The disposable clone was removed by the guarded runner. Log: `70_LOGS/continuation_20261031_d66_clean_rerun_1f8defc.txt`.
- Skip reasons: intentionally non-live AITOOLS smoke/watcher cases; Windows symlink privilege unavailable; optional legacy audio/model/XLSX dependencies unavailable; the clone skips the real-host installer case by design. The real-host installer case was run separately and passed.
- Separate real installer dry-run test from the exact candidate checkout: **1 test passed**. It checked both available PowerShell shells, plan completeness, and before/after host snapshots. Log: `70_LOGS/continuation_20261031_d66_installer_dryrun.txt`.
- Direct installer dry-run for `v1.0.6`: unchanged host, current release `v1.0.6`, task and shortcuts present, command on PATH; exit 2 because that same release is already installed. Log: `70_LOGS/continuation_20261031_d66_installer_host_plan.txt`.
- Read-only release state: rollback target currently resolves to `v1.0.5`; releases `v1.0.5` and `v1.0.6` are present. Existing backups were listed by name/metadata only and not opened.
- The clean-copy regression passed candidate database compatibility, encrypted backup/restore validation and refusal cases, matched DB/file rollback, recovery interruption guards, and essential sphere/agent-manager HTTP/browser workflows. The pre-checkpoint focused suite had 42 backup/recovery/registry tests pass.
- The candidate keeps excluded integrations disabled. No account/provider calls or live backup/restore occurred.

## Installation and rollback commands

After CJ authorizes release packaging and creates/pushes the exact candidate tag (proposed `v1.1.0`), review the real plan first:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.0
```

Only after CJ approves that plan, apply it:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.0 -Apply
```

If the installed candidate needs rollback, the tested recovery command selects the previous manifest-valid release. Before deployment, `v1.0.6` is the current release and `v1.0.5` is its previous release; after `v1.1.0` deployment, the rollback target will be `v1.0.6`. The command restores the matching pre-deploy database and manager-file companion when schema downgrade requires it, retains the failed/newer state, switches back, and checks startup:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\rollback-jarvis.ps1
```

Do not remove `C:\Jarvis\home\manager-restore.json` by hand if a composite recovery is interrupted; preserve the marker and retained recovery sets for deliberate reconciliation.



