"""Private GUI behind a fake HTTPS proxy: real loopback routes, no Tailscale or certificates."""
import http.client
import json
import threading
import unittest
from urllib.parse import urlencode
from engine_support import temp_home
from jarvis_engine import actionlog,action_approvals as aa,db
from jarvis_gui import private_access as access,runtime

PASSWORD='disposable passphrase only'
ORIGIN='https://fixture.tail123.ts.net'


class PrivateAccess(unittest.TestCase):
    def setUp(self):
        f=temp_home();self.base,self.home,self.vols=f.__enter__();self.addCleanup(f.__exit__,None,None,None)
        self.store=db.Store(self.home,self.base,self.vols);self.conn=self.store.open();self.addCleanup(self.conn.close)
        self.log=actionlog.ActionLog(self.conn,['jarvis']);self.revision=0
        self.cfg=dict(enabled=True,origin=ORIGIN,port=8766,password=PASSWORD,revision=0)
        access.configure(self.conn,self.log,self.cfg,'cj_gui')
        self.srv=access.PrivateGuiServer(0,self.base,self.store,integration_preview=True,label_reader=lambda p:'AITOOLS',runtime_view=runtime.RuntimeView(self.home,self.base,self.vols),key_present=lambda p:False)
        threading.Thread(target=self.srv.serve_forever,kwargs={'poll_interval':.01},daemon=True).start()
        self.addCleanup(self.srv.server_close);self.addCleanup(self.srv.shutdown)
        self.cookie=None;self.now=100.;self.srv.sessions.clock=lambda:self.now

    def request(self,path='/',method='GET',body=None,cookie=True,origin=None,token=True,headers=None):
        conn=http.client.HTTPConnection('127.0.0.1',self.srv.server_port,timeout=5)
        configured_origin=self.cfg['origin']
        h={'Host':configured_origin[8:],'X-Forwarded-Proto':'https'}
        if cookie and self.cookie:h['Cookie']=self.cookie
        if method=='POST':h['Origin']=origin or configured_origin;h['Content-Type']='application/json'
        if token:h['X-Jarvis-Token']=self.srv.token
        if headers:h.update(headers)
        if body is not None and not isinstance(body,str):body=json.dumps(body)
        try:
            conn.request(method,path,body,h);r=conn.getresponse();return r.status,dict(r.getheaders()),r.read()
        finally:conn.close()

    def login(self,password=PASSWORD):
        status,headers,body=self.request('/login','POST',urlencode({'password':password}),headers={'Content-Type':'application/x-www-form-urlencoded'})
        if status==303:self.cookie=headers['Set-Cookie'].split(';')[0]
        return status,headers,body

    def test_all_data_requires_auth_membership_headers_do_not_sign_in(self):
        self.assertEqual(self.srv.server_address[0],'127.0.0.1')
        self.assertEqual(self.request()[0],303)
        for path in ('/api/runtime','/api/projects/dispatch','/agent-console.js','/healthz','/api/agents/list'):
            self.assertEqual(self.request(path,headers={'Tailscale-User-Login':'cj@example.invalid'})[0],401)
        self.assertEqual(self.request('/login',headers={'X-Forwarded-Proto':'http'})[0],403)
        self.assertEqual(self.request('/login',headers={'Host':'wrong.ts.net'})[0],403)
        self.assertEqual(self.request('/login',headers={'Tailscale-Funnel-Request':'?1'})[0],403)
        self.assertEqual(self.request('/login')[1]['Referrer-Policy'],'same-origin')
        self.assertEqual(self.request('/login','POST','password=unused',origin='null')[0],403)
        status,h,body=self.login();self.assertEqual(status,303)
        for attr in ('Secure','HttpOnly','SameSite=Strict','Path=/'):self.assertIn(attr,h['Set-Cookie'])
        status,h,body=self.request();self.assertEqual(status,200);self.assertIn(self.srv.token.encode(),body)
        self.assertEqual(h['Cache-Control'],'no-store')
        self.assertEqual(self.request('/api/agents/list')[0],200)

    def test_every_asset_and_read_family_requires_authentication(self):
        paths=set(access.server.STATIC_ROUTES)|{'/private-session.js','/api/system-monitor',
            '/api/approvals','/api/skills','/api/memory','/api/chat','/api/private-access',
            '/api/voice','/api/connections','/api/pilot','/api/availability','/api/projects/dispatch',
            '/api/workers/detail?node=site-finder','/api/agents/export?name=fixture',
            '/api/agents/detail?name=fixture','/api/agents/list','/api/sphere/layout',
            '/api/brain/status','/api/calls','/api/doctor','/api/runtime','/api/runtime/events',
            '/api/workspaces','/api/file','/api/approvals/sample','/api/approvals/shot','/healthz'}
        for path in paths-{'/'}:
            with self.subTest(path=path):self.assertEqual(self.request(path)[0],401)
        for path in set(access.server.POST_ROUTES)|{'/logout','/logout-all'}:
            with self.subTest(path=path):self.assertEqual(self.request(path,'POST',{})[0],401)

    def test_remote_approval_remains_local_only(self):
        row=aa.request(self.conn,self.log,'project_dispatch',dict(project_id='DEMO',project=self.base,engine='codex',executable='fixture only',max_seconds=30,limits='Approval only; no real CLI or account in this fixture.',prompt='Draft a fixture summary.'),'cj_gui')
        self.login()
        action=dict(action='decide',id=row['id'],sha256=row['sha256'],decision='approve')
        self.assertEqual(self.request('/api/projects/dispatch','POST',action,origin='https://other.example')[0],403)
        self.assertEqual(self.request('/api/projects/dispatch','POST',action,token=False)[0],403)
        self.assertEqual(aa.get(self.conn,row['id'])['state'],'pending')
        self.assertEqual(self.request('/api/projects/dispatch','POST',action)[0],403)
        self.assertEqual(aa.get(self.conn,row['id'])['state'],'pending')
        self.assertEqual(self.request('/api/open-terminal','POST',{})[0],403)
        self.assertEqual(self.request('/api/open-terminal?ignored=1','POST',{})[0],403)

    def test_session_expiry_logout_password_change_disable_and_restart(self):
        self.login();self.now+=access.SESSION_SECONDS  # v1.1.41: 12 hours
        self.assertEqual(self.request('/api/runtime')[0],401)
        self.login();self.assertEqual(self.request('/logout','POST',{})[0],303)
        self.assertEqual(self.request('/api/runtime')[0],401)
        self.login()
        cfg=dict(self.cfg,password='',revision=1)
        access.configure(self.conn,self.log,cfg,'cj_gui')
        self.assertEqual(self.request('/api/runtime')[0],401)
        self.login();self.srv.sessions=access.Sessions()
        self.assertEqual(self.request('/api/runtime')[0],401)
        access.configure(self.conn,self.log,dict(cfg,enabled=False,revision=2),'cj_gui')
        self.assertEqual(self.request('/api/runtime')[0],403)

    def test_failed_password_rate_limit_and_no_plaintext_or_hash_in_view(self):
        for _ in range(5):self.assertEqual(self.login('wrong disposable passphrase')[0],403)
        self.assertEqual(self.login()[0],429)
        self.now+=60;self.assertEqual(self.login()[0],303)
        raw=self.conn.execute('SELECT value FROM engine_state WHERE key=?',(access.KEY,)).fetchone()[0]
        self.assertNotIn(PASSWORD,raw);self.assertNotIn('password_hash',access.view(self.conn))
        self.assertNotIn(access.settings(self.conn)['password_hash'],json.dumps(access.view(self.conn)))
        with self.assertRaises(ValueError):access.configure(self.conn,self.log,dict(self.cfg,revision=0),'cj_gui')
        with self.assertRaises(access.availability.AvailabilityRefused):access.configure(self.conn,self.log,dict(self.cfg,revision=1),'service')

    def test_factory_is_off_by_default_and_never_changes_proxy_settings(self):
        access.configure(self.conn,self.log,dict(self.cfg,enabled=False,password='',revision=1),'cj_gui')
        self.assertIsNone(access.configured_server(self.base,runtime.RuntimeView(self.home,self.base,self.vols)))
        for bad in ('http://fixture.tail123.ts.net','https://fixture.tail123.ts.net/path','https://user@fixture.tail123.ts.net','https://public.example','https://fixture.tail123.ts.net:443','https://fixture..tail123.ts.net','https://fixture.tail123.ts.net:bad','https://fixture.tail123.ts.net:09443'):
            with self.assertRaises(ValueError):access.origin(bad)

    def test_explicit_https_port_is_exact_for_host_origin_and_sessions(self):
        target='https://jarvis-host.example.ts.net:9443'
        self.assertEqual(access.origin(target),target)
        access.configure(self.conn,self.log,dict(self.cfg,origin=target,revision=1,password=''),'cj_gui')
        self.cfg=dict(self.cfg,origin=target,revision=1,password='')
        self.assertEqual(self.request('/login')[0],200)
        self.assertEqual(self.request('/login',headers={'Host':'jarvis-host.example.ts.net'})[0],403)
        self.assertEqual(self.request('/login',method='POST',body=urlencode({'password':PASSWORD}),origin='https://jarvis-host.example.ts.net')[0],403)
        self.assertEqual(self.login()[0],303)
        self.assertEqual(self.request('/api/runtime')[0],200)
        self.assertEqual(self.request('/api/runtime',headers={'Host':'jarvis-host.example.ts.net:9444'})[0],403)

    def test_origin_rejects_noncanonical_urls(self):
        for suffix in (':0',':65536',':-1',':', '?', '#', ':9443?', ':9443#'):
            with self.subTest(suffix=suffix),self.assertRaises(ValueError):access.origin(ORIGIN+suffix)
        for value in (' '+ORIGIN, ORIGIN+'\n', ORIGIN.replace('fixture','fix\nture')):
            with self.subTest(value=value),self.assertRaises(ValueError):access.origin(value)

    def test_production_startup_never_calls_private_factory_even_if_stored_enabled(self):
        from types import SimpleNamespace
        from unittest import mock
        from jarvis_services import dashboard
        ctx=SimpleNamespace(home=self.home,allowed_base=self.base,resolver=self.vols,
                            log=mock.Mock(),stop=threading.Event())
        with mock.patch.object(access,'configured_server',side_effect=AssertionError('Private startup attempted')) as factory, \
             mock.patch('jarvis_engine.release_policy.PRIVATE_ACCESS', False), \
             mock.patch.object(dashboard,'beat_loop'):
            self.assertEqual(dashboard.serve(ctx,0,self.base,.1),0)
            factory.assert_not_called()


    def test_revocation_while_body_is_pending_prevents_chat(self):
        from unittest import mock
        self.login()
        raw=json.dumps(dict(action='send',text='Disposable message')).encode()
        entered=threading.Event();original=access.PrivateHandler.authorized
        def observed(handler):
            result=original(handler)
            if result:entered.set()
            return result
        conn=http.client.HTTPConnection('127.0.0.1',self.srv.server_port,timeout=5)
        with mock.patch.object(access.PrivateHandler,'authorized',observed):
            try:
                conn.putrequest('POST','/api/chat',skip_host=True)
                for key,value in {'Host':ORIGIN[8:],'Origin':ORIGIN,'X-Forwarded-Proto':'https','Cookie':self.cookie,'X-Jarvis-Token':self.srv.token,'Content-Type':'application/json','Content-Length':str(len(raw))}.items():conn.putheader(key,value)
                conn.endheaders();self.assertTrue(entered.wait(3))
                access.configure(self.conn,self.log,dict(self.cfg,password='',revision=1),'cj_gui')
                conn.send(raw);response=conn.getresponse();self.assertEqual(response.status,403);response.read()
            finally:conn.close()
        self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM chat_message').fetchone()[0],0)


    def test_large_import_is_refused_before_read_and_never_persists(self):
        import base64
        self.login();content=b'A disposable factual note. '*4000
        raw=json.dumps(dict(action='import',name='fixture.txt',source='Disposable fixture',base64=base64.b64encode(content).decode())).encode()
        self.assertGreater(len(raw),64*1024)
        conn=http.client.HTTPConnection('127.0.0.1',self.srv.server_port,timeout=5)
        try:
            conn.putrequest('POST','/api/memory/write',skip_host=True)
            for key,value in {'Host':ORIGIN[8:],'Origin':ORIGIN,'X-Forwarded-Proto':'https','Cookie':self.cookie,'X-Jarvis-Token':self.srv.token,'Content-Type':'application/json','Content-Length':str(len(raw))}.items():conn.putheader(key,value)
            conn.endheaders()
            response=conn.getresponse();self.assertEqual(response.status,403);response.read()
        finally:conn.close()
        self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM memory_original').fetchone()[0],0)
        self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM memory').fetchone()[0],0)

    def test_remote_authority_is_explicit_for_every_post_route(self):
        self.login()
        # v1.1.41 (D168): without the password, every route either is free, asks for the password, or stays at the PC
        from jarvis_gui import phone_policy as pp
        for path in access.server.POST_ROUTES:
            if path in access.REMOTE_POSTS:continue
            with self.subTest(path=path):
                status,_h,raw=self.request(path+'?ignored=1','POST',{'action':'x'})
                self.assertEqual(status,403)
                self.assertEqual(json.loads(raw).get('step_up_required',False),path not in pp.PC_ONLY_ROUTES and path!='/api/gmail')
        for action in ('confirm','clear'):
            status,_h,raw=self.request('/api/chat','POST',{'action':action,'id':1})
            self.assertEqual((status,json.loads(raw).get('step_up_required')),(403,True))
        self.assertEqual(self.request('/api/chat','POST',{'action':'send','text':'Fixture chat message'})[0],200)
        self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM chat_message').fetchone()[0],1)

    def test_monitor_get_without_origin_and_with_exact_present_origin(self):
        self.login()
        self.assertEqual(self.request('/api/system-monitor')[0],200)
        self.assertEqual(self.request('/api/system-monitor',headers={'Origin':ORIGIN})[0],200)
        self.assertEqual(self.request('/api/system-monitor',headers={'Origin':'https://evil.invalid'})[0],403)
        self.assertEqual(self.request('/api/system-monitor',token=False)[0],403)
        data=json.loads(self.request('/api/system-monitor')[2])
        self.assertEqual(data['source'],'unavailable')

    def test_all_static_routes_navigation_and_disabled_integrations(self):
        self.srv.integration_preview=False
        self.login()
        for path in access.server.STATIC_ROUTES:
            with self.subTest(path=path):self.assertEqual(self.request(path)[0],200)
        for path in ('/api/runtime','/api/agents/list','/api/chat','/api/workspaces','/api/brain/status'):
            with self.subTest(path=path):self.assertEqual(self.request(path)[0],200)
        from jarvis_engine import release_policy
        for path in release_policy.DEFERRED_ROUTES:
            self.assertTrue(json.loads(self.request(path)[2])['release_disabled'])
            self.assertEqual(self.request(path,'POST',{})[0],403)
        page=self.request()[2]
        self.assertIn(b'/private-session.js',page)
        self.assertIn(b'Sign out',self.request('/private-session.js')[2])

    def raw_request(self,method,path,headers,body=b''):
        c=http.client.HTTPConnection('127.0.0.1',self.srv.server_port,timeout=5)
        try:
            c.putrequest(method,path,skip_host=True)
            for key,value in headers:c.putheader(key,value)
            c.endheaders(body)
            r=c.getresponse();return r.status,r.read()
        finally:c.close()

    def test_duplicate_framing_and_security_headers_refused(self):
        self.login()
        base=[('Host',ORIGIN[8:]),('X-Forwarded-Proto','https'),('Origin',ORIGIN),
              ('Cookie',self.cookie),('X-Jarvis-Token',self.srv.token),
              ('Content-Length','2'),('Content-Type','application/json')]
        for key,value in base:
            with self.subTest(header=key):
                self.assertEqual(self.raw_request('POST','/api/chat',base+[(key,value)],b'{}')[0],400)
        self.assertEqual(self.raw_request('POST','/api/chat',base+[('Transfer-Encoding','chunked')],b'{}')[0],400)
        for length in ('-1','+2','2,2','999999999'):
            h=[(k,v) for k,v in base if k!='Content-Length']+[('Content-Length',length)]
            self.assertEqual(self.raw_request('POST','/api/chat',h)[0],400)

    def test_bad_methods_paths_proxy_and_post_tokens(self):
        self.login()
        for method in ('PUT','DELETE','PATCH','OPTIONS','TRACE','CONNECT'):
            with self.subTest(method=method):
                self.assertIn(self.request('/api/chat',method)[0],(404,501))
        for path in ('https://fixture.tail123.ts.net/api/runtime','/api\\runtime','/api/runtime#bad'):
            self.assertEqual(self.request(path)[0],400)
        self.assertEqual(self.request('/api/runtime',headers={'X-Forwarded-Host':'evil.invalid'})[0],403)
        self.assertEqual(self.request('/api/chat','POST',{'action':'send','text':'Fixture'},token=False)[0],403)
        self.assertEqual(self.raw_request('POST','/api/chat',[
            ('Host',ORIGIN[8:]),('X-Forwarded-Proto','https'),('Cookie',self.cookie),
            ('X-Jarvis-Token',self.srv.token),('Content-Length','2')],b'{}')[0],403)
        self.assertEqual(self.request('/api/chat','POST','x'*8193)[0],400)

    def test_direct_headers_never_authenticate_but_do_not_prove_proxy(self):
        # Explicitly records the activation blocker: loopback headers are forgeable.
        self.assertEqual(self.request('/api/runtime',headers={'X-Forwarded-For':'100.64.0.1'})[0],401)
        self.assertEqual(self.login()[0],303)
        self.assertEqual(self.request('/api/runtime')[0],200)
        self.assertEqual(self.request('/api/local','POST',{'on':True})[0],403)

    def test_session_cap_fixation_cleanup_and_timing_safe_passwords(self):
        from concurrent.futures import ThreadPoolExecutor
        cfg=access.settings(self.conn)
        with ThreadPoolExecutor(max_workers=4) as pool:
            tokens=list(pool.map(lambda _:self.srv.sessions.login(PASSWORD,cfg)[0],range(4)))
        self.assertEqual(len(set(tokens)),4)
        self.assertEqual(len(self.srv.sessions.tokens),4)
        for token in tokens:self.assertTrue(self.srv.sessions.authorized(token,cfg))
        fifth,code=self.srv.sessions.login(PASSWORD,cfg)
        self.assertEqual(code,200);self.assertEqual(len(self.srv.sessions.tokens),4)
        self.assertFalse(self.srv.sessions.authorized('A'*43,cfg))
        self.now+=access.SESSION_SECONDS
        self.assertFalse(self.srv.sessions.authorized(fifth,cfg))
        self.assertEqual(self.srv.sessions.tokens,{})
        self.assertFalse(access.password_matches(PASSWORD,'invalid.hash'))
        self.assertFalse(access.password_matches('short',cfg['password_hash']))

    def test_permitted_routes_do_not_connect_outward_or_spawn(self):
        import socket
        from unittest import mock
        original=socket.socket.connect
        def loopback(sock,address):
            if address[0]!='127.0.0.1':raise AssertionError('Outbound connection attempted')
            return original(sock,address)
        self.login()
        with mock.patch.object(socket.socket,'connect',loopback), \
             mock.patch('subprocess.Popen',side_effect=AssertionError('Spawn attempted')):
            for path in ('/','/api/runtime','/api/chat','/api/system-monitor','/api/agents/list'):
                self.assertEqual(self.request(path)[0],200)
            self.assertEqual(self.request('/api/chat','POST',{'action':'send','text':'Synthetic status question'})[0],200)

    def test_concurrent_requests_release_slots_and_cancel_deadlines(self):
        import time
        from concurrent.futures import ThreadPoolExecutor
        from unittest import mock
        self.login()
        timers=[];original=threading.Timer
        def timer(*args,**kwargs):
            result=original(*args,**kwargs);timers.append(result);return result
        with mock.patch.object(threading,'Timer',timer),ThreadPoolExecutor(max_workers=8) as pool:
            codes=list(pool.map(lambda _:self.request('/healthz')[0],range(32)))
        self.assertEqual(codes,[200]*32)
        time.sleep(.1)
        slots=0
        while self.srv.request_slots.acquire(False):slots+=1
        for _ in range(slots):self.srv.request_slots.release()
        self.assertEqual(slots,16)
        # Only inspect threads created by the disposable fixture, never enumerate host processes.
        for t in timers:t.join(1)
        self.assertFalse(any(t.is_alive() for t in timers))

    def test_dribbling_body_has_total_deadline_and_no_mutation(self):
        import socket
        import time
        self.login()
        raw=json.dumps({'action':'send','text':'x'*100}).encode()
        peer=socket.create_connection(('127.0.0.1',self.srv.server_port),timeout=2)
        start=time.monotonic()
        try:
            headers={'Host':ORIGIN[8:],'Origin':ORIGIN,'X-Forwarded-Proto':'https',
                'Cookie':self.cookie,'X-Jarvis-Token':self.srv.token,
                'Content-Type':'application/json','Content-Length':str(len(raw))}
            head='POST /api/chat HTTP/1.1\r\n'+''.join(k+': '+v+'\r\n' for k,v in headers.items())+'\r\n'
            peer.sendall(head.encode())
            for byte in raw:
                try:peer.sendall(bytes([byte]))
                except OSError:break
                time.sleep(.15)  # avoids idle timeout; never completes within total budget
                if time.monotonic()-start>12:break
            self.assertLess(time.monotonic()-start,12.5)
            self.assertEqual(peer.recv(4096),b'')
        except ConnectionError:pass  # Windows may reset an aborted socket rather than send EOF
        finally:peer.close()
        self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM chat_message').fetchone()[0],0)
        self.assertEqual(self.request('/login')[0],200)

    def test_request_limit_refuses_excess_then_recovers(self):
        import socket
        for _ in range(16):self.assertTrue(self.srv.request_slots.acquire(False))
        try:
            with self.assertRaises((OSError,http.client.HTTPException)):
                self.request('/login')
        finally:
            for _ in range(16):self.srv.request_slots.release()
        self.assertEqual(self.request('/login')[0],200)

    def test_incomplete_headers_release_capacity_by_deadline(self):
        import socket
        peers=[]
        try:
            for _ in range(16):
                peer=socket.create_connection(('127.0.0.1',self.srv.server_port),timeout=2)
                peer.sendall(b'GET /login HTTP/1.1\r\nX-Unfinished:')
                peers.append(peer)
            # Peer descriptors stay open; only the server deadline can release these reads.
            threading.Event().wait(6)
            self.assertEqual(self.request('/login')[0],200)
        finally:
            for peer in peers:peer.close()
