"""Release steps for deploy-jarvis.ps1 and rollback-jarvis.ps1 (STEP4_DESIGN section 7). Stdlib only.

CJ's scripts run this with `python -I -B 30_SCRIPTS\\jarvis_release.py <step> ...`; tests call the
functions on disposable folders. Each step prints one result line and exits 0, or prints
"REFUSED: <why>" / "FAILED: <why>" and exits 1. It reads the repo only (git rev-parse, cat-file,
show, ls-tree, archive, merge-base, diff, ls-remote) and writes only under the deploy root it is
given (C:\\Jarvis for real).

Containment (audit S4-01): before ANY folder is created, a clone is made, or a file is written,
moved, backed up or restored, the destination and every folder on the way to it pass the runtime
data-root guard (20_SRC/jarvis_engine/dataroot.py, reused, not copied): an absolute drive path
under the deploy root, no link or junction on any existing component from the drive root down, its
resolved path equal to its plain path, on a known volume that is not the AITOOLS volume (by GUID
and serial, never by letter) and on the root's own volume. A refusal names the guard's category and
nothing is written. Tests inject the volume answers (a resolver).

  qualify  --repo R --tag T [--remote-check]       is T a qualified release?
  stage    --repo R --tag T --root ROOT            clone R into ROOT\\releases\\.staging-T, detached at T (a
                                                   full checkout, so the release's own tests can run there),
                                                   check every file against git, write MANIFEST.json and
                                                   RELEASE.json
  promote  --root ROOT --tag T                     staging -> ROOT\\releases\\T, verified again
  verify   --dir D                                 D matches its MANIFEST.json
  switch   --root ROOT --tag T                     point ROOT\\current at releases\\T (one call) + history
  previous --root ROOT                             the previous deployed tag that still verifies and
                                                   never failed to start
  mark-failed --root ROOT --tag T                  record that T failed to start (rollback skips it)
  current  --root ROOT                             the tag ROOT\\current points at
  backup-db --home H --to FILE --root ROOT         SQLite online backup of H\\data\\jarvis.db
  schema   --file F                                read-only: "<integrity> <schema version>"
  restore-db --home H --backup FILE --tag FAILED --backups DIR --root ROOT [--wait 30]   the R3 restore (move the
                                                   failed set aside; waits for a held database, A108-02)
  wait-start --home H --tag T --after ISO [--timeout 60]         wait for core_start with release=T
  guard    --root ROOT [--path P]                  P (default ROOT) passes the containment guard
  mkdir    --root ROOT --path P                    create P under ROOT, each new folder checked first
  unpack-backup --bundle Z --to DIR --root ROOT    D30 restore: jarvis.db out of a decrypted backup, checked
  note-restore --home H --file NAME --root ROOT    S4B-06: one "restored from NAME" row in the restored database
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time

TAG = re.compile(r"^v\d{1,4}\.\d{1,4}\.\d{1,4}$")
SHA = re.compile(r"^[0-9a-f]{40}$")
TREES = ("20_SRC", "40_TESTS")
DOC_PATHS = ("10_DOCS/", "50_HANDOFF/", "60_AUDIT/", "70_LOGS/", "RESUME.md")
AUDIT_LINE = re.compile(r"^Audit:\s*(60_AUDIT/[A-Za-z0-9_.-]+\.md)\s*$", re.M)
TESTS_LINE = re.compile(r"^Tests:\s*(\d{1,6})\s*$", re.M)
DB_SET = ("jarvis.db", "jarvis.db-wal", "jarvis.db-shm")
RELEASE_CLASSES = ("Rapid", "Standard", "Full")


def release_class_policy(path=None):
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "release-class-policy.json")
    try:
        with open(path, encoding="utf-8") as f:
            policy = json.load(f)
    except (OSError, ValueError) as ex:
        raise Refused("release class policy is missing or invalid: %s" % type(ex).__name__)
    limit = policy.get("max_nonfull_installs")
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 10:
        raise Refused("release class policy has an invalid cumulative Full threshold")
    components = policy.get("max_standard_components")
    if not isinstance(components, int) or isinstance(components, bool) or not 1 <= components <= 3:
        raise Refused("release class policy has an invalid Standard component bound")
    version = policy.get("policy_version")
    if not isinstance(version, int) or isinstance(version, bool) or version != 1:
        raise Refused("release class policy version is missing or unsupported")
    for key in ("full_path_prefixes", "rapid_path_prefixes", "standard_path_prefixes", "standard_test_path_prefixes"):
        values = policy.get(key)
        if not isinstance(values, list) or any(not isinstance(value, str) or not value for value in values):
            raise Refused("release class policy mapping %s is missing or invalid" % key)
    return policy


def minimum_release_class(paths, policy=None):
    """Conservative path mapping. Unknown paths and protected machinery require Full."""
    policy = policy or release_class_policy()
    protected = tuple(policy.get("full_path_prefixes", ()))
    rapid = tuple(policy.get("rapid_path_prefixes", ()))
    standard = tuple(policy.get("standard_path_prefixes", ()))
    standard_tests = tuple(policy.get("standard_test_path_prefixes", ()))
    normalized = [p.replace("\\", "/") for p in paths]
    if not normalized:
        return "Full", "empty or unmapped impact surface"
    if any(any(p == prefix.rstrip("/") or p.startswith(prefix) for prefix in protected) for p in normalized):
        return "Full", "protected release, security, integrity, or recovery path changed"
    classes = []
    for path in normalized:
        if any(path.startswith(prefix) for prefix in rapid):
            classes.append("Rapid")
        elif any(path.startswith(prefix) for prefix in standard):
            classes.append("Standard")
        elif path.startswith("40_TESTS/"):
            if any(path.startswith(prefix) for prefix in standard_tests):
                classes.append("Standard")
            else:
                return "Full", "unmapped or protected test path: " + path
        elif path.startswith(("10_DOCS/", "50_HANDOFF/", "60_AUDIT/", "70_LOGS/")) or path == "RESUME.md":
            classes.append("Rapid")
        else:
            return "Full", "unmapped impact path: " + path
    order = {name: i for i, name in enumerate(RELEASE_CLASSES)}
    required = max(classes, key=order.get)
    buckets = {prefix for p in normalized for prefix in standard + rapid if p.startswith(prefix)}
    if len(buckets) > policy.get("max_standard_components", 3):
        return "Full", "impact spans more components than the policy maps"
    if required == "Rapid" and len(buckets) <= 1:
        return "Rapid", "single mapped reversible component"
    return "Standard", "mapped bounded feature impact"


def nonfull_installations_since_full(root, threshold=3):
    history_path = os.path.join(root, "releases", "history.json")
    current_exists = os.path.lexists(os.path.join(root, "current"))
    try:
        with open(history_path, encoding="utf-8") as f:
            history = json.load(f)
        if not isinstance(history, list) or any(not isinstance(e, dict) for e in history):
            raise ValueError("bad history shape")
    except FileNotFoundError:
        if current_exists:
            raise Refused("release history is missing; require Full")
        history = []
    except (OSError, ValueError):
        raise Refused("release history is unreadable or invalid; require Full")
    accepted = {e.get("tag") for e in history if e.get("event") == "workflow_acceptance" and e.get("accepted") is True}
    count = 0
    for row in reversed(history):
        if row.get("event") != "switch":
            continue
        # Rollback is not a new qualification and must not reset the cumulative Full window.
        if row.get("operation") == "rollback":
            continue
        # Legacy history has no class. Treating it as Full preserves compatibility and resets the window.
        cls = row.get("release_class", "Full")
        if cls == "Full":
            return count
        if cls not in ("Rapid", "Standard"):
            raise Refused("release history contains an invalid release class; require Full")
        if row.get("tag") not in accepted:
            return threshold  # pending installed workflow acceptance forces the next release to Full
        count += 1
    return count


def decide_release_class(root, selected, justification, paths, policy=None, major=False, public=False, unexplained=False):
    policy = policy or release_class_policy()
    requested = selected if selected in RELEASE_CLASSES else "Full"
    reason = "explicit Full or missing/invalid class defaults to Full"
    mapped, mapped_reason = minimum_release_class(paths, policy)
    order = {name: i for i, name in enumerate(RELEASE_CLASSES)}
    required = "Full" if major or public else mapped
    if major or public:
        reason = "major or public release requires Full"
    elif unexplained:
        required = "Full"
        reason = "focused testing found unexplained cross-component behavior"
    elif order[required] < order[requested]:
        required = requested
        reason = "requested class retained; " + mapped_reason
    else:
        reason = mapped_reason
    count = nonfull_installations_since_full(root, policy["max_nonfull_installs"])
    if count >= policy["max_nonfull_installs"]:
        required = "Full"
        if count == policy["max_nonfull_installs"] and not all(
                e.get("tag") in {a.get("tag") for a in read_history(root) if a.get("event") == "workflow_acceptance" and a.get("accepted") is True}
                for e in read_history(root) if e.get("event") == "switch" and e.get("release_class", "Full") in ("Rapid", "Standard")):
            reason = "installed Rapid/Standard workflow acceptance is pending"
        else:
            reason = "cumulative Full checkpoint required after %d non-Full installations" % count
    if required != "Full" and (not isinstance(justification, str) or not justification.strip() or len(justification.strip()) > 500):
        raise Refused("Rapid and Standard require a bounded release-class justification")
    return {"release_class": required, "requested_release_class": requested,
            "release_class_justification": (justification or "").strip()[:500],
            "release_class_reason": reason, "nonfull_since_full": count,
            "full_trigger_after": policy["max_nonfull_installs"]}


def local_impact_paths(repo, root, commit):
    """Diff candidate against the installed release commit; absent/unreadable baseline is unmapped."""
    current = os.path.join(root, "current", "RELEASE.json")
    try:
        with open(current, encoding="utf-8") as f:
            baseline = json.load(f).get("commit")
    except (OSError, ValueError, AttributeError):
        raise Refused("installed release identity is unavailable; classify as Full")
    if not isinstance(baseline, str) or not SHA.fullmatch(baseline):
        raise Refused("installed release baseline is invalid; classify as Full")
    if subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor", baseline, commit], capture_output=True).returncode:
        raise Refused("candidate is not descended from installed release; classify as Full")
    return [p for p in git(repo, "diff", "--name-only", baseline, commit).decode().splitlines() if p]


def local_release_preconditions(root):
    """Read-only confirmation of the deployed rollback image and current DB before a Rapid/Standard plan."""
    current = current_tag(root)
    if not current:
        raise Refused("no installed rollback target; require Full")
    current_dir = os.path.join(root, "current")
    problems = verify(current_dir)
    if problems:
        raise Refused("installed rollback target does not verify; require Full")
    try:
        with open(os.path.join(current_dir, "RELEASE.json"), encoding="utf-8") as f:
            record = json.load(f)
    except (OSError, ValueError):
        raise Refused("installed rollback identity is unreadable; require Full")
    db_path = os.path.join(root, "home", "data", "jarvis.db")
    try:
        integrity, version = schema(db_path)
    except (OSError, sqlite3.Error, Refused):
        raise Refused("current database integrity/schema is unavailable; require Full")
    if integrity != "ok":
        raise Refused("current database integrity check failed; require Full")
    return {"current": current, "rollback_commit": record.get("commit"), "database_schema": version,
            "database_integrity": integrity}


def classify_local(repo, root, selected=None, justification="", major=False, public=False, focused_tests=None,
                   identity="", unexplained=False):
    commit = git(repo, "rev-parse", "HEAD").decode().strip()
    if not SHA.fullmatch(commit):
        raise Refused("candidate commit is invalid")
    paths = local_impact_paths(repo, root, commit)
    policy = release_class_policy()
    result = decide_release_class(root, selected, justification, paths, policy, major, public, unexplained)
    preconditions = local_release_preconditions(root)
    result.update({"commit": commit, "impact_paths": paths,
                   "policy_version": policy["policy_version"],
                   "required_checks": required_checks(result["release_class"], paths)})
    try:
        current = preconditions["current"]
    except OSError:
        current = "unknown"
    plan = {k: result[k] for k in ("release_class", "requested_release_class", "release_class_justification",
                                   "release_class_reason", "nonfull_since_full", "full_trigger_after")}
    plan.update({"commit": commit, "current": current, "impact_paths": paths, "policy_version": policy["policy_version"],
                 "rollback_commit": preconditions["rollback_commit"], "database_schema": preconditions["database_schema"],
                 "database_integrity": preconditions["database_integrity"]})
    result.update(preconditions)
    plan.update({"major": bool(major), "public": bool(public), "unexplained": bool(unexplained), "focused_tests": sorted(set(focused_tests or [])),
                 "identity": identity})
    result["plan_id"] = hashlib.sha256(json.dumps(plan, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:24]
    return result


def required_checks(release_class, paths):
    checks = ["changed_component_tests", "affected_interface_tests", "installed_health", "workflow_acceptance",
              "verified_backup", "verified_rollback", "installer_dry_run"]
    if release_class == "Standard":
        checks += ["affected_integration_tests", "persistence_migration_if_affected",
                   "packaging_dependency_pins_if_affected", "recovery_if_affected"]
    if release_class == "Full":
        checks += ["complete_clean_candidate_suite", "applicable_independent_audit", "packaging_qualification",
                   "installation_gates", "rollback_evidence", "installed_verification"]
    return checks


class Refused(Exception):
    pass


# ---------------------------------------------------------------- containment (audit S4-01)
def _dataroot():
    """The runtime data-root guard from this checkout's own 20_SRC (run with -I, so added by path)."""
    src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "20_SRC")
    if src not in sys.path:
        sys.path.insert(0, src)
    from jarvis_engine import dataroot
    return dataroot


