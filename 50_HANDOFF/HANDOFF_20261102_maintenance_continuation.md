# Maintenance continuation checkpoint — 2026-11-02

## Stop boundary and authority

CJ explicitly directed a short read-only preflight/evidence check and continuation
handoff because usage is nearly exhausted. **Do not install v1.1.7.** No installer
Apply, production service/configuration change, Tailscale change, official tag
creation/publication or new long-running test occurred in this checkpoint.
Production deployment requires separate CJ approval after missing preflight work.
No new features. RESUME and unrelated Aider artifacts/`da` remain untouched.

Verified project `T:\010_AITOOLS\JARVIS-ENGINE`, T: label exactly AITOOLS. File,
command and Git network access work. Initial local main and origin/main both
equal `2b4f0a8f582b17761b3a2c3492403c5068c43117`; this handoff adds documentation
and evidence only. The normal final push must be checked before declaring delivery.

## Verified release/tag and qualification status

- **CONFIRMED now:** GitHub v1.1.6 annotated tag object
  `7e551aa6e14baeb503dc2d4332f079336d33f5bd` peels to
  `4e1a2d78e8c6036f81fb8ac24373e1ca76f34cf5`. The unchanged qualifier passes with
  `--remote-check`, audit `60_AUDIT/AUDIT_20261101_remote_gui_independent.md`,
  audited source `f7c96bd8a555ead28238f2b2aa0e7fe6aef01325`, Tests 1443.
- **CONFIRMED now:** v1.1.7 is absent from local project tags and GitHub tag refs.
  Its earlier test-only tag existed only in the disposable packaging clone,
  removed with that owned fixture. There is no official v1.1.7 release to install.
- **CONFIRMED retained evidence:** maintenance source/tests audited at
  `ef5e82a4ba83213c46befc5d4b982d4ef51cfafa` (source fixes in `9fcfc92`). Actual
  isolated package candidate `0262384afce6a423f66632a30874715630c246f8` has the
  same source/tests. Completed evidence/docs commit `2b4f0a8` also has no
  `20_SRC`, `40_TESTS`, root README or `30_SCRIPTS` difference from audited HEAD.
- **CONFIRMED now:** all seven current service pins remain current. Core
  LF SHA-256 remains
  `62806fb683761ef5c863647095a739c0a5533fec02d307bbd611e5cfb2741219`.
  Retained full/staged raw-log hashes match the recorded qualification summary.
- **READY only for source and isolated packaging:** full clean-copy and staged
  D4 each ran **1,448 total, 1,430 passed, 18 skipped, zero failures/errors,
  exit 0** (912.002 s / 909.528 s respectively). Do not add repeated coverage.
  Post-D4 manifest/runtime/seven pins and shared path/ownership cleanup passed.
  Independent final review is READY for this scope; same-model separate-agent
  review, not a Claude/different-model attestation.
- **UNVERIFIED current production:** installed v1.1.6 health/DB/recovery/Serve
  facts below are dated prior repository evidence. No production file, database,
  service, credential or network configuration was queried in this checkpoint.

## Remaining preflight gates / blockers

1. Official v1.1.7 tag creation/publication and remote qualification have not
   occurred. Do not invent a tag, move one, or mistake the fixture facts for an
   official release. The proposed target below is the already qualified evidence
   commit `2b4f0a8`; later documentation-only commits may also qualify, but inspect
   the actual diff and choose an explicit immutable target.
2. Actual-host installer dry run and fresh verification of current installed
   manifests/pins, DB integrity/schema, interrupted-restore marker absence,
   retained rollback release, matched backup files and recovery-key availability
   are **not performed**. Existing authorization covered C: test fixtures, not
   production inspection. Confirm authorization for that read-only host scope
   before executing it after usage resets. Never print key/passphrase/cookie values.
3. Production Apply is explicitly prohibited now. A successful future dry run
   and reviewed recovery plan do not automatically authorize installation.
4. The 18 skips remain disclosed: five legacy dependency/network/audio cases,
   three symlink-privilege cases, eight opt-in live GUI cases, one live watcher
   case and the actual-host installer case unavailable in a C: clone. Mandatory
   disposable integrity/backup/migration/installer/restore/rollback gates passed.
   No test/guard was weakened. Physical phone, denied-device ACL, CJ's existing
   session, hardware GPU/power and real-model workload acceptance remain separate.

No new critical/high source defect is established. Source/package READY is not
an assertion of actual-host deployment readiness.

## Retained backup and rollback evidence

Historical installed audit
[AUDIT_20261102_remote_gui_installed.md](../60_AUDIT/AUDIT_20261102_remote_gui_installed.md)
and `70_LOGS/remote_v116_morning_verification.txt` record:

- Installed v1.1.6 manifests/seven pins verified; DB integrity `ok`, schema 22,
  no incomplete restore marker; retained previous rollback release **v1.1.5**
  verifies. This describes the existing v1.1.6 installation, not a v1.1.7 install.
