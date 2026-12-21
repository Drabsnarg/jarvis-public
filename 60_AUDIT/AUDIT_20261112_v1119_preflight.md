# v1.1.19 recovery-tools preflight audit

Audited HEAD: 09928f2eb6bcac207afd8f09e7f4eacf28441f1d

## Verdict

**READY** to replace `RECOVERY_TOOLS_PREFLIGHT_v1119.ps1` with the reviewed proposed content (blob `d3acd65a1d78d1684c3c15b4356edd81c00167e9`). The proposed exemption accepts only the tracked native module at its pinned path and exact working-file blob; the current v1.1.19 script (blob `99b7b21c822bd6cac254097abf8c25d5c3f7c488`) blocks the tagged release.

## Findings

### HIGH — Current v1.1.19 preflight blocks the tagged release; proposal resolves it

- **File and lines:** `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1119.ps1:81-99,123-131`; proposed replacement `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1119_PROPOSED.ps1:49,101-106`.
- **What happens:** The current script reports the tracked `20_SRC\psutil\_psutil_windows.pyd` as an import candidate and exits 1 in `-Mode Check`. The proposed script exempts it only when the path is tracked and `git hash-object` of its working file equals `6c73e3667ec530119122b2c8048c5b4ba5c93575`.
- **What should happen:** The exact release-owned binary should pass; any other executable import candidate should stop the preflight.
- **Evidence:** On a fresh C: clone at `1ada998f1b0db0b969c877681ff0d4b28a1d36ac`, proposed `-Mode Clone` and `-Mode Check` exited 0; current `-Mode Check` exited 1 and printed the `.pyd` candidate. The proposal's clean-clone `Get-ImportCandidates` returned none. The tag and working-file blob both resolve to `6c73e3667ec530119122b2c8048c5b4ba5c93575`.
- **Confidence:** **CONFIRMED**.
- **Recommended fix:** Replace the current v1.1.19 preflight with the reviewed proposed content before using this release procedure. No further code change is required for this finding.

No open finding was identified in the proposed exemption.

## What works

- `git diff --no-index` showed that the current v1.1.19 script differs from v1.1.8 only in header comments and the four pin values at lines 41-46. The proposed file adds exactly 12 lines: six comment lines, one allowed-binary entry, and five conditional lines. All other checks remain identical to v1.1.8.
- `git rev-parse` at tag `v1.1.19` resolved commit `1ada998f1b0db0b969c877681ff0d4b28a1d36ac`, trees `20_SRC=3d6e95ad5dfff4496fd73ae067ae84bdebfa9616` and `30_SCRIPTS=5369025b60583f4568f61a0fea8e1915bd0ad9cf`, and all four tool blobs: `rollback-jarvis.ps1=58920df71bea93dea91aa752140432ae168e15de`, `jarvis-deploy-lib.ps1=107ed35cb8e177136c0df094518bc043f5a300bd`, `jarvis_release.py=35a5616f67fc5fd299c8fbb62aff2512f2931700`, `manager-recovery.py=280d1bb9a3a0cdaabefe95eb8c64129bbb54db55`. These match the script pins.
- `git ls-files '*.pyd' '*.pth' '*.pyo' '*.pyc'` found only `20_SRC/psutil/_psutil_windows.pyd`. The tracked-set and hashtable path lookups are case-insensitive, but the exemption still requires the tracked path, `.pyd` extension, and exact blob. The clone's full status and file-list checks still reject changed or additional files.
- Each clone mutation ran in `try/finally` and was reported by `Get-ImportCandidates`: changed allowed blob, untracked `_psutil_extra.pyd`, identical bytes at `20_SRC\other_native\_psutil_windows.pyd`, a `.pyc` beside the module, `__pycache__\probe.pyc` (both folder and file reported), `.pyo`, and `.pth`. The final candidate scan returned zero and `git status --short` was empty.
- `git check-attr` reports `text: unset` for the module. In the clone, `git hash-object`, `git hash-object --no-filters`, and `git hash-object --path=20_SRC/psutil/_psutil_windows.pyd` all returned the same pinned blob. Thus `git hash-object` is an appropriate byte-identity check for this file.
- Allowing this tracked native module is consistent with the preflight's trust boundary: the tagged `20_SRC` tree pins its Git object, while the new allowlist pins the working bytes used by Python. Adding the same path to `$script:PinnedBlobs` would duplicate the working-blob check; it would not narrow the exemption further. This accepts the release's intentional native code, so the release must trust that tagged blob.

## What I could not check

- I did not run an installation, T: cache clearing, `-Mode ScanT`, or recovery tools against live data. Those actions are outside this one-script read-only review. The C: clone checks settle the requested exemption behavior, not the safety of the entire release or installed system.
