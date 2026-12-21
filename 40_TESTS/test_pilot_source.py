"""Scoped source, robots, persistent caps and original samples. All page transports are fakes."""
import concurrent.futures
import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from engine_support import temp_home,forbid_network_and_spawn
from jarvis_engine import actionlog,db,pilot
from jarvis_services.prospecting import sources,sample,scoring


class Pilot(unittest.TestCase):
    def setUp(self):
        f=temp_home();self.base,self.home,self.vols=f.__enter__();self.addCleanup(f.__exit__,None,None,None)
        self.store=db.Store(self.home,self.base,self.vols);self.conn=self.store.open();self.addCleanup(self.conn.close)
        self.log=actionlog.ActionLog(self.conn,['jarvis']);self.calls=[]
        self.values=dict(pilot.DEFAULT,enabled=True,access_reviewed=True,endpoint='https://search.example/search',candidate_domains=['business.example'])
        self.rows=[dict(title='Fixture business',url='https://business.example/')]
        self.robots=b'User-agent: *\nAllow: /\n'
        def get(url,host):
            self.calls.append((url,host))
            if url.endswith('/robots.txt'):return 200,{'content-type':'text/plain'},self.robots,False
            if host=='search.example':return 200,{'content-type':'application/json'},json.dumps({'results':self.rows}).encode(),False
            return 200,{'content-type':'text/html'},b'<h1>Fixture</h1>',False
        self.source=pilot.Source(self.conn,transport=get,clock=lambda:1000)

    def test_off_then_configured_search_fetch_exact_scope_https_and_robots(self):
        with forbid_network_and_spawn():
            with self.assertRaises(sources.SourceError):self.source.search('Queens, New York','Independent plumbers')
            self.assertEqual(self.calls,[])
            with self.assertRaises(ValueError):pilot.configure(self.conn,self.log,self.values,'core')
            pilot.configure(self.conn,self.log,self.values,'cj_gui')
            self.rows += [dict(title='bad',url='http://business.example/'),dict(title='outside',url='https://elsewhere.example/')]
            rows=self.source.search('Queens, New York','Independent plumbers');self.assertEqual(len(rows),1)
            page=self.source.fetch(rows[0]['url']);self.assertEqual(page.status,200)
            with self.assertRaises(sources.SourceError):self.source.fetch(rows[0]['url'])
            self.assertIn('Queens%2C+New+York',self.calls[1][0])
            self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM pilot_visit').fetchone()[0],1)
            self.source.search('Queens, New York','Independent plumbers')
            self.source.robots={};self.robots=b'User-agent: *\nDisallow: /\n'
            with self.assertRaises(sources.SourceError):self.source.fetch(rows[0]['url'])

    def test_concurrent_daily_limit_persists_and_decrease_cannot_add_allowance(self):
        pilot.configure(self.conn,self.log,dict(self.values,max_day=2),'cj_gui')
        def reserve(i):
            with self.store.connect() as conn:
                try:pilot.reserve(conn,'https://business.example/'+str(i),clock=lambda:1000);return True
                except ValueError:return False
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:self.assertEqual(sum(pool.map(reserve,range(8))),2)
        with self.store.connect() as conn:
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM pilot_visit').fetchone()[0],2)
            with self.assertRaises(ValueError):pilot.reserve(conn,'https://business.example/more',clock=lambda:1000)
        for value in [dict(self.values,max_day=21),dict(self.values,endpoint='http://search.example/'),dict(self.values,access_reviewed=False)]:
            with self.assertRaises(ValueError):pilot.configure(self.conn,self.log,value,'cj_gui')

    def test_copyright_alone_scores_zero_and_samples_do_not_copy_marketing(self):
        page=sources.Page(200,'https://business.example/','<meta name="viewport" content="width=device-width"><h1>Business</h1><a href="tel:5555550100">Call</a>Copyright 1999',1)
        analysis=scoring.analyze(page,2026)
        self.assertEqual(analysis['score'],0)
        self.assertIn('human review',analysis['facts']['uncertainty'])
        p=dict(name='Fixture',category='Plumber',area='Queens',url=page.final_url,facts=dict(description='COPYRIGHTED PHRASE',headings=['COPYRIGHTED HEADING']))
        intro=sample.template_intro(p)
        rendered=sample.page_html(p,intro).decode()
        self.assertNotIn('COPYRIGHTED',rendered)
        self.assertNotIn('COPYRIGHTED',sample.prompt_for(p))
