"""Protect RISE pagination and referenced images during course publication."""

import json
import re
import subprocess
from urllib.parse import unquote


IMAGE_FORMATS = {'image/png': '.png', 'image/gif': '.gif', 'image/jpeg': '.jpg'}
IMAGE_NAMES = {
    '4e363585-1e0a-4964-a443-fdf49c7b24e1.png': 'scikit-learn-api-workflow.png',
    'k-fold%20Cross%20Validation.png': 'k-fold-cross-validation.png',
}
COURSE_URL = 'https://qiuzhenpython.github.io/python4data-26fall'
IMAGE_URL = COURSE_URL + '/lite/files/assets/'
IMAGE_PATTERN = r'https://qiuzhen(?:python|course)\.github\.io/python4data-26fall/lite/files/assets/'

# A Colab round trip may leave attachment: links without their payloads.
# A downloaded JupyterLite copy instead contains the published asset URLs.
IMAGE_LINK = re.compile(
    r"""(?:!\[[^\n]*?\]\(\s*<?|<img\b[^>]*?\bsrc=["'])(?P<url>"""
    r"""attachment:[^"'<>\n)]+|(?:""" + IMAGE_PATTERN +
    r"""|(?:/[\w.-]+)*/lite/files/assets/)[\w.%-]+)"""
)


def image_name(slug, cell_number, image_number, key, bundle):
    for mime, suffix in IMAGE_FORMATS.items():
        if mime in bundle:
            # Once a URL is public its filename must survive moves and insertions.
            if key in IMAGE_NAMES.values() or re.fullmatch(
                    rf'{re.escape(slug)}-\d+-\d+{re.escape(suffix)}', key):
                return key, mime
            return IMAGE_NAMES.get(key, f'{slug}-{cell_number}-{image_number}{suffix}'), mime
    raise ValueError(f'{slug}: unsupported image attachment {key!r}')


def use_embedded_images(cells):
    """Resolve the course's HTTPS links locally, without fetching remote data."""
    for cell in cells:
        if cell['cell_type'] != 'markdown' or not cell.get('attachments'):
            continue

        def local(match):
            url = match['url']
            key = url.rsplit('/', 1)[-1]
            if url.startswith('attachment:') or key not in cell['attachments']:
                return match[0]
            return match[0][:-len(url)] + 'attachment:' + key

        cell['source'] = IMAGE_LINK.sub(local, ''.join(cell['source']))


def history(root, filename):
    """Read only revisions touching this lecture, newest first, when needed."""
    if not (root / '.git').exists():
        return
    path = f'source/{filename}'

    def git(*args):
        return subprocess.check_output(['git', *args], cwd=root)

    revisions = git('log', '--diff-filter=AM', '--format=%H', '--', path)
    for revision in revisions.decode().splitlines():
        yield json.loads(git('show', f'{revision}:{path}'))['cells']


def slide_type(cell):
    meta = cell.get('metadata', {})
    return meta.get('slideshow', {}).get('slide_type') or meta.get('slide_type')


def cell_id(cell):
    return cell.get('id') or cell.get('metadata', {}).get('id')


def paginate(cells, previous):
    # A single explicit setting makes this a hand-authored deck. An absent
    # setting within that deck means Continue, including after a manual edit.
    if any(map(slide_type, cells)):
        return
    prior = {(cell_id(c), c['cell_type']): slide_type(c) or '-'
             for c in previous if cell_id(c)}
    last = None
    for cell in cells:
        kind = cell['cell_type']
        mark = prior.get((cell_id(cell), kind))
        if mark is None:
            mark = 'fragment' if kind == 'code' and last == 'markdown' else 'slide'
        cell.setdefault('metadata', {}).setdefault('slideshow', {})['slide_type'] = mark
        last = kind


def missing_images(cells):
    for cell in cells:
        if cell['cell_type'] != 'markdown':
            continue
        for match in IMAGE_LINK.finditer(''.join(cell['source'])):
            url = match['url']
            if url.startswith('attachment:') and url.removeprefix('attachment:') in cell.get('attachments', {}):
                continue
            yield cell, url


def recover_images(slug, pending, previous):
    by_id, by_link = {}, {}
    for i, cell in enumerate(previous, 1):
        for j, (key, bundle) in enumerate(cell.get('attachments', {}).items(), 1):
            name, _ = image_name(slug, i, j, key, bundle)
            for link in ('attachment:' + unquote(key), name):
                if cell_id(cell):
                    by_id[cell_id(cell), link] = (key, bundle)
                by_link.setdefault(link, []).append((key, bundle))

    for cell, url in pending:
        link = unquote(url) if url.startswith('attachment:') else url.rsplit('/', 1)[-1]
        image = by_id.get((cell_id(cell), link))
        # Public filenames are unique within a lecture, even after a cell
        # was recreated by Colab. Never guess between duplicate attachments.
        if not image and link in by_link:
            # Do not search even older revisions for a coincidental unique match.
            if len(by_link[link]) > 1:
                raise ValueError(f'{slug}: cannot restore ambiguous image {url} in {cell_id(cell)}')
            image = by_link[link][0]
        if not image:
            yield cell, url
            continue
        key, bundle = image
        if url.startswith('attachment:'):
            key = url.removeprefix('attachment:')
        else:
            cell['source'] = ''.join(cell['source']).replace(url, f'attachment:{key}')
        cell.setdefault('attachments', {}).setdefault(key, bundle)


def protect_notebook(notebook, slug, revisions):
    """Repair the in-memory build input without writing to the source branch."""
    cells = notebook['cells']
    need_layout = not any(map(slide_type, cells))
    use_embedded_images(cells)
    pending = list(missing_images(cells))
    layout = []
    if need_layout or pending:
        for previous in revisions:
            if need_layout and any(map(slide_type, previous)):
                layout = previous
                need_layout = False
            if pending:
                pending = list(recover_images(slug, pending, previous))
            if not need_layout and not pending:
                break
    if pending:
        details = ', '.join(f'{cell_id(c)}: {url}' for c, url in pending)
        raise ValueError(f'{slug}: cannot restore referenced images ({details}). '
                         'Restore the attachments or check out the full Git history.')
    paginate(cells, layout)
