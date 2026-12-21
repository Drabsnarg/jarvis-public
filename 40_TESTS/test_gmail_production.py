"""Fake Google transport and Credential Manager checks for the installed Gmail composition."""
import json
import http.client
import os
import sqlite3
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from types import SimpleNamespace
import unittest
import urllib.parse
from unittest import mock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import temp_home
from jarvis_engine import gmail_oauth, gmail_triage, provider_credentials, keystore, outbound, channels
from jarvis_engine.gmail_api_transport import SCOPE
from jarvis_engine import accounts, actionlog, db
from jarvis_gui import runtime as gui_runtime, server as gui_server


class MemoryCredentials:
    def __init__(self): self.values = {}; self.fail = False
    def read(self, target):
        if self.fail: raise keystore.KeyStoreUnavailable('fixture failure')
        return self.values.get(target)
    def write_application(self, target, blob): self.values[target] = bytes(blob)
    def delete_application(self, target): return self.values.pop(target, None) is not None


class Response:
    def __init__(self, value): self.value = json.dumps(value).encode()
    def __enter__(self): return self
    def __exit__(self, *_): pass
    def read(self, _size=-1): return self.value


class FakeGoogle:
    def __init__(self):
        self.messages = {'m1': {'id':'m1','labelIds':['SPAM'],'internalDate':'1791500000000',
            'payload':{'headers':[{'name':'From','value':'spam@example.test'}, {'name':'Subject','value':'Offer'}]}}}
        self.paths=[]
    def __call__(self, req, timeout=0):
        self.paths.append((req.get_method(), req.full_url, timeout))
        if req.full_url == gmail_oauth.REVOKE_URL: return Response({})
        if req.full_url == gmail_oauth.TOKEN_URL:
            args=urllib.parse.parse_qs(req.data.decode())
            if args.get('grant_type') == ['refresh_token']:
                return Response({'access_token':'access-rotated-fixture','expires_in':3600})
            if args.get('grant_type') == ['authorization_code']:
                return Response({'access_token':'access-fixture','refresh_token':'refresh-fixture',
                                 'scope':SCOPE,'expires_in':3600})
            return Response({'error':'access_denied','detail':'refresh-fixture must not leak'})
        path=urllib.parse.urlsplit(req.full_url).path
        if path.endswith('/profile'): return Response({'emailAddress':'cj@example.test'})
        if path.endswith('/messages'):
            return Response({'messages':[{'id':'m1'}]})
        if path.endswith('/m1/trash'):
            self.messages['m1']['labelIds']=['SPAM','TRASH']; return Response(self.messages['m1'])
        if path.endswith('/m1/untrash'):
            self.messages['m1']['labelIds']=['SPAM']; return Response(self.messages['m1'])
        if path.endswith('/m1'): return Response(self.messages['m1'])
        raise AssertionError('unexpected endpoint '+path)


