"""The nightly encrypted backup (D30; STEP4_DESIGN section 14).

run_backup() makes ONE encrypted copy of Jarvis's database and configuration:
1. paused -> nothing (the durable pause is read again here; the scheduler also skips the job);
2. the key (Credential Manager "Jarvis/backup/key", 32 bytes as base64; keystore.BackupKey);
3. the local folder (config backup.local_dir, C:\\JarvisBackup) passes the full guard with itself
   as the allowed base, and is created folder by folder, each checked first;
4. a consistent snapshot through the SQLite backup API (integrity-checked) and the release's
   default_config.json and registry.json (no secrets live there) are zipped in the data root's
   guarded "backup-work" folder;
5. the registered, pinned PowerShell tool backup_crypto.ps1, run only through
   launcher.run_tool, encrypts the zip (AES-256-CBC + HMAC-SHA256, encrypt-then-MAC) to
   "<local>\\.partial-<name>"; the tag is checked again HERE in Python (stdlib hmac); then the
   file is renamed to "jarvis-backup-YYYYMMDD-HHMMSS.jvbk" and the plain files are deleted;
6. only the newest `keep` (14) backups stay (only names of that exact form are ever deleted);
7. offsite (config backup.offsite_dir, default None = off): the same guard with that folder as
   its own base (never the AITOOLS volume); only the ENCRYPTED file is copied, checked, renamed.
Every failure is a BackupFailed with a fixed category word; nothing secret is ever in it.
backup_job() is the registry job "backup" (daily 02:00, effects local, never while paused); it
runs the pass on the core's backup worker (its own connection), which logs the result as a
job_run row for node "backup" and raises a WARN alert "backup_failed" on failure.
"""
import base64
import binascii
import datetime as dt
import hashlib
import hmac
import json
import os
import re
import sqlite3
import zipfile
import uuid
from dataclasses import dataclass

from . import alerts, dataroot, launcher
from .keystore import KeyStoreUnavailable

MAGIC = b"JVBKUP01"
NAME = re.compile(r"^jarvis-backup-\d{8}-\d{6}\.jvbk$")
TOOL = "backup-crypto"
CRYPT_TIMEOUT_S = 600
WORK = "backup-work"
SNAP, BUNDLE = "snapshot.db", "bundle.zip"
SNAP_SET = [SNAP + s for s in ("",) + dataroot.SQLITE_SIDECARS]  # the snapshot and its -wal, -shm, -journal
WORK_FILES = SNAP_SET + [BUNDLE]
NODE = "backup"


class BackupFailed(Exception):
    """The backup run failed. `category` is a fixed word; `kept` names the finished encrypted copy
    when one was made before the failure (it is never deleted by the failure; S4B-04)."""

    def __init__(self, category, kept=None):
        super().__init__(category)
        self.category = category
        self.kept = kept


@dataclass
class Wiring:
    """What a backup needs from outside: key() -> base64 text or None; crypt(mode, src, dst, key)."""
    key: object
    crypt: object


# ---------------------------------------------------------------- the format (checked in Python)
def derive(key_b64):
    try:
        master = base64.b64decode(key_b64, validate=True)
    except (binascii.Error, ValueError, TypeError):
        raise BackupFailed("bad_key")
    if len(master) != 32:
        raise BackupFailed("bad_key")
    enc = hmac.new(master, b"jarvis-backup v1 enc", hashlib.sha256).digest()
    mac = hmac.new(master, b"jarvis-backup v1 mac", hashlib.sha256).digest()
    return enc, mac


def tag_problem(data, key_b64):
    """'' if `data` (a whole backup file) is well formed and its tag matches the key, else why not."""
    _enc, mac = derive(key_b64)
    if len(data) < 8 + 16 + 16 + 32:
        return "too_short"
    if data[:8] != MAGIC:
        return "not_a_backup"
    if (len(data) - 8 - 16 - 32) % 16:
        return "bad_length"
    if not hmac.compare_digest(hmac.new(mac, data[:-32], hashlib.sha256).digest(), data[-32:]):
        return "tag_mismatch"
    return ""


def tool_crypt(reg, run_tool=launcher.run_tool):
    """crypt(mode, src, dst, key_b64) through the fixed launcher and the pinned tool."""
    def crypt(mode, src, dst, key_b64):
        try:
            rc, last = run_tool(reg, TOOL, ["-Mode", mode, "-In", src, "-Out", dst], key_b64, timeout_s=CRYPT_TIMEOUT_S)
        except launcher.LaunchError as ex:
            raise BackupFailed("crypt_" + ex.reason)
        if rc == 3 or last.startswith("REFUSED"):
            raise BackupFailed("refused")
        if rc != 0 or not last.startswith("OK "):
            raise BackupFailed("crypt_failed")
        return last
    return crypt


