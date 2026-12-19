"""Configure the bundled kernel and version the editable course notebooks."""

from hashlib import sha256
import json
from pathlib import Path
import re
from shutil import copyfile

from lecture_runtime import NUMPY_CELLS


def version_notebooks(lite):
    # Keep the public download URLs. Lab lists one version per lecture, alongside
    # any older files the student saved in this browser.
    indexes = {}
    versions = {}
    for index in sorted((lite / 'api' / 'contents').rglob('all.json')):
        listing = json.loads(index.read_text(encoding='utf-8'))
        indexes[index] = listing
        for item in listing['content']:
            if not re.fullmatch(r'lecture-\d+(?:-part-\d+)?\.ipynb', item['name']):
                continue
            path = Path(item['path'])
            source = lite / 'files' / path
            revision = sha256(source.read_bytes()).hexdigest()[:12]
            version = path.with_name(f'{path.stem}-v{revision}.ipynb')
            copyfile(source, lite / 'files' / version)
            versions[path.as_posix()] = version.as_posix()
            item.update(name=version.name, path=version.as_posix())

    # A new catalog URL avoids mixing an old browser-cached index with new paths.
    digest = sha256(json.dumps(versions, sort_keys=True).encode()).hexdigest()[:12]
    catalog = f'all-{digest}.json'
    for index, listing in indexes.items():
        index.with_name(catalog).write_text(json.dumps(listing), encoding='utf-8')
    slides_only = {path: Path(path).stem for path in versions if Path(path).stem in NUMPY_CELLS}
    manifest = {'catalog': catalog, 'paths': versions, 'slidesOnly': slides_only}
    (lite / 'notebook-versions.json').write_text(json.dumps(manifest), encoding='utf-8')


def configure_lab(root, lite):
    # Run before Lab resolves ?path= or restores its workspace. Leave the
    # same versioned catalog for tree and single-document notebook links.
    launcher = (lite / 'config-utils.js').read_text(encoding='utf-8')
    hook = 'const config = await jupyterConfigData();'
    if launcher.count(hook) != 1:
        raise ValueError('Check the JupyterLite configuration hook after upgrading')
    # A cached configuration can point to extension bundles from a prior build.
    launcher = launcher.replace('fetch(liteUrl)', "fetch(liteUrl, { cache: 'reload' })")
    resolver = (root / 'assets' / 'notebook-versions.js').read_text(encoding='utf-8')
    launcher = launcher.replace(hook, hook + '\n  await selectCourseVersion(config);')
    launcher += '\n' + resolver
    revision = sha256(launcher.encode()).hexdigest()[:12]
    filename = f'course-config-{revision}.js'
    (lite / filename).write_text(launcher, encoding='utf-8')
    index = lite / 'lab' / 'index.html'
    html, count = re.subn(r"\.\./(?:config-utils\.js(?:\?[^']*)?|course-config-[a-f0-9]+\.js)'",
                          f"../{filename}'", index.read_text(encoding='utf-8'))
    if count != 1:
        raise ValueError('Cannot locate the JupyterLite Lab launcher')
    copyfile(root / 'assets' / 'notebook-marker.css', lite / 'notebook-marker.css')
    marker = '<link rel="stylesheet" href="../notebook-marker.css">'
    if marker not in html:
        html = html.replace('</head>', marker + '\n  </head>', 1)
    index.write_text(html, encoding='utf-8')
    for app in ('notebooks', 'tree', 'edit'):
        page = lite / app / 'index.html'
        if not page.exists():
            continue
        page_html = re.sub(r"\.\./(?:config-utils\.js(?:\?[^']*)?|course-config-[a-f0-9]+\.js)'",
                           f"../{filename}'", page.read_text(encoding='utf-8'))
        page.write_text(page_html, encoding='utf-8')


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    lite = root / '_build' / 'html' / 'lite'
    config_file = lite / 'jupyter-lite.json'
    config = json.loads(config_file.read_text(encoding='utf-8'))
    plugin = '@jupyterlite/pyodide-kernel-extension:kernel'
    settings = config['jupyter-config-data'].setdefault('litePluginSettings', {})
    if (lite / 'static' / 'pyodide' / 'pyodide.mjs').is_file():
        url = './static/pyodide/pyodide.mjs'
    else:
        defaults = json.loads((root / 'jupyter-lite.json').read_text(encoding='utf-8'))
        url = defaults['jupyter-config-data']['litePluginSettings'][plugin]['pyodideUrl']
    settings.setdefault(plugin, {})['pyodideUrl'] = url
    config_file.write_text(json.dumps(config, indent=2) + '\n', encoding='utf-8')
    version_notebooks(lite)
    configure_lab(root, lite)