def _resolver(resolver):
    return resolver if resolver is not None else _dataroot().WindowsVolumes()


def contained(path, root, resolver=None):
    """`path` (existing or not), normalised, or Refused: it must be `root` or under it and pass the
    data-root guard with `root` as the allowed base. Creates nothing."""
    dr = _dataroot()
    try:
        return dr.check(path, root, _resolver(resolver))
    except dr.DataRootRefused as ex:
        raise Refused("%s is not a safe place to write (%s)" % (path, ex.category))


def contained_entries(folder, names, root, resolver=None):
    """`folder` as contained(), and each of `names` in it absent or a plain regular file with one
    name, in place (no link, no hard link). Creates nothing."""
    dr = _dataroot()
    try:
        return dr.check_entries(folder, list(names), root, _resolver(resolver))
    except dr.DataRootRefused as ex:
        raise Refused("%s is not a safe place to write (%s)" % (folder, ex.category))


def safe_makedirs(path, root, resolver=None):
    """Create `path` under `root`: the whole path is checked first, every missing folder again right
    before its own mkdir, and the result once more afterwards."""
    resolver = _resolver(resolver)
    path = contained(path, root, resolver)
    drive, rest = os.path.splitdrive(path)
    cur = drive + "\\"
    for part in [p for p in rest.split("\\") if p]:
        cur = os.path.join(cur, part)
        if not os.path.lexists(cur):
            contained(cur, root, resolver)
            try:
                os.mkdir(cur)
            except FileExistsError:
                pass
    return contained(path, root, resolver)


