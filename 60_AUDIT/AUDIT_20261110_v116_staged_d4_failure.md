# v1.1.16 staged installer D4 failure

## Verdict

**NOT READY.** Candidate `9a3118f` passed the uninterrupted clean-clone full suite, but the installer’s required staged D4 run failed one packaging assertion. The installer stopped before promotion; `C:\Jarvis\current` remains v1.1.15. No v1.1.16 installation is claimed.

**Audited HEAD:** `9a3118f818ed7d617448054c0e5ddc7bb8e25d77`.

## Findings

### MEDIUM — Staged release changes the pinned psutil license bytes

**File/lines:** `40_TESTS/test_system_monitor_packaging.py:22`; `.gitattributes`; `20_SRC/psutil-7.2.2.dist-info/LICENSE`.

**What happens:** the AITOOLS checkout has the expected CRLF license bytes and hash `c7adc4d5…`. The deployment staging clone deliberately disables `core.autocrlf`, so the Git blob (LF, hash `b89c063b…`) is packaged and the staged D4 test fails. The installed release is not switched.

**Evidence:** the normal clean-clone suite at `9a3118f` completed 1,653 tests with 18 skips and exit 0. The installer D4 run completed 1,653 tests with one failure, 18 skips, zero errors, and 1,045.278 seconds; exact output is retained in `70_LOGS/d91_staged_d4_v116_20261110.txt`. The failure is `test_system_monitor_packaging.MonitorPackaging.test_pinned_wheel_files_and_license_are_shipped`. The staged license hash was `b89c063b3786e28e0c0a38f1931db61fed35e69dd2a2966fbecffee0f46c8d10`; the expected hash, also documented in `10_DOCS/THIRD_PARTY.md`, is `c7adc4d5d1337a548b967421f1fbe258b93033a0417708fd6f4e38f8ecbceb80`. Error-detective confirmed the `-text` rule covered `20_SRC/psutil/**` but omitted the sibling dist-info directory.

**Confidence:** **CONFIRMED**.

**Recommended fix:** preserve the vendored license bytes in Git with a matching `.gitattributes` rule. The corrected index blob now hashes to the documented CRLF value; the affected focused packaging test passed 1/1. A complete suite on the corrected candidate is still required before installation.

## What works

- The first fresh full clean-clone run at `9a3118f` was uninterrupted and passed: 1,653 total, 1,445 passed, 18 skipped, zero failures/errors; 1,084.707 seconds; runner exit 0. Its partial predecessor remains preserved and was not counted.
- The installer's built-in D4 failure occurred before promotion or switch. `C:\Jarvis\current` still points to v1.1.15; no candidate code was installed. The existing verified pre-install database backup and matched manager snapshot remain intact.
- The corrected license hash is preserved in the Git index, and the affected test passed after the `.gitattributes` correction. This focused pass does not qualify the corrected full candidate.
- No files under `.staging-v1.1.13` were read, changed, removed, or reused.

## What could not be checked

- The corrected candidate still needs one uninterrupted complete clean-clone suite. Until it passes, no new release tag, installation, or installed-feature claim is made.
- Installation, post-install manifest/schema/doctor/tray/dashboard/restart/browser/workflow verification remain pending.
