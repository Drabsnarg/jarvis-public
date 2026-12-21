import unittest
from engine_support import temp_home
from jarvis_engine import drive_connector,universal_search
from jarvis_gui.runtime import RuntimeView
from jarvis_engine.calendar_connector import FakeCalendarProvider
import datetime as dt

class DriveConnectorTests(unittest.TestCase):
    def setUp(self):self.fx=temp_home();self.base,self.home,self.volumes=self.fx.__enter__();self.view=RuntimeView(self.home,self.base,self.volumes)
    def tearDown(self):self.view.close();self.fx.__exit__(None,None,None)
    def test_default_is_consent_required_and_never_calls_provider(self):
        self.assertEqual(self.view.drive_view()["state"],"consent_required")
        with self.assertRaises(Exception):self.view.drive_folders("account")
    def test_fake_selected_folder_search_is_bounded_and_read_only(self):
        provider=drive_connector.FakeDriveProvider();self.view._drive_provider=provider;self.view._drive_service=None
        folders=self.view.drive_folders("fixture-account");self.assertEqual(folders["folders"][0]["id"],"fixture-folder")
        with self.assertRaises(drive_connector.DriveRefused):provider.search("fixture-account",[],"notes",10)
        self.view.drive_select({"action":"select","account_id":"fixture-account","folder_ids":["fixture-folder"]})
        with self.view._store().connect() as c:universal_search.save_settings(c,{"enabled":{"drive":True}})
        results=self.view.universal_search("Project notes")["results"]
        self.assertEqual(results[0]["source"],"drive");self.assertEqual(results[0]["original"],"https://drive.google.test/file/fixture-file")
        self.assertEqual([x[0] for x in provider.calls],["folders","folders","search"])
        with self.assertRaises(Exception):self.view.drive_select({"action":"select","account_id":"fixture-account","folder_ids":["other-folder"]})

    def test_calendar_search_uses_only_injected_fake_agenda(self):
        start=dt.datetime.now(dt.timezone.utc)+dt.timedelta(days=1);end=start+dt.timedelta(minutes=30)
        event={"title":"Fixture Standup","start":start.isoformat(),"end":end.isoformat(),"timezone":"America/New_York","location":"Fixture Room","guests":[],"description":"Fixture only","reminders":[10],"notify_guests":False}
        self.view._calendar_provider=FakeCalendarProvider([dict(event,id="fixture-calendar-item")]);self.view._calendar_service=None
        with self.view._store().connect() as c:universal_search.save_settings(c,{"enabled":{"calendar":True}})
        result=self.view.universal_search("Fixture Standup")
        self.assertEqual(result["results"][0]["source"],"calendar");self.assertEqual(result["sources"]["calendar"],"current")

if __name__=="__main__":unittest.main()
