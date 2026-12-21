"""24/7 availability, ordinary-work quiet hours, explicit wake exceptions and bounded mute."""
import datetime as dt
import json
import time
import re
import functools

from . import control,home_time

class AvailabilityRefused(ValueError):pass

def _get(conn,key):
    row=conn.execute("SELECT value FROM engine_state WHERE key=?",(key,)).fetchone()
    return row[0] if row else None

def _put(conn,key,value):
    conn.execute("INSERT INTO engine_state(key,value,ts) VALUES (?,?,datetime('now')) ON CONFLICT(key) DO UPDATE SET value=excluded.value,ts=excluded.ts",(key,value))

def _cj(actor):
    if actor not in control.CJ_ACTORS:raise AvailabilityRefused("not_cj")

def atomic(fn):
    @functools.wraps(fn)
    def wrapped(conn,*args,**kwargs):
        # An outer SAVEPOINT is deferred: if this function reads first, another WAL
        # writer can commit before our first write and make the read snapshot
        # impossible to upgrade (SQLITE_BUSY_SNAPSHOT). Reserve the writer slot
        # before invoking the operation. Preserve composability when the caller
        # already owns a transaction by using a savepoint only for that nested case.
        outer=not conn.in_transaction
        name="availability_change"
        conn.execute("BEGIN IMMEDIATE" if outer else "SAVEPOINT "+name)
        try:
            out=fn(conn,*args,**kwargs)
            conn.execute("COMMIT" if outer else "RELEASE "+name)
            return out
        except BaseException:
            if outer:
                if conn.in_transaction:conn.execute("ROLLBACK")
            else:
                conn.execute("ROLLBACK TO "+name);conn.execute("RELEASE "+name)
            raise
    return wrapped

HHMM=re.compile(r"^([01][0-9]|2[0-3]):[0-5][0-9]$")

DEFAULT=dict(home_timezone='America/New_York',quiet_from='23:00',quiet_to='05:30')


def settings(conn):
    raw=_get(conn,'availability')
    return dict(DEFAULT,**(json.loads(raw) if raw else {}))


@atomic
def configure(conn,log,values,actor):
    _cj(actor)
    if not isinstance(values,dict) or set(values)!=set(DEFAULT):raise AvailabilityRefused('bad_availability')
    try:home_time.validate(values['home_timezone'])
    except ValueError:raise AvailabilityRefused('bad_availability')
    if any(not isinstance(values[k],str) or not HHMM.fullmatch(values[k]) for k in ('quiet_from','quiet_to')) or values['quiet_from']==values['quiet_to']:
        raise AvailabilityRefused('bad_availability')
    _put(conn,'availability',json.dumps(values))
    log.write('setting','jarvis',actor,code='availability')


def local(conn,epoch):return home_time.local_time(epoch,settings(conn)['home_timezone'])


def quiet(conn,epoch,spec=None):
    s=settings(conn);q=(spec or {}).get('quiet') or {'from':s['quiet_from'],'to':s['quiet_to']}
    hm=local(conn,epoch).strftime('%H:%M')
    return q['from']<=hm<q['to'] if q['from']<q['to'] else hm>=q['from'] or hm<q['to']


def critical_wake(conn,node):return _get(conn,'critical_wake:'+node)=='on'


def set_wake(conn,log,node,on,actor):
    _cj(actor)
    if not isinstance(node,str) or not 1<=len(node)<=80 or type(on)is not bool:raise AvailabilityRefused('bad_availability')
    _put(conn,'critical_wake:'+node,'on' if on else 'off')
    log.write('setting','jarvis',actor,code='critical_wake',detail='on' if on else 'off')


def mute_state(conn):
    raw=_get(conn,'notification_mute')
    return json.loads(raw) if raw else None


def muted(conn,level,epoch):
    m=mute_state(conn)
    return bool(m and (m['until'] is None or epoch<m['until']) and (level!='critical' or m['include_critical']))


def mute(conn,log,choice,include_critical,actor,clock=time.time):
    _cj(actor)
    if choice not in ('hour','morning','manual','off') or type(include_critical)is not bool:raise AvailabilityRefused('bad_availability')
    until=clock()+3600 if choice=='hour' else home_time.next_daily(settings(conn)['quiet_to'],clock(),settings(conn)['home_timezone']) if choice=='morning' else None
    value=None if choice=='off' else dict(choice=choice,until=until,include_critical=include_critical)
    _put(conn,'notification_mute',json.dumps(value))
    log.write('setting','jarvis',actor,code='notification_mute',detail=choice)
    return value
