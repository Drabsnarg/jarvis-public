"""What every service shares (STEP3_DESIGN sections 3, 4, 7).

- Arguments: the registry's own arguments plus the four the launcher always adds: --name,
  --home, --allowed-base and --fs-write (the node's EFFECTIVE folders, comma-separated, "-" = none).
- Stop: closing the service's stdin is the graceful stop; `ctx.stop` is set on EOF.
- Writes: only through ctx.write_json(folder, name, obj), and only into a folder named in
  --fs-write, created and checked by the Step 2 data-root guard (never T:, never outside the data
  root). Asking for any other folder is refused and logged as a policy_denial.
- Action-log rows: ctx.log(kind, code=..., ...), as actor "service", on the guarded DB.
- exit(code) ends the process with os._exit: the stdin reader thread may still be blocked, and a
  normal interpreter shutdown with it can crash on Windows.
"""
import argparse
import json
import os
import re
import sys
import threading

from jarvis_engine import actionlog, dataroot, db

LAUNCHER_ARGS = ("--name", "--home", "--allowed-base", "--fs-write")


class Refused(Exception):
    pass


def parser(description):
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument("--name", required=True)
    ap.add_argument("--home", required=True)
    ap.add_argument("--allowed-base", required=True)
    ap.add_argument("--fs-write", required=True)
    return ap


class Context:
    def __init__(self, ns, resolver=None, watch_stdin=True):
        self.name = ns.name
        self.resolver = resolver
        self.allowed_base = ns.allowed_base
        self.home = dataroot.check(ns.home, ns.allowed_base, resolver)  # refuses before anything is made
        self.fs_write = frozenset(x for x in ns.fs_write.split(",") if x and x != "-")
        self.store = db.Store(self.home, self.allowed_base, resolver)
        self.stop = threading.Event()
        if watch_stdin:
            threading.Thread(target=self._watch_stdin, daemon=True).start()

    def _watch_stdin(self):
        try:
            while sys.stdin.buffer.read(4096):
                pass
        except (OSError, ValueError, AttributeError):
            pass
        self.stop.set()

    def log(self, kind, **fields):
        with self.store.connect() as conn:
            return actionlog.ActionLog(conn, [self.name]).write(kind, self.name, "service", **fields)

    def folder(self, sub):
        if sub not in self.fs_write:
            plain = isinstance(sub, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,32}", sub)
            self.log("policy_denial", code="widen_fs_write", detail="folder=" + (sub if plain else "invalid"))
            raise Refused("folder %r is not one this service may write" % sub)
        return dataroot.ensure_dir(self.home, sub, self.allowed_base, self.resolver)

    def write_json(self, sub, name, obj):
        """Replace <data root>\\<sub>\\<name> atomically with `obj` as JSON. Returns the path."""
        folder = self.folder(sub)
        tmp = name + ".tmp"
        dataroot.check_entries(folder, [name, tmp], self.allowed_base, self.resolver)
        path, tmp_path = os.path.join(folder, name), os.path.join(folder, tmp)
        if os.path.lexists(tmp_path):
            os.remove(tmp_path)  # a plain leftover file (checked above), from an interrupted run
        data = json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True).encode("utf-8")
        with open(tmp_path, "xb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
        return path


def exit(code):
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)