def git(repo, *args, check=True):
    cp = subprocess.run(["git", "-c", "core.autocrlf=false", "-C", repo] + list(args), capture_output=True, timeout=120)
    if check and cp.returncode != 0:
        raise Refused("git %s failed" % args[0])
    return cp.stdout


def now_iso():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------- qualify
def audit_facts(text):
    """(verdict, audited sha) from an audit file: the first bold words under "Verdict", and the sha
    in "Audited HEAD: <sha>" or at the end of "Range reviewed: <a>..<sha>"."""
    verdict = None
    m = re.search(r"^#+\s*\d*\.?\s*Verdict\s*$(.*?)(?=^#)", text + "\n#", re.M | re.S | re.I)
    if m:
        b = re.search(r"\*\*([^*]+)\*\*", m.group(1))
        verdict = b.group(1).strip().rstrip(".").upper() if b else None
    sha = None
    m = re.search(r"Audited HEAD:\s*`?([0-9a-f]{40})", text) or re.search(r"Range reviewed:\s*`?[0-9a-f]{7,40}\.\.([0-9a-f]{40})", text)
    if m:
        sha = m.group(1)
    return verdict, sha


def qualify(repo, tag, remote_check=None):
    """{"tag", "commit", "audited", "audit", "tests"} for a qualified release, else Refused.
    remote_check: None, or a callable(tag) -> the remote's peeled sha (git ls-remote)."""
    if not TAG.match(tag or ""):
        raise Refused("the tag must look like v1.2.3")
    if git(repo, "cat-file", "-t", "refs/tags/" + tag, check=False).strip() != b"tag":
        raise Refused("%s is not an annotated tag" % tag)
    commit = git(repo, "rev-parse", tag + "^{commit}").decode().strip()
    message = git(repo, "cat-file", "-p", "refs/tags/" + tag).decode("utf-8", "replace")
    am, tm = AUDIT_LINE.search(message), TESTS_LINE.search(message)
    if not am or not tm:
        raise Refused("the tag message must name the audit (Audit: 60_AUDIT/<file>.md) and the test count (Tests: <N>)")
    audit = am.group(1)
    text = git(repo, "show", "%s:%s" % (commit, audit), check=False).decode("utf-8", "replace")
    if not text:
        raise Refused("the audit %s is not in the tagged version" % audit)
    verdict, audited = audit_facts(text)
    if verdict != "READY":
        raise Refused("the audit's verdict is %s, not READY" % (verdict or "missing"))
    if not audited:
        raise Refused("the audit does not name the audited commit")
    if subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor", audited, commit], capture_output=True).returncode:
        raise Refused("the audited commit is not part of the tagged version")
    changed = [p for p in git(repo, "diff", "--name-only", audited, commit).decode().splitlines() if p]
    code = [p for p in changed if not p.startswith(DOC_PATHS)]
    if code:
        raise Refused("code changed after the audit: %s" % ", ".join(code[:5]))
    if remote_check is not None:
        remote = remote_check(tag)
        if remote != commit:
            raise Refused("the tag on GitHub points somewhere else (a moved tag)")
    return {"tag": tag, "commit": commit, "audited": audited, "audit": audit, "tests": int(tm.group(1))}


def ls_remote(repo):
    def check(tag):
        out = git(repo, "ls-remote", "origin", "refs/tags/%s^{}" % tag).decode().split()
        return out[0] if out else None
    return check


