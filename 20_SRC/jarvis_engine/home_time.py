"""Home-time conversion using stdlib zoneinfo or Windows' installed timezone rules.

Python on Windows need not have the optional tzdata package. The native fallback is read-only:
enumerate installed timezone rules, convert timestamps; never change the host timezone.
"""
import calendar
import ctypes
import datetime as dt
import functools
import os
from ctypes import wintypes
from zoneinfo import ZoneInfo,ZoneInfoNotFoundError

ALIASES={'America/New_York':'Eastern Standard Time','America/Chicago':'Central Standard Time',
         'America/Denver':'Mountain Standard Time','America/Los_Angeles':'Pacific Standard Time',
         'America/Phoenix':'US Mountain Standard Time','Pacific/Honolulu':'Hawaiian Standard Time',
         'America/Anchorage':'Alaskan Standard Time','UTC':'UTC'}


@functools.lru_cache(maxsize=32)
def zone_info(zone):
    try:return ZoneInfo(zone)
    except ZoneInfoNotFoundError:return None


class SYSTEMTIME(ctypes.Structure):
    _fields_=[(k,wintypes.WORD) for k in ('year','month','weekday','day','hour','minute','second','millisecond')]


class DYNAMIC_TZI(ctypes.Structure):
    _fields_=[('Bias',wintypes.LONG),('StandardName',wintypes.WCHAR*32),('StandardDate',SYSTEMTIME),
              ('StandardBias',wintypes.LONG),('DaylightName',wintypes.WCHAR*32),('DaylightDate',SYSTEMTIME),
              ('DaylightBias',wintypes.LONG),('TimeZoneKeyName',wintypes.WCHAR*128),('DynamicDaylightTimeDisabled',wintypes.BOOLEAN)]


@functools.lru_cache(maxsize=32)
def native(zone):
    if os.name!='nt':raise ValueError('Timezone data unavailable')
    key=ALIASES.get(zone,zone)
    kernel=ctypes.WinDLL('advapi32',use_last_error=True)
    kernel.EnumDynamicTimeZoneInformation.argtypes=[wintypes.DWORD,ctypes.POINTER(DYNAMIC_TZI)]
    kernel.EnumDynamicTimeZoneInformation.restype=wintypes.DWORD
    for i in range(1024):
        info=DYNAMIC_TZI();result=kernel.EnumDynamicTimeZoneInformation(i,ctypes.byref(info))
        if result==259:break
        if result!=0:raise ValueError('Timezone enumeration failed')
        if info.TimeZoneKeyName.casefold()==key.casefold():return info
    raise ValueError('Unknown home timezone')


def validate(zone):
    if not isinstance(zone,str) or not 1<=len(zone)<=128:raise ValueError('Unknown home timezone')
    if zone=='system':return zone
    if zone_info(zone) is None:native(zone)
    return zone


def _system(value):
    return SYSTEMTIME(value.year,value.month,(value.weekday()+1)%7,value.day,value.hour,value.minute,value.second,value.microsecond//1000)


def _convert(info,value,reverse=False):
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    fn=kernel.TzSpecificLocalTimeToSystemTimeEx if reverse else kernel.SystemTimeToTzSpecificLocalTimeEx
    fn.argtypes=[ctypes.POINTER(DYNAMIC_TZI),ctypes.POINTER(SYSTEMTIME),ctypes.POINTER(SYSTEMTIME)]
    fn.restype=wintypes.BOOL
    source=_system(value);target=SYSTEMTIME()
    if not fn(ctypes.byref(info),ctypes.byref(source),ctypes.byref(target)):
        raise ValueError('Home-time conversion failed')
    return dt.datetime(target.year,target.month,target.day,target.hour,target.minute,target.second,target.millisecond*1000)


def local_time(epoch,zone='America/New_York'):
    if zone=='system':return dt.datetime.fromtimestamp(epoch).astimezone()
    info=zone_info(zone)
    if info is not None:return dt.datetime.fromtimestamp(epoch,info)
    else:
        utc=dt.datetime.fromtimestamp(epoch,dt.timezone.utc).replace(tzinfo=None)
        local=_convert(native(zone),utc)
        return local.replace(tzinfo=dt.timezone(local-utc,zone))


def local_epoch(value,zone='America/New_York'):
    value=value.replace(tzinfo=None)
    if zone=='system':return value.timestamp()
    info=zone_info(zone)
    if info is not None:return value.replace(tzinfo=info).timestamp()
    else:
        utc=_convert(native(zone),value,reverse=True)
        return calendar.timegm(utc.timetuple())+utc.microsecond/1e6


def next_daily(hhmm,epoch,zone='America/New_York'):
    hour,minute=map(int,hhmm.split(':'));base=local_time(epoch,zone)
    for day in range(3):
        date=base.date()+dt.timedelta(days=day)
        candidate=dt.datetime.combine(date,dt.time(hour,minute))
        result=local_epoch(candidate,zone)
        if result>epoch:return result
    raise ValueError('No next daily slot')
