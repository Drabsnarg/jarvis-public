"""Calendar agenda, exact-preview safety, timezone and reversal checks using the fake provider."""
import unittest
import datetime as dt
from engine_support import temp_home
from jarvis_engine.calendar_connector import CalendarService,FakeCalendarProvider,CalendarRefused
from jarvis_engine.home_time import local_time
from jarvis_gui.runtime import RuntimeView

def event(title,start,end,**kw):
    base={"title":title,"start":start,"end":end,"timezone":"America/New_York","location":"Room 2","guests":[],"description":"Fixture only","reminders":[10],"notify_guests":False}
    base.update(kw);return base

class CalendarConnectorTests(unittest.TestCase):
    def test_agenda_timezone_conflicts_and_bounds(self):
        provider=FakeCalendarProvider([
            dict(event("First","2026-11-09T09:00:00-05:00","2026-11-09T10:00:00-05:00"),id="a"),
            dict(event("Overlap","2026-11-09T09:30:00-05:00","2026-11-09T10:30:00-05:00"),id="b")])
        view=CalendarService(provider).agenda("2026-11-09T00:00:00-05:00","2026-11-10T00:00:00-05:00","America/New_York")
        self.assertEqual(view["state"],"current");self.assertTrue(all(x["conflict"] for x in view["events"]))
        before=local_time(1772951400,"America/New_York");after=local_time(1772955000,"America/New_York")
        self.assertEqual(before.hour,1);self.assertEqual(after.hour,3)

    def test_preview_confirm_guest_notice_and_undo_are_exact(self):
        provider=FakeCalendarProvider();service=CalendarService(provider)
        proposal=service.preview("create",event("Review","2026-11-09T14:00:00-05:00","2026-11-09T14:30:00-05:00",guests=["guest@example.test"],notify_guests=True))
        self.assertEqual(proposal["account"],"Fixture calendar account");self.assertTrue(proposal["notify_guests"])
        self.assertEqual(provider.calls,[])
        result=service.confirm(proposal["id"],proposal["digest"]);self.assertEqual(result["result"]["title"],"Review")
        self.assertEqual(provider.calls,[("create",None)])
        service.undo();self.assertEqual(provider.events,[]);self.assertEqual(provider.calls[-1][0],"cancel")

    def test_preview_digest_expiry_invalid_timezone_and_notification_choice(self):
        provider=FakeCalendarProvider();service=CalendarService(provider)
        proposal=service.preview("create",event("Review","2026-11-09T14:00:00-05:00","2026-11-09T14:30:00-05:00"))
        with self.assertRaises(CalendarRefused):service.confirm(proposal["id"],"0"*64)
        bad=event("Review","2026-11-09T14:00:00-05:00","2026-11-09T14:30:00-05:00");bad["timezone"]="No/Such_Zone"
        with self.assertRaises(CalendarRefused):service.preview("create",bad)
        bad=event("Review","2026-11-09T14:00:00-05:00","2026-11-09T14:30:00-05:00");bad["notify_guests"]=None
        with self.assertRaises(CalendarRefused):service.preview("create",bad)
        self.assertEqual(provider.calls,[])

    def test_fake_provider_flows_through_runtime_and_situation(self):
        fixture=temp_home();base,home,volumes=fixture.__enter__();view=RuntimeView(home,base,volumes)
        try:
            # P13-F1 (full-codebase audit 2026-11-15): near midnight at home, now+2h falls on the next
            # date there and situation() (which queries only today) reported empty. Keep the fixture
            # inside today's date in the home zone the query uses (D176: not the PC's own zone).
            home_date=lambda when:local_time(when.timestamp()).date();now=dt.datetime.now(dt.timezone.utc)
            starts=next(now+d for d in (dt.timedelta(hours=2),dt.timedelta(minutes=5),dt.timedelta())
                        if home_date(now+d)==home_date(now))
            ends=starts+dt.timedelta(minutes=30)
            view._calendar_provider=FakeCalendarProvider([dict(event("Fixture meeting",starts.isoformat(),ends.isoformat()),id="fixture-event")])
            agenda=view.calendar_agenda((starts-dt.timedelta(hours=1)).isoformat(),(ends+dt.timedelta(hours=1)).isoformat(),"America/New_York")
            self.assertEqual(agenda["events"][0]["title"],"Fixture meeting")
            situation=view.situation();self.assertEqual(situation["calendar"]["state"],"current")
            self.assertEqual(situation["calendar"]["items"][0]["source"],"Google Calendar (fake provider)")
            notices=view.notification_feed()["items"];self.assertTrue(any(n.get("category")=="calendar" and n.get("title")=="Fixture meeting" for n in notices))
            proposal=view.calendar_action({"action":"preview","operation":"create","event":event("New fixture","2026-11-10T14:00:00-05:00","2026-11-10T14:30:00-05:00")})["proposal"]
            result=view.calendar_action({"action":"confirm","proposal_id":proposal["id"],"digest":proposal["digest"]})
            self.assertEqual(result["result"]["operation"]["result"],"applied")
            self.assertEqual(view.calendar_action({"action":"undo"})["result"]["title"],"New fixture")
        finally:view.close();fixture.__exit__(None,None,None)

if __name__=="__main__":unittest.main()
