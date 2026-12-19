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
