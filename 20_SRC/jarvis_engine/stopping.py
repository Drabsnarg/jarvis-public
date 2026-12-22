"""A clean stop asked from outside the core's own process (D176).

Two engine_state keys, both harmless when stale, so nothing has to delete them:
- "core_run": JSON {"run", "pid", "started"}: which process is the core. Core.start() writes it;
- "stop_request": the id of the ONE run to stop. A later start has a new id, so an old request never stops it.

stop() only asks, and then watches the PROCESS (pid and creation time, so a reused pid is never mistaken for
Jarvis). It never ends a process, creates a file, checks the whole database or migrates it. The running core sees
the request between two ticks and shuts itself down (core.Core.run). What stop() answers, and its exit code:
- 0: it stopped; or it is not running (no database, or the recorded process is gone and nothing ticked lately);
- 1: still starting, or busy (the request stands); another core runs too; it ticked lately but its process is not on
  record (an older release, or it just crashed); or it could not be asked (locked, refused by the guard, unreadable).

Only core.py and cli.py import this module: it uses the vendored psutil, which the read-only services are not
approved for (test_runtime_registry). trusted_send reads the two keys with plain SQL instead.
"""
import datetime as dt
import json
import os
import sqlite3
import time
import uuid
from pathlib import Path

from . import actionlog, control, dataroot
from .db import DB_NAME

RUN_KEY = "core_run"
REQUEST_KEY = "stop_request"
WAIT_DEFAULT_S, WAIT_MIN_S, WAIT_MAX_S = 45, 5, 300
LOCK_WAIT_S = 10.0
POLL_S = 0.2
LOOK_AGAIN_S = 3.0  # another core shows itself at its next tick, about a second away


class CannotAsk(Exception):
    """The request could not be made; the text says why, in plain words."""


def process_started(pid):
    """The creation time of the live process `pid`, or None when there is none."""
    import psutil
    try:
        return psutil.Process(pid).create_time()
    except psutil.NoSuchProcess:
        return None


def new_run():
    """This process, as a new run."""
    pid = os.getpid()
    return {"run": uuid.uuid4().hex, "pid": pid, "started": process_started(pid)}


def write_run(conn, rec):
    control._put(conn, RUN_KEY, json.dumps(rec, sort_keys=True))


def read_run(conn):
    """The recorded run, or None when there is none or it is not readable."""
    try:
        rec = json.loads(control._get(conn, RUN_KEY) or "")
        if isinstance(rec["run"], str) and type(rec["pid"]) is int and isinstance(rec["started"], (int, float)):
            return rec
    except (ValueError, KeyError, TypeError):
        pass
    return None


def alive(rec, started_of=process_started):
    """Is the recorded process still that same process?"""
    if rec is None:
        return False
    now = started_of(rec["pid"])
    return now is not None and abs(now - rec["started"]) < 0.05


def keep_run(conn, rec):
    """Each tick: put this core's record back if another core, now gone, left its own there."""
    cur = read_run(conn)
    if cur is None or (cur["run"] != rec["run"] and not alive(cur)):
        write_run(conn, rec)


def asked(conn, rec):
    """Has somebody asked this very run to stop?"""
    return rec is not None and control._get(conn, REQUEST_KEY) == rec["run"]


def _open(home, allowed_base, resolver, timeout):
    """_open_once, with db.Store.open's retry: a side file may vanish between the guard's two looks at it."""
    for attempt in range(3):
        try:
            return _open_once(home, allowed_base, resolver, timeout)
        except dataroot.DataRootRefused as ex:
            side_file = any(DB_NAME + suffix in str(ex) for suffix in ("-wal", "-shm"))
            if attempt == 2 or ex.category not in ("redirected", "unreadable") or not side_file:
                raise
            time.sleep(0.01 * (attempt + 1))