# ---------------------------------------------------------------- guarded places
def guarded_folder(path, resolver):
    """`path` passes the full guard with ITSELF as the allowed base, and exists afterwards: each
    missing folder is checked again right before its own mkdir, the result once more after."""
    try:
        path = dataroot.check(path, path, resolver)
        drive, rest = os.path.splitdrive(path)
        cur = drive + "\\"
        for part in [p for p in rest.split("\\") if p]:
            cur = os.path.join(cur, part)
            if not os.path.lexists(cur):
                dataroot.check(path, path, resolver)
                try:
                    os.mkdir(cur)
                except FileExistsError:
                    pass
        return dataroot.check_entries(path, [], path, resolver)
    except dataroot.DataRootRefused as ex:
        raise BackupFailed("unsafe_destination:" + ex.category)
    except OSError:
        raise BackupFailed("destination_unwritable")


def _entries(folder, names, base, resolver, what="unsafe_destination"):
    try:
        dataroot.check_entries(folder, names, base, resolver)
    except dataroot.DataRootRefused as ex:
        raise BackupFailed(what + ":" + ex.category)


def _remove_own(folder, names, base, resolver, what="unsafe_destination"):
    """Delete files this module made (by exact name), only if each is a plain file in place."""
    for n in names:
        p = os.path.join(folder, n)
        if os.path.lexists(p):
            _entries(folder, [n], base, resolver, what)
            os.remove(p)


# ---------------------------------------------------------------- the pieces
def snapshot(conn, folder, allowed_base, resolver):
    """A consistent copy of the open database through the SQLite backup API, integrity-checked.
    Returns (path, schema version).

    Audit S4B-01: opened the way Store.open opens the engine DB, never by a raw connect. Before
    sqlite3.connect, dataroot.pin_file checks the work folder, snapshot.db AND each SQLite sidecar
    (-wal, -shm, -journal): absent or a plain regular file with one name, not a reparse point, in
    place, not on the AITOOLS volume; it then holds snapshot.db open so the connect reaches that
    same file. The held file is verified again after the connect and after the copy, and every
    sidecar SQLite made is checked again once the connection is closed."""
    try:
        pin = dataroot.pin_file(folder, SNAP, allowed_base, resolver, sidecars=dataroot.SQLITE_SIDECARS)
    except dataroot.DataRootRefused as ex:
        raise BackupFailed("unsafe_work:" + ex.category)
    try:
        dataroot.check(folder, allowed_base, resolver)  # again, right before the open
        dst = sqlite3.connect(pin.path)
        try:
            pin.verify()
            conn.backup(dst)
            pin.verify()
            if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise BackupFailed("snapshot_damaged")
            version = dst.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
        finally:
            dst.close()
        dataroot.check_entries(folder, SNAP_SET, allowed_base, resolver)
    except dataroot.DataRootRefused as ex:
        raise BackupFailed("unsafe_work:" + ex.category)
    finally:
        pin.close()
    return pin.path, version


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def make_bundle(folder, snap, version, code_root, release, when, home=None, allowed_base=None, resolver=None):
    """The zip that gets encrypted: jarvis.db, the release's config (no secrets) and BACKUP.json."""
    files = {"jarvis.db": snap}
    for name in ("default_config.json", "registry.json"):
        p = os.path.join(code_root, "jarvis_engine", name)
        if os.path.isfile(p):
            files["config/" + name] = p
    info = {"format": "jarvis-backup/1", "created": when.isoformat(timespec="seconds"), "schema": version,
            "release": release or "", "files": {k: _sha(v) for k, v in files.items()}}
    path = os.path.join(folder, BUNDLE)
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED) as z:
        for arc, src in sorted(files.items()):
            z.write(src, arc)
        if home is not None:
            from . import backup_state
            info['files'].update(backup_state.add_to_zip(z,home,allowed_base,resolver))
            info['format']='jarvis-backup/2';info['state_roots']=list(backup_state.ROOTS)
        manifest=json.dumps(info, indent=1, sort_keys=True)
        if home is not None:
            # Producer and consumer have one bounded contract. Count the DB/config too,
            # not just manager files; never advertise an encrypted but unrestorable copy.
            if sum(entry.file_size for entry in z.infolist())>backup_state.MAX_TOTAL or len(manifest.encode('utf-8'))>backup_state.MAX_MANIFEST:
                raise ValueError('Complete backup exceeds restore limits')
        z.writestr("BACKUP.json", manifest)
    return path


