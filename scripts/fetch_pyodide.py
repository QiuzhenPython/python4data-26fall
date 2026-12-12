"""Bundle Pyodide and the packages used by the runnable lectures."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
from time import sleep
from urllib.error import URLError
from urllib.request import urlopen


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
        'numpy', 'scipy', 'sympy', 'matplotlib', 'pandas', 'scikit-learn',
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


if __name__ == '__main__':
    main()
