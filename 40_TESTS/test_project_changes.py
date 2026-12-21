"""Real existing-file work through fake CLI and two exact approvals; no real CLI/account."""
import base64
import json
import os
from pathlib import Path
from unittest import mock
import browser_support  # noqa: E402
from test_project_dispatch import Dispatch,Run
from jarvis_engine import project_changes as changes,action_approvals as aa,agents,project_dispatch as pd,control
from jarvis_gui import guard


class ProjectWork(Dispatch):
    def work_job(self):
        row=changes.propose_work(self.conn,self.log,str(self.root),'DEMO','RESUME.md','Improve the next-step wording.','cj_gui',self.label,lambda:self.time)
        self.approve(row);self.owner.tick(self.conn,self.log)
        self.assertEqual(len(self.launched),1)
        p,ident=self.launched[0];self.assertIn('file_work',p)
        output=json.dumps(dict(path='RESUME.md',before_sha256=p['file_work']['before_sha256'],replacement='ABOUT: Updated fixture.\nNEXT: Literal $(never executed).'))
        self.owner.owned[ident].result=lambda:output;self.owner.owned[ident].code=0
        self.owner.tick(self.conn,self.log)
        return ident

    def write_request(self):return changes.propose_write(self.conn,self.log,str(self.root),self.work_job(),'cj_gui',self.label,lambda:self.time)
    def apply(self,row):return changes.apply(self.conn,self.log,str(self.root),row['id'],row['sha256'],'cj_gui',self.label,lambda:self.time)

    def test_full_file_work_requires_separate_exact_approval_and_keeps_original(self):
        path=self.root/'DEMO'/'RESUME.md';original=path.read_bytes();row=self.write_request()
        self.assertEqual(path.read_bytes(),original)
        with self.assertRaises(agents.AgentRefused):self.apply(row)
        self.approve(row);self.apply(row)
        self.assertEqual(path.read_text(encoding='utf-8'),row['payload']['request']['replacement'])
        self.assertEqual(base64.b64decode(aa.get(self.conn,row['id'])['payload']['request']['before_base64']),original)
        self.assertEqual(aa.get(self.conn,row['id'])['state'],'consumed')
        with self.assertRaises((ValueError,agents.AgentRefused)):self.apply(row)

    def test_changed_file_expiry_and_config_revoke_write(self):
        path=self.root/'DEMO'/'RESUME.md';row=self.write_request();self.approve(row)
        path.write_text('CJ changed this',encoding='utf-8')
        with self.assertRaises(ValueError):self.apply(row)
        self.assertEqual(path.read_text(),'CJ changed this')
        self.assertEqual(aa.get(self.conn,row['id'])['state'],'approved')

    def test_expired_approval_and_pause_write_nothing(self):
        path=self.root/'DEMO'/'RESUME.md';original=path.read_bytes();row=self.write_request();self.approve(row)
        self.time=row['expires']
        with self.assertRaises(agents.AgentRefused):self.apply(row)
        self.assertEqual(path.read_bytes(),original)
        self.time=1000.;control._put(self.conn,'pause','paused')
        with self.assertRaises(agents.AgentRefused):self.apply(row)
        self.assertEqual(path.read_bytes(),original)

    def test_uncertain_write_is_consumed_and_original_remains_recoverable(self):
        row=self.write_request();self.approve(row)
        real=changes.exclusive
        class File:
            def __init__(self,f):self.f=f
            def __enter__(self):return self
            def __exit__(self,*args):self.f.close()
            def __getattr__(self,name):return getattr(self.f,name)
            def write(self,data):self.f.write(data);self.f.flush();raise OSError('fixture uncertain completion')
        with mock.patch.object(changes,'exclusive',side_effect=lambda path:File(real(path))):
            with self.assertRaises(OSError):self.apply(row)
        self.assertEqual(aa.get(self.conn,row['id'])['state'],'consumed')
        self.assertEqual(pd._get(self.conn,'project_write:'+row['id'],{})['state'],'uncertain')
        self.assertTrue(base64.b64decode(aa.get(self.conn,row['id'])['payload']['request']['before_base64']))
        with self.assertRaises((ValueError,agents.AgentRefused)):self.apply(row)

    def test_scope_and_result_parser_reject_credential_links_unknown_fields(self):
        for name in ('../RESUME.md','/RESUME.md','secrets.py','.env'):
            with self.assertRaises((ValueError,guard.Refused,OSError)):
                changes.read_file(str(self.root),'DEMO',name,self.label)
        for raw in ('{}','{"path":"a","path":"b","before_sha256":"x","replacement":"y"}',json.dumps(dict(path='a',before_sha256='x',replacement='y',command='no'))):
            with self.assertRaises(ValueError):changes.parse_result(raw)
        link=self.root/'DEMO'/'link.md';os.link(self.root/'DEMO'/'RESUME.md',link)
        with self.assertRaises(guard.Refused):changes.read_file(str(self.root),'DEMO','link.md',self.label)

    def test_configuration_edit_revokes_pending_write(self):
        row=self.write_request();self.approve(row)
        pd.configure(self.conn,self.log,str(self.root),'DEMO',self.cfg,'cj_gui',self.label)
        with self.assertRaises(ValueError):self.apply(row)


