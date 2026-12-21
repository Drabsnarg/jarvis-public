# Handoff: P-03 draft 7 and P-07 draft 3 ready for CJ's signature — 2026-11-05

Builder: Claude Code (Opus 5.5), docs-only, from `60_AUDIT/AUDIT_20261105_n1-n8_confirm.md` (READY WITH MINOR FIXES, nothing above LOW) and CJ's decisions of 2026-11-05.

**Nothing is signed.** `C:\Jarvis` was not accessed. No installer, rollback, drill, suite or harness ran. No tag was made, Codex was not invoked, and no T: cache was cleared.

## What changed and why

| Commit | Change |
|---|---|
| `63e12c2` | P-03 draft 7: CJ's section 12 expiry wording, ID line and status. Runbook C1: :386 and :618. |
| `eecb69b` | P-03 section 14 and P-07 section 14 filled, except CJ's signature and date. P-07's status line updated. |
| The commit holding this file | This handoff and `RESUME.md` |

**C1 (LOW), fixed as Codex's smallest fix.** Runbook:386 now says 10b repeats 10a's automatic gate. Runbook:618 says the 1-6 state read (`INSTALLED_STATE_CHECK_1-6.py`) remains 10a's approval evidence for CJ and is not repeated in 10b. No PowerShell block changed, so there is no behaviour change.

## CJ's decisions, recorded

| Decision | Applied |
|---|---|
| Sign-off rule | Standing rule for playbook and runbook doc reviews, in `RESUME.md`. Codex READY or READY WITH MINOR FIXES with nothing above LOW: Claude applies the fixes and CJ signs with no further Codex round. MEDIUM or higher: one more targeted confirm. The 0274f7f verdict qualifies. |
| P-03 expiry | Section 12 replaced with CJ's exact wording. Next review date 2027-01-04 unchanged. This also settles the audit observation that the old clause had no activation point. |

**Five builder choices from the N1-N8 round, now CJ-accepted (2026-11-05):**

1. P-07 starts only from `Ready`.
2. Step 10a stops on any scan failure.
3. The 1-6 state read is in 10a.
4. An unreadable schedule file counts as partial.
5. The wider N8 wording is kept.

## What CJ signs

SHA-256 is of the committed bytes, and each equals the working file. Filling section 14 changed the P-03 and P-07 blobs, so these are the values after that edit.

| File | Git blob | SHA-256 |
|---|---|---|
| `10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md` (draft 7) | `e92429b57770394832a44ce3c0ca332b4b332e11` | `217dd9471355608c89b316ca173b8c000f3dedf1794198a8e65ebe6e14d723d5` |
| `10_DOCS/RECOVERY_PLAYBOOK_P07_FAILED_APPLY.md` (draft 3) | `739b79628bc57a626563da3728e9f06ba2027dcd` | `f4fd66d0bac99c3ca52dd7f3d0f4328816ac4c13a063d76a4476523e115f5b09` |
| `10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md` (not signed; for reference) | `adb8ffad3979050abd6aee3444d0e9b9c08434b0` | `f3eb19c95e6430b8ac2de47e14012170fb0924c2698b45f34d34d8a360555adb` |

Tool pin unchanged: `8daf384a406aeec843483c0bde1ce001f8a5cdc4`.

## For CJ to see before signing

1. **Signing changes these blobs again.** Runbook step 2c has CJ fill in section 14, and the title and status stop saying DRAFT. So `<P03_BLOB>` and `<P07_BLOB>`, the blobs of the signed files, will differ from the table above. The signature commit's diff should show only the signature, the date and the DRAFT wording.
2. **Stale runbook text, left alone.** CJ limited the runbook diff to the two C1 edits. Runbook:114 still says "P-03 draft 6 and P-07 draft 3 answer it" and tells CJ to paste the confirm prompt. Runbook:577 says "draft 6 before signing" and points to the older handoff. Runbook:554's commit and verdict blanks are still open: the values are `0274f7f` and READY WITH MINOR FIXES. None of this changes a step. It needs CJ's word to fix.
3. **P-07's status line is outside section 14.** I changed it because it still said the targeted confirm was open, which would contradict the filled row. P-07 stays draft 3, since CJ asked for a bump on P-03 only.
4. **Codex did not review draft 7, or the runbook's two new sentences.** That follows CJ's rule, and P-03's section 14 says so.
5. **The drill does not cover P-07.** P-07's signature row cites the drill handoff as CJ asked, and says it is P-03's drill. It also says `AUDIT_20261104_p03_review.md` reviewed P-03 only.
6. **`test_blocks.ps1:175` checks for "P-03, draft 6".** A rerun now fails that one check, because of the bump, not because of a defect. I left it unchanged because the audit hashed that file. It was not rerun.

## How to check

```powershell
git diff 0274f7f 63e12c2 -- 10_DOCS
git diff 63e12c2 eecb69b -- 10_DOCS
git rev-parse HEAD:10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md
git rev-parse HEAD:10_DOCS/RECOVERY_PLAYBOOK_P07_FAILED_APPLY.md
git diff 2b4f0a8 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS
```

## CONFIRMED vs UNVERIFIED

**CONFIRMED:**

- Volume label `AITOOLS`. `git pull --ff-only` was up to date at `0274f7f`.
- `git diff 0274f7f 63e12c2 -- 10_DOCS` shows three P-03 lines and two runbook lines, and nothing else.
- `git diff 2b4f0a8 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` was empty after `63e12c2` and `eecb69b`.
- The five pinned helpers have no diff from `8daf384`.
- The blobs and SHA-256 values above, read from the commit and from the working files.

**UNVERIFIED:** everything the earlier handoffs and `60_AUDIT/AUDIT_20261105_n1-n8_confirm.md` section 6 list as unverified, with the tests that settle each. This session changed no tool and tested nothing live.

## Known issues

- The D8 case stays uncovered until item 9 of the next-candidate plan exists.
- One command in this session hung on a stray `cat` of mine, before any edit ran. I stopped it, confirmed the tree was unchanged, and reran the edits.

## Next single action

CJ signs P-03 and P-07. Owner: CJ.
