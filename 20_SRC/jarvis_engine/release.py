"""Release folders, seen from the runtime (STEP4_DESIGN section 7; CJ's answer: the dev tree is
never the runtime).

A deployed release is <allowed base>\\releases\\<tag>\\ holding 20_SRC, 40_TESTS, MANIFEST.json
(SHA-256 of every file, written by the deploy script after it checked each file against the
tagged version in git) and RELEASE.json. `jarvis core` calls runtime_check() first: the code it is
running from (resolved with realpath, so the C:\\Jarvis\\current junction leads to the real folder)
must be such a folder, and every file must still match MANIFEST.json, with no file added or
missing. Otherwise the core refuses to start. The registry pins then resolve against that folder.
Read-only: nothing here writes or starts anything.
"""
import hashlib
import json
import os
import re

TAG = re.compile(r"^v\d{1,4}\.\d{1,4}\.\d{1,4}$")
TREES = ("20_SRC", "40_TESTS")
MANIFEST = "MANIFEST.json"
RELEASE = "RELEASE.json"
SKIP_DIRS = ("__pycache__",)


class ReleaseRefused(Exception):
    """Not a verified release folder. The message is plain and holds no file content."""


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def walk(release_dir):
    """Every file under the release's trees: '/'-separated paths relative to release_dir, sorted.
    A link or junction inside refuses."""
    out = []
    for tree in TREES:
        top = os.path.join(release_dir, tree)
        if not os.path.isdir(top):
            continue
        for dirpath, dirs, files in os.walk(top, followlinks=False):
            for d in list(dirs):
                p = os.path.join(dirpath, d)
                if os.path.islink(p) or os.path.isjunction(p):
                    raise ReleaseRefused("a link inside the release: %s" % os.path.relpath(p, release_dir))
                if d in SKIP_DIRS:
                    dirs.remove(d)
            for f in files:
                p = os.path.join(dirpath, f)
                if os.path.islink(p):
                    raise ReleaseRefused("a link inside the release: %s" % os.path.relpath(p, release_dir))
                out.append(os.path.relpath(p, release_dir).replace(os.sep, "/"))
    return sorted(out)


def manifest(release_dir):
    return {rel: file_sha256(os.path.join(release_dir, *rel.split("/"))) for rel in walk(release_dir)}


def verify(release_dir):
    """[] if every file matches MANIFEST.json exactly, else plain problem descriptions."""
    try:
        with open(os.path.join(release_dir, MANIFEST), "rb") as f:
            want = json.loads(f.read().decode("utf-8")).get("files")
    except (OSError, ValueError, AttributeError):
        return ["MANIFEST.json is missing or unreadable"]
    if not isinstance(want, dict) or not want:
        return ["MANIFEST.json lists no files"]
    try:
        got = manifest(release_dir)
    except ReleaseRefused as ex:
        return [str(ex)]
    problems = ["changed: " + k for k in sorted(want) if k in got and got[k] != want[k]]
    problems += ["missing: " + k for k in sorted(set(want) - set(got))]
    problems += ["added: " + k for k in sorted(set(got) - set(want))]
    return problems


def release_of(code_root, allowed_base):
    """(tag, release folder) if code_root is <allowed_base>\\releases\\<tag>\\20_SRC, else raises."""
    real = os.path.normcase(os.path.realpath(code_root))
    base = os.path.normcase(os.path.realpath(os.path.join(allowed_base, "releases")))
    rel_dir = os.path.dirname(real)
    tag = os.path.basename(rel_dir)
    if os.path.basename(real) != "20_src" or os.path.normcase(os.path.dirname(rel_dir)) != base or not TAG.match(tag):
        raise ReleaseRefused("Jarvis runs only from a deployed release folder under %s\\releases (the code here is %s); "
                             "the development folder is never the runtime" % (allowed_base, os.path.realpath(code_root)))
    return tag, os.path.realpath(rel_dir)


def runtime_check(code_root, allowed_base):
    """The tag of the verified release this code is running from, or ReleaseRefused."""
    tag, rel_dir = release_of(code_root, allowed_base)
    problems = verify(rel_dir)
    if problems:
        raise ReleaseRefused("release %s does not match its manifest (%s)" % (tag, "; ".join(problems[:5])))
    return tag
