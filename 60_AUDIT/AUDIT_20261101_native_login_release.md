# Native private login correction

## Verdict

**READY** for scoped installed v1.1.5. Browser fixture verifies native form login; live HTTPS serves corrected policy. CJ's real passphrase login remains UNVERIFIED pending private retry.

Audited HEAD: 24cbbc1d0d1b747e0720baf1f2e82ff0bd920294

## Findings

**CONFIRMED HIGH, corrected:** server.py:192 emitted Referrer-Policy:no-referrer on private login, causing native browser form submissions to send Origin:null and fail strict Origin admission (private_access.py do_POST). Earlier browser coverage used fetch and missed this. Exact reproduction with form.requestSubmit() fails with the user's error (70_LOGS/native_form_before.txt). Fix retains base no-referrer and gives PrivateHandler same-origin policy, preserving exact native Origin and suppressing cross-origin referrers. Origin:null still403; no admission relaxation. Files: server.py:192, private_access.py:128, test_private_access_browser.py:38. Independent review: AUDIT_20261101_native_login_independent.md.

## What works

- CONFIRMED: 31 private/browser/activation tests passed; 74 adjacent GUI tests ran,73passed1skip. Independent24/24 security/native Edge tests passed. Native submission, navigation/chat, expiry/re-login and logout exercised. Service pins regenerated and verified.
- CONFIRMED: v1.1.5 annotated tag and audit pushed; qualification and installer dry run passed. Full regression remains waived explicitly by CJ. One-off 70_LOGS/native_login_expedited_install.ps1 replaces broad D4 only, retaining original staging, qualification, integrity, stop, backup, matched snapshot, switch, startup and failure recovery. Production release scripts unchanged.
- CONFIRMED: installed manifest VERIFIED; database ok/schema22; previous verified rollback target v1.1.4. Matched pre-v1.1.5 backup jarvis_20261101-224747_pre-v1.1.5.db integrity and managerZIP CRC pass. Repair installer reports installed/started/healthyYES (install_20261101-224756.txt). Evidence70_LOGS/native_login_install.txt.
- CONFIRMED: live target /login HTTPS200, TLS verification0, Referrer-Policy:same-origin. Transitional502 during dashboard restart was followed by healthy200. Settings unchanged at revision2, passphrase configured, exact9443 origin and loopback8766 listener. No credential read/reset or settings mutation in this correction.
- CONFIRMED: Serve before/after JSON identical, retaining443/8443/9443; no Funnel or identity/tag changes.

## What could not be checked

Real existing-passphrase login and physical tailnet device acceptance require CJ's private retry. No successful real-account login is claimed. Full suite waived; no different-model review or destructive rollback drill. Reports and raw logs distinguish synthetic browser success from live HTTPS transport acceptance.

## Follow-up: page visible but loading incomplete

CJ reports page visible but not loading. CONFIRMED fresh live HTTPS /login200; unauthenticated API/static requests401, listener running at8766, configuration unchanged revision2. This does not verify authenticated dashboard rendering. Failure location, browser and device remain UNVERIFIED; next evidence needed is whether the browser stays on sign-in, displays a blank dashboard, or displays controls with an empty sphere. No additional code or configuration change justified by current evidence.
