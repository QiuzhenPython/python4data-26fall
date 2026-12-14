"""Install the pinned RISE Lite frontend with the cold-start rendering fix."""

from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen


REVISION = '9d8c4e05c90075965d182528089c1041c7134d69'
CHECKSUM = 'd78b11ad0e43b660dccf02ef5519324a8702239be79c711374f7eb03e8b88eb5'
PATCH = Path(__file__).with_name('rise-lite-rendering.patch')
SLIDE_STYLE = PATCH.parents[1] / 'assets' / 'slide-content.css'


def prepare_source(directory):
    archive = directory / 'rise-lite.tar.gz'
    url = f'https://codeload.github.com/thomasliebig/RISE-lite/tar.gz/{REVISION}'
    with urlopen(url, timeout=45) as response:
        contents = response.read()
    if sha256(contents).hexdigest() != CHECKSUM:
        raise ValueError('Unexpected checksum for the RISE Lite source')
    archive.write_bytes(contents)
    shutil.unpack_archive(archive, directory)
    source = directory / f'RISE-lite-{REVISION}'
    subprocess.run(['patch', '-p1', '-i', str(PATCH.resolve())], cwd=source, check=True)
    shutil.copyfile(SLIDE_STYLE.with_name('notebook-navigation.ts'), source / 'src' / 'notebook-navigation.ts')
    with (source / 'style' / 'index.css').open('a', encoding='utf-8') as stylesheet:
        stylesheet.write('\n' + SLIDE_STYLE.read_text(encoding='utf-8'))
    return source


if __name__ == '__main__':
    with TemporaryDirectory() as temp:
        source = prepare_source(Path(temp))
        subprocess.run([sys.executable, '-m', 'pip', 'install', str(source)], check=True)