# ---------------------------------------------------------------- stage / verify
def blob_id(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def files_under(d):
    out = []
    for tree in TREES:
        for dirpath, dirs, files in os.walk(os.path.join(d, tree), followlinks=False):
            dirs[:] = [x for x in dirs if x != "__pycache__"]
            out += [os.path.relpath(os.path.join(dirpath, f), d).replace(os.sep, "/") for f in files]
    return sorted(out)


def stage(repo, tag, root, facts=None, resolver=None):
    resolver = _resolver(resolver)
    contained(root, root, resolver)  # S4-01: before anything else
    facts = facts or qualify(repo, tag)
    facts = dict(facts)
    facts.setdefault("release_class", "Full")  # legacy qualified tags are conservatively Full
    facts.setdefault("release_class_reason", "legacy qualified tag defaults to Full")
    facts.setdefault("release_class_justification", "qualified tag and existing full gates")
    facts.setdefault("requested_release_class", "Full")
    facts.setdefault("required_checks", required_checks("Full", []))
    facts.setdefault("full_suite", "REQUIRED_BY_D4")
    facts.setdefault("final_audit", "READY_TAG_REQUIRED")
    releases = os.path.join(root, "releases")
    final, staging = os.path.join(releases, tag), os.path.join(releases, ".staging-" + tag)
    contained(final, root, resolver)
    contained(staging, root, resolver)
    if os.path.lexists(final):
        raise Refused("releases\\%s already exists (never overwritten)" % tag)
    if os.path.lexists(staging):
        raise Refused("a staging folder for %s is left over; remove it by hand after a look" % tag)
    safe_makedirs(releases, root, resolver)
    contained(staging, root, resolver)  # again, right before the clone creates it
    # A full clone (read from the repo only; no hard links into it), detached at the tagged commit.
    # The release's own test suite needs the whole checkout, its history included (deploy step D4).
    cp = subprocess.run(["git", "-c", "core.autocrlf=false", "clone", "-q", "--no-hardlinks", "--no-checkout", repo,
                         staging], capture_output=True, timeout=600)
    if cp.returncode:
        raise Refused("git clone failed")
    contained(staging, root, resolver)  # what the clone made is a plain folder in place
    git(staging, "config", "core.autocrlf", "false")
    git(staging, "-c", "advice.detachedHead=false", "checkout", "-q", "--detach", facts["commit"])
    if git(staging, "rev-parse", "HEAD").decode().strip() != facts["commit"]:
        raise Refused("the staged checkout is not at the tagged commit")
    if git(staging, "status", "--porcelain").strip():
        raise Refused("the staged checkout is not clean")
    want = {}
    for line in git(staging, "ls-tree", "-r", facts["commit"]).decode().splitlines():
        meta, path = line.split("\t", 1)
        mode, kind, oid = meta.split()
        if kind != "blob" or mode == "120000":
            raise Refused("the tagged version holds a link or submodule: %s" % path)
        want[path] = oid
    got = all_files(staging)
    if sorted(want) != got:
        raise Refused("the checkout does not hold exactly the tagged files")
    for rel in got:
        with open(os.path.join(staging, *rel.split("/")), "rb") as f:
            if blob_id(f.read()) != want[rel]:
                raise Refused("%s differs from the tagged version" % rel)
    got = files_under(staging)  # the manifest covers what the runtime runs: 20_SRC and 40_TESTS
    manifest = {rel: _sha256(os.path.join(staging, *rel.split("/"))) for rel in got}
    contained_entries(staging, ["MANIFEST.json", "RELEASE.json"], root, resolver)
    manifest_record = {"tag": tag, "commit": facts["commit"], "files": manifest}
    for key in ("release_class", "requested_release_class", "release_class_justification", "release_class_reason",
                "policy_version", "nonfull_since_full", "full_trigger_after", "required_checks", "full_suite", "final_audit",
                "plan_id", "focused_tests", "impact_paths", "qualification_label"):
        if key in facts:
            manifest_record[key] = facts[key]
    with open(os.path.join(staging, "MANIFEST.json"), "w", encoding="utf-8") as f:
        json.dump(manifest_record, f, indent=1, sort_keys=True)
    with open(os.path.join(staging, "RELEASE.json"), "w", encoding="utf-8") as f:
        json.dump(dict(facts, staged=now_iso(), bench=bench_evidence(staging)), f, indent=1, sort_keys=True)
    return staging


def stage_local(repo, tag, root, commit, authorization, selected_class=None, justification="", focused_tests=None,
                major=False, public=False, unexplained=False, plan_id=None, resolver=None, scoped_full_deferral=False):
    """Stage an explicitly authorized, unqualified local install. This does not qualify a release.

    The caller must supply the exact frozen commit and CJ authorization record. The normal stage
    command and qualify path are unchanged; RELEASE.json makes every deferred gate explicit.
    """
    if not TAG.match(tag or ""):
        raise Refused("local install identity must look like v1.2.3")
    if not re.fullmatch(r"[0-9a-f]{40}", commit or ""):
        raise Refused("local install requires a full commit SHA")
    authorization = (authorization or "").strip()
    if not authorization or len(authorization) > 500:
        raise Refused("a bounded CJ authorization record is required")
    if git(repo, "status", "--porcelain", "--untracked-files=no").strip():
        raise Refused("tracked source changes exist; freeze and commit the tested source first")
    head = git(repo, "rev-parse", "HEAD").decode().strip()
    if head != commit:
        raise Refused("the frozen commit is not repository HEAD")
    if git(repo, "tag", "--list", tag, check=False).decode(errors="replace").strip() == tag:
        raise Refused("the local install identity already names a Git tag")
    decision = classify_local(repo, root, selected_class, justification, major, public, focused_tests, tag, unexplained)
    if not plan_id or plan_id != decision["plan_id"]:
        raise Refused("the Apply plan ID is missing or differs from the current dry-run plan")
    paths = decision["impact_paths"]
    policy = release_class_policy()
    if decision["release_class"] == "Full":
        if not (scoped_full_deferral and tag == "v1.1.18" and decision["current"] == "v1.1.17"
                and "D93" in authorization and selected_class == "Full"):
            raise Refused("Full release class requires the qualified full-release path; expedited local staging is not allowed")
    elif scoped_full_deferral:
        raise Refused("D93 scoped deferral applies only to a Full v1.1.18 candidate replacing v1.1.17")
    tests = focused_tests or []
    if any(not re.fullmatch(r"test_[A-Za-z0-9_]+\.py", t) for t in tests):
        raise Refused("focused tests must be test_*.py modules under 40_TESTS")
    minimum_tests = 1 if decision["release_class"] == "Rapid" else 2
    if len(set(tests)) < minimum_tests:
        raise Refused("%s requires at least %d distinct focused test modules" % (decision["release_class"], minimum_tests))
    facts = {"commit": commit, "identity": tag, "qualified": False,
             "authorization": authorization, "install_mode": "ScopedFullDeferralD93" if scoped_full_deferral else "ExpeditedLocalInstall",
             "full_suite": "PENDING_2026-11-12_D93" if scoped_full_deferral else "DEFERRED_BY_RELEASE_CLASS",
             "final_audit": "READ_ONLY_REVIEW_COMPLETED" if scoped_full_deferral else "DEFERRED_BY_RELEASE_CLASS",
             "qualification_label": "UNQUALIFIED LOCAL DEVELOPMENT INSTALL — FULL SUITE PENDING" if scoped_full_deferral else "",
             "signature": "NOT_CLAIMED", "oauth_consent": "NOT_COMPLETED",
             "gmail_acceptance": "NOT_CLAIMED", "impact_paths": paths,
             "policy_version": policy["policy_version"], "focused_tests": sorted(set(tests)),
             "required_checks": decision["required_checks"], "plan_id": decision["plan_id"]}
    facts.update({k: v for k, v in decision.items() if k != "impact_paths"})
    return stage(repo, tag, root, facts=facts, resolver=resolver)


def bench_evidence(checkout):
    """D33 part 3: optional evidence for the release record: a summary of each lane benchmark result
    committed under 40_TESTS/bench/results/<lane>.json in the tagged checkout ({} if none). It never
    gates a release; an unreadable file is listed as "unreadable"."""
    folder = os.path.join(checkout, "40_TESTS", "bench", "results")
    out = {}
    if not os.path.isdir(folder):
        return out
    for name in sorted(os.listdir(folder)):
        if not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}\.json", name):
            continue
        try:
            with open(os.path.join(folder, name), "rb") as f:
                doc = json.loads(f.read(256 * 1024).decode("utf-8"))
            out[name[:-5]] = {"passed": int(doc["passed"]), "total": int(doc["total"]), "skipped": doc.get("skipped"),
                              "when": str(doc.get("when", ""))[:40]}
        except (OSError, ValueError, KeyError, TypeError, UnicodeDecodeError):
            out[name[:-5]] = "unreadable"
    return out


