"""F1 regression: synthetic documents only, including actual HTTP and opening races."""
import http.client
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '20_SRC'))
from jarvis_gui import collect, guard, server
from test_gui_collect import LABEL_OK, git


class Documents(unittest.TestCase):
    def setUp(self):
        logs = Path(__file__).resolve().parents[1] / '70_LOGS'
        logs.mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(prefix='document-security-', dir=logs)
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / 'root'
        self.project = self.root / 'fixture'
        self.project.mkdir(parents=True)
        git(self.project, 'init', '-q')
        for name in ('README.md', 'RESUME.md'):
            (self.project / name).write_text('PLAIN SUMMARY: legitimate document\n', encoding='utf-8')
        self.private = self.base / 'synthetic.txt'
        self.private.write_text('SYNTHETIC-PRIVATE-CONTENT', encoding='utf-8')

    def read(self, name='README.md'):
        return guard.read_text(self.root, 'fixture', '', name)

    def hardlink(self, name):
        path = self.project / name
        path.unlink()
        os.link(self.private, path)

    def get(self, doc):
        srv = server.GuiServer(0, self.root, label_reader=LABEL_OK)
        thread = threading.Thread(target=srv.serve_forever, kwargs={'poll_interval': .01}, daemon=True)
        thread.start()
        try:
            conn = http.client.HTTPConnection('127.0.0.1', srv.server_port, timeout=10)
            try:
                conn.request('GET', '/api/file?project=fixture&doc=' + doc)
                response = conn.getresponse()
                return response.status, response.read()
            finally:
                conn.close()
        finally:
            srv.shutdown()
            srv.server_close()
            thread.join(5)

    def test_single_link_documents_and_http(self):
        for name, doc in [('README.md', 'readme'), ('RESUME.md', 'resume')]:
            with self.subTest(name=name):
                self.assertIn('legitimate document', self.read(name))
                status, body = self.get(doc)
                self.assertEqual(status, 200)
                self.assertIn('legitimate document', json.loads(body)['text'])

    def test_legitimate_in_place_edit_remains_readable(self):
        self.assertIn('legitimate', self.read())
        (self.project / 'README.md').write_text('Updated legitimate document', encoding='utf-8')
        self.assertEqual(self.read(), 'Updated legitimate document')

    def test_hardlinked_readme_and_resume_refused_in_guard_http_collection(self):
        for name, doc in [('README.md', 'readme'), ('RESUME.md', 'resume')]:
            with self.subTest(name=name):
                self.hardlink(name)
                with self.assertRaisesRegex(guard.Refused, 'multiply linked'):
                    self.read(name)
                status, body = self.get(doc)
                self.assertEqual(status, 404)
                self.assertNotIn(b'SYNTHETIC-PRIVATE-CONTENT', body)
                result = collect.collect_project(self.root, 'fixture')
                self.assertFalse(result[doc + '_present'])
                self.assertTrue(any(item.startswith(name) for item in result['refused']))
                self.assertNotIn('SYNTHETIC-PRIVATE-CONTENT', json.dumps(result))

    def test_ordinary_content_reader_retains_hardlink_refusal(self):
        self.assertIn('legitimate', guard.read_content(self.root, 'fixture', ['README.md']))
        self.hardlink('README.md')
        with self.assertRaisesRegex(guard.Refused, 'multiply linked'):
            guard.read_content(self.root, 'fixture', ['README.md'])

    def test_missing_and_containment(self):
        (self.project / 'README.md').unlink()
        with self.assertRaises(guard.Missing):
            self.read()
        self.assertEqual(self.get('readme')[0], 404)
        for pid, folder, name in [('..', '', 'README.md'), ('fixture', '..', 'README.md'),
                                  ('fixture', '', '../synthetic.txt'), ('fixture', '', 'synthetic.txt')]:
            with self.subTest(pid=pid, folder=folder, name=name), self.assertRaises(guard.Refused):
                guard.read_text(self.root, pid, folder, name)

    def test_file_symlink_refused_where_supported(self):
        path = self.project / 'README.md'
        path.unlink()
        try:
            path.symlink_to(self.private)
        except OSError as ex:
            self.skipTest('file symlink privilege unavailable: %s' % ex)
        with self.assertRaises(guard.Refused):
            self.read()

    def test_hardlink_created_between_validation_and_open(self):
        def changed(path):
            os.link(path, self.base / 'second-link.md')
            return open(path, 'rb')
        with mock.patch.object(guard, '_open', changed), self.assertRaises(guard.Refused):
            self.read()

    def test_replacement_at_same_path_between_validation_and_open(self):
        replacement = self.base / 'replacement.md'
        replacement.write_text('replacement', encoding='utf-8')
        def changed(path):
            os.replace(replacement, path)
            return open(path, 'rb')
        with mock.patch.object(guard, '_open', changed), self.assertRaisesRegex(guard.Refused, 'changed'):
            self.read()

    def test_opened_other_file_is_refused_even_with_matching_reported_path(self):
        # Identity must be checked on Windows too, independently of the handle's path string.
        with mock.patch.object(guard, '_open', lambda p: open(self.private, 'rb')), \
             mock.patch.object(guard, '_handle_path', return_value=str(self.project / 'README.md')), \
             self.assertRaisesRegex(guard.Refused, 'changed'):
            self.read()

    def test_new_link_during_read_is_refused_before_return(self):
        original_open = guard._open
        class ChangedRead:
            def __enter__(inner):
                inner.file = original_open(self.project / 'README.md')
                return inner
            def fileno(inner):
                return inner.file.fileno()
            def read(inner, count):
                raw = inner.file.read(count)
                os.link(self.project / 'README.md', self.base / 'during-read.md')
                return raw
            def __exit__(inner, *args):
                inner.file.close()
        with mock.patch.object(guard, '_open', lambda p: ChangedRead()), self.assertRaises(guard.Refused):
            self.read()

    def test_modification_during_read_is_refused_before_return(self):
        original_open = guard._open
        class ChangedRead:
            def __enter__(inner):
                inner.file = original_open(self.project / 'README.md')
                return inner
            def fileno(inner):
                return inner.file.fileno()
            def read(inner, count):
                raw = inner.file.read(count)
                (self.project / 'README.md').write_text('Changed document of another size')
                return raw
            def __exit__(inner, *args):
                inner.file.close()
        with mock.patch.object(guard, '_open', lambda p: ChangedRead()), self.assertRaises(guard.Refused):
            self.read()

    def test_descriptor_check_error_fails_closed(self):
        with mock.patch.object(guard.os, 'fstat', side_effect=OSError('synthetic check failure')), \
             self.assertRaisesRegex(guard.Refused, 'identity'):
            self.read()

    def test_unavailable_identity_is_refused(self):
        real_fstat = os.fstat
        def unknown(fd):
            result = real_fstat(fd)
            return type('UnknownIdentity', (), dict(st_mode=result.st_mode, st_nlink=1,
                                                   st_ino=0, st_dev=result.st_dev))()
        with mock.patch.object(guard.os, 'fstat', unknown), self.assertRaisesRegex(guard.Refused, 'identity'):
            self.read()

    @unittest.skipUnless(os.name == 'nt', 'Windows handle path requirement')
    def test_unavailable_windows_handle_location_fails_closed(self):
        with mock.patch.object(guard, '_handle_path', return_value=None), self.assertRaises(guard.Refused):
            self.read()
