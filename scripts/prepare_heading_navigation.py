"""Prepare MyST's notebook headings and shared course stylesheet."""

from collections import defaultdict
import json
from pathlib import Path
from urllib.parse import quote

import yaml


def walk(nodes):
    for node in nodes:
        yield node
        yield from walk(node.get('children', []))


def heading_text(node):
    return node.get('value') or node.get('alt') or ''.join(map(heading_text, node.get('children', [])))


def main():
    root = Path(__file__).resolve().parents[1]
    config_path = root / 'myst.yml'
    config = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    notebooks = {item['file']: item for item in walk(config['project']['toc'])
                 if item.get('file', '').endswith('.ipynb')}
    selectors = defaultdict(list)
    for path in sorted((root / '_build' / 'site' / 'content').glob('*.json')):
        document = json.loads(path.read_text(encoding='utf-8'))
        if document['kind'] != 'Notebook':
            continue
        entry = notebooks.pop(document['location'].lstrip('/'), None)
        if entry is None:
            continue
        links = []
        for node in walk(document['mdast']['children']):
            # H1 is the page title. List its first two section levels in the sidebar.
            if node['type'] != 'heading' or not 2 <= node['depth'] <= 3:
                continue
            fragment = quote(node['html_id'], safe='')
            url = f'/{document["slug"]}/#{fragment}'
            links.append({'title': heading_text(node), 'url': url, 'open_in_same_tab': True})
            selectors[node['depth'] - 1].append(f'[href$={json.dumps(url)}]')

        entry.setdefault('children', []).extend(links)

    if notebooks:
        raise ValueError(f'MyST did not build these notebooks: {", ".join(notebooks)}')

    stylesheet = root / '_build' / 'course-site.css'
    rules = ['''.myst-primary-sidebar-toc :is(a.myst-toc-item, .myst-toc-item > :is(a, div)[title]) {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.course-toc-tooltip {
  position: fixed;
  z-index: 60;
  box-sizing: border-box;
  width: max-content;
  max-width: min(28rem, calc(100vw - 1rem));
  padding: 0.4rem 0.65rem;
  border: 1px solid var(--myst-color-border);
  border-radius: 0.375rem;
  background: var(--myst-color-surface);
  color: var(--myst-color-text);
  box-shadow: 0 4px 14px rgb(0 0 0 / 0.16);
  font-size: 0.875rem;
  line-height: 1.35;
  overflow-wrap: anywhere;
}''']
    for level, attributes in sorted(selectors.items()):
        selector = ',\n'.join(f'.myst-primary-sidebar-toc a{attribute}' for attribute in attributes)
        rules.append(f'{selector} {{\n'
                     f'  padding-inline-start: {0.5 + (level - 1) * 0.5}rem;\n'
                     '  padding-block: 0.25rem;\n'
                     '  font-size: 0.875rem;\n'
                     '  line-height: 1.35;\n'
                     '}\n')
    rules.append('''/* Use the hidden outline's space on lecture reading pages. */
@media (min-width: 1024px) {
  article.article-grid:has(> .myst-jp-nb-block a[href*="/lite/lab/index.html?path="][href$="presentation=1"])
    > :is(.myst-fm-block, .myst-jp-nb-block) {
    grid-column-end: page-inset-end;
  }
}''')
    rules.append((root / 'assets' / 'notebook-marker.css').read_text(encoding='utf-8'))
    stylesheet.write_text('\n'.join(rules), encoding='utf-8')
    config['site']['options']['style'] = str(stylesheet.relative_to(root))
    config_path.write_text(yaml.safe_dump(config, allow_unicode=True, sort_keys=False), encoding='utf-8')


if __name__ == '__main__':
    main()
