"""pre-push check: no forced push, no deleting main, no moving or deleting a tag. stdin: git's pre-push lines."""
import subprocess
import sys

ZERO = set("0")


def check(line):
    local_ref, local, remote_ref, remote = line.split()
    new, gone = set(remote) == ZERO, set(local) == ZERO
    if remote_ref.startswith("refs/tags/") and not new and local != remote:
        return "%s is already on GitHub; tags never move and are never deleted" % remote_ref
    if gone:
        return "main is never deleted" if remote_ref == "refs/heads/main" else None
    if new or not remote_ref.startswith("refs/heads/"):
        return None
    r = subprocess.run(["git", "merge-base", "--is-ancestor", remote, local], capture_output=True)
    if r.returncode != 0:
        return "%s: this push would throw away commits on GitHub (or they are not fetched yet; fetch first)" % remote_ref
    return None


if __name__ == "__main__":
    try:
        bad = [p for p in (check(ln) for ln in sys.stdin.read().splitlines() if ln.strip()) if p]
    except Exception as e:
        bad = ["the check itself failed (%s)" % e]
    if bad:
        sys.exit("PUSH REFUSED: " + "; ".join(bad))
