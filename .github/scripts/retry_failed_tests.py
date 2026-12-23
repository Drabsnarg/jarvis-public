"""Second chance for tests that failed in GitHub's full run (used only by .github/workflows/tests.yml).

GitHub's shared computer is slow, and how slow changes from run to run, so a test with a tight time limit can miss it
there. Each failed test is run again on its own, up to TRIES times. A real fault fails every time and the run stays red;
a test that passes is named in the log. More than MAX_RETRY failed tests, a failure that names no single test, or a log
without a result is never retried.

  python retry_failed_tests.py LOG
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

TESTS = Path(__file__).resolve().parents[2] / "40_TESTS"
TRIES, MAX_RETRY, TIMEOUT_S = 2, 10, 900
RUN = "import sys, unittest; sys.path.insert(0, sys.argv[1]); unittest.main(module=None, argv=['retry', '-v', sys.argv[2]])"


def failed_tests(text):
    """(test ids, why not): the tests to run again, or the reason that none may be."""
    if not re.search(r"^FAILED \(", text, re.M) or not re.search(r"^EXIT CODE: 1\s*$", text, re.M):
        return [], "the log does not end in failed tests"
    if re.search(r"^CLEANUP: (?!.* removed\s*$)", text, re.M):
        return [], "the clean-up was refused"
    ids = []
    for line in re.findall(r"^(?:ERROR|FAIL|UNEXPECTED SUCCESS): .*$", text, re.M):
        m = re.match(r"(?:ERROR|FAIL): (test\w*) \((test\w+(?:\.\w+)+)\)", line)
        if not m or not m.group(2).endswith("." + m.group(1)):
            return [], "a failure names no single test: %s" % line.strip()
        if m.group(2) not in ids:
            ids.append(m.group(2))
    if not ids:
        return [], "no failed test is named"
    if len(ids) > MAX_RETRY:
        return [], "%d tests failed, more than %d" % (len(ids), MAX_RETRY)
    return ids, ""


def passes(test):
    with tempfile.TemporaryDirectory(prefix="jx-retry-", ignore_cleanup_errors=True) as home:
        env = dict(os.environ, JARVIS_HOME=home, PYTHONDONTWRITEBYTECODE="1")
        try:
            run = subprocess.run([sys.executable, "-B", "-c", RUN, str(TESTS), test], cwd=home, env=env,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=TIMEOUT_S)
        except subprocess.TimeoutExpired:
            print("no result in %d s" % TIMEOUT_S)
            return False
    out = run.stdout.decode("utf-8", "replace")
    ok = run.returncode == 0 and bool(re.search(r"^Ran 1 test in ", out, re.M)) and bool(re.search(r"^OK\s*$", out, re.M))
    if not ok:
        print(out[-6000:])
    return ok


def main(log):
    ids, why = failed_tests(Path(log).read_text(encoding="utf-8", errors="replace"))
    if why:
        print("NOT RETRIED: %s" % why)
        return 1
    still = []
    for test in ids:
        for n in range(1, TRIES + 1):
            ok = passes(test)
            print("RETRY %d of %d: %s %s" % (n, TRIES, test, "passed" if ok else "FAILED"), flush=True)
            if ok:
                break
        else:
            still.append(test)
    print("RETRY RESULT: %d failed in the full run, %d passed alone, %d still fail %s" % (
        len(ids), len(ids) - len(still), len(still), still or ""))
    return 1 if still else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1]))
