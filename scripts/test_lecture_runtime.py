"""Regression checks for Colab lectures and their RISE-only copies."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from lecture_runtime import NUMPY_CELLS, configure_presentation


class LectureRuntimeTests(unittest.TestCase):
    def test_other_lectures_unchanged(self):
        book = {'metadata': {}, 'cells': [{'cell_type': 'code', 'metadata': {}}]}
        original = deepcopy(book)
        configure_presentation(book, 'lecture-27')
        self.assertEqual(book, original)

    def test_slide_execution_choices(self):
        for slug, allowed in NUMPY_CELLS.items():
            with self.subTest(slug=slug):
                path = Path(__file__).resolve().parents[1] / 'source' / f'{slug}.ipynb'
                book = json.loads(path.read_text(encoding='utf-8'))
                original = deepcopy(book)
                configure_presentation(book, slug)
                self.assertEqual(book['metadata'].pop('course_slides_only'), slug)
                runnable = set()
                for cell in book['cells']:
                    if cell['cell_type'] != 'code':
                        continue
                    self.assertNotIn('emscripten', ''.join(cell['source']))
                    if not cell['metadata'].pop('course_colab_only'):
                        runnable.add(cell.get('id') or cell['metadata']['id'])
                self.assertEqual(runnable, allowed)
                self.assertEqual(book, original)

    def test_new_framework_cells_are_protected_by_default(self):
        cell = {'cell_type': 'code', 'id': 'new-cell', 'metadata': {}, 'source': 'import tensorflow'}
        configure_presentation({'metadata': {}, 'cells': [cell]}, 'lecture-28')
        self.assertTrue(cell['metadata']['course_colab_only'])