class ProjectWorkApi(ProjectWork):
    def test_real_loopback_http_two_approvals_and_write(self):
        import http.client
        import threading
        import time
        from jarvis_gui import runtime,server
        self.time=time.time()
        srv=server.GuiServer(0,str(self.root),integration_preview=True,label_reader=self.label,runtime_view=runtime.RuntimeView(self.home,self.base,self.vols))
        threading.Thread(target=srv.serve_forever,kwargs={'poll_interval':.01},daemon=True).start()
        self.addCleanup(srv.server_close);self.addCleanup(srv.shutdown)
        def post(body,token=True):
            conn=http.client.HTTPConnection('127.0.0.1',srv.server_port,timeout=5)
            headers={'Content-Type':'application/json'}
            if token:headers['X-Jarvis-Token']=srv.token
            try:
                conn.request('POST','/api/projects/dispatch',json.dumps(body),headers)
                response=conn.getresponse();return response.status,json.loads(response.read())
            finally:conn.close()
        body=dict(action='file_work',project='DEMO',path='RESUME.md',prompt='Improve the summary.')
        self.assertEqual(post(body,False)[0],403)
        status,data=post(body);self.assertEqual(status,200)
        request=data['state']['approvals'][0]
        self.assertEqual(post(dict(action='decide',id=request['id'],sha256=request['sha256'],decision='approve'))[0],200)
        self.owner.tick(self.conn,self.log);payload,ident=self.launched[0]
        output=json.dumps(dict(path='RESUME.md',before_sha256=payload['file_work']['before_sha256'],replacement='ABOUT: Approved fixture update.'))
        self.owner.owned[ident].result=lambda:output;self.owner.owned[ident].code=0;self.owner.tick(self.conn,self.log)
        status,data=post(dict(action='review_write',id=ident));self.assertEqual(status,200)
        request=next(row for row in data['state']['approvals'] if row['kind']==changes.KIND)
        self.assertEqual(post(dict(action='apply_write',id=request['id'],sha256=request['sha256']))[0],409)
        self.assertEqual(post(dict(action='decide',id=request['id'],sha256=request['sha256'],decision='approve'))[0],200)
        self.assertEqual(post(dict(action='apply_write',id=request['id'],sha256=request['sha256']))[0],200)
        self.assertEqual((self.root/'DEMO'/'RESUME.md').read_text(),'ABOUT: Approved fixture update.')


class AdmissionRace(ProjectWork):
    def test_pause_between_precheck_and_exclusive_open_prevents_consumption_and_write(self):
        row=self.write_request();self.approve(row);path=self.root/'DEMO'/'RESUME.md';original=path.read_bytes()
        real=changes.exclusive
        def paused(path):
            control._put(self.conn,'pause','paused');return real(path)
        with mock.patch.object(changes,'exclusive',side_effect=paused):
            with self.assertRaises(agents.AgentRefused):self.apply(row)
        self.assertEqual(path.read_bytes(),original);self.assertEqual(aa.get(self.conn,row['id'])['state'],'approved')

    def test_config_change_between_precheck_and_open_prevents_write(self):
        row=self.write_request();self.approve(row);path=self.root/'DEMO'/'RESUME.md';original=path.read_bytes()
        real=changes.exclusive
        def reconfigured(path):
            pd.configure(self.conn,self.log,str(self.root),'DEMO',self.cfg,'cj_gui',self.label);return real(path)
        with mock.patch.object(changes,'exclusive',side_effect=reconfigured):
            with self.assertRaises(ValueError):self.apply(row)
        self.assertEqual(path.read_bytes(),original);self.assertEqual(aa.get(self.conn,row['id'])['state'],'approved')

    def test_failed_intent_record_rolls_back_consumption_before_file_write(self):
        row=self.write_request();self.approve(row);path=self.root/'DEMO'/'RESUME.md';original=path.read_bytes()
        real=pd._put
        def failed(conn,key,value):
            if key.startswith('project_write:'):raise OSError('fixture durable intent failure')
            return real(conn,key,value)
        with mock.patch.object(pd,'_put',side_effect=failed):
            with self.assertRaises(OSError):self.apply(row)
        self.assertEqual(path.read_bytes(),original);self.assertEqual(aa.get(self.conn,row['id'])['state'],'approved')