- Pre-v1.1.6 backup basename `jarvis_20261101-234433_pre-v1.1.6.db`: read-only
  integrity/schema verified; companion manager ZIP CRC/all four metadata SHA-256
  entries match and standalone DB equals the ZIP's DB entry. The exact current
  file locations/existence were not rechecked here; do not guess them from names.
- Production private origin recorded as
  `https://jarvis-host.example.ts.net:9443/`, backend 8766. Original
  443→8888 / 8443→3000 / 9443→8766 mappings were preserved; no Funnel.

Before any future v1.1.7 installation, freshly verify v1.1.6 as the retained
immediate rollback release and let the unchanged installer create/verify a fresh
matched **pre-v1.1.7** DB plus manager-file snapshot. Do not reuse the older
pre-v1.1.6 backup as proof of a new predeploy backup. After such a future upgrade,
rollback should target that verified v1.1.6, rather than blindly using today's
historical v1.1.5 previous target. No destructive live rollback/restore drill ran.
Never restore a DB without its matching manager files.

## Exact next commands — ordered and gated

After usage resets, first read RESUME, this handoff, the audits and the release
plan. These commands are short repository/network reads; no test or Apply:

```powershell
Set-Location -LiteralPath T:\010_AITOOLS\JARVIS-ENGINE
Get-Volume -DriveLetter T | Select-Object DriveLetter,FileSystemLabel
git status --short
git rev-parse HEAD
git ls-remote --heads origin main
git ls-remote --tags origin refs/tags/v1.1.6 'refs/tags/v1.1.6^{}' refs/tags/v1.1.7 'refs/tags/v1.1.7^{}'
git diff --name-only ef5e82a4ba83213c46befc5d4b982d4ef51cfafa HEAD -- 20_SRC 40_TESTS README.md 30_SCRIPTS
python -I -B 30_SCRIPTS\repin_services.py
python -I -B 30_SCRIPTS\jarvis_release.py qualify --repo T:\010_AITOOLS\JARVIS-ENGINE --tag v1.1.6 --remote-check
```

Expected: exact AITOOLS label, only known unrelated untracked files, matching
main/origin identity, no official v1.1.7 yet, empty source/test diff, current pins,
qualified v1.1.6. Stop and inspect unexpected changes rather than assuming prior
qualification survives. Check new commits outside the qualifier's documentation
allowlist too; root/nested README changes cannot silently inherit an old audit.

**Future publication only, after explicit release-publication authorization and
fresh confirmation the tag is absent; do not run these now:**

```powershell
git tag -a v1.1.7 2b4f0a8f582b17761b3a2c3492403c5068c43117 -m "JARVIS v1.1.7 maintenance" -m "Audit: 60_AUDIT/AUDIT_20261102_maintenance_qualification.md" -m "Tests: 1448"
git push origin refs/tags/v1.1.7
python -I -B 30_SCRIPTS\jarvis_release.py qualify --repo T:\010_AITOOLS\JARVIS-ENGINE --tag v1.1.7 --remote-check
```

After official remote qualification **and authorization to inspect production
read-only**, the exact installer preflight command is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.7
```

This intentionally has **no `-Apply`**. Preserve a fresh, uniquely named
preflight log and its exit code. Review every STOP, complete the fresh host and
recovery-material checks above, and report the concrete plan to CJ. Do not
execute Apply, repair, uninstall, rollback, restore, service controls or Tailscale
commands under this handoff. Deployment requires CJ's separate approval.

No long suite rerun is needed merely for this documentation checkpoint. If
future source/tests or disallowed qualification paths change, re-evaluate and
run applicable gates with fresh log names and existing C: path/ownership checks.
Do not overwrite earlier failures or reuse/delete unknown fixture directories.

## Evidence and continuation references

- [Final qualification](../60_AUDIT/AUDIT_20261102_maintenance_qualification.md),
  [independent review](../60_AUDIT/AUDIT_20261102_maintenance_independent.md),
  [release plan](../10_DOCS/RELEASE_PLAN_20261102_maintenance.md).
- `70_LOGS/maintenance_full_clean.txt`, `maintenance_staged_d4.txt`,
  `maintenance_qualification_summary.json` (raw hashes and verbatim skip lists).
- `maintenance_independent_c_safety.txt`/`_meta.json`,
  `maintenance_independent_full_inspection.json`,
  `maintenance_independent_package_final.json`, `maintenance_package_verified.json`.
- `maintenance_staged_MANIFEST.json`, `maintenance_staged_RELEASE.json`,
  `maintenance_package_state.json`: fixture-only package facts, not an official tag.
- `maintenance_package_cleanup.txt`, `maintenance_final_base_check.txt`,
  `maintenance_independent_package_base_check.txt`: owned fixtures removed.
- This short checkpoint: `maintenance_continuation_v116_qualification.json`,
  `maintenance_continuation_pin_check.txt`,
  `maintenance_continuation_evidence_check.json` under `70_LOGS`.
- Original T: test-precondition failures, reviewer wrapper failures and the
  read-only inspector correction remain committed; no failed evidence removed.

Next owner: resume the gated release preflight from these verified records after
usage resets; complete missing production-read checks with appropriate authority,
then obtain separate deployment approval. No action from CJ is required now.