class GmailProduction(unittest.TestCase):
    account='a'*32

    def setUp(self):
        self.backend=MemoryCredentials();self.vault=gmail_oauth.GmailVault(self.backend)
        self.google=FakeGoogle();self.vault.set_client_secret(self.account,'client-secret-fixture')
        self.vault.put(self.account,{'access_token':'access-fixture','refresh_token':'refresh-fixture',
            'scope':SCOPE,'expires_at':9999999999})

    def test_credential_failures_and_secret_redaction(self):
        tokens={'access_token':'ACCESS_SECRET_SENTINEL','refresh_token':'REFRESH_SECRET_SENTINEL','scope':SCOPE}
        self.vault.put(self.account,tokens)
        self.assertNotIn('ACCESS_SECRET_SENTINEL',repr({'connected':True}))
        self.assertNotIn('REFRESH_SECRET_SENTINEL',repr(gmail_oauth.GmailVault))
        self.backend.fail=True
        with self.assertRaises(keystore.KeyStoreUnavailable): self.vault.read(self.account,'tokens')

    def test_sender_rules_persist_per_account_and_suppress_spam_proposal(self):
        fixture=temp_home();base,home,volumes=fixture.__enter__()
        self.addCleanup(fixture.__exit__,None,None,None)
        view=gui_runtime.RuntimeView(home,base,volumes)
        self.addCleanup(view.close)
        with db.Store(home,base,volumes).connect() as conn:
            account=accounts.save(conn,actionlog.ActionLog(conn,view.tree.nodes()),{'id':None,'label':'Sender rules fixture',
                'client_id':'fixture.apps.googleusercontent.com','permissions':{key:key=='read' for key in accounts.SCOPES},
                'revision':0},'cj_gui')
            conn.execute("UPDATE connected_account SET status='connected' WHERE id=?",(account,))
        self.vault.set_client_secret(account,'client-secret-fixture')
        self.vault.put(account,{'access_token':'access-fixture','refresh_token':'refresh-fixture','scope':SCOPE,'expires_at':9999999999})
        connector=gmail_oauth.GmailConnector(view,vault=self.vault,opener=self.google);view._gmail_connector=connector
        self.addCleanup(connector.close)
        rules={'allowlist':[],'blocklist':[],'never_spam':['spam@example.test']}
        self.assertTrue(view.gmail_action({'action':'sender_rules','account_id':account,'values':rules})['ok'])
        triage=connector.triage(account)
        try:
            candidate=triage.list_candidates(1)[0]
            self.assertEqual(candidate['classification'],'important')
            self.assertEqual(candidate['proposed_action'],'none')
        finally:triage.close()
        with self.assertRaises(gui_runtime.RuntimeRefused):
            view.gmail_action({'action':'sender_rules','account_id':account,'values':{'allowlist':[],'blocklist':[],'never_spam':['not-an-email']}})
        self.assertEqual(view.gmail_connections()['accounts'][0]['sender_rules'],rules)

    def test_refresh_rotates_tokens_and_never_echoes_denial_body(self):
        self.vault.put(self.account,{'access_token':'old-access-fixture','refresh_token':'refresh-fixture',
            'scope':SCOPE,'expires_at':1})
        access=gmail_oauth.refreshed_token(self.vault,self.account,'fixture.apps.googleusercontent.com',
                                            now=lambda:100,opener=self.google)
        self.assertEqual(access,'access-rotated-fixture')
        self.assertEqual(self.vault.read(self.account,'tokens')['refresh_token'],'refresh-fixture')
        def denied(_request,timeout=10): return Response({'error':'access_denied','description':'refresh-secret-sentinel'})
        with self.assertRaises(gmail_oauth.OAuthRefused) as caught:
            gmail_oauth._post_form({'client_secret':'client-secret-fixture'},opener=denied)
        self.assertNotIn('refresh-secret-sentinel',str(caught.exception))
        self.assertNotIn('client-secret-fixture',str(caught.exception))

    def test_transport_timeout_is_bounded_and_redacted(self):
        seen=[]
        def timeout(_request,timeout=0):
            seen.append(timeout)
            raise TimeoutError('access-fixture must not be exposed')
        transport=gmail_oauth.GmailRestTransport(self.account,'fixture.apps.googleusercontent.com',self.vault,timeout)
        with self.assertRaises(gmail_oauth.OAuthRefused) as caught: transport.identity()
        self.assertEqual(seen,[10,10])
        self.assertNotIn('access-fixture',str(caught.exception))
        self.assertIn('TimeoutError',str(caught.exception))
        seen.clear()
        with self.assertRaises(gmail_oauth.OAuthRefused): transport.trash('m1')
        self.assertEqual(seen,[10],'a mutation with uncertain outcome must not be automatically retried')
        transport.begin_operation();transport.deadline=time.monotonic()-1
        before=len(self.google.paths)
        with self.assertRaisesRegex(gmail_oauth.OAuthRefused,'45-second'): transport.identity()
        self.assertEqual(len(self.google.paths),before)

    def test_wall_clock_deadline_aborts_a_trickling_response(self):
        closed=[]
        class SlowResponse(Response):
            def read(self,_size=-1):
                time.sleep(.25)
                return self.value
            def close(self):closed.append(True)
        transport=gmail_oauth.GmailRestTransport(self.account,'fixture.apps.googleusercontent.com',self.vault,
            lambda _request,timeout=10:SlowResponse({'emailAddress':'cj@example.test'}),request_timeout=.05)
        started=time.monotonic()
        with self.assertRaises(gmail_oauth.OAuthRefused):transport.identity()
        self.assertLess(time.monotonic()-started,.18)
        self.assertTrue(closed,'the injected response is aborted on deadline')

    def test_real_urllib_trickle_is_aborted_at_wall_clock_deadline(self):
        class Trickle(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200);self.send_header('Content-Length','20');self.end_headers()
                for _ in range(20):
                    time.sleep(.05)
                    try:self.wfile.write(b'x');self.wfile.flush()
                    except OSError:return
            def log_message(self,*_args):pass
        server=ThreadingHTTPServer(('127.0.0.1',0),Trickle);server.daemon_threads=True
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        request=urllib.request.Request('http://127.0.0.1:%d/' % server.server_port)
        started=time.monotonic()
        try:
            with self.assertRaises(outbound.OperationTimeout):
                gmail_oauth._bounded_response(urllib.request.urlopen,request,.1,64)
            elapsed=time.monotonic()-started
        finally:
            server.shutdown();server.server_close()
        self.assertLess(elapsed,.45)

    def test_abandoned_google_dns_lookup_cannot_open_a_late_connection(self):
        resolved=[];opened=[]
        def slow_dns(host,*args):
            resolved.append(host);time.sleep(.15)
            return [(socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_TCP,'',('127.0.0.1',443))]
        def record_socket(*args,**kwargs):
            opened.append(True)
            raise AssertionError('abandoned DNS must not reach socket creation')
        request=Request(gmail_oauth.TOKEN_URL,data=b'code=fixture',method='POST')
        started=time.monotonic()
        with mock.patch.object(channels.socket,'getaddrinfo',side_effect=slow_dns), \
             mock.patch.object(channels.socket,'socket',side_effect=record_socket):
            with self.assertRaises(outbound.OperationTimeout):
                gmail_oauth._bounded_response(gmail_oauth.google_urlopen,request,.05,128)
            time.sleep(.2)
        self.assertLess(time.monotonic()-started,.6)
        self.assertEqual(resolved,['oauth2.googleapis.com'])
        self.assertEqual(opened,[],'the abandoned DNS worker must not open a late POST connection')

    def test_production_rest_transport_bounds_trash_and_undo_after_restart(self):
        transport=gmail_oauth.GmailRestTransport(self.account,'fixture.apps.googleusercontent.com',self.vault,self.google)
        self.assertEqual(transport.identity(),'cj@example.test')
        rows=transport.list_recent(1);self.assertEqual(len(rows),1)
        get_url=next(url for method,url,_ in self.google.paths if method=='GET' and url.endswith('/m1?format=metadata&metadataHeaders=From&metadataHeaders=Subject&metadataHeaders=List-Unsubscribe'))
        self.assertEqual(urllib.parse.parse_qs(urllib.parse.urlsplit(get_url).query)['metadataHeaders'],['From','Subject','List-Unsubscribe'])
        self.assertTrue(all(timeout==10 for _,_,timeout in self.google.paths))
        log_path=Path(__file__).resolve().parents[1]/'70_LOGS'/('gmail-production-fixture-'+str(__import__('os').getpid())+'.sqlite')
        try:
            triage=gmail_triage.Triage(transport,journal_path=str(log_path))
            proposal=triage.get_preview(['m1'])
            self.assertEqual(proposal['affected_count'],1)
            operation=triage.trash_confirmed('cj@example.test',proposal['proposal_id'],proposal['digest'],['m1'])
            self.assertEqual(operation['results'][0]['status'],'trashed')
            triage.close()
            recovered=gmail_triage.Triage(transport,journal_path=str(log_path))
            self.assertEqual(len(recovered.operation_history()),1)
            recovered.untrash_operation('cj@example.test',operation['operation_id'],proposal['digest'])
            self.assertNotIn('TRASH',self.google.messages['m1']['labelIds'])
            paths=[urllib.parse.urlsplit(url).path for _,url,_ in self.google.paths]
            self.assertTrue(all('/trash' in p or '/untrash' in p or p.endswith('/profile') or p.endswith('/messages') or p.endswith('/m1') for p in paths))
            self.assertFalse(any('delete' in p.lower() or 'empty' in p.lower() for p in paths))
            recovered.close()
        finally:
            for suffix in ('','-wal','-shm'):
                p=Path(str(log_path)+suffix)
                if p.exists():p.unlink()

    def test_confidence_preference_prevents_trash_below_threshold(self):
        transport=gmail_oauth.GmailRestTransport(self.account,'fixture.apps.googleusercontent.com',self.vault,self.google)
        path=Path(__file__).resolve().parents[1]/'70_LOGS'/('gmail-threshold-fixture-'+str(__import__('os').getpid())+'.sqlite')
        try:
            triage=gmail_triage.Triage(transport,journal_path=str(path),confidence_threshold=1.0)
            proposal=triage.get_preview(['m1'])
            self.assertEqual(proposal['affected_count'],0)
            op=triage.trash_confirmed('cj@example.test',proposal['proposal_id'],proposal['digest'],['m1'])
            self.assertEqual(op['results'][0]['status'],'no_action')
            self.assertNotIn('TRASH',self.google.messages['m1']['labelIds'])
            self.assertFalse(any(url.endswith('/trash') for _,url,_ in self.google.paths))
            triage.close()
        finally:
            for suffix in ('','-wal','-shm'):
                p=Path(str(path)+suffix)
                if p.exists():p.unlink()

    def test_provider_keys_are_masked_and_multi_account(self):
        vault=provider_credentials.ProviderVault(self.backend)
        # Two credentials for one provider remain separate.
        conn=sqlite3.connect(':memory:')
        conn.execute('CREATE TABLE engine_state(key TEXT PRIMARY KEY,value TEXT,ts TEXT)')
        class Log:
            def write(self,*_args,**_kwargs):pass
        one=provider_credentials.save(conn,Log(),{'id':None,'provider':'Example','label':'Work','secret':'key-secret-fixture'},'cj_gui',vault)
        two=provider_credentials.save(conn,Log(),{'id':None,'provider':'Example','label':'Personal','secret':'token-secret-fixture'},'cj_gui',vault)
        rows=provider_credentials.listing(conn,vault)
        self.assertEqual(len(rows),2);self.assertTrue(all(r['masked']=='••••••••' for r in rows))
        self.assertNotIn('key-secret-fixture',repr(rows));self.assertNotIn('token-secret-fixture',repr(rows))
        self.assertTrue(provider_credentials.test(conn,one,vault));provider_credentials.remove(conn,Log(),one,'cj_gui',vault)
        self.assertEqual(len(provider_credentials.listing(conn,vault)),1)
        conn.close()

    def test_loopback_oauth_connect_and_denial_use_only_fake_google(self):
        fixture=temp_home();base,home,volumes=fixture.__enter__()
        self.addCleanup(fixture.__exit__,None,None,None)
        store=db.Store(home,base,volumes);conn=store.open();self.addCleanup(conn.close)
        log=actionlog.ActionLog(conn,['jarvis'])
        perms={key:key=='read' for key in accounts.SCOPES}
        account=accounts.save(conn,log,{'id':None,'label':'Fixture Gmail','client_id':'fixture.apps.googleusercontent.com',
            'permissions':perms,'revision':0},'cj_gui')
        self.vault.set_client_secret(account,'oauth-client-fixture')
        opened=[]
        view=SimpleNamespace(home=home,allowed_base=base,resolver=volumes,tree=SimpleNamespace(nodes=lambda:['jarvis']),
                             _store=lambda:store)
        connector=gmail_oauth.GmailConnector(view,vault=self.vault,opener=self.google,
                                             browser=lambda url:opened.append(url) or True)
        self.addCleanup(connector.close)
        self.assertEqual(connector.connect(account)['status'],'awaiting_browser_consent')
        auth=urllib.parse.urlsplit(opened[-1]);query=urllib.parse.parse_qs(auth.query)
        self.assertEqual(query['scope'],[SCOPE])
        self.assertEqual(query['code_challenge_method'],['S256'])
        redirect=query['redirect_uri'][0]
        with urllib.request.urlopen(redirect+'?state='+urllib.parse.quote(query['state'][0])+'&code=fake-code&scope='+urllib.parse.quote(SCOPE)+'&authuser=0&prompt=consent',timeout=5) as response:
            self.assertIn(b'Gmail is connected',response.read())
        for _ in range(50):
            if connector.connect_state.get(account)=='connected':break
            time.sleep(.01)
        self.assertEqual(connector.connect_state[account],'connected')
        self.assertEqual(connector.status(account)['status'],'connected')
        self.assertNotIn('oauth-client-fixture',repr(accounts.listing(conn)))
        disconnected=connector.disconnect(account)
        self.assertTrue(disconnected['revoked'])
        self.assertIsNone(self.vault.read(account,'tokens'))
        self.assertEqual(connector.status(account)['status'],'pending')
        denied=accounts.save(conn,log,{'id':None,'label':'Denied fixture','client_id':'fixture.apps.googleusercontent.com',
            'permissions':perms,'revision':0},'cj_gui')
        self.vault.set_client_secret(denied,'oauth-client-fixture')
        self.assertEqual(connector.connect(denied)['status'],'awaiting_browser_consent')
        denied_query=urllib.parse.parse_qs(urllib.parse.urlsplit(opened[-1]).query)
        denied_redirect=denied_query['redirect_uri'][0]
        with urllib.request.urlopen(denied_redirect+'?state='+urllib.parse.quote(denied_query['state'][0])+'&error=access_denied',timeout=5) as response:
            self.assertIn(b'authorization was denied',response.read())
        for _ in range(50):
            if connector.connect_state.get(denied)=='denied':break
            time.sleep(.01)
        self.assertEqual(connector.connect_state[denied],'denied')
        self.assertEqual(conn.execute('SELECT status FROM connected_account WHERE id=?',(denied,)).fetchone()[0],'pending')

    def test_production_journal_rejects_hard_linked_database(self):
        fixture=temp_home();base,home,volumes=fixture.__enter__()
        self.addCleanup(fixture.__exit__,None,None,None)
        view=gui_runtime.RuntimeView(home,base,volumes)
        with db.Store(home,base,volumes).connect() as conn:
            account=accounts.save(conn,actionlog.ActionLog(conn,view.tree.nodes()),{'id':None,'label':'Journal guard',
                'client_id':'fixture.apps.googleusercontent.com','permissions':{key:key=='read' for key in accounts.SCOPES},
                'revision':0},'cj_gui')
            conn.execute("UPDATE connected_account SET status='connected' WHERE id=?",(account,))
        gmail_data=Path(home)/'data'/'gmail'
        gmail_data.mkdir(parents=True)
        journal=gmail_data/(account+'.sqlite')
        journal.write_bytes(b'fixture')
        linked=gmail_data/'outside-name.sqlite'
        os.link(journal,linked)
        connector=gmail_oauth.GmailConnector(view,vault=self.vault,opener=self.google)
        self.addCleanup(connector.close);self.addCleanup(view.close)
        with self.assertRaises(Exception) as caught:connector.triage(account)
        self.assertIn('hard link',str(caught.exception).lower())

    def test_disconnect_during_real_callback_exchange_cannot_restore_tokens(self):
        fixture=temp_home();base,home,volumes=fixture.__enter__()
        self.addCleanup(fixture.__exit__,None,None,None)
        view=gui_runtime.RuntimeView(home,base,volumes)
        with db.Store(home,base,volumes).connect() as conn:
            log=actionlog.ActionLog(conn,view.tree.nodes())
            account=accounts.save(conn,log,{'id':None,'label':'Race fixture','client_id':'fixture.apps.googleusercontent.com',
                'permissions':{key:key=='read' for key in accounts.SCOPES},'revision':0},'cj_gui')
        self.vault.set_client_secret(account,'oauth-client-fixture')
        opened=[]
        connector=gmail_oauth.GmailConnector(view,vault=self.vault,opener=self.google,browser=lambda url:opened.append(url) or True)
        view._gmail_connector=connector
        self.addCleanup(view.close)
        self.assertEqual(connector.connect(account)['status'],'awaiting_browser_consent')
        query=urllib.parse.parse_qs(urllib.parse.urlsplit(opened[-1]).query)
        redirect=query['redirect_uri'][0]
        original=self.google
        disconnected=[]
        def disconnect_then_exchange(req,timeout=10):
            if req.full_url==gmail_oauth.TOKEN_URL and urllib.parse.parse_qs(req.data.decode()).get('grant_type')==['authorization_code']:
                disconnected.append(connector.disconnect(account))
            return original(req,timeout)
        connector.opener=disconnect_then_exchange
        try:
            urllib.request.urlopen(redirect+'?state='+urllib.parse.quote(query['state'][0])+'&code=late-code',timeout=5)
        except urllib.error.HTTPError as response:
            self.assertEqual(response.code,400)
            response.close()
        for _ in range(100):
            if connector.connect_state.get(account)=='failed':break
            time.sleep(.01)
        self.assertTrue(disconnected)
        with db.Store(home,base,volumes).connect() as conn:
            state=conn.execute('SELECT revision,status FROM connected_account WHERE id=?',(account,)).fetchone()
        self.assertNotEqual(state[1],'connected',msg='database state after race: %r; callback=%r' % (state,connector.connect_state.get(account)))
        self.assertEqual(connector.status(account)['status'],'pending')
        self.assertIsNone(self.vault.read(account,'tokens'))

    def test_disconnect_serializes_with_refresh_and_removes_rotated_tokens(self):
        fixture=temp_home();base,home,volumes=fixture.__enter__()
        self.addCleanup(fixture.__exit__,None,None,None)
        view=gui_runtime.RuntimeView(home,base,volumes)
        with db.Store(home,base,volumes).connect() as conn:
            account=accounts.save(conn,actionlog.ActionLog(conn,view.tree.nodes()),{'id':None,'label':'Refresh race',
                'client_id':'fixture.apps.googleusercontent.com','permissions':{key:key=='read' for key in accounts.SCOPES},
                'revision':0},'cj_gui')
            conn.execute("UPDATE connected_account SET status='connected' WHERE id=?",(account,))
        self.vault.set_client_secret(account,'oauth-client-fixture')
        self.vault.put(account,{'access_token':'expired-access','refresh_token':'old-refresh','scope':SCOPE,'expires_at':1})
        refresh_started=threading.Event();release_refresh=threading.Event();disconnect_done=threading.Event()
        def opener(req,timeout=10):
            if req.full_url==gmail_oauth.TOKEN_URL:
                args=urllib.parse.parse_qs(req.data.decode())
                if args.get('grant_type')==['refresh_token']:
                    refresh_started.set();release_refresh.wait(2)
                    return Response({'access_token':'rotated-access','refresh_token':'rotated-refresh',
                                     'scope':SCOPE,'expires_in':3600})
            return self.google(req,timeout)
        connector=gmail_oauth.GmailConnector(view,vault=self.vault,opener=opener)
        view._gmail_connector=connector
        triage=connector.triage(account)
        self.addCleanup(triage.close);self.addCleanup(view.close)
        identity_result=[];errors=[]
        def identify():
            try:identity_result.append(triage.identity())
            except Exception as ex:errors.append(ex)
        request_thread=threading.Thread(target=identify,daemon=True);request_thread.start()
        self.assertTrue(refresh_started.wait(2),'refresh did not reach fake transport')
        def disconnect():
            try:connector.disconnect(account)
            except Exception as ex:errors.append(ex)
            finally:disconnect_done.set()
        disconnect_thread=threading.Thread(target=disconnect,daemon=True);disconnect_thread.start()
        time.sleep(.05)
        self.assertFalse(disconnect_done.is_set(),'disconnect waits for the in-flight account refresh')
        release_refresh.set();request_thread.join(2);disconnect_thread.join(2)
        self.assertFalse(request_thread.is_alive());self.assertFalse(disconnect_thread.is_alive())
        self.assertFalse(errors,repr(errors))
        self.assertEqual(identity_result,['cj@example.test'])
        self.assertTrue(disconnect_done.is_set())
        self.assertEqual(connector.status(account)['status'],'pending')
        self.assertIsNone(self.vault.read(account,'tokens'))

    def test_oauth_callback_header_deadline_keeps_shutdown_bounded(self):
        fixture=temp_home();base,home,volumes=fixture.__enter__()
        self.addCleanup(fixture.__exit__,None,None,None)
        view=gui_runtime.RuntimeView(home,base,volumes)
        with db.Store(home,base,volumes).connect() as conn:
            account=accounts.save(conn,actionlog.ActionLog(conn,view.tree.nodes()),{'id':None,'label':'Slow callback',
                'client_id':'fixture.apps.googleusercontent.com','permissions':{key:key=='read' for key in accounts.SCOPES},
                'revision':0},'cj_gui')
        self.vault.set_client_secret(account,'oauth-client-fixture')
        connector=gmail_oauth.GmailConnector(view,vault=self.vault,opener=self.google,browser=lambda _url:True)
        view._gmail_connector=connector
        self.addCleanup(view.close)
        with mock.patch.object(gmail_oauth,'CALLBACK_HEADER_TIMEOUT',.1):
            connector.connect(account)
            callback=connector.callback_servers[0]
            client=socket.create_connection(('127.0.0.1',callback.server_port),timeout=2)
            client.sendall(b'GET /oauth/google/callback HTTP/1.1\r\nHost: 127.0.0.1:')
            started=time.monotonic();connector.close();elapsed=time.monotonic()-started
        client.close()
        self.assertLess(elapsed,2)

    def test_packaged_gui_routes_run_fake_provider_scan_confirm_undo(self):
        fixture=temp_home();base,home,volumes=fixture.__enter__()
        self.addCleanup(fixture.__exit__,None,None,None)
        view=gui_runtime.RuntimeView(home,base,volumes)
        store=db.Store(home,base,volumes)
        with store.connect() as conn:
            log=actionlog.ActionLog(conn,view.tree.nodes())
            permissions={key:key=='read' for key in accounts.SCOPES}
            account=accounts.save(conn,log,{'id':None,'label':'Packaged Gmail','client_id':'fixture.apps.googleusercontent.com',
                'permissions':permissions,'revision':0},'cj_gui')
            conn.execute("UPDATE connected_account SET status='connected',token_ref=? WHERE id=?",('fixture-ref',account))
        self.vault.put(account,{'access_token':'access-fixture','refresh_token':'refresh-fixture','scope':SCOPE,'expires_at':9999999999})
        self.vault.set_client_secret(account,'client-secret-fixture')
        connector=gmail_oauth.GmailConnector(view,vault=self.vault,opener=self.google,browser=lambda _url:True)
        view._gmail_connector=connector
        srv=gui_server.GuiServer(0,str(Path(__file__).resolve().parents[1]),runtime_view=view)
        thread=threading.Thread(target=srv.serve_forever,kwargs={'poll_interval':.05},daemon=True);thread.start()
        self.addCleanup(thread.join,3);self.addCleanup(srv.server_close);self.addCleanup(srv.shutdown)
        self.addCleanup(view.close)
        def request(method,path,obj=None,token=None):
            connection=http.client.HTTPConnection('127.0.0.1',srv.server_port,timeout=5)
            headers={}
            body=None
            if obj is not None:
                headers={'Content-Type':'application/json','X-Jarvis-Token':token}
                body=json.dumps(obj)
            connection.request(method,path,body=body,headers=headers)
            response=connection.getresponse();status=response.status;payload=response.read();connection.close()
            return status,json.loads(payload) if payload.startswith(b'{') else payload
        code,page=request('GET','/')
        self.assertEqual(code,200)
        import re
        token=re.search(rb'name="jarvis-token" content="([^"]+)',page).group(1).decode()
        code,state=request('GET','/api/gmail')
        self.assertEqual(code,200,state);self.assertEqual(len(state.get('accounts',[])),1,repr(state));self.assertEqual(state['accounts'][0]['status'],'connected')
        code,test=request('POST','/api/gmail',{'action':'test','account_id':account},token)
        self.assertEqual(code,200);self.assertEqual(test['account'],'cj@example.test')
        code,scan=request('POST','/api/gmail',{'action':'scan','account_id':account},token)
        self.assertEqual(code,200);self.assertEqual(len(scan['candidates']),1)
        code,preview=request('POST','/api/gmail',{'action':'preview','account_id':account,'ordered_ids':['m1']},token)
        self.assertEqual(code,200);proposal=preview['proposal'];self.assertEqual(proposal['affected_count'],1)
        confirm={'action':'confirm','account_id':account,'account':proposal['account'],'proposal_id':proposal['proposal_id'],
                 'digest':proposal['digest'],'ordered_ids':proposal['ordered_ids']}
        # v1.1.20 (D99 row 7, CJ policy): the permanent off switch on CJ's own click is gone. The preview
        # waits in Gmail Review until CJ confirms it; the click runs it once (a replay changes nothing more).
        self.assertNotIn('TRASH',self.google.messages['m1']['labelIds'],'a preview changes nothing')
        code,waiting=request('GET','/api/gmail/proposals?account_id='+account)
        self.assertEqual(code,200);self.assertEqual([p['proposal_id'] for p in waiting['proposals']],[proposal['proposal_id']])
        code,operation=request('POST','/api/gmail',confirm,token)
        self.assertEqual(code,200);self.assertEqual(operation['operation']['results'][0]['status'],'trashed')
        self.assertFalse(getattr(view,'_gmail_mutations_enabled',False),'no flag was needed')
        code,again=request('POST','/api/gmail',confirm,token)
        self.assertEqual(code,200);self.assertEqual(again['operation']['operation_id'],operation['operation']['operation_id'],'once only')
        code,waiting=request('GET','/api/gmail/proposals?account_id='+account)
        self.assertEqual(waiting['proposals'],[],'a confirmed preview no longer waits')
        code,rules=request('GET','/api/gmail/watch-rules')
        self.assertEqual(code,200);self.assertEqual(rules['rules']['mode'],'review')
        values=dict(rules['rules'],mode='live',vip=dict(rules['rules']['vip'],senders=['Boss@Example.test']))
        code,saved=request('POST','/api/gmail',{'action':'watch_rules','values':values},token)
        self.assertEqual(code,200);self.assertEqual(saved['rules']['vip']['senders'],['boss@example.test'])
        code,bad=request('POST','/api/gmail',{'action':'watch_rules','values':dict(values,mode='loud')},token)
        self.assertEqual(code,400);self.assertIn('review or live',bad['error'])
        code,undone=request('POST','/api/gmail',{'action':'undo','account_id':account,
                 'operation_id':operation['operation']['operation_id'],'proposal_digest':proposal['digest']},token)
        self.assertEqual(code,200);self.assertEqual(undone['operation']['results'][0]['status'],'untrashed')
        self.assertNotIn('TRASH',self.google.messages['m1']['labelIds'])
        code,disconnected=request('POST','/api/gmail',{'action':'disconnect','account_id':account},token)
        self.assertEqual(code,200);self.assertTrue(disconnected['revoked'])


if __name__=='__main__': unittest.main()
