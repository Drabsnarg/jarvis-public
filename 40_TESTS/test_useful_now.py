import datetime as dt
import sqlite3
import unittest
import threading
import http.client
import json
from engine_support import temp_home
from jarvis_engine import useful_now
from jarvis_engine import db, local_context_mcp, personal_tasks, notifications
from jarvis_engine import accounts, actionlog, availability, gmail_oauth, gmail_workflows
from jarvis_gui import runtime, server, telemetry
from test_gmail_workflows import FakeTransport, MemoryCredentials
from jarvis_engine.gmail_api_transport import SCOPE
from pathlib import Path
import tempfile


class Rules(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime(2026,11,8,12,tzinfo=dt.timezone.utc)
        self.rows=[
            {'kind':'task','item':'2','ts':'2026-11-08T11:00:00+00:00'},
            {'kind':'approval','item':'3','ts':'2026-11-08T10:00:00+00:00'},
            {'kind':'service','item':'dashboard','ts':'2026-11-07T10:00:00+00:00'},
            {'kind':'service','item':'dashboard','ts':'2026-11-08T11:00:00+00:00'},
        ]

    def test_order_dedupe_stale_and_empty(self):
        cards=useful_now.evaluate(self.rows,now=self.now)
        self.assertEqual([c['kind'] for c in cards],['service','approval','task'])
        self.assertEqual(len(set(c['key'] for c in cards)),3)
        self.assertTrue(cards[0]['stale'])
        self.assertEqual(useful_now.evaluate(self.rows,now=self.now,quiet=True),[])
        self.assertEqual(useful_now.evaluate([],now=self.now),[])

    def test_cooldown_frequency_and_model_independence(self):
        now=self.now.timestamp()
        self.assertEqual(len(useful_now.evaluate(self.rows,now=self.now,dismissed={'service:dashboard':now-60},
                                                 last_shown={'approval:3':now-30})),1)
        self.assertNotIn('model',str(useful_now.evaluate(self.rows,now=self.now)))

    def test_fixed_database_reads(self):
        db=sqlite3.connect(':memory:')
        try:
            db.executescript("""
              CREATE TABLE action_log(id INTEGER,kind TEXT,node TEXT,code TEXT,ts TEXT);
              CREATE TABLE approval_item(id INTEGER,ts TEXT,state TEXT);
              CREATE TABLE task(id INTEGER,ts TEXT,state TEXT);
              INSERT INTO action_log VALUES(1,'exit','dashboard','crash','2026-11-08T11:00:00+00:00');
              INSERT INTO approval_item VALUES(3,'2026-11-08T11:00:00+00:00','ready');
              INSERT INTO task VALUES(2,'2026-11-08T11:00:00+00:00','open');
            """)
            before=db.total_changes
            self.assertEqual(len(useful_now.evaluate(useful_now.local_evidence(db),now=self.now)),2)
            self.assertEqual(db.total_changes,before)
            db.execute("INSERT INTO action_log VALUES(2,'start','dashboard','ok','2026-11-08T11:05:00+00:00')")
            self.assertEqual(len(useful_now.evaluate(useful_now.local_evidence(db),now=self.now)),1)
        finally:db.close()

    def test_gui_route_and_script_are_local_read_only(self):
        srv=server.GuiServer(0,'C:\\fixture',runtime_view=None,key_present=lambda p:False)
        thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
        try:
            conn=http.client.HTTPConnection('127.0.0.1',srv.server_port,timeout=3)
            conn.request('GET','/api/useful-now');response=conn.getresponse()
            self.assertEqual(response.status,200)
            self.assertEqual(json.loads(response.read())['cards'],[])
            conn.request('GET','/api/situation');response=conn.getresponse()
            self.assertEqual(json.loads(response.read())['state'],'unavailable')
            conn.request('GET','/useful-now.js');response=conn.getresponse()
            self.assertEqual(response.status,200)
            self.assertIn(b'The Situation',response.read())
            conn.close()
        finally:
            srv.shutdown();srv.server_close()

    def test_useful_now_integrates_monitor_tasks_connectors_and_configured_context(self):
        class Collector:
            source="fixture"
            def __init__(self): self.memory=98;self.free=1;self.sustained=True
            def collect(self):
                return {"memory_percent":self.memory,"disk_total_bytes":100,"disk_free_bytes":self.free,
                        "disk_active_percent":None,"metric_reasons":{"disk_active_percent":"disk_activity"},
                        "disks":[{"name":"C:","total_bytes":100,"free_bytes":self.free}],"explanations":["CPU remained elevated"] if self.sustained else []}
        with temp_home() as (base,home,volumes), tempfile.TemporaryDirectory(prefix="jarvis-useful-") as folder:
            Path(folder,"notes.txt").write_text("not read",encoding="utf-8")
            view=runtime.RuntimeView(home,base,volumes);collector=Collector()
            provider=telemetry.TelemetryProvider(collector);view.telemetry_provider=provider
            with view._store().connect() as conn:
                due=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(minutes=30)).isoformat()
                task=personal_tasks.create(conn,{"title":"Finish local review","due_utc":due})
                local_context_mcp.save_settings(conn,{"allowed_folders":[folder],"sources":{"recent_files":True},"recency_days":14})
                conn.execute("INSERT INTO connected_account(id,label,client_id,permissions,revision,status,token_ref) VALUES('a','private@example.test','x','[]',1,'needs_oauth',NULL)")
            cards=view.useful_now()["cards"]
            self.assertLessEqual(len(cards),3)
            self.assertTrue(any(c["source"]=="System Monitor" and c["state"]=="critical" for c in cards))
            collector.memory=20;collector.free=50;collector.sustained=False;provider.last_attempt=None
            active=view.useful_now()["cards"]
            self.assertTrue(any(c.get("task_id")==task["id"] for c in active))
            self.assertTrue(all("private@example.test" not in json.dumps(c) for c in cards))
            with view._store().connect() as conn:
                personal_tasks.act(conn,{"action":"complete","id":task["id"]})
                conn.execute("UPDATE connected_account SET status='connected'")
            later=view.useful_now()["cards"]
            self.assertTrue(any(c["kind"]=="local_context" and c["affected_item"]=="notes.txt" for c in later))
            self.assertFalse(any(c["kind"]=="personal_task" for c in later))

    def test_situation_uses_real_tasks_notifications_waiting_and_redacted_connector_status(self):
        with temp_home() as (base,home,volumes):
            view=runtime.RuntimeView(home,base,volumes)
            try:
                with view._store().connect() as conn:
                    due=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(days=2)).isoformat()
                    task=personal_tasks.create(conn,{"title":"Situation fixture commitment","notes":"private task note fixture","due_utc":due})
                    notifications.emit(conn,priority="high",category="connector",source="gmail",source_key="fixture",
                        title="Review a Gmail connection",explanation="A real connector status needs review.")
                    conn.execute("INSERT INTO connected_account(id,label,client_id,permissions,revision,status,token_ref) VALUES(?,?,?,?,1,'needs_oauth',NULL)",
                                 ('a' * 32,'private@example.test','x',json.dumps({'read':True,'calendar':False,'send':False,'drive_backup':False})))
                result=view.situation()
                self.assertTrue(result["connected"])
                self.assertTrue(any(x.get("id")==task["id"] for x in result["tasks"]))
                self.assertEqual(result["commitments"],[])
                self.assertTrue(any(x["title"]=="Review a Gmail connection" for x in result["important_notifications"]),
                    [(x.get("title"),x.get("priority"),x.get("source"),x.get("state")) for x in result["important_notifications"]])
                self.assertIn("review",result["waiting"])
                self.assertNotIn("private@example.test",json.dumps(result))
                self.assertNotIn("private task note fixture",json.dumps(result))
                self.assertNotIn("draft_body",json.dumps(result))
                self.assertEqual(result["calendar"]["state"],"not_configured")
            finally:view.close()

    def test_daily_brief_gmail_is_bounded_account_pinned_and_read_only(self):
        with temp_home() as (base,home,volumes):
            view=runtime.RuntimeView(home,base,volumes)
            backend=MemoryCredentials();vault=gmail_oauth.GmailVault(backend)
            transports={};ids=[]
            with view._store().connect() as conn:
                for number in (1,2):
                    ident=accounts.save(conn,actionlog.ActionLog(conn,()),{"id":None,"label":"Account %d"%number,
                        "client_id":"fixture.apps.googleusercontent.com","permissions":{k:k=="read" for k in accounts.SCOPES},
                        "revision":0},"cj_gui")
                    ids.append(ident);conn.execute("UPDATE connected_account SET status='connected' WHERE id=?",(ident,))
                    transport=FakeTransport(account="user%d@example.test"%number);transports[ident]=transport
                    vault.set_client_secret(ident,"fixture-secret")
                    vault.put(ident,{"access_token":"a","refresh_token":"r","scope":SCOPE,"expires_at":9999999999})
                availability._put(conn,"gmail_account_emails",json.dumps({ident:transports[ident].account for ident in ids}))
                personal_tasks.create(conn,{"title":"Overdue review","due_utc":"2026-01-01T00:00:00Z"})
                expired=personal_tasks.create(conn,{"title":"Old completed fixture"})
                conn.execute("UPDATE personal_task SET status='completed',updated_at='2020-01-01T00:00:00Z',active_dedupe=NULL WHERE id=?",(expired["id"],))
                snoozed=personal_tasks.create(conn,{"title":"Expired snooze fixture"})
                conn.execute("UPDATE personal_task SET status='snoozed',snoozed_until='2020-01-01T00:00:00Z' WHERE id=?",(snoozed["id"],))
                old_note=notifications.emit(conn,priority="normal",category="system",source="fixture",source_key="expired",
                    title="Old notification",explanation="fixture")
                conn.execute("UPDATE notification SET created_at='2020-01-01T00:00:00Z',read_at='2020-01-01T00:00:00Z' WHERE id=?",(old_note["id"],))
                before=conn.execute("SELECT count(*) FROM automation_history").fetchone()[0]
            for index,ident in enumerate(ids):
                for n in range(8):
                    transports[ident].add("a%d-m%d"%(index,n),subject="Reply to question %d?"%n,
                        labels=("INBOX","UNREAD","IMPORTANT","CATEGORY_PERSONAL"))
            view._brief_gmail_access=gmail_workflows.GmailAccess(home,base,volumes,vault=vault,
                transport_factory=lambda aid,_cid:transports[aid])
            try:
                observer=sqlite3.connect("file:"+str(Path(home)/"data"/"jarvis.db").replace("\\","/")+"?mode=ro",uri=True)
                data_version=observer.execute("PRAGMA data_version").fetchone()[0]
                first=view.situation();second=view.situation()
                self.assertEqual(observer.execute("PRAGMA data_version").fetchone()[0],data_version,
                                 "Situation reads must not commit any database writes")
                brief=first["gmail_brief"]
                self.assertEqual(brief["state"],"connected")
                self.assertEqual((brief["account_count"],brief["omitted_accounts"]),(2,0))
                self.assertEqual(len(brief["important_unread"]),10)
                self.assertLessEqual(len(brief["needs_reply"]),10)
                self.assertEqual({m["account_id"] for m in brief["important_unread"]},set(ids))
                self.assertTrue(all(m["source"]=="Gmail" and m["fetched_at"] for m in brief["important_unread"]))
                self.assertNotIn("fixture-secret",json.dumps(first))
                self.assertNotIn("Plain text body",json.dumps(first))
                self.assertTrue(first["suggestions"])
                self.assertEqual(len(first["gmail_brief"]["important_unread"]),len(second["gmail_brief"]["important_unread"]))
                with view._store().connect() as conn:
                    self.assertEqual(conn.execute("SELECT count(*) FROM automation_history").fetchone()[0],before)
                self.assertFalse((Path(home)/"data"/"gmail").exists(),"brief reads must not create Gmail journals")
                self.assertFalse(getattr(view,"_gmail_mutations_enabled",False))
                self.assertFalse(getattr(view,"_calendar_mutations_enabled",False))
            finally:
                observer.close()
                view.close()

    def test_daily_brief_prioritizes_connected_account_after_setup_rows(self):
        with temp_home() as (base,home,volumes):
            view=runtime.RuntimeView(home,base,volumes)
            calls=[]
            class Flow:
                def important_unread(self,limit):return {"messages":[{"id":"live","subject":"Connected fact"}]}
                def needs_reply(self,limit):return {"messages":[]}
                def close(self):pass
            class Access:
                def overview(self,conn):return {"state":"connected","accounts":[
                    {"id":"a"*32,"state":"client_missing","reason":"Setup required"},
                    {"id":"b"*32,"state":"consent_required","reason":"Consent required"},
                    {"id":"c"*32,"state":"connected","reason":"Connected"}]}
                def service(self,ident,read_only=False):
                    calls.append((ident,read_only));return Flow()
            view._brief_gmail_access=Access()
            try:
                brief=view._brief_gmail("2026-11-11T12:00:00Z")
                self.assertEqual(calls,[("c"*32,True)])
                self.assertEqual(brief["important_unread"][0]["subject"],"Connected fact")
                self.assertEqual((brief["account_count"],brief["omitted_accounts"]),(3,1))
                self.assertEqual(brief["state"],"degraded")
            finally:view.close()


if __name__=='__main__':unittest.main()
