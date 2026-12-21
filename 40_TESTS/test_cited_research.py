"""On-demand research uses real grant/queue/output paths with fake model and page provider."""
from pathlib import Path
import sys
import json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_sphere_grants import Case,Script
from jarvis_engine import agents,grants


class Research(Case):
    def job(self):
        agents.edit(self.conn,self.log,self.ah,'helper',{'require_citations':True},'cj_gui')
        ident=agents.task_create(self.conn,self.log,'helper','Research the permitted page and propose next steps.','cj_gui','cj_gui')
        agents.task_state(self.conn,ident,'running');self.ctx.task_id=ident;return ident

    def go(self,script):return agents.run(self.conn,self.log,self.ah,'helper','Research the permitted page and propose next steps.',self.engine(),'core',call=script,tools=self.ctx)

    def test_cited_report_records_only_retrieved_sources_and_remains_private(self):
        ident=self.job();url='https://example.com/source'
        grants.give(self.conn,self.log,'helper','fetch_public_url',dict(domains=['example.com'],urls=[url]),'cj_gui')
        script=Script(['TOOL '+json.dumps(dict(tool='fetch_public_url',args=dict(url=url))),'Finding: the source says Open 9–5. Proposal: confirm the current opening times.'])
        result=self.go(script);self.assertTrue(result['ok'])
        self.assertEqual(self.conn.execute('SELECT task_id,url FROM agent_job_source').fetchall(),[(ident,url)])
        text=self.ah.read(self.ah.folder('helper','output'),result['result'],256*1024)
        self.assertIn('Sources actually retrieved by this job',text);self.assertIn(url,text)
        self.assertIn('unverified',text);self.assertEqual(len(self.fetched),1)
        self.assertEqual(len(agents.results(self.ah,'helper')),1)

    def test_domain_grant_cannot_upload_private_text_in_a_generated_url(self):
        self.job();grants.give(self.conn,self.log,'helper','fetch_public_url',dict(domains=['example.com']),'cj_gui')
        script=Script(['TOOL '+json.dumps(dict(tool='fetch_public_url',args=dict(url='https://example.com/?q=private-notes'))),'Unverified draft.'])
        result=self.go(script);self.assertFalse(result['ok']);self.assertEqual(result['reason'],'refused_sources')
        self.assertEqual(self.fetched,[])
        self.assertIn('private_url_needs_approval',script.prompts[1][0])
        text=self.ah.read(self.ah.folder('helper','output'),result['result'],256*1024)
        self.assertIn('No source was retrieved',text)

    def test_reading_private_content_narrows_a_public_job_and_exact_scope_does_not_expand(self):
        self.ctx.job_class='public';self.ctx.tagged=['sensitive']
        grants.give(self.conn,self.log,'helper','fetch_public_url',dict(domains=['example.com'],urls=['https://example.com/source']),'cj_gui')
        blocked=self.use('fetch_public_url',dict(url='https://example.com/source/private-notes'))
        self.assertEqual(blocked['why'],'private_url_needs_approval');self.assertEqual(self.fetched,[])
        self.assertTrue(self.use('fetch_public_url',dict(url='https://example.com/source'))['ok'])
        for urls in [['http://example.com/'],['https://elsewhere.example/'],['https://user:pw@example.com/']]:
            with self.assertRaises(grants.GrantRefused):grants.give(self.conn,self.log,'helper','fetch_public_url',dict(domains=['example.com'],urls=urls),'cj_gui')
