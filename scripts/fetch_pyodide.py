"""Bundle Pyodide and the packages used by the runnable lectures."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
from time import sleep
from urllib.error import URLError
from urllib.request import urlopen


EXTRA_WHEELS = (
    ('ipywidgets', '8.1.9'),
    ('comm', '0.2.3'),
    ('jupyterlab_widgets', '3.0.17'),
    ('openpyxl', '3.1.5'),
    ('et_xmlfile', '2.0.0'),
    ('seaborn', '0.13.2'),
)


def fetch(base, name, checksum=None):
    for attempt in range(3):
        try:
            with urlopen(base + name, timeout=60) as response:
                data = response.read()
            if checksum and sha256(data).hexdigest() != checksum:
                raise ValueError(f'Checksum mismatch for {name}')
            return data
        except (OSError, URLError, ValueError):
            if attempt == 2:
                raise
            sleep(2 ** attempt)


def fetch_extra_wheels(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name, version in EXTRA_WHEELS:
        release = json.loads(fetch('https://pypi.org/pypi/', f'{name}/{version}/json'))
        wheel = next(
            entry for entry in release['urls']
            if entry['filename'].endswith(('-py3-none-any.whl', '-py2.py3-none-any.whl'))
        )
        checksum = wheel['digests']['sha256']
        target = directory / wheel['filename']
        if target.is_file() and sha256(target.read_bytes()).hexdigest() == checksum:
            continue
        target.write_bytes(fetch('', wheel['url'], checksum))


def main():
    root = Path(__file__).resolve().parents[1]
    config = json.loads((root / 'jupyter-lite.json').read_text(encoding='utf-8'))
    kernel = config['jupyter-config-data']['litePluginSettings']['@jupyterlite/pyodide-kernel-extension:kernel']
    base = kernel['pyodideUrl'].rsplit('/', 1)[0] + '/'
    dest = root / 'static' / 'pyodide'
    dest.mkdir(parents=True, exist_ok=True)

    lock_file = dest / 'pyodide-lock.json'
    lock_data = lock_file.read_bytes() if lock_file.is_file() else fetch(base, lock_file.name)
    packages = json.loads(lock_data)['packages']
    files = dict.fromkeys(('pyodide.mjs', 'pyodide.asm.mjs', 'pyodide.asm.wasm', 'python_stdlib.zip'))
    pending = [
        'micropip', 'packaging', 'ipython', 'jedi',
        'numpy', 'scipy', 'sympy', 'matplotlib', 'pandas', 'scikit-learn', 'xgboost',
    ]
    while pending:
        package = re.sub(r'[-_.]+', '-', pending.pop()).lower()
        entry = packages[package]
        if entry['file_name'] not in files:
            files[entry['file_name']] = entry['sha256']
            pending.extend(entry.get('depends', []))

    def cache(entry):
        name, checksum = entry
        target = dest / name
        if target.is_file() and (not checksum or sha256(target.read_bytes()).hexdigest() == checksum):
            return
        target.write_bytes(fetch(base, name, checksum))

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(cache, files.items()))
    lock_file.write_bytes(lock_data)
    print(f'Bundled {len(files)} Pyodide runtime files.')

    fetch_extra_wheels(root / 'pypi')


if __name__ == '__main__':
    main()