def _open_once(home, allowed_base, resolver, timeout):
    """The existing database, or None when there is none. The guard runs as for every command; the full integrity
    check and the migrations do not: a stop must be quick and change nothing else."""
    home = dataroot.check(home, allowed_base, resolver)
    if os.path.lexists(os.path.join(home, "manager-restore.json")):
        raise CannotAsk("an interrupted restore has to be finished first")
    data = os.path.join(home, "data")
    path = os.path.join(data, DB_NAME)
    if not os.path.isfile(path):
        return None
    dataroot.check_entries(data, [DB_NAME] + [DB_NAME + s for s in dataroot.SQLITE_SIDECARS], allowed_base, resolver)
    conn = sqlite3.connect(Path(path).as_uri() + "?mode=rw", uri=True, timeout=timeout, isolation_level=None)
    try:
        # as db.Store sets them: the action log's guards depend on recursive_triggers
        for pragma in ("synchronous=FULL", "foreign_keys=ON", "recursive_triggers=ON"):
            conn.execute("PRAGMA " + pragma)
    except BaseException:
        conn.close()
        raise
    return conn


def _ask(conn, actor, started_of):
    """One transaction: refuse every held trusted-list email, and name the run to stop if it is alive.
    (record, is it alive, how many emails were refused)"""
    conn.execute("BEGIN IMMEDIATE")
    try:
        rec = read_run(conn)
        live = alive(rec, started_of)
        held = control._withdraw_held(conn, "stopped")
        if live:
            control._put(conn, REQUEST_KEY, rec["run"])
        if live or held:
            actionlog.ActionLog(conn, ()).write("stop", "jarvis", actor, code="requested",
                                                detail="" if live else "not_running", count=held)
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return rec, live, held


def stop(home, allowed_base, resolver, say, wait_s=WAIT_DEFAULT_S, actor="cj_cli", started_of=process_started,
         clock=time.monotonic, sleep=time.sleep):
    """Ask the running core to stop and wait until its process is gone: at most `wait_s`, then up to
    LOOK_AGAIN_S more for a second core.
    0: Jarvis is not running now. 1: it still runs, or it could not be asked (what was said names which)."""
    if actor not in control.CJ_ACTORS:
        raise control.ControlRefused("not_cj")
    end = clock() + wait_s

    def opened():
        return _open(home, allowed_base, resolver, max(0.1, min(LOCK_WAIT_S, end - clock())))

    try:
        conn = opened()
        if conn is None:
            say("Jarvis is not running (it has no database yet).")
            return 0
        try:
            rec, live, held = _ask(conn, actor, started_of)
            ticking, _ts, age = control.core_alive(conn)
        finally:
            conn.close()
        say("Held emails to your trusted list that were refused, so they will not be sent: %d." % held)
        if not live:
            if ticking:
                say("Jarvis could not be asked: it reported %s s ago, but the process on record is gone. It is an older "
                    "release without this command, or it just stopped by itself. Try again in a minute." % age)
                return 1
            say("Jarvis is not running. If it was started just now, ask again in a minute.")
            return 0
        while alive(rec, started_of):
            if clock() >= end:
                return _still_there(opened, rec, say)
            sleep(POLL_S)
        if _another(opened, rec, started_of, clock, sleep):
            say("One Jarvis stopped, but another one is running. Run stop again.")
            return 1
        say("Jarvis has stopped. It starts again at your next sign-in to Windows.")
        return 0
    except (CannotAsk, dataroot.DataRootRefused, sqlite3.Error, OSError) as ex:
        why = str(ex) if isinstance(ex, CannotAsk) else getattr(ex, "category", None) or type(ex).__name__
        say("Jarvis could not be asked to stop: %s." % why)
        return 1


def _another(opened, rec, started_of, clock, sleep):
    """Does a second core run on this home? It puts its own record back, and ticks, only once the first one is gone."""
    conn = opened()
    try:
        tick = control._get(conn, control.CORE_TICK_KEY)
        until = clock() + LOOK_AGAIN_S
        while True:
            other = read_run(conn)
            if other is not None and other["run"] != rec["run"] and alive(other, started_of):
                return True
            now = control._get(conn, control.CORE_TICK_KEY)
            if now is not None and now != tick:
                return True
            if clock() >= until:
                return False
            sleep(POLL_S)
    finally:
        conn.close()


def _still_there(opened, rec, say):
    conn = opened()
    try:
        _alive, ts, age = control.core_alive(conn)
    finally:
        conn.close()
    if ts is None or dt.datetime.fromisoformat(ts).timestamp() + 1 < rec["started"]:
        say("Jarvis is still starting. It will stop when it has started.")
    else:
        say("Jarvis is still busy (it last reported %s s ago). It will stop when it is done with that." % age)
    return 1