def all_files(d):
    """Every file in a checkout except inside .git, '/'-separated, sorted."""
    out = []
    for dirpath, dirs, files in os.walk(d, followlinks=False):
        dirs[:] = [x for x in dirs if not (dirpath == d and x == ".git")]
        out += [os.path.relpath(os.path.join(dirpath, f), d).replace(os.sep, "/") for f in files]
    return sorted(out)


def verify(d):
    try:
        with open(os.path.join(d, "MANIFEST.json"), encoding="utf-8") as f:
            manifest = json.load(f)
            want = manifest["files"]
    except (OSError, ValueError, KeyError):
        return ["MANIFEST.json is missing or unreadable"]
    got = files_under(d)
    problems = ["missing: " + k for k in sorted(set(want) - set(got))] + ["added: " + k for k in sorted(set(got) - set(want))]
    problems += ["changed: " + k for k in got if k in want and _sha256(os.path.join(d, *k.split("/"))) != want[k]]
    if "release_class" in manifest:
        if manifest.get("release_class") not in RELEASE_CLASSES:
            problems.append("invalid release class in manifest")
        try:
            with open(os.path.join(d, "RELEASE.json"), encoding="utf-8") as f:
                release_record = json.load(f)
            if release_record.get("release_class") != manifest.get("release_class"):
                problems.append("release class differs between manifest and RELEASE.json")
            if release_record.get("release_class_justification") != manifest.get("release_class_justification"):
                problems.append("release class justification differs between manifest and RELEASE.json")
            for key in ("requested_release_class", "release_class_reason", "policy_version", "nonfull_since_full",
                        "full_trigger_after", "required_checks", "full_suite", "final_audit", "plan_id", "focused_tests", "impact_paths", "qualification_label"):
                if key in manifest and release_record.get(key) != manifest.get(key):
                    problems.append("%s differs between manifest and RELEASE.json" % key)
        except (OSError, ValueError):
            problems.append("RELEASE.json is missing or unreadable")
    return problems


def promote(root, tag, resolver=None):
    resolver = _resolver(resolver)
    releases = os.path.join(root, "releases")
    staging, final = os.path.join(releases, ".staging-" + tag), os.path.join(releases, tag)
    contained(staging, root, resolver)
    contained(final, root, resolver)
    if os.path.lexists(final):
        raise Refused("releases\\%s already exists (never overwritten)" % tag)
    problems = verify(staging)
    if problems:
        raise Refused("the staged release does not match its manifest: %s" % "; ".join(problems[:3]))
    os.rename(staging, final)
    contained(final, root, resolver)
    problems = verify(final)
    if problems:
        raise Refused("releases\\%s does not match its manifest: %s" % (tag, "; ".join(problems[:3])))
    return final


# ---------------------------------------------------------------- the current junction (one call)
FSCTL_SET_REPARSE_POINT = 0x000900A4
IO_REPARSE_TAG_MOUNT_POINT = 0xA0000003


def _set_mount_point(link, target):
    """Point the junction `link` (an empty folder or an existing junction) at `target` with one
    FSCTL_SET_REPARSE_POINT call, so there is never a moment without it."""
    import ctypes
    import struct
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = wintypes.HANDLE
    k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                              wintypes.DWORD, wintypes.HANDLE]
    k.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p,
                                  wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    target = os.path.abspath(target)
    sub, prt = ("\\??\\" + target).encode("utf-16-le"), target.encode("utf-16-le")
    path_buf = sub + b"\0\0" + prt + b"\0\0"
    data = struct.pack("<HHHH", 0, len(sub), len(sub) + 2, len(prt)) + path_buf
    buf = struct.pack("<LHH", IO_REPARSE_TAG_MOUNT_POINT, len(data), 0) + data
    h = k.CreateFileW(link, 0x40000000, 0, None, 3, 0x00200000 | 0x02000000, None)  # GENERIC_WRITE, OPEN_EXISTING
    if h in (None, wintypes.HANDLE(-1).value):
        raise Refused("could not open %s (Windows error %d)" % (link, ctypes.get_last_error()))
    try:
        out = wintypes.DWORD(0)
        b = ctypes.create_string_buffer(buf, len(buf))
        if not k.DeviceIoControl(h, FSCTL_SET_REPARSE_POINT, b, len(buf), None, 0, ctypes.byref(out), None):
            raise Refused("could not point %s at %s (Windows error %d)" % (link, target, ctypes.get_last_error()))
    finally:
        k.CloseHandle(h)


def junction_target(link):
    if not os.path.isjunction(link):
        return None
    t = os.readlink(link)
    return t[4:] if t.startswith("\\\\?\\") else t


def _current_text(root):
    """The release `current` really points at right now, as words for a report (never assumed)."""
    try:
        return current_tag(root) or "none"
    except OSError as ex:
        return "unknown (%s)" % type(ex).__name__


def switch(root, tag, resolver=None, release_class=None, justification="", class_reason="", plan_id="", operation="install"):
    """`current` itself is the one junction allowed: it must BE a junction (or be absent).

    Audit S4B-02: EVERY write destination is checked before the first mutation: the root that holds
    `current`, the release it will point at, and history.json and history.json.tmp in releases\\.
    A refusal there changes nothing and says so. A failure AFTER `current` was retargeted (the
    check of the new target, or the history write) is handled explicitly: `current` is put back to
    its previous target (or the junction this call made is removed on a first switch), and the
    refusal names the release `current` really points at afterwards."""
    if operation not in ("install", "rollback"):
        raise Refused("switch operation must be install or rollback")
    resolver = _resolver(resolver)
    final = os.path.join(root, "releases", tag)
    link = os.path.join(root, "current")
    try:
        contained(root, root, resolver)
        contained(final, root, resolver)
        if not os.path.isdir(final) or verify(final):
            raise Refused("releases\\%s is missing or does not match its manifest" % tag)
        if release_class is not None:
            try:
                with open(os.path.join(final, "RELEASE.json"), encoding="utf-8") as f:
                    record = json.load(f)
            except (OSError, ValueError):
                raise Refused("release evidence is missing or unreadable")
            if record.get("release_class") != release_class or record.get("release_class_justification", "") != (justification or "")[:500]:
                raise Refused("deployment class or justification differs from staged release evidence")
            if record.get("plan_id", "") != (plan_id or "")[:64]:
                raise Refused("deployment Plan ID differs from staged release evidence")
        if os.path.lexists(link) and not os.path.isjunction(link):
            raise Refused("%s exists and is not a junction" % link)
        contained_entries(os.path.join(root, "releases"), ["history.json", "history.json.tmp"], root, resolver)
        contained(root, root, resolver)  # again, right before the first change
    except Refused as ex:
        raise Refused("%s; nothing was changed (current is %s)" % (ex, _current_text(root)))
    before = junction_target(link) if os.path.lexists(link) else None
    made = False
    if not os.path.lexists(link):
        os.mkdir(link)
        made = True
    try:
        _set_mount_point(link, final)
        if os.path.normcase(junction_target(link) or "") != os.path.normcase(final):
            raise Refused("current does not point at the new release after the switch")
        entry = {"tag": tag, "at": now_iso(), "event": "switch"}
        if operation == "rollback":
            entry["operation"] = "rollback"
        if release_class is not None:
            if release_class not in RELEASE_CLASSES:
                raise Refused("invalid release class")
            entry.update({"release_class": release_class,
                          "release_class_justification": (justification or "")[:500],
                          "release_class_reason": (class_reason or "")[:500],
                          "plan_id": (plan_id or "")[:64]})
            if record.get("qualification_label"):
                entry["qualification_label"] = record["qualification_label"]
        _append_history(root, entry, resolver)
    except (Refused, OSError) as ex:
        why = str(ex) if isinstance(ex, Refused) else "%s (%s)" % (type(ex).__name__, ex.strerror or ex)
        raise Refused("%s; %s" % (why, _put_back(root, link, before, made)))
    return final