def retention(folder, keep, resolver):
    """Keep the newest `keep` backups; delete older ones (only exact backup names). Returns the
    names deleted."""
    names = sorted(n for n in os.listdir(folder) if NAME.match(n))
    old = names[:-keep] if len(names) > keep else []
    _remove_own(folder, old, folder, resolver)
    return old


def _place(make, folder, name, key_b64, resolver):
    """Write `name` into a guarded `folder` through a .partial file: make it, check its tag in
    Python, rename. Nothing is left behind on failure."""
    partial = ".partial-" + name
    _entries(folder, [name, partial], folder, resolver)
    if os.path.lexists(os.path.join(folder, name)) or os.path.lexists(os.path.join(folder, partial)):
        raise BackupFailed("exists")
    try:
        make(os.path.join(folder, partial))
        _entries(folder, [partial], folder, resolver)
        with open(os.path.join(folder, partial), "rb") as f:
            why = tag_problem(f.read(), key_b64)
        if why:
            raise BackupFailed("verify_" + why)
        _entries(folder, [name, partial], folder, resolver)
        os.replace(os.path.join(folder, partial), os.path.join(folder, name))
    finally:
        _remove_own(folder, [partial], folder, resolver)
    return os.path.join(folder, name)


# ---------------------------------------------------------------- one backup
def run_backup(conn, home, allowed_base, resolver, cfg, wiring, code_root, release=None, now=None, is_paused=None):
    """One encrypted backup. Returns {"file", "bytes", "schema", "offsite", "deleted"}; raises
    BackupFailed. `cfg` is config.BackupConfig; `now` a local datetime (tests)."""
    if is_paused is not None and is_paused():
        raise BackupFailed("paused")
    if wiring is None:
        raise BackupFailed("not_wired")
    try:
        key_b64 = wiring.key()
    except KeyStoreUnavailable:
        raise BackupFailed("key_unavailable")
    if not key_b64:
        raise BackupFailed("no_key")
    derive(key_b64)
    resolver = resolver or dataroot.WindowsVolumes()
    local = guarded_folder(cfg.local_dir, resolver)
    try:
        work = dataroot.ensure_dir(home, WORK, allowed_base, resolver)
    except dataroot.DataRootRefused as ex:
        raise BackupFailed("unsafe_work:" + ex.category)
    try:
        _remove_own(work, WORK_FILES, allowed_base, resolver, "unsafe_work")  # a crashed run's leftovers (S4B-01: every sidecar)
    except OSError as ex:
        raise BackupFailed("cleanup:" + type(ex).__name__)
    when = now or dt.datetime.now().astimezone()
    name = "jarvis-backup-%s.jvbk" % when.strftime("%Y%m%d-%H%M%S")
    failure, final = None, None
    try:
        snap, version = snapshot(conn, work, allowed_base, resolver)
        _entries(work, WORK_FILES, allowed_base, resolver, "unsafe_work")  # the snapshot set and the bundle, right before use
        bundle = make_bundle(work, snap, version, code_root, release, when, home, allowed_base, resolver)
        _entries(work, [BUNDLE], allowed_base, resolver, "unsafe_work")
        final = _place(lambda dst: wiring.crypt("encrypt", bundle, dst, key_b64), local, name, key_b64, resolver)
    except BackupFailed as ex:
        failure = ex.category
    except (OSError, ValueError, dataroot.DataRootRefused, sqlite3.Error, zipfile.BadZipFile) as ex:
        failure = "write_failed:" + type(ex).__name__
    finally:  # S4B-04: the plain work files go in every case; a failure to remove them is a failure too
        try:
            _remove_own(work, WORK_FILES, allowed_base, resolver, "unsafe_work")
        except BackupFailed as ex:
            failure = failure or "cleanup:" + ex.category
        except OSError as ex:
            failure = failure or "cleanup:" + type(ex).__name__
    kept = name if final else None
    if failure:
        raise BackupFailed(failure, kept)
    try:  # the copy is finished and kept from here on; anything that fails now says so (S4B-04)
        try:
            deleted = retention(local, cfg.keep, resolver)
        except BackupFailed as ex:
            raise BackupFailed("retention:" + ex.category, kept)
        except OSError as ex:
            raise BackupFailed("retention:" + type(ex).__name__, kept)
        out = {"file": name, "bytes": os.path.getsize(final), "schema": version, "offsite": "off", "deleted": deleted}
    except BackupFailed:
        raise
    except Exception as ex:
        raise BackupFailed("unexpected:" + type(ex).__name__, kept)
    if cfg.offsite_dir:
        try:
            if is_paused is not None and is_paused():
                raise BackupFailed("paused")
            off = guarded_folder(cfg.offsite_dir, resolver)

            def copy(dst):
                with open(final, "rb") as s, open(dst, "xb") as d:
                    for chunk in iter(lambda: s.read(1 << 20), b""):
                        d.write(chunk)
            _place(copy, off, name, key_b64, resolver)
            retention(off, cfg.keep, resolver)
            out["offsite"] = "copied"
        except BackupFailed as ex:
            out["offsite"] = "failed:" + ex.category
        except OSError as ex:
            out["offsite"] = "failed:write_failed:" + type(ex).__name__
        except Exception as ex:
            out["offsite"] = "failed:unexpected:" + type(ex).__name__
    return out


