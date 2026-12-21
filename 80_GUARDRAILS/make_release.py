"""Write one release's install scripts and recovery playbooks from the v1.1.39 set, the last one proven end to end.

  python -B 80_GUARDRAILS/make_release.py <facts.json> [--out FOLDER] [--repin]

facts.json (example: 80_GUARDRAILS/release_facts_example.json):
  tag, prev           this version and the live one it replaces
  code                the audited commit, 40 hex
  pin                 the tag commit, 40 hex; leave "" until the tag exists (the audited commit is used until then)
  prev_commit, prev_manifest   the live release's tag commit and MANIFEST.json SHA-256
  schema, prev_schema the database version after and before
  summary             one paragraph for the tag message

Every fact is checked against git where git knows it. Nothing is overwritten, except that --repin rewrites the two files
that hold the tag commit (STEP10 and the backup test). The printed REVIEW lines are prose only a person can update: read
each one. 10_DOCS/INSTALL_RUNBOOK.md is the order of work. No release gate or installer file is written."""
import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE = "1e8b8705e32b3f37734c16463a2d11b1f3ef2a21"  # the commit after v1.1.39 was ACCEPTED
OLD = dict(tag="v1.1.39", prev="v1.1.37", code="afb7c0b05d92ab5d3cf008f2b1527b4e84f95864", pin="e5c9885a147bb7f2800879c94e3e809bbd691d32",
           prev_commit="78c1806123d66feb9ae584829149f7165c533625", schema=52, prev_schema=50, pre_blob="ec8cb5b325d5e5ddc7f7a6b98744c1bd6d79e095",
           prev_manifest="07E530C5DAF08F9E25E04C9719689C9D509BEC6E0642C596B9AE07C08F90000C")
PREFLIGHT, STEP10 = "10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1139.ps1", "10_DOCS/RELEASE_v1139_STEP10.ps1"
AUTO = "10_DOCS/BACKUP_TESTRESTORE_v1139_AUTO.ps1"
FILES = [PREFLIGHT, STEP10, AUTO, "10_DOCS/BACKUP_TESTRESTORE_v1139_AUTO_SELFTEST.ps1", "10_DOCS/RECOVERY_PLAYBOOK_P10_ROLLBACK_v1139.md",
         "10_DOCS/RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1139.md"] + ["70_LOGS/v1139_%s.ps1" % s for s in
         ("tag", "identity", "prep", "backup", "apply", "step11", "acceptance")]
BLOBS = ["30_SCRIPTS/rollback-jarvis.ps1", "30_SCRIPTS/jarvis-deploy-lib.ps1", "30_SCRIPTS/jarvis_release.py", "30_SCRIPTS/manager-recovery.py",
         "10_DOCS/P03_POST_CHECKS.py", "10_DOCS/P03_RESTORED_STATE_REPORT.py", "10_DOCS/INSTALLED_STATE_CHECK_1-6.py",
         "10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1", "20_SRC/psutil/_psutil_windows.pyd"]
PROSE = re.compile(r"20\d\d-\d\d-\d\d|\bD1\d\d\b|[Mm]igration|memory fact|chat task|mail rule|morning.brief|v11\d\d\b|\bv1\.1\.\d+|\br\d+\b")


def git(*a):
    r = subprocess.run(["git", "-C", str(ROOT)] + list(a), capture_output=True)
    if r.returncode != 0:
        sys.exit("STOP: git %s: %s" % (" ".join(a), r.stderr.decode("utf-8", "replace").strip()))
    return r.stdout


def rev(x):
    return git("rev-parse", "--verify", x).decode().strip()


def short(tag):
    return tag.replace(".", "")


def check(f):
    need = {"tag", "prev", "code", "pin", "prev_commit", "prev_manifest", "schema", "prev_schema", "summary"}
    if set(f) != need:
        sys.exit("STOP: facts need exactly: " + ", ".join(sorted(need)))
    rules = dict(tag=r"v\d+\.\d+\.\d+", prev=r"v\d+\.\d+\.\d+", code=r"[0-9a-f]{40}", pin=r"([0-9a-f]{40})?", prev_commit=r"[0-9a-f]{40}",
                 prev_manifest=r"[0-9A-F]{64}", schema=r"\d+", prev_schema=r"\d+", summary=r"[^\"`$\r\n]{20,900}")
    for k, pat in rules.items():
        if not re.fullmatch(pat, str(f[k])):
            sys.exit("STOP: %s is not in the right form" % k)
    if rev(f["prev"] + "^{commit}") != f["prev_commit"]:
        sys.exit("STOP: prev_commit is not the commit that tag %s names" % f["prev"])
    if f["pin"] and rev(f["tag"] + "^{commit}") != f["pin"]:
        sys.exit("STOP: pin is not the commit that tag %s names" % f["tag"])
    rev(f["code"] + "^{commit}")


