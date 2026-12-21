"""Independent real-Git and framing regressions for committed RESUME batching."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '20_SRC'))
from jarvis_gui import collect
from test_gui_collect import git, write


def reference_owner(repo):
    """Prior per-revision implementation, kept only as a comparison oracle."""
    out = collect._git(repo, 'log', '-51', '--format=%H%x1f%ct', '--', 'RESUME.md')
    commits = [(s, int(t)) for s, t in (line.split('\x1f') for line in out.splitlines())]
    current = collect._committed_next_action(repo, commits[0][0])
    owner, why = collect.owner_and_reason(current)
    if not owner:
        return {'owner': None, 'time': None, 'sha': None, 'why': why}
    changed_sha, changed = commits[0]
    for sha, stamp in commits[1:50]:
        if not collect._same_value(collect._committed_next_action(repo, sha), current):
            return dict(owner=owner, time=changed, sha=changed_sha, why='')
        changed_sha, changed = sha, stamp
    return dict(owner=owner, time=changed, sha=changed_sha, why='')


class BatchHistory(unittest.TestCase):
    def setUp(self):
        scratch = Path(__file__).resolve().parents[1] / '70_LOGS'
        temporary = tempfile.TemporaryDirectory(prefix='jx-batch-', dir=scratch)
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        git(self.repo, 'init', '-q')
        git(self.repo, 'config', 'core.autocrlf', 'false')
        self.count = 0

    def commit(self, body):
        self.count += 1
        write(self.repo / 'RESUME.md', body)
        git(self.repo, 'add', '-A')
        git(self.repo, 'commit', '-q', '-m', 'history %d' % self.count,
            when='2026-10-17T01:%02d:00-04:00' % self.count)
        return git(self.repo, 'rev-parse', 'HEAD')

    def test_real_history_crlf_unicode_and_unrelated_changes_match_old_algorithm(self):
        self.commit('NEXT SINGLE ACTION AND OWNER: Codex audits.\r\n\r\nRésumé 世界\r\n')
        boundary = self.commit('NEXT SINGLE ACTION AND OWNER: CJ decides.\r\n\r\nRésumé 世界\r\n')
        self.commit('NEXT SINGLE ACTION AND OWNER: CJ decides.\r\n\r\nOther change 😀\r\n')
        result = collect.resume_owner_claim(self.repo)
        self.assertEqual(result, reference_owner(self.repo))
        self.assertEqual(result['sha'], boundary)
        self.assertEqual(result['owner'], 'CJ')

    def test_multibyte_body_preserves_prior_decoded_character_limit(self):
        body = 'NEXT SINGLE ACTION AND OWNER: CJ decides.\n\n' + '界' * (collect.MAX_FILE_BYTES // 2)
        self.assertLess(len(body), collect.MAX_FILE_BYTES)
        self.assertGreater(len(body.encode('utf8')), collect.MAX_FILE_BYTES)
        self.commit(body)
        self.assertEqual(collect.resume_owner_claim(self.repo), reference_owner(self.repo))

    def test_missing_path_nonblob_and_oversized_objects_are_per_revision_errors(self):
        write(self.repo / 'other.txt', 'fixture')
        git(self.repo, 'add', '-A')
        git(self.repo, 'commit', '-q', '-m', 'no resume')
        missing = git(self.repo, 'rev-parse', 'HEAD')
        large = self.commit('x' * (collect.MAX_FILE_BYTES + 1))
        (self.repo / 'RESUME.md').unlink()
        (self.repo / 'RESUME.md').mkdir()
        write(self.repo / 'RESUME.md' / 'child.txt', 'fixture')
        git(self.repo, 'add', '-A')
        git(self.repo, 'commit', '-q', '-m', 'resume is tree')
        tree = git(self.repo, 'rev-parse', 'HEAD')
        result = collect._resume_history_actions(self.repo, [(missing, 1), (large, 2), (tree, 3)])
        self.assertIsInstance(result[missing], collect.GitError)
        self.assertIsInstance(result[large], ValueError)
        self.assertIsInstance(result[tree], collect.GitError)

    def test_unreadable_older_revision_does_not_hide_known_owner_boundary(self):
        newest, prior, ancient = '1' * 40, '2' * 40, '3' * 40
        oid1, oid2 = 'a' * 40, 'b' * 40
        one = b'NEXT SINGLE ACTION AND OWNER: CJ decides.\n'
        two = b'NEXT SINGLE ACTION AND OWNER: Codex audits.\n'
        log = '\n'.join(s + '\x1f' + str(t) for s, t in [(newest, 3), (prior, 2), (ancient, 1)])
        meta = '%s blob %d\n%s blob %d\n%s:RESUME.md missing\n' % (oid1, len(one), oid2, len(two), ancient)
        raw = ('%s blob %d\n' % (oid1, len(one))).encode() + one + b'\n' + ('%s blob %d\n' % (oid2, len(two))).encode() + two + b'\n'
        with mock.patch.object(collect, '_git', side_effect=[log, meta, raw]):
            self.assertEqual(collect.resume_owner_claim(self.repo), dict(owner='CJ', time=3, sha=newest, why=''))

    def test_malformed_metadata_and_binary_framing_are_refused(self):
        sha, oid = '1' * 40, 'a' * 40
        commits = [(sha, 1)]
        for metadata in ('', 'two\nlines\n'):
            with self.subTest(metadata=metadata), mock.patch.object(collect, '_git', return_value=metadata):
                with self.assertRaises(collect.GitError):
                    collect._resume_history_actions(self.repo, commits)
        metadata = '%s blob 2\n' % oid
        for raw in (b'', b'bad header\nab\n', ('%s blob 2\n' % oid).encode() + b'abX',
                    ('%s blob 2\n' % oid).encode() + b'ab\ntrailing'):
            with self.subTest(raw=raw), mock.patch.object(collect, '_git', side_effect=[metadata, raw]):
                with self.assertRaises(collect.GitError):
                    collect._resume_history_actions(self.repo, commits)

    def test_batch_input_is_bounded_and_cannot_inject_object_queries(self):
        for commits in ([], [('1' * 40, 1)] * 51, [('1' * 40 + '\nHEAD:secret', 1)]):
            with self.subTest(commits=len(commits)), mock.patch.object(collect, '_git') as called:
                with self.assertRaises(collect.GitError):
                    collect._resume_history_actions(self.repo, commits)
                called.assert_not_called()

    def test_bad_batch_falls_back_to_lazy_history_before_older_failure(self):
        ancient = self.commit('NEXT SINGLE ACTION AND OWNER: Codex reviews ancient.\n')
        self.commit('NEXT SINGLE ACTION AND OWNER: Codex audits.\n')
        self.commit('NEXT SINGLE ACTION AND OWNER: CJ decides.\n')
        expected = reference_owner(self.repo)
        original = collect._git
        def broken_batch(repo, *args, **kwargs):
            if args[:2] == ('cat-file', '--batch-check'):
                return 'malformed metadata\n'
            return original(repo, *args, **kwargs)
        old_action = collect._committed_next_action
        def unreadable_ancient(repo, sha):
            if sha == ancient:
                raise collect.GitError('Older revision unreadable')
            return old_action(repo, sha)
        with mock.patch.object(collect, '_git', side_effect=broken_batch), \
                mock.patch.object(collect, '_committed_next_action', side_effect=unreadable_ancient):
            self.assertEqual(collect.resume_owner_claim(self.repo), expected)


if __name__ == '__main__':
    unittest.main()
