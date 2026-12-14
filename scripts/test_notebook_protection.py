"""Regression tests for Colab saves and JupyterLite exports (stdlib only)."""

from copy import deepcopy
import unittest

from notebook_protection import protect_notebook, slide_type


def cell(key, kind='markdown', source='', mark=None):
    meta = {'slideshow': {'slide_type': mark}} if mark else {}
    return dict(cell_type=kind, id=key, source=source, metadata=meta)


class ProtectionTests(unittest.TestCase):
    def test_auto_layout(self):
        cells = [cell(str(i), kind) for i, kind in enumerate(
            ['markdown', 'markdown', 'code', 'code', 'markdown', 'code'])]
        protect_notebook({'cells': cells}, 'example', [])
        self.assertEqual(list(map(slide_type, cells)),
                         ['slide', 'slide', 'fragment', 'slide', 'slide', 'fragment'])

    def test_manual_deck_including_unmarked_continue_wins(self):
        for mark in ['slide', 'subslide', 'fragment', '-', 'skip', 'notes']:
            cells = [cell('a', mark=mark), cell('b'), cell('c', 'code')]
            expected = deepcopy(cells)
            protect_notebook({'cells': cells}, 'example', [[cell('b', mark='slide')]])
            self.assertEqual(cells, expected)

    def test_reordered_cells_and_duplicate_image_names(self):
        prior = [cell('a', mark='slide'), cell('b', mark='subslide')]
        for c in prior:
            c['attachments'] = {'image.png': {'image/png': c['id']}}
        cells = [cell('b', source='![changed](attachment:image.png)'),
                 cell('new', 'code'), cell('a', source='image deliberately removed')]
        protect_notebook({'cells': cells}, 'example', [deepcopy(cells), prior])
        self.assertEqual(list(map(slide_type, cells)), ['subslide', 'fragment', 'slide'])
        self.assertEqual(cells[0]['attachments'], prior[1]['attachments'])
        self.assertNotIn('attachments', cells[2])

    def test_never_guess_for_ambiguous_or_missing_image(self):
        prior = [cell('a'), cell('b')]
        for c in prior:
            c['attachments'] = {'image.png': {'image/png': c['id']}}
        for key in ['image.png', 'missing.png']:
            with self.assertRaisesRegex(ValueError, 'cannot restore'):
                protect_notebook({'cells': [cell('z', source=f'![](attachment:{key})')]},
                                 'example', [prior, prior[:1]])

    def test_consecutive_colab_saves(self):
        prior = [cell('title', mark='slide'), cell('graph', mark='fragment',
                 source='![chart](attachment:chart.png)'), cell('output', 'code', mark='-')]
        prior[1]['attachments'] = {'chart.png': {'image/png': 'AAAA'}}
        cells = deepcopy(prior)
        for c in cells:
            c['metadata'].pop('slideshow')
            c.pop('attachments', None)
        stripped = deepcopy(cells)
        cells[0]['source'] = '## Edited contents'
        cells[2]['outputs'] = [{'output_type': 'stream', 'text': 'updated'}]
        protect_notebook({'cells': cells}, 'example', [stripped, prior])
        self.assertEqual(cells[0]['source'], '## Edited contents')
        self.assertEqual(cells[1], prior[1])
        self.assertEqual(slide_type(cells[2]), '-')
        self.assertEqual(cells[2]['outputs'][0]['text'], 'updated')

    def test_new_attachment_wins(self):
        current = cell('a', source='![chart](attachment:chart.png)')
        current['attachments'] = {'chart.png': {'image/png': 'BBBB'}}
        old = deepcopy(current)
        old['attachments']['chart.png']['image/png'] = 'AAAA'
        protect_notebook({'cells': [current]}, 'example', [[old]])
        self.assertEqual(current['attachments']['chart.png']['image/png'], 'BBBB')

    def test_jupyterlite_download_preserves_manual_settings(self):
        prior = cell('a', mark='slide')
        prior['attachments'] = {'plot.png': {'image/png': 'AAAA'}}
        c = cell('a', mark='-', source='![plot](/course/lite/files/assets/example-1-1.png)')
        protect_notebook({'cells': [c]}, 'example', [[prior]])
        self.assertEqual(slide_type(c), '-')
        self.assertEqual(c['source'], '![plot](attachment:plot.png)')
        self.assertEqual(c['attachments'], prior['attachments'])
