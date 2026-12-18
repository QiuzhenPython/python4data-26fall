"""Check that a shared cover works with the different course renderers."""

import json
from pathlib import Path
import tempfile
import unittest

from notebook_navigation import source
from prepare_notebook import prepare_lecture, reading_contents


class CoverTests(unittest.TestCase):
    def test_course_markers(self):
        marker = '*✧ ─────────────────── Python Programming for Data and Computation ─────────────────── ✧*'
        for path in (Path(__file__).resolve().parents[1] / 'source').glob('lecture-*.ipynb'):
            with self.subTest(lecture=path.stem):
                cells = json.loads(path.read_bytes())['cells']
                closing = next(c for c in reversed(cells) if source(c).strip())
                for text in (source(cells[0]), source(closing), reading_contents(source(cells[0]))):
                    self.assertEqual(text.rstrip().splitlines()[-1], marker)

    def test_reading_and_presentation_links(self):
        for slug, bookmark in [('lecture-02', 'lecture-02-lecture-contents'),
                               ('lecture-20', 'lecture-20-contents'),
                               ('lecture-21', 'lecture-21-contents'),
                               ('lecture-24-part-1', 'lecture-contents'),
                               ('lecture-24-part-2', 'lecture-24-part-2-lecture-contents')]:
            with self.subTest(slug=slug), tempfile.TemporaryDirectory() as folder:
                root = Path(folder) / 'book'
                path = Path(slug + '.ipynb')
                public = root / 'source' / path
                public.parent.mkdir(parents=True)
                public.write_bytes((Path(__file__).resolve().parents[1] / 'source' / path).read_bytes())
                original = json.loads(public.read_bytes())['cells']
                prepare_lecture(root, slug, 'Lecture · Test', '', '/run', '/slides', path)
                reading = json.loads((root / 'lectures' / path).read_bytes())['cells']
                lab = json.loads((root / '_build/lite-content' / path).read_bytes())['cells']

                self.assertTrue(source(reading[2]).startswith(f'({bookmark})=\n## Contents\n'))
                self.assertIn(f'[Back to contents](#{bookmark})', source(reading[-1]))
                self.assertEqual(lab[0]['id'], original[0]['id'])
                self.assertIn('\n# Lecture ', source(lab[0]))
                self.assertIn('[Back to contents](#lecture-contents)', source(lab[-1]))
                marker = source(original[0]).rsplit('\n\n<br>\n\n', 1)[-1]
                self.assertTrue(marker.startswith('*✧ '))
                for cell in (reading[2], reading[-1], lab[0], lab[-1]):
                    self.assertTrue(source(cell).rstrip().endswith('<br>\n\n' + marker.rstrip()))
