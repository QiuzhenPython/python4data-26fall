#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
export PATH="$PWD/.venv/bin:$PATH"

python scripts/prepare_notebook.py
cp myst.yml.in myst.yml
jupyter book build --site
python scripts/prepare_heading_navigation.py
jupyter book build --html
python scripts/localize_book_styles.py
jupyter lite build --contents _build/lite-content --output-dir _build/html/lite
python scripts/configure_lite_kernel.py

python scripts/render_homepage.py

# Keep direct-link drafts outside the book, search index and public Lab catalog.
python scripts/prepare_preview.py

python scripts/install_course_tools.py

# Keep this origin available for existing browser storage, teacher authorization
# and direct downloads. Only the original Pages deployment forwards visitors.
if [[ "${GITHUB_REPOSITORY_OWNER:-}" == "QiuzhenPython" ]]; then
python - <<'PY'
import os
import re
from pathlib import Path
from urllib.parse import quote

repo = os.environ['GITHUB_REPOSITORY'].split('/')[1]
assert repo in ('python4data-26fall', 'middle101-26fall')
site = Path('_build/html')
target = 'https://qiuzhencourse.github.io/' + repo + '/'
script = """<script id="course-redirect">
(() => {
  'use strict';
  if (location.hostname !== 'qiuzhenpython.github.io') return;
  const url = new URL(location.href);
  const mode = url.searchParams.get('original');
  const key = 'REPO/original-tab';
  let original = mode === '1' || mode === 'teacher';
  try {
    if (original) sessionStorage.setItem(key, '1');
    original ||= sessionStorage.getItem(key) === '1';
  } catch {}
  if (!original) {
    url.hostname = 'qiuzhencourse.github.io';
    location.replace(url.href);
    return;
  }
  if (mode === 'teacher') {
    document.addEventListener('DOMContentLoaded', () => {
      const tip = document.createElement('aside');
      tip.style.cssText = 'position:fixed;inset:auto 10px 12px;z-index:99999;text-align:center;color:white;background:#19334a;padding:10px;border-radius:6px;font:15px/1.6 sans-serif';
      tip.textContent = '已打开原站。请点击教师姓名或「教师登录」完成授权，并在此标签页发布讲义。 ';
      const close = document.createElement('button');
      close.textContent = '知道了';
      close.onclick = () => tip.remove();
      tip.append(close);
      document.body.append(tip);
      setTimeout(() => tip.remove(), 12000);
    });
  }
})();
</script>""".replace('REPO', repo)
count = 0
for page in site.rglob('*.html'):
    rel = page.relative_to(site).as_posix()
    if rel in ('teacher-login.html', '404.html'):
        continue
    html = page.read_text(encoding='utf-8')
    head = re.search(r'<head(?:\s[^>]*)?>', html, re.I)
    if not head:
        print('Retaining HTML fragment:', rel)
        continue
    fallback = '<noscript><meta http-equiv="refresh" content="0;url=' + target + quote(rel) + '"></noscript>'
    meta = re.search(r'<meta[^>]*charset=[^>]*>', html[:1024], re.I)
    pos = meta.end() if meta and meta.start() >= head.end() else head.end()
    page.write_text(html[:pos] + '\n' + script + fallback + '\n' + html[pos:], encoding='utf-8')
    count += 1
for entry in ('index.html', 'lite/lab/index.html', 'jupyterlite-guide/index.html'):
    assert 'id="course-redirect"' in (site / entry).read_text()
print('Enabled forwarding on', count, 'HTML pages')
PY
fi
