"""Install the course UI after both the public catalog and preview catalogs exist."""
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
from shutil import copyfile

from notebook_protection import IMAGE_PATTERN, IMAGE_FORMATS

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / '_build/html'
LITE = SITE / 'lite'
ASSETS = ROOT / 'assets'


def blob_id(data):
    return sha1(b'blob %d\0' % len(data) + data).hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')


def add_sources(manifest):
    # Keep the pre-existing editable filenames and their hashes exactly as built.
    # Do not merge private-link previews into the public lecture list.
    data = json.loads(manifest.read_bytes())
    sources = {}
    for path, version in data['paths'].items():
        name = Path(path).name
        assert re.fullmatch(r'lecture-\d\d(?:-part-\d+)?\.ipynb', name)
        raw = (ROOT / 'source' / name).read_bytes()
        nb = json.loads(raw)
        meta = nb['metadata']
        payload = (LITE / 'files' / version).read_bytes()
        assert version.endswith('-v' + sha256(payload).hexdigest()[:12] + '.ipynb')
        images = {}
        for filename in set(re.findall(IMAGE_PATTERN + r'([\w.%-]+)', payload.decode())):
            asset = LITE / 'files/assets' / filename
            if not asset.is_file() or asset.suffix not in IMAGE_FORMATS.values():
                continue
            images[filename] = {'digest': sha256(asset.read_bytes()).hexdigest(),
                                'mime': next(k for k, v in IMAGE_FORMATS.items() if v == asset.suffix)}
        entry = {'sha': blob_id(raw), 'path': 'source/' + name,
                 'kernel': {k: meta[k] for k in ('kernelspec', 'language_info') if k in meta},
                 'images': images}
        if name.startswith('lecture-24-part-'):
            link = re.search(r'https://colab\.research\.google\.com/github/Qiuzhen(?:Python|Course)/'
                             r'python4data-26fall/blob/main/source/lecture-24-part-[12]\.ipynb#scrollTo=[\w-]+',
                             ''.join(nb['cells'][0]['source']))
            if link:
                entry['otherPart'] = link[0]
        sources[path] = entry
    data['sources'] = sources
    write(manifest, data)


def inject(page, tags):
    html = page.read_text(encoding='utf-8')
    html = re.sub(r'<!-- p4d-tools:start -->.*?<!-- p4d-tools:end -->\n?', '', html, flags=re.S)
    if '</head>' not in html:
        raise ValueError(f'Missing HTML head in {page}')
    block = '<!-- p4d-tools:start -->\n' + tags + '\n<!-- p4d-tools:end -->\n'
    page.write_text(html.replace('</head>', block + '</head>', 1), encoding='utf-8')


def main():
    for manifest in [LITE / 'notebook-versions.json', *LITE.glob('lecture-*-preview.json')]:
        add_sources(manifest)
    config = LITE / 'jupyter-lite.json'
    settings = json.loads(config.read_bytes())
    settings['jupyter-config-data']['exposeAppInBrowser'] = True
    write(config, settings)
    files = ['teacher-ui.js', 'teacher-ui.css', 'github-save.css', 'github-save.js',
             'lecture-updates.css', 'lecture-updates.js', 'colab-updates.js', 'publish-notebook.js']
    revision = sha256(b''.join((ASSETS / f).read_bytes() for f in files)).hexdigest()[:12]
    for name in files:
        src = ASSETS / name
        text = src.read_text(encoding='utf-8').replace('?v=COURSE', '?v=' + revision)
        (LITE / name).write_text(text, encoding='utf-8')
    copyfile(ROOT / 'teacher-login.html', SITE / 'teacher-login.html')
    lite_tags = (f'<link rel="stylesheet" href="../teacher-ui.css?v={revision}">\n'
                 f'<link rel="stylesheet" href="../github-save.css?v={revision}">\n'
                 f'<link rel="stylesheet" href="../lecture-updates.css?v={revision}">\n'
                 f'<script type="module" src="../github-save.js?v={revision}"></script>')
    entries = set()
    for page in LITE.glob('*/index.html'):
        if 'id="jupyter-lite-main"' in page.read_text(encoding='utf-8'):
            inject(page, lite_tags)
            entries.add(page.parent.name)
    if not {'lab','notebooks','tree','edit','consoles','repl'}.issubset(entries):
        raise ValueError(f'Unexpected JupyterLite entry points: {entries}')
    for page in [SITE / 'index.html', *SITE.glob('*-guide/index.html'), *SITE.glob('lecture-*/index.html')]:
        prefix = '' if page.parent == SITE else '../'
        scripts = []
        if page.parent in (SITE, SITE / 'teacher-guide'):
            scripts += [f'<link rel="stylesheet" href="{prefix}lite/teacher-ui.css?v={revision}">',
                        f'<script type="module" src="{prefix}lite/teacher-ui.js?v={revision}"></script>']
        scripts += [f'<link rel="stylesheet" href="{prefix}lite/lecture-updates.css?v={revision}">',
                    f'<script type="module" src="{prefix}lite/colab-updates.js?v={revision}"></script>']
        inject(page, '\n'.join(scripts))


if __name__ == '__main__':
    main()
