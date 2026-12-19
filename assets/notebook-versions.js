// Local files and checkpoints belong to their original paths. Only resolve the
// launch URL, so even a tab left open during a release can save its own work.
async function selectCourseVersion(config) {
  const query = new URLSearchParams(window.location.search);
  const preview = query.get('preview') || '';
  // Unlisted slides have a separate manifest and contents catalog. A regular
  // Lab session never loads them or sees them in the course file browser.
  const manifest = new URL(/^lecture-\d+$/.test(preview)
    ? preview + '-preview.json' : 'notebook-versions.json', import.meta.url);
  let versions;
  try {
    const response = await fetch(manifest, { cache: 'no-store' });
    if (!response.ok) throw new Error(response.statusText);
    versions = await response.json();
  } catch (error) {
    console.warn('Course versions unavailable. Opening the regular file browser.', error);
    return;
  }

  config.contentsAllJsonFile = versions.catalog;
  const url = new URL(window.location.href);
  const path = url.searchParams.get('path') || url.searchParams.get('lecture');
  if (!path) return;

  // Both the original course link and bookmarks from older releases work.
  const original = path.replace(/-v[0-9a-f]{12}\.ipynb$/, '.ipynb');
  let current = versions.paths[original];
  if (typeof current !== 'string') return;
  // Legacy run links for deep learning now lead to the reading page.
  // Keep the underlying notebook for presentations and existing personal files.
  const slug = versions.slidesOnly?.[original];
  const mode = url.searchParams.get('presentation') ?? url.searchParams.get('rise') ?? '';
  if (slug && !/^(1|true|yes)$/i.test(mode)) {
    window.location.replace(new URL('../../' + slug + '/', url));
    return;
  }
  // A user explicitly selected a local RISE copy. The public catalog stays
  // unchanged. Remove the one-time choice from the address bar.
  const saved = url.searchParams.get('saved');
  url.searchParams.delete('saved');
  if (saved && saved.replace(/-v[0-9a-f]{12}\.ipynb$/, '.ipynb') === original) current = saved;
  // Lab removes "path" after opening a file. Keep a target for reloads and RISE.
  url.searchParams.set('lecture', current);
  url.searchParams.set('path', current);
  history.replaceState(history.state, '', url);
}
