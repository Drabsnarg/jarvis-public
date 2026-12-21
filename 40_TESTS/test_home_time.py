"""Installed timezone conversion and durable policy boundaries, without network or host changes."""
import datetime as dt
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from engine_support import temp_home
from jarvis_engine import actionlog,availability,db,home_time


def epoch(text):return dt.datetime.fromisoformat(text).timestamp()


class HomeTime(unittest.TestCase):
    def test_native_home_zone_dst_and_next_morning(self):
        for utc,local in [('2026-03-08T06:59:00+00:00','01:59'),('2026-03-08T07:00:00+00:00','03:00'),
                          ('2026-11-01T05:59:00+00:00','01:59'),('2026-11-01T06:00:00+00:00','01:00')]:
            self.assertEqual(home_time.local_time(epoch(utc)).strftime('%H:%M'),local)
        value=home_time.next_daily('05:30',epoch('2026-03-08T06:59:00+00:00'))
        self.assertEqual(value,epoch('2026-03-08T09:30:00+00:00'))
        with self.assertRaises(ValueError):home_time.validate('not/a/zone')

    def test_persistent_boundaries_mute_scope_and_cj_only(self):
        with temp_home() as (base,home,vols):
            store=db.Store(home,base,vols)
            with store.connect() as conn:
                log=actionlog.ActionLog(conn,['jarvis'])
                for text,expected in [('2026-10-31T02:59:00+00:00',False),('2026-10-31T03:00:00+00:00',True),
                                      ('2026-10-31T09:29:00+00:00',True),('2026-10-31T09:30:00+00:00',False)]:
                    self.assertEqual(availability.quiet(conn,epoch(text)),expected)
                now=epoch('2026-10-31T03:00:00+00:00')
                availability.mute(conn,log,'morning',False,'cj_gui',clock=lambda:now)
                self.assertTrue(availability.muted(conn,'warn',now))
                self.assertFalse(availability.muted(conn,'critical',now))
                self.assertFalse(availability.muted(conn,'warn',epoch('2026-10-31T09:30:00+00:00')))
                self.assertFalse(availability.critical_wake(conn,'jarvis'))
                with self.assertRaises(Exception):availability.configure(conn,log,dict(availability.DEFAULT),'core')
            with store.connect() as conn:self.assertEqual(availability.mute_state(conn)['choice'],'morning')
