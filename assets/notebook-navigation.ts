import { MarkdownCell } from '@jupyterlab/cells';
import type { NotebookPanel } from '@jupyterlab/notebook';
import type Reveal from 'reveal.js';

// JupyterLab rewrites IDs on sanitized Markdown. RISE clones must not keep
// document IDs, and another open notebook can use exactly the same labels.
function destination(cell: HTMLElement, label: string): HTMLElement {
  const marker = cell.querySelector<HTMLElement>(
    'a[data-jupyter-id="' + label + '"],a[data-course-anchor="' + label + '"],a[id="' + label + '"]'
  );
  if (label === 'contents' || label === 'lecture-contents') {
    const title = Array.from(cell.querySelectorAll<HTMLElement>('.jp-RenderedMarkdown h2'))
      .find(node => /^Contents\b/.test(node.textContent?.trim() ?? ''));
    if (title) return title;
  }
  return marker?.closest<HTMLElement>('h1,h2,h3,h4,h5,h6') ?? marker ?? cell;
}

export function installNavigation(panel: NotebookPanel, root: HTMLElement, deck?: Reveal.Api): void {
  const notebook = panel.content;
  const jump = (label: string): boolean => {
    if (!/^[\w-]+$/.test(label)) return false;
    const anchor = new RegExp(`<a id=["']${label}["']></a>`);
    const index = notebook.widgets.findIndex(cell =>
      cell instanceof MarkdownCell && anchor.test(cell.model.sharedModel.getSource()));
    if (index < 0) return false;
    const cell = notebook.widgets[index];
    if (!deck) {
      notebook.activeCellIndex = index;
      void notebook.scrollToCell(cell, 'start').then(() => requestAnimationFrame(() =>
        destination(cell.node, label).scrollIntoView({block: 'start'})));
      return true;
    }

    const clone = root.querySelector<HTMLElement>('[data-rise-lite-cell-index="' + index + '"]');
    const section = clone?.closest('section');
    if (!section || !clone || clone.closest('aside.notes')) return false;
    const { h, v } = deck.getIndices(section);
    const fragment = Number(clone.dataset.fragmentIndex ?? -1);
    deck.slide(h, v ?? 0, fragment);
    requestAnimationFrame(() => {
      if (!section.classList.contains('present')) return;
      const target = destination(clone, label);
      const delta = target.getBoundingClientRect().top - section.getBoundingClientRect().top;
      section.scrollTop = Math.max(0, section.scrollTop + delta - 16);
    });
    return true;
  };

  root.addEventListener('click', event => {
    if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey ||
        event.altKey || event.shiftKey || !(event.target instanceof Element)) return;
    const link = event.target.closest<HTMLAnchorElement>('.jp-RenderedMarkdown a[href^="#"]');
    if (!link || link.classList.contains('anchor-link') || !jump(link.hash.slice(1))) return;
    event.preventDefault();
    event.stopPropagation();
  }, true);

  // A link between lecture parts should stay in the current viewing mode.
  const query = new URLSearchParams(window.location.search);
  const section = query.get('section');
  const requested = query.get('lecture') || query.get('path');
  if (section && requested === panel.context.path && !!deck === (query.get('presentation') === '1')) {
    if (deck) jump(section);
    else void panel.context.ready.then(() => requestAnimationFrame(() => {
      if (!panel.isDisposed) jump(section);
    }));
  }
  if (deck) {
    root.querySelectorAll<HTMLAnchorElement>('.jp-RenderedMarkdown a[href*="&section="]').forEach(link => {
      const url = new URL(link.href);
      if (url.origin === location.origin && url.pathname.endsWith('/lite/lab/index.html')) {
        url.searchParams.set('presentation', '1');
        link.href = url.href;
        link.target = '_blank';
        link.rel = 'noopener';
      }
    });
    const home = notebook.widgets[0]?.model.sharedModel.getSource()
      .match(/<a id=['"](lecture-contents|contents)['"]><\/a>/)?.[1];
    if (!home) return;
    const button = document.createElement('button');
    button.className = 'rise-lite-contents';
    button.textContent = 'Back to contents';
    button.onclick = () => { jump(home); button.blur(); };
    root.appendChild(button);
  }
}
