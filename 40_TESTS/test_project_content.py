"""Broader ordinary read boundary retains path, handle, hardlink and credential exclusions."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parent))
from engine_support import remove_fixture
from jarvis_gui import guard


class Content(unittest.TestCase):
    def setUp(self):
        self.root=tempfile.mkdtemp(prefix='jx-content-');self.addCleanup(remove_fixture,self.root)
        self.p=Path(self.root,'project');(self.p/'20_SRC').mkdir(parents=True)
        (self.p/'20_SRC'/'ordinary.py').write_text('print("text only")',encoding='utf-8')

    def test_nested_ordinary_text_is_read_without_executing(self):
        self.assertEqual(guard.read_content(self.root,'project',['20_SRC','ordinary.py']),'print("text only")')
        for parts in [['..','other'],['.git','config'],['secrets.json'],['passwords.txt'],['tokens.json']]:
            with self.assertRaises(guard.Refused):guard.read_content(self.root,'project',parts)
        with self.assertRaises(guard.Refused):guard.read_content(self.root,'999_PCARCHIVE',['README.md'])

    def test_hardlinks_and_changed_open_handles_are_refused(self):
        path=self.p/'20_SRC'/'ordinary.py';os.link(path,self.p/'also.py')
        with self.assertRaises(guard.Refused):guard.read_content(self.root,'project',['also.py'])
        path2=self.p/'plain.txt';path2.write_text('safe')
        with mock.patch.object(guard,'_handle_path',return_value=str(self.p/'elsewhere.txt')):
            with self.assertRaises(guard.Refused):guard.read_content(self.root,'project',['plain.txt'])
