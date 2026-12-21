# Proposed v1.1.2 document-read security patch

Recommendation: prepare a narrowly scoped v1.1.2 patch for confirmed MEDIUM F1. This is a qualification/deployment plan, not authorization to install or tag. CJ's current request explicitly excludes packaging a new installation, release tags and deployment. Installed v1.1.1 is untouched and does not receive the repository fix automatically.

## Scope and prerequisites

Candidate source is `36ede4f9dfd6c2f9448896d0474ae05bb39f7459`: hard-link and opened-file identity checks, 14 synthetic security tests, and mandatory regenerated registry hashes. No dependency, database schema, dispatcher or integration activation changes. Original evidence remains `../60_AUDIT/AUDIT_20261101_v111_full_system.md`; correction evidence is `../60_AUDIT/AUDIT_20261101_v111_corrections.md` and the separate-agent recheck.

1. Select the final committed candidate including factual documentation. Verify clean tracked state, GitHub identity, service hashes and the exact diff against v1.1.1. Preserve unrelated untracked files. Review any source changes made after this candidate and rerun affected checks.
2. Require the focused document/Board/content/API suite and applicable full regression to pass, with all skips recorded. Repeat the synthetic exploit probe against the staged artifact: README/RESUME hard links must refuse, ordinary documents must work. Run mandatory database, backup, encrypted recovery, installer and rollback fixtures unchanged. No destructive drill against the installed system.
3. Record reviewer identity and scope. Same-model separate-agent review is available; Claude/different-model review is deferred and must either complete or remain explicitly deferred under an applicable release authorization. A scoped READY does not establish live host acceptance.
4. Under separate deployment authorization, verify current/previous installed manifests, host health, schema, recovery key availability and valid backup. Run the installer no-apply preflight and establish the concrete installer/rollback commands from its current checked output. Stop if any mandatory gate or recovery path is unavailable.

## Later deployment, separately authorized

Use the existing release qualifier, immutable tag and installer workflow without bypasses. Retain verified v1.1.1 and its matched database/manager-file backup as the immediate rollback target. The staged D4 suite remains mandatory. Verify new installed manifest, health, database integrity/schema and actual Board single-link/refusal behavior after promotion; preserve logs and compare scope against the qualified source. If health or manifest verification fails, follow the existing matched rollback procedure and verify the restored release. Never overwrite a release folder or move an existing tag.

No command in this plan has been executed against the live installation. Concrete installation commands should be generated from the final qualified artifact and current host preflight under a new deployment request, not copied from historical release names.

## Next development milestone

After the security patch is qualified, agree with Claude on the fixture-only Project Execution Engine task/result contract, isolation and immutable verifier from the master capability document. Keep process completion, validation success and verified task completion separate. General project execution, overnight writes and integration activation remain outside this patch.