def verify_file(path, home, allowed_base, resolver, reg, key_reader=None, crypt=None):
    """Authenticate one encrypted copy and verify its manifest and SQLite, without restoring it."""
    resolver=resolver or dataroot.WindowsVolumes();folder=os.path.dirname(os.path.abspath(path));name=os.path.basename(path)
    if not NAME.fullmatch(name):raise BackupFailed("invalid_name")
    try:
        dataroot.check(folder,folder,resolver)
        pin=dataroot.pin_file(folder,name,folder,resolver)
    except dataroot.DataRootRefused as ex:raise BackupFailed("unsafe_source:"+ex.category)
    verify_name="verified-"+uuid.uuid4().hex+".zip"
    database_name="db-"+uuid.uuid4().hex+".sqlite"
    work_name="verify-"+uuid.uuid4().hex[:16]
    work=None
    try:
        work=dataroot.ensure_dir(home,work_name,allowed_base,resolver)
        dataroot.check_entries(work,[verify_name],allowed_base,resolver)
        if key_reader is None:
            from .keystore import BackupKey
            key_reader=BackupKey().read
        key=key_reader()
        if not key:raise BackupFailed("no_key")
        decrypt=crypt or tool_crypt(reg)
        pin.verify();decrypt("decrypt",pin.path,os.path.join(work,verify_name),key);pin.verify()
        dataroot.check_entries(work,[verify_name,database_name],allowed_base,resolver)
        from . import backup_state
        result=backup_state.inspect_bundle(os.path.join(work,verify_name),os.path.join(work,database_name))
        dataroot.check_entries(work,[database_name],allowed_base,resolver)
        os.remove(os.path.join(work,database_name))
        return result
    except BackupFailed:raise
    except (OSError,ValueError,sqlite3.Error,zipfile.BadZipFile,dataroot.DataRootRefused,KeyStoreUnavailable) as ex:
        raise BackupFailed("verify_failed:"+type(ex).__name__) from None
    finally:
        try:
            if work and os.path.lexists(os.path.join(work,verify_name)):
                dataroot.check_entries(work,[verify_name],allowed_base,resolver);os.remove(os.path.join(work,verify_name))
            if work and os.path.lexists(os.path.join(work,database_name)):
                dataroot.check_entries(work,[database_name],allowed_base,resolver);os.remove(os.path.join(work,database_name))
            if work and os.path.isdir(work):
                dataroot.check(work,allowed_base,resolver);os.rmdir(work)
        finally:pin.close()


# ---------------------------------------------------------------- the job and the record
def detail_for(failure, kept=None):
    """The failed row's detail (an action-log label, at most 80 characters): the reason, and
    ",kept=<date-time>" when a finished encrypted copy was kept."""
    suffix = ""
    if kept and NAME.match(kept):
        suffix = ",kept=" + kept[len("jarvis-backup-"):-len(".jvbk")]
    return re.sub(r"[^A-Za-z0-9_.:=-]", "_", str(failure))[:80 - len(suffix)] + suffix


def kept_file(detail):
    """The kept copy's file name from a failed row's detail, or None."""
    m = re.search(r",kept=(\d{8}-\d{6})$", detail or "")
    return "jarvis-backup-%s.jvbk" % m.group(1) if m else None


def record(conn, log, actor, result=None, failure=None, kept=None, dedupe_min=15):
    """The definitive job_run row for node "backup": "ok" (detail file=...), or "failed" with the
    reason (S4B-04: every failure, the offsite copy's too) plus one WARN alert "backup_failed"."""
    if failure is None and str(result.get("offsite", "")).startswith("failed:"):
        failure, kept = "offsite:" + result["offsite"][len("failed:"):], result["file"]
    if failure is None:
        log.write("job_run", NODE, actor, code="ok", detail="file=%s,offsite=%s" % (result["file"], result["offsite"]))
        return "ok"
    why = detail_for(failure, kept)
    log.write("job_run", NODE, actor, code="failed", detail=why)
    alerts.raise_alert(conn, log, NODE, "backup_failed", "warn", tried=why, dedupe_min=dedupe_min)
    return "failed"


