"""Prepare reading and browser copies of the published lectures."""

import base64
from copy import deepcopy
import json
import os
from pathlib import Path
import re
import shutil

from lecture_runtime import NUMPY_CELLS, colab_url, configure_presentation
from notebook_navigation import navigation
from notebook_protection import history, image_name, protect_notebook


LECTURES = (
    ('lecture-02', 'Lecture 02 · Getting Started with Python'),
    ('lecture-03', 'Lecture 03 · Control Structures and Logic'),
    ('lecture-04', 'Lecture 04 · Data Structures'),
    ('lecture-06', 'Lecture 06 · Modules and Packages'),
    ('lecture-07', 'Lecture 07 · File Operations'),
    ('lecture-08', 'Lecture 08 · Exception Handling'),
    ('lecture-09', 'Lecture 09 · Writing Clean and Readable Code'),
    ('lecture-10', 'Lecture 10 · Object-Oriented Programming'),
    ('lecture-11', 'Lecture 11 · Iterators, Generators, Decorators and Context Managers'),
    ('lecture-12', 'Lecture 12 · Functional Programming Modules'),
    ('lecture-13', 'Lecture 13 · Tour of the Standard Library (Selected)'),
    ('lecture-14', 'Lecture 14 · Tour of the Standard Library (Others)'),
    ('lecture-15', 'Lecture 15 · The Mathematics Library'),
    ('lecture-16', 'Lecture 16 · Numerical Computation with NumPy'),
    ('lecture-17', 'Lecture 17 · Numerical Computation with SciPy'),
    ('lecture-18', 'Lecture 18 · Symbolic Computation with SymPy'),
    ('lecture-19', 'Lecture 19 · Advanced NumPy'),
    ('lecture-20', 'Lecture 20 · Math Visualization with Matplotlib'),
    ('lecture-21', 'Lecture 21 · Case Study – From Math Problem to Code'),
    ('lecture-22', 'Lecture 22 · Introduction to Pandas'),
    ('lecture-23', 'Lecture 23 · Exploratory Data Analysis with Pandas – The Titanic Dataset'),
    ('lecture-24-part-1', 'Lecture 24 · Key Functions and Algorithms in Scikit-learn (Part 1)'),
    ('lecture-24-part-2', 'Lecture 24 · Key Functions and Algorithms in Scikit-learn (Part 2)'),
    ('lecture-25', 'Lecture 25 · Classification with scikit-learn – The CreditCard Example'),
    ('lecture-26', 'Lecture 26 · Regression with scikit-learn – The House Price Example'),
    ('lecture-27', 'Lecture 27 · Clustering with scikit-learn – The Customer Personality Example'),
    ('lecture-28', 'Lecture 28 · Introduction to Deep Learning Frameworks'),
    ('lecture-29', 'Lecture 29 · Classification and Regression with Keras'),
    ('lecture-30', 'Lecture 30 · Image Classification with Convolutional Neural Networks (ConvNets)'),
    ('lecture-31', 'Lecture 31 · Text Classification'),
)


def extract_images(notebook, assets, slug):
    assets.mkdir(parents=True, exist_ok=True)
    written = {}
    for cell_number, cell in enumerate(notebook['cells'], 1):
        attachments = cell.get('attachments', {})
        if not attachments:
            continue
        source = ''.join(cell['source'])
        for image_number, (key, bundle) in enumerate(list(attachments.items()), 1):
            name, mime = image_name(slug, cell_number, image_number, key, bundle)
            data = base64.b64decode(''.join(bundle[mime]))
            if written.setdefault(name, data) != data:
                raise ValueError(f'{slug}: conflicting images named {name}')
            (assets / name).write_bytes(data)
            source = source.replace(f'attachment:{key}', f'assets/{name}')
            del attachments[key]
        cell['source'] = source
        if not attachments:
            cell.pop('attachments')


def write_notebook(notebook, path):
    path.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')


def replace_anchors(notebook, prefix=''):
    anchors = re.compile(r'''^(?P<heading>#{1,6} [^\n]+?)?[ \t]*<a id=(['"])(?P<label>[^'"]+)\2></a>[ \t]*(?:<p>[ \t]*)?$''', re.M)
    labels = {}

    def label(match):
        name = match['label']
        # Keep existing reading-page bookmarks after standardizing the covers.
        legacy = name == 'lecture-contents' and prefix in ('lecture-20-', 'lecture-21-')
        labels[name] = prefix + ('contents' if legacy else name)
        anchor = f'({labels[name]})='
        heading = match['heading']
        return f'{anchor}\n{heading}' if heading else anchor

    markdown_cells = [cell for cell in notebook['cells'] if cell['cell_type'] == 'markdown']
    for cell in markdown_cells:
        cell['source'] = anchors.sub(label, ''.join(cell['source']))
    if prefix:
        for cell in markdown_cells:
            for original, scoped in labels.items():
                cell['source'] = cell['source'].replace(f'](#{original})', f'](#{scoped})')


def normalize_output_text(output):
    # JupyterLite can insert commas between nbformat text fragments. The
    # fragments already contain line breaks. Leave JSON and tracebacks intact.
    if output.get('output_type') == 'stream':
        parts = output.get('text')
        if isinstance(parts, list) and len(parts) > 1:
            output['text'] = ''.join(parts)
    data = output.get('data', {})
    for mime, parts in data.items():
        if mime.startswith('text/') and isinstance(parts, list) and len(parts) > 1:
            data[mime] = ''.join(parts)


def reading_contents(contents):
    """Omit the lecturer details, preserving the marker below them."""
    return re.sub(r'\n\n> Lecturer:[^\n]*\n> Semester:[^\n]*\n(?:<br>\n)?', '\n', contents)


