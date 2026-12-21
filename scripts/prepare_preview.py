"""Build direct-link lecture previews after the book and Lite indexes are final."""

from copy import deepcopy
from hashlib import sha256
from html import escape
from http.client import HTTPException
import json
import re
from urllib.request import urlopen
from pathlib import Path
from shutil import copyfile
from string import Template

import nbformat
from nbconvert import HTMLExporter
from pygments.formatters import HtmlFormatter

from lecture_runtime import colab_url, configure_presentation
from notebook_navigation import navigation
from notebook_protection import COURSE_URL, IMAGE_URL, history, protect_notebook
from prepare_notebook import (LECTURES, extract_images, normalize_output_text,
                              reading_contents, write_notebook)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / '_build' / 'html'
LITE = OUTPUT / 'lite'
PREVIEWS = {
    # Lectures 30 and 31 are public; these entries only serve their classroom data.
    'lecture-30': [('lecture30_cats_dogs_4x.zip', '课堂数据')],
    'lecture-31': [('pg2701.txt', '《白鲸》'), ('aclImdb_v1.tar.gz', 'IMDb')],
}
IMDB_SHA256 = 'c40f74a18d3b61f90feba1e17730e0d38e8b97c05fde7008942e91923d1658fe'


def copy_data(slug, filename, destination):
    """Keep the large Stanford archive out of Git and the shared Lite bundle."""
    source = ROOT / 'data' / filename
    target = destination / filename
    if filename != 'aclImdb_v1.tar.gz':
        copyfile(source, target)
        return
    if source.exists() and sha256(source.read_bytes()).hexdigest() == IMDB_SHA256:
        copyfile(source, target)
        return
    # The last successful Pages artifact is a fallback during upstream outages.
    urls = [f'https://ai.stanford.edu/~amaas/data/sentiment/{filename}',
            f'{COURSE_URL}/{slug}/{filename}']
    for url in [*urls, urls[0]]:
        try:
            with urlopen(url, timeout=120) as response:
                data = response.read()
            if sha256(data).hexdigest() == IMDB_SHA256:
                target.write_bytes(data)
                return
            print(f'Checksum mismatch for {url}')
        except (OSError, HTTPException) as error:
            print(f'Could not retrieve {url}: {error}')
    raise RuntimeError('No verified copy of the Stanford IMDb corpus is available.')


def make_slides(book, slug):
    """Use the course RISE runtime with its own versioned catalog for this link."""
    slides = deepcopy(book)
    slides['metadata']['kernelspec'] = {
        'name': 'python', 'language': 'python', 'display_name': 'Python (Pyodide)'
    }
    configure_presentation(slides, slug)
    for cell in slides['cells']:
        for output in cell.get('outputs', []):
            normalize_output_text(output)
    filename = slug + '.ipynb'
    payload = json.dumps(slides, ensure_ascii=False).encode()
    revision = sha256(payload).hexdigest()[:12]
    version = f'{slug}-v{revision}.ipynb'
    (LITE / 'files' / version).write_bytes(payload)

    directory = LITE / 'api' / 'contents'
    listing = json.loads((directory / 'all.json').read_bytes())
    # Reuse the site's current Jupyter Contents schema, without changing its index.
    example = next(row for row in listing['content'] if row['type'] == 'notebook')
    listing['content'] = [dict(example, name=version, path=version, size=len(payload))]
    catalog = f'all-preview-{revision}.json'
    write_notebook(listing, directory / catalog)
    write_notebook({
        'catalog': catalog, 'paths': {filename: version}, 'slidesOnly': {filename: slug}
    }, LITE / f'{slug}-preview.json')
    return f'{COURSE_URL}/lite/lab/index.html?path={filename}&presentation=1&preview={slug}'


def make_reader(book, slug, slides_url, destination):
    """Render saved cells only. Do not execute code or generate book metadata."""
    cover = book['cells'][0]
    text = ''.join(cover['source'])
    title = next(line[2:] for line in text.splitlines() if line.startswith('# Lecture '))
    cover['source'] = reading_contents('## Contents\n' + text.split('## Contents\n', 1)[1])
    # The sidebar uses each cover's resolved anchors, never the public book TOC.
    entries = re.findall(r'^#### (.+?) \[(.+?)\]\(#([\w-]+)\)', text, re.M)
    sidebar = [f'<a href="#top">{escape(slug.replace("-", " ").title())} · Contents</a>']
    sidebar.extend(f'<a href="#{anchor}">{escape(prefix)} {escape(label)}</a>'
                   for prefix, label, anchor in entries)
    downloads = [f'<a href="{escape(name)}" download>{escape(label)}</a>'
                 for name, label in PREVIEWS[slug]]
    exporter = HTMLExporter(template_name='basic', exclude_input_prompt=True,
                            exclude_output_prompt=True)
    body, _ = exporter.from_notebook_node(nbformat.reads(json.dumps(book), as_version=4))
    template = Template((ROOT / 'assets' / 'preview.html').read_text(encoding='utf-8'))
    page = template.substitute(
        marker_styles=(ROOT / 'assets' / 'notebook-marker.css').read_text(encoding='utf-8'),
        title=escape(title), course=COURSE_URL, slides=escape(slides_url),
        colab=escape(colab_url(slug)), downloads='\n    '.join(downloads), body=body,
        sidebar='\n    '.join(sidebar),
        highlighting=HtmlFormatter(style='friendly').get_style_defs('.highlight'),
    )
    (destination / 'index.html').write_text(page, encoding='utf-8')


def publish_preview(slug):
    destination = OUTPUT / slug
    destination.mkdir(exist_ok=True)
    for filename, _ in PREVIEWS[slug]:
        copy_data(slug, filename, destination)
    if slug in dict(LECTURES):
        return  # Once listed, keep the data URL but let the book own the page.

    filename = slug + '.ipynb'
    book = json.loads((ROOT / 'source' / filename).read_bytes())
    protect_notebook(book, slug, history(ROOT, filename))
    navigation(book)
    # Files added after JupyterLite builds are accessible by URL only.
    extract_images(book, LITE / 'files' / 'assets', slug)
    for cell in book['cells']:
        if cell['cell_type'] == 'markdown':
            cell['source'] = ''.join(cell['source']).replace('](assets/', '](' + IMAGE_URL)
    slides_url = make_slides(book, slug)
    make_reader(book, slug, slides_url, destination)


if __name__ == '__main__':
    for slug in PREVIEWS:
        publish_preview(slug)