import html
import re
import threading
import unittest
from test_a109_sphere_browser import EDGE
from jarvis_gui import runtime,server

@unittest.skipUnless(EDGE and os.name=='nt','Edge is not installed')
class ProjectWorkBrowser(unittest.TestCase):
    def test_review_approve_and_apply_use_real_ui_and_persist(self):
        fixture=ProjectWork('test_full_file_work_requires_separate_exact_approval_and_keeps_original')
        fixture.setUp();self.addCleanup(fixture.doCleanups);fixture.time=__import__('time').time()
        fixture.work_job()
        srv=server.GuiServer(0,str(fixture.root),integration_preview=True,label_reader=fixture.label,runtime_view=runtime.RuntimeView(fixture.home,fixture.base,fixture.vols),key_present=lambda p:False)
        bridge="window.JarvisApi={get:function(p){return fetch(p).then(function(r){return r.json();});},post:function(p,b){return fetch(p,{method:'POST',headers:{'Content-Type':'application/json','X-Jarvis-Token':TOKEN},body:JSON.stringify(b)}).then(function(r){return r.json().then(function(d){return {ok:r.ok,status:r.status,data:d};});});}};".replace('TOKEN',json.dumps(srv.token))
        probe="""(async function(){var result={errors:[]};window.addEventListener('error',function(e){result.errors.push(e.message);});
        var pre=document.createElement('pre');pre.id='project-test';document.body.appendChild(pre);
        function button(text){return Array.from(UI.top().body.querySelectorAll('button')).find(function(b){return b.textContent===text;});}
        async function wait(fn){for(var i=0;i<300;i++){if(fn())return;await new Promise(function(r){setTimeout(r,20);});}throw Error('UI timeout');}
        try{JarvisProjectDispatch.open('DEMO');await wait(function(){return button('Review proposed file replacement');});button('Review proposed file replacement').click();
        await wait(function(){return button('Approve exact replacement');});result.original=UI.top().body.textContent.indexOf('ABOUT: A fixture.')>=0;
        result.preview=UI.top().body.textContent.indexOf('Literal $(never executed)')>=0;button('Approve exact replacement').click();
        await wait(function(){return button('Apply approved replacement');});button('Apply approved replacement').click();
        await wait(function(){return UI.top().body.textContent.indexOf('Write result: done')>=0;});result.done=true;
        }catch(e){result.error=String(e);}pre.textContent=JSON.stringify(result);})();"""
        class Handler(server.Handler):
            def do_GET(self):
                if self.path=='/project-test':return self._send(200,'<html><body><script src="/fixture-api.js"></script><script src="/ui.js"></script><script src="/project-dispatch.js"></script><script src="/file-probe.js"></script></body></html>','text/html')
                if self.path=='/fixture-api.js':return self._send(200,bridge,'text/javascript')
                if self.path=='/file-probe.js':return self._send(200,probe,'text/javascript')
                return super().do_GET()
        srv.RequestHandlerClass=Handler
        threading.Thread(target=srv.serve_forever,kwargs={'poll_interval':.01},daemon=True).start()
        self.addCleanup(srv.server_close);self.addCleanup(srv.shutdown)
        proc=browser_support.run_edge('project',[EDGE,'--headless=new','--disable-background-networking','--disable-sync','--no-first-run','--no-pings','--user-data-dir='+str(Path(fixture.base,'edit-profile')),'--virtual-time-budget=30000','--dump-dom','http://127.0.0.1:%d/project-test'%srv.server_port])
        match=re.search(r'<pre id="project-test">(.*?)</pre>',proc.stdout,re.S)
        self.assertIsNotNone(match,browser_support.settle(proc,match is not None,'project-test'));result=json.loads(html.unescape(match[1]));self.assertNotIn('error',result,result)
        self.assertEqual(result['errors'],[],result)
        self.assertTrue(all(result.get(k) for k in ('original','preview','done')),result)
        self.assertIn('Literal $(never executed)',(fixture.root/'DEMO'/'RESUME.md').read_text())