def _put_back(root, link, before, made):
    """After a failed switch: point `current` back at `before` (or remove the junction this switch
    made). Returns what was really achieved, read back from the junction itself."""
    try:
        if before:
            _set_mount_point(link, before)
        elif made and os.path.isjunction(link):
            os.rmdir(link)  # removes only the junction made a moment ago, never what it pointed at
    except (Refused, OSError) as ex:
        return "putting current back failed (%s); current is %s" % (
            str(ex) if isinstance(ex, Refused) else type(ex).__name__, _current_text(root))
    now = _current_text(root)
    if before and os.path.normcase(junction_target(link) or "") == os.path.normcase(before):
        return "current was put back to %s" % now
    if not before and not os.path.lexists(link):
        return "current was removed again (current is none)"
    return "putting current back did not hold; current is %s" % now


def _append_history(root, entry, resolver=None):
    releases = os.path.join(root, "releases")
    contained_entries(releases, ["history.json", "history.json.tmp"], root, resolver)
    hist_path = os.path.join(releases, "history.json")
    hist = read_history(root)
    hist.append(entry)
    tmp = hist_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(hist, f, indent=1)
    os.replace(tmp, hist_path)


def mark_failed(root, tag, resolver=None):
    if not TAG.match(tag or ""):
        raise Refused("bad tag")
    _append_history(root, {"tag": tag, "at": now_iso(), "event": "failed_start"}, resolver)


def record_workflow_acceptance(root, tag, record, resolver=None):
    if not TAG.match(tag or "") or current_tag(root) != tag:
        raise Refused("workflow acceptance must name the installed current release")
    if not isinstance(record, str) or not record.startswith("ACCEPTED:") or len(record.strip()) < 12 or len(record) > 500:
        raise Refused("workflow acceptance must be a bounded ACCEPTED: record")
    _append_history(root, {"tag": tag, "at": now_iso(), "event": "workflow_acceptance",
                           "accepted": True, "record": record.strip()}, resolver)
    return tag


def read_history(root):
    try:
        with open(os.path.join(root, "releases", "history.json"), encoding="utf-8") as f:
            h = json.load(f)
        return [e for e in h if isinstance(e, dict) and TAG.match(str(e.get("tag", "")))]
    except (OSError, ValueError):
        return []


def current_tag(root):
    t = junction_target(os.path.join(root, "current"))
    return os.path.basename(t) if t else None


def previous(root):
    cur = current_tag(root)
    hist = read_history(root)
    failed = {e["tag"] for e in hist if e.get("event") == "failed_start"}
    for e in reversed(hist):
        tag = e["tag"]
        d = os.path.join(root, "releases", tag)
        if tag != cur and tag not in failed and e.get("event", "switch") == "switch" and os.path.isdir(d) and not verify(d):
            return tag
    raise Refused("there is no earlier release that still matches its manifest")


# ---------------------------------------------------------------- the database (R3)
def backup_db(home, to, root, resolver=None):
    """The backup's folder passes the guard before anything is made; the file and each SQLite
    sidecar of it must not exist yet."""
    resolver = _resolver(resolver)
    data = contained(os.path.join(home, "data"), root, resolver)
    src = os.path.join(data, "jarvis.db")
    folder = contained(os.path.dirname(os.path.abspath(to)), root, resolver)
    name = os.path.basename(to)
    if not os.path.isfile(src):
        return None  # first deploy: no database yet, the core creates it
    contained_entries(data, list(DB_SET), root, resolver)
    if os.path.lexists(os.path.join(folder, name)):
        raise Refused("the backup file already exists")
    safe_makedirs(folder, root, resolver)
    sidecars = [name + x for x in ("", "-journal", "-wal", "-shm")]
    contained_entries(folder, sidecars, root, resolver)
    if any(os.path.lexists(os.path.join(folder, n)) for n in sidecars):
        raise Refused("the backup file or a sidecar of it already exists")
    to = os.path.join(folder, name)
    s = sqlite3.connect("file:%s?mode=ro" % src.replace("\\", "/"), uri=True)
    d = sqlite3.connect(to)
    try:
        s.backup(d)
    finally:
        d.close()
        s.close()
    return to


def schema(path):
    c = sqlite3.connect("file:%s?mode=ro" % path.replace("\\", "/"), uri=True)
    try:
        ok = c.execute("PRAGMA integrity_check").fetchone()[0]
        v = c.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
        return ok, v
    finally:
        c.close()


def db_holders(paths):
    """A108-02: the programs holding any of these files open, as "name (pid N)" lines, from the
    Windows Restart Manager (rstrtmgr.dll, documented calls, read-only: it only asks, it never
    closes or restarts anything). [] when nothing holds them, off Windows, or if the question fails."""
    paths = [p for p in paths if os.path.lexists(p)]
    if os.name != "nt" or not paths:
        return []
    import ctypes
    from ctypes import wintypes

    class UNIQUE(ctypes.Structure):
        _fields_ = [("pid", wintypes.DWORD), ("start", wintypes.FILETIME)]

    class INFO(ctypes.Structure):
        _fields_ = [("proc", UNIQUE), ("app", ctypes.c_wchar * 256), ("svc", ctypes.c_wchar * 64),
                    ("kind", ctypes.c_int), ("status", wintypes.ULONG), ("session", wintypes.DWORD),
                    ("restartable", wintypes.BOOL)]
    try:
        rm = ctypes.WinDLL("rstrtmgr")
        handle = wintypes.DWORD()
        key = ctypes.create_unicode_buffer(33)
        if rm.RmStartSession(ctypes.byref(handle), 0, key) != 0:
            return []
        try:
            arr = (ctypes.c_wchar_p * len(paths))(*paths)
            if rm.RmRegisterResources(handle, len(paths), arr, 0, None, 0, None) != 0:
                return []
            needed, reasons = wintypes.UINT(0), wintypes.DWORD(0)
            infos = (INFO * 1)()
            for _ in range(3):
                count = wintypes.UINT(len(infos))
                rc = rm.RmGetList(handle, ctypes.byref(needed), ctypes.byref(count), infos, ctypes.byref(reasons))
                if rc == 0:
                    break
                if rc != 234:  # ERROR_MORE_DATA: ask again with room for everyone
                    return []
                infos = (INFO * max(needed.value, 1))()
            else:
                return []
            return ["%s (pid %d)" % (infos[i].app or "a program", infos[i].proc.pid) for i in range(count.value)]
        finally:
            rm.RmEndSession(handle)
    except Exception:
        return []


