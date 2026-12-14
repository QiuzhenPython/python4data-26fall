from copy import deepcopy
import json
from pathlib import Path
import unittest

from notebook_navigation import ANCHOR, LINK, navigation, source


class NavigationTests(unittest.TestCase):
    def setUp(self):
        self.book = {'cells': [
            {'cell_type': 'markdown', 'id': 'top', 'metadata': {},
             'source': ['## Contents:\n', '[One](#one)\n', '[Two](#two)']},
            {'cell_type': 'markdown', 'id': 'shared', 'metadata': {'id': 'custom-id'},
             'source': '## One <a id="one"></a>\n\n<a id="two"></a>\n### Two'},
            {'cell_type': 'code', 'source': 'print("[One](#one)")', 'outputs': []},
        ]}

    def test_shared_targets_roundtrip(self):
        code = deepcopy(self.book['cells'][-1])
        navigation(self.book, colab=True)
        first, section, last = self.book['cells']
        self.assertEqual(source(first).count('#scrollTo=custom-id'), 2)
        self.assertEqual(source(section).count('[Back to contents](#scrollTo=top)'), 1)
        copy = deepcopy(self.book)
        navigation(self.book, colab=True)
        self.assertEqual(self.book, copy)
        navigation(self.book)
        self.assertIn('[One](#one)\n[Two](#two)', source(first))
        self.assertIn('[Back to contents](#lecture-contents)', source(section))
        self.assertEqual(last, code)

    def test_new_colab_cell_without_anchor(self):
        self.book['cells'][0]['source'] = '## Contents\n[New](#scrollTo=second)'
        self.book['cells'][1] = {'cell_type': 'markdown', 'metadata': {'id': 'second'},
                                'source': '## New'}
        navigation(self.book)
        self.assertIn('[New](#cell-second)', source(self.book['cells'][0]))
        self.assertIn('<a id="cell-second"></a>', source(self.book['cells'][1]))

    def test_reject_broken_navigation(self):
        for key in ['missing', 'scrollTo=gone']:
            with self.subTest(key=key):
                self.book['cells'][0]['source'] = f'## Contents\n[Missing](#{key})'
                with self.assertRaisesRegex(ValueError, 'Unresolved'):
                    navigation(self.book)

    def test_course_notebooks(self):
        for path in sorted((Path(__file__).resolve().parents[1] / 'source').glob('lecture-*.ipynb')):
            with self.subTest(path=path.name):
                book = json.loads(path.read_text(encoding='utf-8'))
                navigation(book, colab=True)
                cells = book['cells']
                by_id = {c['metadata']['id']: i for i, c in enumerate(cells) if c.get('metadata', {}).get('id')}
                links = [(i, by_id[m['key']]) for i, c in enumerate(cells) if c['cell_type'] == 'markdown'
                         for m in LINK.finditer(source(c)) if m['colab']]
                self.assertTrue(any(i == 0 for i, j in links))
                for i, j in links:
                    if i == 0:
                        self.assertIn((j, 0), links)
                navigation(book)
                targets = {name: i for i, c in enumerate(cells) if c['cell_type'] == 'markdown'
                           for name in ANCHOR.findall(source(c))}
                self.assertEqual(links, [(i, targets[m['key']]) for i, c in enumerate(cells)
                                         if c['cell_type'] == 'markdown' for m in LINK.finditer(source(c))
                                         if m['key'] in targets])
