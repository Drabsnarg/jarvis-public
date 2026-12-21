"""v1.1.20 part A1: install Jarvis's built-in SearXNG (run by 30_SCRIPTS/install-searxng.ps1).

An installer step CJ runs, never the running engine: it downloads the pinned SearXNG commit from
GitHub through Jarvis's strict TLS context, keeps only the searx/ tree, LICENSE and requirements.txt
(every archive name checked), refuses the archive unless its searx/ tree matches
searxng_builtin.TREE_PIN, writes the two Jarvis files beside it (version_frozen.py, the pwd shim) and
the shipped settings with a fresh secret key, creates a private environment with uv (uv may not
download a Python; the given interpreter is used) and installs the dependencies from
requirements-searxng-win-py312.lock with --require-hashes and wheels only. A previous install is kept
beside the new one. Finally searxng_builtin.verify() must pass.
"""
import io
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
import zipfile

from jarvis_engine.searxng_builtin import (ARCHIVE_MAX, ARCHIVE_URL, COMMIT, LICENSE, PORT, PWD_SHIM, TREE_PIN,
                                           VERSION_FROZEN, SearxngError, endpoint, folder, install_dir,
                                           lock_digest, lock_path, settings_yaml, status, tree_pin, venv_pin,
                                           verify)


def _download(url, limit=ARCHIVE_MAX):
    import urllib.request
    from jarvis_engine import outbound
    if not url.startswith("https://codeload.github.com/searxng/searxng/zip/"):
        raise SearxngError("bad_url")
    req = urllib.request.Request(url, headers={"User-Agent": "Jarvis installer (pinned SearXNG commit)"})
    # Jarvis's own strict TLS context: Windows' trusted roots, certificate and host checks on
    with urllib.request.urlopen(req, timeout=60, context=outbound.client_context()) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise SearxngError("archive_too_big")
    return data


def _extract(data, dest):
    """Only the pinned commit's searx/ tree, LICENSE and requirements.txt; every name is checked."""
    prefix = "searxng-%s/" % COMMIT
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in z.infolist():
            name = info.filename
            if not name.startswith(prefix):
                raise SearxngError("unexpected_archive")
            rel = name[len(prefix):]
            # exactly LICENSE and requirements.txt at the top; the searx/ folder by prefix
            if not rel or info.is_dir() or not (rel in ("LICENSE", "requirements.txt") or rel.startswith("searx/")):
                continue
            parts = rel.split("/")
            if any(p in ("", ".", "..") or ":" in p or "\\" in p for p in parts):
                raise SearxngError("unsafe_name", rel[:80])
            target = os.path.join(dest, *parts)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with z.open(info) as src, open(target, "xb") as out:
                shutil.copyfileobj(src, out)


def provision(home, *, download=_download, run=subprocess.run, uv=None, python=None, log=print, force=False):
    """Install the pinned SearXNG into <home>\\searxng\\<commit>. Returns the manifest. Refuses an
    archive whose searx/ tree does not match TREE_PIN, and installs dependencies only with
    --require-hashes from the shipped lock. A previous good install of the same commit is replaced
    only after the new one is complete."""
    if not force and verify(home)[0]:
        log("The built-in search is already installed and unchanged; nothing to do.")
        with open(os.path.join(install_dir(home), "manifest.json"), encoding="utf-8") as f:
            return json.load(f)
    uv = uv or shutil.which("uv")
    python = python or sys.executable
    if not uv:
        raise SearxngError("uv_missing", "install uv (https://docs.astral.sh/uv/) for this user, then run again")
    lock = lock_path()
    lock_sha = lock_digest(lock)  # verify() compares this with the lock file before every start
    os.makedirs(folder(home), exist_ok=True)
    stage = os.path.join(folder(home), "staging-" + secrets.token_hex(4))
    os.makedirs(stage)
    log("Downloading SearXNG %s ..." % COMMIT[:12])
    data = download(ARCHIVE_URL)
    _extract(data, os.path.join(stage, "src"))
    pin = tree_pin(os.path.join(stage, "src", "searx"))
    if pin != TREE_PIN:
        raise SearxngError("pin_mismatch", "the downloaded searx tree is %s, expected %s" % (pin, TREE_PIN))
    with open(os.path.join(stage, "src", "searx", "version_frozen.py"), "w", encoding="utf-8", newline="\n") as f:
        f.write(VERSION_FROZEN)
    os.makedirs(os.path.join(stage, "shim"))
    with open(os.path.join(stage, "shim", "pwd.py"), "w", encoding="utf-8", newline="\n") as f:
        f.write(PWD_SHIM)
    secret = secrets.token_hex(32)
    with open(os.path.join(stage, "settings.yml"), "w", encoding="utf-8", newline="\n") as f:
        f.write(settings_yaml(secret))
    venv = os.path.join(stage, "venv")
    log("Creating the private Python environment ...")
    flags = 0x08000000 | 0x00004000  # CREATE_NO_WINDOW, BELOW_NORMAL_PRIORITY_CLASS
    env = dict(os.environ, UV_PYTHON_DOWNLOADS="never")
    r = run([uv, "venv", "--python", python, venv], capture_output=True, env=env, creationflags=flags)
    if r.returncode != 0:
        raise SearxngError("venv_failed", (r.stderr or b"")[-300:].decode("utf-8", "replace"))
    log("Installing locked dependencies ...")
    r = run([uv, "pip", "install", "--python", os.path.join(venv, "Scripts", "python.exe"), "--require-hashes",
             "--only-binary", ":all:", "-r", lock], capture_output=True, env=env, creationflags=flags)
    if r.returncode != 0:
        raise SearxngError("install_failed", (r.stderr or b"")[-300:].decode("utf-8", "replace"))
    manifest = {"commit": COMMIT, "tree_pin": TREE_PIN, "lock_sha256": lock_sha, "venv_pin": venv_pin(venv),
                "port": PORT, "license": LICENSE, "python": python,
                "provisioned_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    with open(os.path.join(stage, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
    target = install_dir(home)
    if os.path.isdir(target):
        old = target + ".old-" + secrets.token_hex(4)
        os.replace(target, old)
        log("The previous install was kept as %s" % old)
    os.replace(stage, target)
    ok, why = verify(home)
    if not ok:
        raise SearxngError("verify_failed", why)
    log("Installed. Jarvis's searxng service starts it on %s." % endpoint())
    return manifest


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Install or check Jarvis's built-in SearXNG")
    ap.add_argument("action", choices=("provision", "status", "pin"))
    ap.add_argument("--home", required=True, help="Jarvis's data root, for example C:\\Jarvis\\home")
    ap.add_argument("--uv", default=None)
    ap.add_argument("--python", default=None)
    ap.add_argument("--force", action="store_true", help="install again even when the current install verifies")
    ns = ap.parse_args(argv)
    if ns.action == "pin":  # builder tool: the pin of an extracted archive at --home\searxng\pin-check
        data = _download(ARCHIVE_URL)
        dest = os.path.join(ns.home, "pin-check-" + secrets.token_hex(4))
        _extract(data, dest)
        print(tree_pin(os.path.join(dest, "searx")))
        return 0
    if ns.action == "status":
        print(json.dumps(status(ns.home), indent=1))
        return 0
    try:
        provision(ns.home, uv=ns.uv, python=ns.python, force=ns.force)
    except SearxngError as ex:
        print("Built-in search was not installed: %s" % ex, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
