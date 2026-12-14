"""Keep GitHub sources Colab-ready and resolve links for the course site."""

import argparse
import json
from pathlib import Path
import re

ANCHOR = re.compile(r"""<a id=['"]([\w-]+)['"]></a>""")
CONTENTS = re.compile(r'^## Contents:?[ \t]*$', re.M)
LINK = re.compile(r'\]\(#(?P<colab>scrollTo=)?(?P<key>[\w-]+)(?: "anchor:(?P<label>[\w-]+)")?\)')
BACK = '[Back to contents]'


def source(cell):
    return ''.join(cell['source'])


def update(cell, text):
    if text != source(cell):
        cell['source'] = text.splitlines(keepends=True) if isinstance(cell['source'], list) else text


def navigation(notebook, colab=False):
    """Resolve links through cell IDs, retaining sub-targets sharing one cell."""
    cells = notebook['cells']
    markdown = [i for i, c in enumerate(cells) if c['cell_type'] == 'markdown' and source(c).strip()]
    if not markdown or not CONTENTS.search(source(cells[markdown[0]])):
        raise ValueError('Expected a Contents heading in the first Markdown cell')
    cover = markdown[0]
    first = cells[cover]
    home = next((a for a in ANCHOR.findall(source(first)) if a in ('contents', 'lecture-contents')), None)
    if not home:
        home = 'lecture-contents'
        update(first, CONTENTS.sub(r'\g<0>' + f'\n\n<a id="{home}"></a>\n', source(first), count=1))

    anchors, by_label, by_id = {}, {}, {}
    for i in markdown:
        cell = cells[i]
        anchors[i] = ANCHOR.findall(source(cell))
        for label in anchors[i]:
            if label in by_label:
                raise ValueError(f'Duplicate anchor #{label}')
            by_label[label] = i
        for key in (cell.get('id'), cell.get('metadata', {}).get('id')):
            if key and by_id.setdefault(key, i) != i:
                raise ValueError(f'Ambiguous cell ID {key}')

    destinations = {markdown[-1]}
    for i in markdown:
        for link in LINK.finditer(source(cells[i])):
            key = link['key']
            if link['colab']:
                if key not in by_id:
                    raise ValueError(f'Unresolved Colab link #scrollTo={key}')
                target = by_id[key]
                if not anchors[target]:
                    label = f'cell-{key}'
                    update(cells[target], f'<a id="{label}"></a>\n\n' + source(cells[target]))
                    anchors[target].append(label)
                    by_label[label] = target
            elif key in by_label:
                target = by_label[key]
            else:
                # Leave ordinary renderer-generated heading fragments alone.
                if i == cover:
                    raise ValueError(f'Unresolved Contents link #{key}')
                continue
            if target != cover:
                destinations.add(target)

    for i in destinations - {cover}:
        cell = cells[i]
        text = source(cell)
        if BACK + '(#' in text:
            continue
        footer = re.search(r'(?m)^(?:---[ \t]*|\*?✧[^\n]*)\s*\Z', text)
        at = footer.start() if footer else len(text)
        before, after = text[:at], text[at:]
        update(cell, (before.rstrip('\n') + '\n\n' if before.strip() else '') +
               f'{BACK}(#{home})' + ('\n\n' + after if after else '\n' if text.endswith('\n') else ''))

    def rewrite(match):
        key = match['key']
        if match['colab']:
            index = by_id[key]
            label = match['label'] or anchors[index][0]
            if label not in anchors[index]:
                raise ValueError(f'Anchor #{label} does not belong to {key}')
        elif key in by_label:
            label, index = key, by_label[key]
        else:
            return match[0]
        if not colab:
            return f'](#{label})'
        cell = cells[index]
        meta = cell.setdefault('metadata', {})
        ident = meta.get('id') or cell.get('id')
        if not ident:
            raise ValueError(f'Missing cell ID for #{label}')
        meta['id'] = ident
        # The title does not change Colab's URL. MyST and RISE can distinguish
        # two different headings in a single Markdown cell on the return trip.
        title = f' "anchor:{label}"' if len(anchors[index]) > 1 else ''
        return f'](#scrollTo={ident}{title})'

    for i in markdown:
        update(cells[i], LINK.sub(rewrite, source(cells[i])))
    return home


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('paths', nargs='*', type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    for path in args.paths or sorted((root / 'source').glob('lecture-*.ipynb')):
        raw = path.read_text(encoding='utf-8')
        notebook = json.loads(raw)
        navigation(notebook, colab=True)
        if notebook != json.loads(raw):
            indent = len(re.search(r'\n( +)"', raw)[1])
            data = json.dumps(notebook, ensure_ascii=False, indent=indent)
            path.write_text(data + ('\n' if raw.endswith('\n') else ''), encoding='utf-8')
            print(f'Updated {path.name}')


if __name__ == '__main__':
    main()