def swaps(f, pre_blob):
    """old text -> new text for every fact, applied in ONE pass so a new value is never itself rewritten."""
    pin = f["pin"] or f["code"]
    m = {OLD["tag"]: f["tag"], OLD["prev"]: f["prev"], re.escape(OLD["tag"]): re.escape(f["tag"]), short(OLD["tag"]): short(f["tag"]),
         OLD["code"]: f["code"], OLD["code"][:7]: f["code"][:7], OLD["pin"]: pin, OLD["pin"][:7]: pin[:7],
         OLD["prev_commit"]: f["prev_commit"], OLD["prev_commit"][:7]: f["prev_commit"][:7], OLD["prev_manifest"]: f["prev_manifest"],
         "ok %d" % OLD["schema"]: "ok %d" % int(f["schema"]), "ok %d" % OLD["prev_schema"]: "ok %d" % int(f["prev_schema"]),
         "%d -> %d" % (OLD["prev_schema"], OLD["schema"]): "%d -> %d" % (int(f["prev_schema"]), int(f["schema"])),
         OLD["pre_blob"]: pre_blob}
    for folder in ("20_SRC", "30_SCRIPTS"):
        m[rev(OLD["code"] + ":" + folder)] = rev(f["code"] + ":" + folder)
    for path in BLOBS:
        m[rev(OLD["code"] + ":" + path)] = rev(f["code"] + ":" + path)
    return m


def fill(text, m):
    return re.sub("|".join(re.escape(k) for k in sorted(m, key=len, reverse=True)), lambda x: m[x.group(0)], text)


def build(f):
    """{path: text}, all LF."""
    src = {p: git("show", SOURCE + ":" + p).decode("utf-8").replace("\r\n", "\n") for p in FILES}
    out, pre_blob = {}, OLD["pre_blob"]
    for p in FILES:  # PREFLIGHT is first: STEP10 and the playbooks carry its hash
        text = src[p]
        if p.endswith("v1139_tag.ps1"):
            text, n = re.subn(r'(?m)^  -m "v1\.1\.37 \(live.*?" `$', lambda _: '  -m "@@SUMMARY@@" `', text)
            if n != 1:
                sys.exit("STOP: the tag message line was not found")
        if p.endswith("v1139_step11.ps1"):  # a comment, with the manifest cut short
            text = text.replace("07E530C5...000C", "<see below>")
        text = fill(text, swaps(f, pre_blob)).replace("@@SUMMARY@@", f["summary"])
        if p == PREFLIGHT:
            b = text.encode("utf-8")
            pre_blob = hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()
        out[p.replace(short(OLD["tag"]), short(f["tag"]))] = text
    return out


def leftovers(f, out):
    """Lines that still hold a v1.1.39 fact although this release's is different: always a bug in this script."""
    old = [OLD["code"][:7], OLD["pin"][:7], OLD["prev_manifest"][:8], OLD["pre_blob"]]
    if f["prev"] != OLD["prev"]:
        old += [OLD["prev"], OLD["prev_commit"][:7]]
    if f["prev"] != OLD["tag"]:
        old += [OLD["tag"]]
    return ["%s:%d" % (p, n) for p, t in out.items() for n, ln in enumerate(t.split("\n"), 1)
            if any(o in ln for o in old if o not in (f["code"][:7], f["prev_commit"][:7], (f["pin"] or "-")[:7], f["prev_manifest"][:8]))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("facts"); ap.add_argument("--out", default=str(ROOT)); ap.add_argument("--repin", action="store_true")
    a = ap.parse_args()
    f = json.loads(pathlib.Path(a.facts).read_text(encoding="utf-8"))
    check(f)
    out, dest = build(f), pathlib.Path(a.out)
    bad = leftovers(f, out)
    if bad:
        sys.exit("STOP: old values left in " + ", ".join(bad))
    if a.repin:
        if not f["pin"]:
            sys.exit("STOP: --repin needs pin, the tag commit")
        keep = {p.replace(short(OLD["tag"]), short(f["tag"])) for p in (STEP10, AUTO)}
        out = {p: t for p, t in out.items() if p in keep}
    there = [p for p in out if (dest / p).exists()]
    if there and not a.repin:
        sys.exit("STOP: already there, nothing written: " + ", ".join(there))
    for p, t in out.items():
        (dest / p).parent.mkdir(parents=True, exist_ok=True)
        (dest / p).write_bytes(t.encode("utf-8"))
        print("wrote", p)
    if a.repin:
        return
    if f["schema"] == f["prev_schema"]:
        print("REVIEW FIRST: the database version does not change, so a rollback keeps the data. P-10 is written for the other case.")
    for p, t in out.items():
        if p.endswith(".md"):
            for n, ln in enumerate(t.split("\n"), 1):
                if PROSE.search(ln.replace(f["tag"], "").replace(f["prev"], "").replace(short(f["tag"]), "")):
                    print("REVIEW %s:%d %s" % (p, n, ln[:110].encode("ascii", "replace").decode()))


if __name__ == "__main__":
    main()