def attempt(conn, log, actor, run, dedupe_min=15):
    """Run one backup (`run()` -> run_backup's result) and record its outcome, whatever happens:
    (code, result or None, failure detail or None). Any exception, expected or not, is a recorded
    failure with a WARN alert (S4B-04); recording itself failing is the only thing that raises."""
    try:
        res = run()
    except BackupFailed as ex:
        return record(conn, log, actor, failure=ex.category, kept=ex.kept, dedupe_min=dedupe_min), None, \
            detail_for(ex.category, ex.kept)
    except Exception as ex:
        why = "unexpected:" + type(ex).__name__
        return record(conn, log, actor, failure=why, dedupe_min=dedupe_min), None, why
    code = record(conn, log, actor, result=res, dedupe_min=dedupe_min)
    return code, res, None if code == "ok" else detail_for("offsite:" + res["offsite"][len("failed:"):], res["file"])


def backup_pass(core, conn, actor="scheduler"):
    from . import actionlog, control
    log = actionlog.ActionLog(conn, core.tree.nodes())
    names = [e.name for e in core.reg.jobs() if e.function == "backup"] or [NODE]
    ancestors = core.ancestors(names[0]) if names[0] in core.reg.entries else []
    return attempt(conn, log, actor, lambda: run_backup(
        conn, core.home, core.allowed_base, core.resolver, core.cfg.backup, core.backup, core.reg.code_root,
        core.release, now=dt.datetime.fromtimestamp(core.wall()).astimezone(),
        is_paused=lambda: getattr(getattr(core,'backup_worker',None),'stopping',lambda:False)() or (actor not in control.CJ_ACTORS and control.paused(conn, names[0], ancestors))), core.cfg.alerts.dedupe_min)[0]


def report_lost(core, conn, error):
    """A backup pass that died before it could write its own record (S4B-04): its failed row and
    WARN alert are written now, on `conn`, so no outcome is ever lost."""
    from . import actionlog
    return record(conn, actionlog.ActionLog(conn, core.tree.nodes()), "scheduler", failure="worker:" + error,
                  dedupe_min=core.cfg.alerts.dedupe_min)


def backup_job(core):
    """The registry job "backup" (daily 02:00). The pass runs on the backup worker and writes its
    own result row; this slot's row only says it started (or that one is still running). A pass
    that died without its record is reported here at the latest (and by the core's next tick)."""
    w = getattr(core, "backup_worker", None)
    if w is None:
        return {"code": backup_pass(core, core.conn), "detail": "inline"}
    lost = w.take_error()
    if lost:
        report_lost(core, core.conn, lost)
    if w.busy():
        return {"code": "ok", "detail": "busy"}
    if not w.submit(lambda conn: backup_pass(core, conn)):  # SP-02-R1: no pass, so its failed row is written here
        why = "submit_" + (w.refused or "refused")
        report_lost(core, core.conn, why)
        return {"code": "error", "detail": why}
    return {"code": "ok", "detail": "started"}


def last_restore(conn):
    """(ts, file name) of the newest restore noted by restore-jarvis.ps1 (S4B-06), or None. A restore
    is never a backup record: last() still answers from the backup history inside the copy."""
    row = conn.execute("SELECT ts, detail FROM action_log WHERE kind = 'run' AND node = ? AND code = 'restored' "
                       "ORDER BY id DESC LIMIT 1", (NODE,)).fetchone()
    return (row[0], row[1][len("from="):] if row[1].startswith("from=") else row[1]) if row else None


def last(conn):
    """(ts, detail) of the newest good backup and (ts, code, detail) of the newest attempt."""
    good = conn.execute("SELECT ts, detail FROM action_log WHERE kind = 'job_run' AND node = ? AND code = 'ok' AND "
                        "detail LIKE 'file=%' ORDER BY id DESC LIMIT 1", (NODE,)).fetchone()
    att = conn.execute("SELECT ts, code, detail FROM action_log WHERE kind = 'job_run' AND node = ? AND "
                       "(detail LIKE 'file=%' OR code IN ('failed', 'partial')) ORDER BY id DESC LIMIT 1", (NODE,)).fetchone()
    return good, att
