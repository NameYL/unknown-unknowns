import datetime as dt
import io
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import radar
import sources


DAY = dt.date(2026, 1, 10)


class DiscoveryTest(unittest.TestCase):
    def test_recognize_duplicates(self):
        self.assertEqual(radar.identity('https://github.com/A/b/issues/32'),
                         radar.identity('https://github.com/a/B.git'))
        self.assertEqual(radar.identity('https://arxiv.org/pdf/2601.12345v3.pdf'),
                         radar.identity('https://huggingface.co/papers/2601.12345'))
        self.assertFalse(radar.link('javascript:bad()'))

    def test_select_one_per_lane_without_reusing_code(self):
        link = 'https://github.com/owner/project'
        rows = {'one': [dict(url=link)], 'two': [dict(url='https://arxiv.org/abs/2601.12345', extra=link),
                                                 dict(url='https://example.com')] }
        picks = radar.choose(rows, set())
        self.assertEqual([p['url'] for p in picks], [link, 'https://example.com'])

    def test_repetition_needs_another_author(self):
        post = dict(url='https://github.com/a/b', author='alice', signal='', rank=1)
        other = dict(post, author='bob')
        today = [dict(post, rank=2), dict(other)]
        radar.boost_repeats(today, [post, post])
        self.assertEqual(today[0]['author'], 'bob')
        self.assertIn('1 个账号', today[0]['signal'])
        self.assertFalse(today[1]['signal'])

    def test_follow_first_person_link(self):
        story = dict(title='Example', url='https://github.com/a/b', num_comments=5, objectID='12')
        def fetch(url):
            return {'children': [
                dict(id=13, text='<a href="https://github.com/a/b">same repo</a>'),
                dict(id=14, text='I made a thing <a href="https:&#x2F;&#x2F;other.org">link</a>'),
                dict(id=15, text='<a href="https://example.com">other</a>')]}
        candidates = sorted(radar.branches([story], fetch), key=lambda x: -x['rank'])
        self.assertEqual(len(candidates), 2)
        self.assertEqual(candidates[0]['url'], 'https://other.org')

    def test_hf_prefer_code(self):
        paper = dict(title='test', summary='text', id='1', upvotes=100)
        rows = sources.papers(DAY, lambda *a, **kw: [
            dict(paper=paper), dict(paper=dict(paper, id='2', githubRepo='https://github.com/x/y', upvotes=1))])
        self.assertGreater(rows[1]['rank'], rows[0]['rank'])

    def test_idempotence_history_and_feedback(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as log:
            folder = Path(tmp)
            def collect(*args):
                rows = [dict(title=t, note='', signal='', rank=1, url='https://example.org/' + t)
                        for t in ['first', 'second']]
                return {radar.QUIET: rows}, []
            with patch.object(radar, 'collect', collect):
                radar.run(DAY, folder)
                radar.run(DAY, folder)
                radar.run(DAY + dt.timedelta(days=1), folder)
            self.assertIn('second', (folder / '2026-01-11.md').read_text(encoding='utf-8'))
            radar.feedback(folder, DAY, ('1', '已知'))
            radar.feedback(folder, DAY, ('1', '新且有用'))
            self.assertIn('1/1', log.getvalue())
            with sqlite3.connect(folder / 'radar.sqlite3') as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM runs').fetchone()[0], 2)


if __name__ == '__main__':
    unittest.main()