def _move_back(moved):
    """Put files moved aside back where they were (newest move first). Returns the names that could not be."""
    stuck = []
    for src, dst in reversed(moved):
        try:
            if os.path.lexists(src):
                stuck.append(os.path.basename(src))
            else:
                os.rename(dst, src)
        except OSError:
            stuck.append(os.path.basename(src))
    return stuck


def restore_db(home, backup, failed_tag, backups, root, resolver=None, wait_s=30.0, sleep=time.sleep,
               clock=time.monotonic, holders=None):
    """Phase 0 f.3 R3: MOVE the failed set (db, -wal, -shm) aside, check none is left, copy the
    backup in, check it. Run only with the engine stopped. The data folder and every file of the
    set, the backup, the backups folder and the folder the set moves to pass the guard first.

    A108-02: a file of the set still held open by a program (an engine helper still ending, a stray
    dashboard, antivirus) cannot be moved on Windows (PermissionError). Then whatever was already
    moved goes back (each move is a rename on the root's one volume), and the whole move is tried again every half second for up to `wait_s`
    seconds. Still held: nothing is changed and the refusal names the programs holding it. Any
    failure after the move (the copy, the integrity check) puts the previous set back, so the live
    database is never left missing or half restored."""
    resolver = _resolver(resolver)
    holders = holders or db_holders
    if not TAG.match(failed_tag or ""):
        raise Refused("bad tag")
    data = contained(os.path.join(home, "data"), root, resolver)
    contained_entries(data, list(DB_SET) + ["jarvis.db-journal"], root, resolver)
    backups = contained(backups, root, resolver)
    bfolder = contained(os.path.dirname(os.path.abspath(backup)), root, resolver)
    contained_entries(bfolder, [os.path.basename(backup)], root, resolver)
    backup = os.path.join(bfolder, os.path.basename(backup))
    if not os.path.isfile(backup):
        raise Refused("the backup file is missing")
    stamp = "rolled-back_%s_%s" % (failed_tag, dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
    keep = os.path.join(backups, stamp)
    for n in range(2, 10):  # a second restore in the same second gets its own folder (A108-02)
        if not os.path.lexists(keep):
            break
        keep = os.path.join(backups, "%s-%d" % (stamp, n))
    contained(keep, root, resolver)
    if os.path.lexists(keep):
        raise Refused("the folder for the failed set already exists")
    safe_makedirs(keep, root, resolver)
    deadline = clock() + max(0.0, wait_s)
    while True:
        moved, held = [], None
        for name in DB_SET:
            p = os.path.join(data, name)
            if os.path.lexists(p):
                try:  # a rename, never shutil.move: its copy-and-delete fallback would leave a copy of a held file
                    os.rename(p, os.path.join(keep, name))
                    moved.append((p, os.path.join(keep, name)))
                except PermissionError:
                    held = p
                    break
        if held is None:
            break
        stuck = _move_back(moved)
        if stuck:
            raise Refused("the database could not be put back after a failed move (%s); it is kept in %s"
                          % (", ".join(stuck), keep))
        if clock() >= deadline:
            who = holders([os.path.join(data, n) for n in DB_SET])
            try:
                os.rmdir(keep)
            except OSError:
                pass
            raise Refused("the database is still in use by %s after %d s; nothing was changed"
                          % (", ".join(who) if who else "another program (Windows did not say which)", int(wait_s)))
        sleep(0.5)
    copied, ours = os.path.join(data, "jarvis.db"), False
    try:
        if any(os.path.lexists(os.path.join(data, n)) for n in DB_SET):
            raise Refused("the failed database files are still in place")
        contained_entries(data, list(DB_SET), root, resolver)  # again, right before the copy
        ours = True  # from here on, every file of the set in the data folder was made by this call
        shutil.copy2(backup, copied)
        ok, version = schema(copied)
        if ok != "ok":
            raise Refused("the restored database fails its integrity check")
    except (Refused, OSError, sqlite3.Error) as ex:
        why = str(ex) if isinstance(ex, Refused) else type(ex).__name__
        if ours:
            for n in DB_SET:
                try:
                    if os.path.lexists(os.path.join(data, n)):
                        os.remove(os.path.join(data, n))
                except OSError:
                    pass
        stuck = _move_back(moved)
        if stuck:
            raise Refused("%s; the previous database could NOT be put back (%s), it is kept in %s"
                          % (why, ", ".join(stuck), keep)) from None
        raise Refused("%s; the previous database was put back" % why) from None
    return keep, version


BACKUP_NAME = re.compile(r"^jarvis-backup-\d{8}-\d{6}\.jvbk$")


def note_restore(home, backup_name, root, resolver=None):
    """Audit S4B-06: after a D30 restore (Jarvis stopped), one truthful action-log row in the
    RESTORED database: kind "run", node "backup", actor "cj_cli", code "restored", detail
    "from=<backup file name>", stamped with the time of the restore. It is never a backup record:
    the database's backup history stays exactly as it was in the copy. Returns (ts, detail)."""
    resolver = _resolver(resolver)
    data = contained(os.path.join(home, "data"), root, resolver)
    contained_entries(data, list(DB_SET) + ["jarvis.db-journal"], root, resolver)
    path = os.path.join(data, "jarvis.db")
    if not os.path.isfile(path):
        raise Refused("there is no restored database to note")
    name = os.path.basename(backup_name or "")
    detail = "from=" + name if BACKUP_NAME.match(name) else "from=other_file"
    ts = dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds")
    c = sqlite3.connect(path, timeout=30)
    try:
        c.execute("INSERT INTO action_log (ts, kind, node, actor, code, detail) VALUES (?, 'run', 'backup', 'cj_cli', "
                  "'restored', ?)", (ts, detail))
        c.commit()
    finally:
        c.close()
    contained_entries(data, list(DB_SET) + ["jarvis.db-journal"], root, resolver)
    return ts, detail


def unpack_backup(bundle, to, root, resolver=None):
    """D30 restore: take ONLY jarvis.db out of a decrypted backup bundle (a zip) into the guarded
    folder `to`, and check it: integrity ok and a schema version. Returns (path, version)."""
    import zipfile
    resolver = _resolver(resolver)
    folder = contained(to, root, resolver)
    contained_entries(folder, ["jarvis.db", "jarvis.db-journal", "jarvis.db-wal", "jarvis.db-shm"], root, resolver)
    out = os.path.join(folder, "jarvis.db")
    if os.path.lexists(out):
        raise Refused("the unpacked database already exists")
    try:
        with zipfile.ZipFile(bundle) as z:
            if "jarvis.db" not in z.namelist():
                raise Refused("the backup holds no database")
            with z.open("jarvis.db") as src, open(out, "xb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
    except zipfile.BadZipFile:
        raise Refused("the backup's content is not readable")
    ok, version = schema(out)
    if ok != "ok" or not version:
        raise Refused("the database in the backup fails its integrity check")
    return out, version


def wait_start(home, tag, after, timeout=60.0, sleep=time.sleep, clock=time.monotonic):
    path = os.path.join(home, "data", "jarvis.db")
    end = clock() + timeout
    while True:
        if os.path.isfile(path):
            try:
                c = sqlite3.connect("file:%s?mode=ro" % path.replace("\\", "/"), uri=True, timeout=5)
                try:
                    row = c.execute("SELECT id FROM action_log WHERE kind = 'core_start' AND detail = ? AND ts >= ? "
                                    "ORDER BY id DESC LIMIT 1", ("release=" + tag, after)).fetchone()
                finally:
                    c.close()
                if row:
                    return True
            except sqlite3.Error:
                pass
        if clock() >= end:
            return False
        sleep(1.0)


# ---------------------------------------------------------------- command line
def main(argv=None):
    ap = argparse.ArgumentParser(prog="jarvis_release.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, args in {"qualify": ("repo", "tag"), "stage": ("repo", "tag", "root"),
                       "stage-local": ("repo", "tag", "root", "commit", "authorization"), "promote": ("root", "tag"),
                       "classify-local": ("repo", "root"),
                       "verify": ("dir",), "switch": ("root", "tag"), "previous": ("root",), "current": ("root",),
                       "acceptance": ("root", "tag", "record"),
                       "mark-failed": ("root", "tag"),
                       "backup-db": ("home", "to", "root"), "schema": ("file",),
                       "restore-db": ("home", "backup", "tag", "backups", "root"), "wait-start": ("home", "tag", "after"),
                       "guard": ("root",), "mkdir": ("root", "path"), "unpack-backup": ("bundle", "to", "root"),
                       "note-restore": ("home", "file", "root")}.items():
        p = sub.add_parser(name)
        for a in args:
            p.add_argument("--" + a, required=True)
        if name == "qualify":
            p.add_argument("--remote-check", action="store_true")
        if name == "stage-local":
            p.add_argument("--release-class", default=None)
            p.add_argument("--justification", default="")
            p.add_argument("--focused-test", action="append", default=[])
            p.add_argument("--major", action="store_true")
            p.add_argument("--public", action="store_true")
            p.add_argument("--unexplained-cross-component", action="store_true")
            p.add_argument("--plan-id", default=None)
            p.add_argument("--scoped-full-deferral", action="store_true")
        if name == "classify-local":
            p.add_argument("--release-class", default=None)
            p.add_argument("--justification", default="")
            p.add_argument("--major", action="store_true")
            p.add_argument("--public", action="store_true")
            p.add_argument("--unexplained-cross-component", action="store_true")
            p.add_argument("--identity", default="")
            p.add_argument("--focused-test", action="append", default=[])
        if name == "wait-start":
            p.add_argument("--timeout", type=float, default=60.0)
        if name == "restore-db":
            p.add_argument("--wait", type=float, default=30.0)
        if name == "guard":
            p.add_argument("--path", default=None)
        if name == "switch":
            p.add_argument("--release-class", default=None)
            p.add_argument("--justification", default="")
            p.add_argument("--class-reason", default="")
            p.add_argument("--plan-id", default="")
            p.add_argument("--operation", choices=("install", "rollback"), default="install")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "qualify":
            print(json.dumps(qualify(a.repo, a.tag, ls_remote(a.repo) if a.remote_check else None)))
        elif a.cmd == "stage":
            print("STAGED " + stage(a.repo, a.tag, a.root))
        elif a.cmd == "stage-local":
            print("STAGED LOCAL INSTALL " + stage_local(a.repo, a.tag, a.root, a.commit, a.authorization,
                  a.release_class, a.justification, a.focused_test, a.major, a.public, a.unexplained_cross_component, a.plan_id,
                  scoped_full_deferral=a.scoped_full_deferral))
        elif a.cmd == "classify-local":
            print(json.dumps(classify_local(a.repo, a.root, a.release_class, a.justification, a.major, a.public,
                                             a.focused_test, a.identity, a.unexplained_cross_component)))
        elif a.cmd == "promote":
            print("PROMOTED " + promote(a.root, a.tag))
        elif a.cmd == "verify":
            problems = verify(a.dir)
            if problems:
                raise Refused("; ".join(problems[:5]))
            print("VERIFIED")
        elif a.cmd == "switch":
            print("SWITCHED " + switch(a.root, a.tag, release_class=a.release_class,
                  justification=a.justification, class_reason=a.class_reason, plan_id=a.plan_id,
                  operation=a.operation))
        elif a.cmd == "mark-failed":
            mark_failed(a.root, a.tag)
            print("MARKED " + a.tag)
        elif a.cmd == "acceptance":
            print("WORKFLOW ACCEPTED " + record_workflow_acceptance(a.root, a.tag, a.record))
        elif a.cmd == "previous":
            print(previous(a.root))
        elif a.cmd == "current":
            print(current_tag(a.root) or "")
        elif a.cmd == "backup-db":
            r = backup_db(a.home, a.to, a.root)
            print("BACKED UP " + r if r else "NO DATABASE YET")
        elif a.cmd == "schema":
            print("%s %s" % schema(a.file))
        elif a.cmd == "restore-db":
            keep, v = restore_db(a.home, a.backup, a.tag, a.backups, a.root, wait_s=a.wait)
            print("RESTORED ok %s (failed set kept in %s)" % (v, keep))
        elif a.cmd == "guard":
            print("SAFE " + contained(a.path or a.root, a.root))
        elif a.cmd == "mkdir":
            print("MADE " + safe_makedirs(a.path, a.root))
        elif a.cmd == "unpack-backup":
            path, v = unpack_backup(a.bundle, a.to, a.root)
            print("UNPACKED ok %s %s" % (v, path))
        elif a.cmd == "note-restore":
            ts, detail = note_restore(a.home, a.file, a.root)
            print("NOTED restored %s at %s" % (detail, ts))
        elif a.cmd == "wait-start":
            if not wait_start(a.home, a.tag, a.after, a.timeout):
                raise Refused("the core did not start release %s within %d s" % (a.tag, a.timeout))
            print("STARTED " + a.tag)
    except Refused as ex:
        print("REFUSED: %s" % ex)
        return 1
    except (OSError, sqlite3.Error, subprocess.SubprocessError) as ex:
        print("FAILED: %s" % type(ex).__name__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
