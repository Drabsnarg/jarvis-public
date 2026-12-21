"""Pending account setup and OAuth boundaries use injected exchange/vault only; no sign-in."""
import hashlib
import json
import sys
import unittest
from pathlib import Path
from urllib.parse import parse_qs,urlsplit
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parent))
from engine_support import temp_home,forbid_network_and_spawn
from jarvis_engine import accounts,actionlog,agents,brain,db,grants,local


class Vault:
    def __init__(self):self.items={};self.verifiers={}
    def put(self,account,tokens):self.items[account]=tokens;return 'fixture-ref:'+account
    def remove(self,account,kind):return self.items.pop(account,None) is not None
    def put_verifier(self,state,verifier):self.verifiers[state]=verifier
    def take_verifier(self,state):return self.verifiers.pop(state)
    def remove_verifier(self,state):return self.verifiers.pop(state,None) is not None


class Accounts(unittest.TestCase):
    def setUp(self):
        f=temp_home();self.base,self.home,self.vols=f.__enter__();self.addCleanup(f.__exit__,None,None,None)
        self.store=db.Store(self.home,self.base,self.vols);self.conn=self.store.open();self.addCleanup(self.conn.close)
        self.log=actionlog.ActionLog(self.conn,['jarvis']);self.time=1000
        self.values=dict(id=None,label='Personal fixture',client_id='fixture.apps.googleusercontent.com',permissions={k:k=='read' for k in accounts.SCOPES},revision=0)
        self.one=accounts.save(self.conn,self.log,self.values,'cj_gui');self.vault=Vault();self.calls=[]
        def exchange(args):self.calls.append(args);return dict(access_token='fixture-access',scope=accounts.SCOPES['read'])
        self.exchange=exchange

    def begin(self):
        return accounts.begin(self.conn,self.log,self.one,'http://127.0.0.1:9999/oauth/google/callback','cj_gui',vault=self.vault,exchange=self.exchange,clock=lambda:self.time)

    def test_multiple_accounts_are_separate_pending_and_permissions_are_not_grants(self):
        two=accounts.save(self.conn,self.log,dict(self.values,label='Outreach fixture',permissions={k:k=='send' for k in accounts.SCOPES}),'cj_gui')
        self.assertNotEqual(two,self.one)
        self.assertEqual([r['status'] for r in accounts.listing(self.conn)],['pending','pending'])
        self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM agent_grant').fetchone()[0],0)
        with self.assertRaises(ValueError):accounts.save(self.conn,self.log,self.values,'core')
        with self.assertRaises(ValueError):accounts.begin(self.conn,self.log,self.one,'http://127.0.0.1:9999/oauth/google/callback','cj_gui')
        accounts.configure_backup(self.conn,self.log,dict(accounts.backup_connection(self.conn),account_id=two),'cj_gui')
        self.assertFalse(accounts.backup_connection(self.conn)['enabled'])
        with self.assertRaises(ValueError):accounts.configure_backup(self.conn,self.log,dict(accounts.backup_connection(self.conn),enabled=True),'cj_gui')
        self.assertEqual(self.calls,[])

    def test_pkce_exact_scopes_expiry_replay_and_revision_change(self):
        with forbid_network_and_spawn():
            query=parse_qs(urlsplit(self.begin()).query);state=query['state'][0]
            self.assertEqual(query['scope'],[accounts.SCOPES['read']])
            self.assertEqual(query['code_challenge_method'],['S256'])
            digest=hashlib.sha256(state.encode()).hexdigest()
            self.assertEqual(self.conn.execute('SELECT verifier FROM google_connection WHERE state_hash=?',(digest,)).fetchone()[0],'')
            self.assertIn(digest,self.vault.verifiers)
            self.assertTrue(any(v for v in self.vault.verifiers.values()))
            accounts.finish(self.conn,self.log,state,'fixture-code','cj_gui',vault=self.vault,exchange=self.exchange,clock=lambda:self.time)
            self.assertNotIn(digest,self.vault.verifiers)
            self.assertIn(self.one,self.vault.items);self.assertNotIn('access_token',repr(accounts.listing(self.conn)))
            with self.assertRaises(ValueError):accounts.finish(self.conn,self.log,state,'fixture-code','cj_gui',vault=self.vault,exchange=self.exchange,clock=lambda:self.time)
            query=parse_qs(urlsplit(self.begin()).query);self.time+=601
            with self.assertRaises(ValueError):accounts.finish(self.conn,self.log,query['state'][0],'fixture-code','cj_gui',vault=self.vault,exchange=self.exchange,clock=lambda:self.time)
            query=parse_qs(urlsplit(self.begin()).query)
            accounts.save(self.conn,self.log,dict(self.values,id=self.one,revision=1,label='Changed'),'cj_gui')
            with self.assertRaises(ValueError):accounts.finish(self.conn,self.log,query['state'][0],'fixture-code','cj_gui',vault=self.vault,exchange=self.exchange,clock=lambda:self.time)
            self.assertEqual(len(self.calls),1)

    def test_overscoped_or_uncertain_exchange_is_not_connected_or_retried(self):
        query=parse_qs(urlsplit(self.begin()).query);state=query['state'][0]
        def too_broad(args):return dict(access_token='fixture-access',scope=' '.join(accounts.SCOPES.values()))
        with self.assertRaises(ValueError):accounts.finish(self.conn,self.log,state,'fixture-code','cj_gui',vault=self.vault,exchange=too_broad,clock=lambda:self.time)
        self.assertEqual(accounts.listing(self.conn)[0]['status'],'pending')
        self.assertEqual(self.vault.items,{})
        with self.assertRaises(ValueError):accounts.finish(self.conn,self.log,state,'fixture-code','cj_gui',vault=self.vault,exchange=self.exchange,clock=lambda:self.time)

    def test_disconnect_during_oauth_exchange_invalidates_before_token_storage(self):
        query=parse_qs(urlsplit(self.begin()).query);state=query['state'][0]
        def exchange(args):
            self.conn.execute("UPDATE connected_account SET status='pending',token_ref=NULL,revision=revision+1 WHERE id=?",(self.one,))
            return dict(access_token='late-access',refresh_token='late-refresh',scope=accounts.SCOPES['read'])
        with self.assertRaisesRegex(ValueError,'changed during sign-in'):
            accounts.finish(self.conn,self.log,state,'fixture-code','cj_gui',vault=self.vault,exchange=exchange,clock=lambda:self.time)
        self.assertEqual(accounts.listing(self.conn)[0]['status'],'pending')
        self.assertNotIn(self.one,self.vault.items)

    def test_reviewed_agent_creation_grant_failure_is_atomic_and_presets_leave_ai_off(self):
        ah=agents.Home(self.home,self.base,self.vols)
        with mock.patch.object(grants,'give',side_effect=RuntimeError('fixture')):
            with self.assertRaises(RuntimeError):agents.create_with_ai(self.conn,self.log,ah,{'name':'outreach-agent'},True,'cj_gui')
        self.assertEqual(agents.names(self.conn),[])
        agents.create_with_ai(self.conn,self.log,ah,{'name':'outreach-agent'},True,'cj_gui')
        self.assertEqual([r['tool'] for r in grants.live(self.conn,'outreach-agent')],['use_ai'])
        brain.set_preset(self.conn,self.log,'thorough','fixture-model','cj_gui')
        self.assertTrue(brain.thinks(self.conn,'fixture-model'));self.assertEqual(brain.think_budget(self.conn),4096)
        brain.set_preset(self.conn,self.log,'fast','fixture-model','cj_gui')
        self.assertFalse(brain.thinks(self.conn,'fixture-model'));self.assertFalse(local.on(self.conn))
