"""Execution choices for lectures whose primary runtime is Colab."""

# In framework lectures, only these independent NumPy cells and their shared
# data setup run in RISE Lite. Use IDs, not positions, so reordering is safe.
NUMPY_CELLS = {
    'lecture-28': {'d95098bf', 'c9e67939', 'batch-shapes', 'batch-count-code', 'batch-loop-code'},
    'lecture-29': {'lab-data-code', 'lab-binary-code', 'lab-multiclass-code', 'lab-regression-code'},
}


def colab_url(slug):
    return f'https://colab.research.google.com/github/QiuzhenPython/python4data-26fall/blob/main/source/{slug}.ipynb'


def configure_presentation(notebook, slug):
    """Mark only the site's presentation copy, leaving source and output intact."""
    if slug not in NUMPY_CELLS:
        return
    notebook['metadata']['course_slides_only'] = slug
    for cell in notebook['cells']:
        if cell['cell_type'] == 'code':
            uid = cell.get('id') or cell['metadata'].get('id')
            cell['metadata']['course_colab_only'] = uid not in NUMPY_CELLS[slug]
