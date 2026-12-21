"""Real Credential Manager probe (D25 #6). Run ONLY by CJ, through 30_SCRIPTS\\probe-credential-store.ps1.

It writes ONE dummy credential named "JarvisTest:<random>" with a random dummy value, checks that
it is present and reads back the same, deletes it and checks that it is gone. It prints each step
and never prints the value. Exit code 0 = every step passed. Automated tests never run this.
"""
import secrets
import sys

from .keystore import TEST_PREFIX, KeyStoreUnavailable, WinCredBackend


def main():
    backend = WinCredBackend()
    target = TEST_PREFIX + secrets.token_hex(8)
    value = secrets.token_urlsafe(24).encode("ascii")
    print("Probe credential: %s (a random dummy value, never shown)" % target)
    ok = True
    written = False
    try:
        backend.write(target, value)
        written = True
        print("1. write: done")
        got = backend.read(target)
        found, same = bool(got), got == value
        got = None
        print("2. present: %s; read back the same value: %s" % ("yes" if found else "no", "yes" if same else "NO"))
        ok = ok and found and same
    except KeyStoreUnavailable as ex:
        print("FAILED: %s" % ex)
        ok = False
    finally:
        if written:
            try:
                print("3. delete: %s" % ("done" if backend.delete(target) else "it was already gone"))
                gone = backend.read(target) is None
                print("4. gone afterwards: %s" % ("yes" if gone else "NO"))
                ok = ok and gone
            except KeyStoreUnavailable as ex:
                print("FAILED during clean-up: %s. Delete '%s' in Credential Manager by hand." % (ex, target))
                ok = False
    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
