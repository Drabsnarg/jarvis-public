"""No model needed: missing requirements, persisted questions, reviewed configuration, atomic confirmation."""
import concurrent.futures
import sys
from pathlib import Path
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_sphere_chat import ChatCase
from jarvis_engine import agents,chat,grants


class Guided(ChatCase):
    def draft(self):
        conn=self.c.conn
        for text in ['/agent new','guided-worker','Draft research notes','Read evidence; cite sources; ask before acting.','skip','local','sensitive']:
            chat.send(conn,self.log,text,'cj_gui', origin=None)
        return chat.history(conn)[-1]

    def test_questions_persist_and_creation_needs_confirmation(self):
        row=self.draft();self.assertEqual(agents.names(self.c.conn),[])
        self.assertEqual(row['draft_state'],'waiting')
        self.assertEqual(row['draft']['spec']['schedule'],{'kind':'on_demand'})
        self.assertEqual(row['draft']['spec']['caps']['runs_per_day'],5)
        ah=agents.Home(self.home,self.base,self.vols)
        self.assertEqual(chat.confirm(self.c.conn,self.log,ah,row['id'],'cj_gui'),'guided-worker')
        # D99 row 28 (v1.1.20): the card proposes the tools the purpose needs and CJ's confirm grants exactly
        # those; a private research-notes agent gets its own output folder and no web tools (was: use_ai only)
        self.assertEqual(row['draft']['grants'],[{'tool':'write_output','scope':{}}])
        self.assertEqual([g['tool'] for g in grants.live(self.c.conn,'guided-worker')],['write_output','use_ai'])
        with self.assertRaises(chat.ChatRefused):chat.confirm(self.c.conn,self.log,ah,row['id'],'cj_gui')

    def test_invalid_values_cancel_and_clear_do_not_create(self):
        chat.send(self.c.conn,self.log,'create an agent','cj_gui', origin=None)
        chat.send(self.c.conn,self.log,'../../unsafe','cj_gui', origin=None)
        self.assertIn('did not pass',chat.history(self.c.conn)[-1]['text'])
        chat.send(self.c.conn,self.log,'/cancel','cj_gui', origin=None)
        self.assertIsNone(chat._state(self.c.conn,chat.WIZARD_KEY))
        chat.send(self.c.conn,self.log,'/agent new','cj_gui', origin=None)
        chat.clear(self.c.conn,self.log,'cj_gui')
        self.assertIsNone(chat._state(self.c.conn,chat.WIZARD_KEY))
        self.assertEqual(agents.names(self.c.conn),[])

    def test_failed_confirmation_rolls_back_agent_grant_and_draft(self):
        row=self.draft();ah=agents.Home(self.home,self.base,self.vols)
        with mock.patch.object(grants,'give',side_effect=RuntimeError('fixture')):
            with self.assertRaises(RuntimeError):chat.confirm(self.c.conn,self.log,ah,row['id'],'cj_gui')
        self.assertEqual(agents.names(self.c.conn),[])
        self.assertEqual(chat.history(self.c.conn)[-1]['draft_state'],'waiting')
        chat.confirm(self.c.conn,self.log,ah,row['id'],'cj_gui')
        self.assertEqual(agents.names(self.c.conn),['guided-worker'])