def prepare_lecture(demo, slug, title, web_root, run_url, presentation_url, browser_path):
    filename = f'{slug}.ipynb'
    original = demo / 'source' / filename
    notebook = json.loads(original.read_text(encoding='utf-8'))
    protect_notebook(notebook, slug, history(demo, filename))
    home = navigation(notebook)
    notebook['metadata']['kernelspec'] = {
        'display_name': 'Python (Pyodide)',
        'language': 'python',
        'name': 'python',
    }
    archive = demo / 'lectures'
    browser_file = demo / '_build' / 'lite-content' / browser_path
    extract_images(notebook, archive / 'assets', slug)
    browser_file.parent.mkdir(parents=True, exist_ok=True)
    if browser_path.parent != Path('.'):
        shutil.copytree(demo / 'source' / slug, browser_file.parent, dirs_exist_ok=True)
    browser_notebook = deepcopy(notebook)
    configure_presentation(browser_notebook, slug)
    # Downloads from JupyterLite must still resolve images when opened in Colab.
    for cell in browser_notebook['cells']:
        if cell['cell_type'] == 'markdown':
            cell['source'] = ''.join(cell['source']).replace('](assets/', f']({web_root}/lite/files/assets/')
        for output in cell.get('outputs', []):
            normalize_output_text(output)
    # Lecture 24's two outlines also point at the other half of the lecture.
    if slug in ('lecture-24-part-1', 'lecture-24-part-2'):
        part = '2' if slug.endswith('1') else '1'
        other = f'lecture-24-part-{part}'
        remote = (r'https://colab\.research\.google\.com/github/Qiuzhen(?:Python|Course)/python4data-26fall/'
                  rf'blob/main/source/{other}\.ipynb#scrollTo=[\w-]+')
        section = f'sec{part}'
        label = section if part == '1' else f'{other}-{section}'
        for book, target in (
            (browser_notebook, f'{web_root}/lite/lab/index.html?path={other}.ipynb&section={section}'),
            (notebook, f'{web_root}/{other}/#{label}'),
        ):
            cover = book['cells'][0]
            cover['source'] = re.sub(remote, target, ''.join(cover['source']))
    write_notebook(browser_notebook, browser_file)

    # MyST already displays the module in the breadcrumb and the lecture as H1.
    first_cell = notebook['cells'][0]
    # The two parts share a Colab cover ID. MyST requires project-wide uniqueness.
    if slug == 'lecture-24-part-2':
        first_cell['id'] = f'{slug}-cover'
    if first_cell['cell_type'] == 'markdown':
        cover, separator, contents = ''.join(first_cell['source']).partition('\n---\n\n')
        if (separator and cover.startswith(('## *Module ', '# *面向数据与计算的 Python 编程*',
                                           '# *Python Programming for Data and Computation*'))
                and contents.startswith(('## Contents\n', '## Contents:\n'))):
            first_cell['source'] = reading_contents(contents)

    # MyST attaches a label to the next block. Point back to the heading,
    # not to the first linked chapter beneath it.
    first_cell['source'] = re.sub(
        r'''^(## Contents:?)[ \t]*\n+(<a id=['"]''' + home + r'''['"]></a>)''',
        r'\2\n\1', ''.join(first_cell['source']), flags=re.M,
    )

    # Keep Lecture 24's published URLs and scope the other notebooks' explicit labels.
    replace_anchors(notebook, '' if slug == 'lecture-24-part-1' else f'{slug}-')
    notebook['cells'].insert(0, {
        'cell_type': 'markdown',
        'id': f'{slug}-page-title',
        'metadata': {},
        'source': (
            '---\n'
            f'title: {json.dumps(title, ensure_ascii=False)}\n'
            '---\n'
        ),
    })
    action = '在 Colab 中运行' if slug in NUMPY_CELLS else '在线运行'
    notebook['cells'].insert(1, {
        'cell_type': 'markdown',
        'id': f'{slug}-run-link',
        'metadata': {},
        'source': f'[{action} {title.partition(" · ")[0]}]({run_url}) · [幻灯片放映]({presentation_url})\n',
    })
    write_notebook(notebook, archive / filename)


def main():
    demo = Path(__file__).resolve().parents[1]
    interactive = demo / '_build' / 'lite-content'
    base_path = os.environ.get('BASE_URL', '').rstrip('/')
    web_root = os.environ.get('PUBLIC_SITE_URL', '').rstrip('/') or base_path
    homepage = (demo / 'index.md.in').read_text(encoding='utf-8')
    for slug, title in LECTURES:
        browser_path = Path(f'{slug}.ipynb')
        if (demo / 'source' / slug).is_dir():
            browser_path = Path(slug) / browser_path
        lite_url = f'{web_root}/lite/lab/index.html?path={browser_path.as_posix()}'
        presentation_url = f'{lite_url}&presentation=1'
        run_url = colab_url(slug) if slug in NUMPY_CELLS else lite_url
        prepare_lecture(demo, slug, title, web_root, run_url, presentation_url, browser_path)
        (interactive / f'{slug}.css').unlink(missing_ok=True)
        homepage = homepage.replace('{{run:' + slug + '}}', run_url)
        homepage = homepage.replace('{{slides:' + slug + '}}', presentation_url)

    (demo / 'index.md').write_text(homepage, encoding='utf-8')
    shutil.copytree(demo / 'lectures' / 'assets', interactive / 'assets', dirs_exist_ok=True)
    shutil.copyfile(demo / 'assets' / 'lecture.css', interactive / 'lecture.css')


if __name__ == '__main__':
    main()
