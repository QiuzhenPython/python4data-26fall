"""Publish the course homepage using the same lecture list as the book."""

from html import escape
from pathlib import Path
import re
from shutil import copyfile, copytree

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from markupsafe import Markup
import yaml


MODULE_LABELS = ('课程导读', '编程基础', '进阶编程', '科学计算', '数据科学', '深度学习')
LINK = re.compile(r'^- \[([^\]\n]+)\]\(([^)\n]+)\)$', re.MULTILINE)


def paragraph(markdown):
    """Render the homepage descriptions' inline code without accepting raw HTML."""
    parts = re.split(r'`([^`\n]+)`', markdown)
    return Markup(''.join(f'<code>{escape(part)}</code>' if index % 2 else escape(part)
                          for index, part in enumerate(parts)))


def entry_links(text, site):
    links = []
    for label, target in LINK.findall(text):
        slug = None
        if target.startswith('lectures/') and target.endswith('.ipynb'):
            slug = Path(target).stem
            if not (site / slug / 'index.html').is_file():
                raise ValueError(f'Homepage links to a missing lecture: {target}')
            target = f'{slug}/'
        if target.startswith('course-materials/') and not (site / target).is_file():
            raise ValueError(f'Homepage links to a missing course file: {target}')
        if '{{' in target:
            raise ValueError(f'Homepage link did not resolve: {target}')
        links.append({'label': label, 'href': target, 'slug': slug})
    return links


def read_homepage(markdown, site):
    _, frontmatter, content = markdown.split('---\n', 2)
    title = yaml.safe_load(frontmatter)['title']
    opening, *sections = re.split(r'^## ', content, flags=re.MULTILINE)
    details, introduction = opening.strip().split('\n\n', 1)
    teacher, department, semester = details.split(' · ')

    modules = []
    for section in sections:
        heading, _, content = section.partition('\n')
        module, _, name = heading.partition(' · ')
        number = int(module.removeprefix('Module '))
        description, *lecture_sections = re.split(r'^### ', content, flags=re.MULTILINE)
        introductory_text = LINK.sub('', description).strip()
        lectures = []
        for entry in lecture_sections:
            heading, _, content = entry.partition('\n')
            lecture_id, _, name_text = heading.partition(' · ')
            lecture_number = lecture_id.removeprefix('Lecture ')
            links = entry_links(content, site)
            reading = next((link for link in links if link['slug']), None)
            if reading is None:
                preview = next((link for link in links
                                if link['href'].startswith('course-materials/')
                                and link['href'].endswith('.pdf')), None)
                if preview is None:
                    raise ValueError(f'{lecture_id} has no notebook or PDF preview')
                reading = {**preview, 'slug': f'lecture-{lecture_number}'}
            lectures.append({
                'number': lecture_number,
                'name': name_text,
                'description': paragraph(LINK.sub('', content).strip()),
                'reading': reading,
                'actions': [link for link in links if link is not reading],
            })
        modules.append({
            'id': f'module-{number}',
            'number': number,
            'name': name,
            'label': MODULE_LABELS[number],
            'description': paragraph(introductory_text),
            'resources': entry_links(description, site),
            'lectures': lectures,
        })
    return {'title': title, 'teacher': teacher, 'department': department,
            'semester': semester, 'introduction': paragraph(introduction.strip()), 'modules': modules}


def main():
    root = Path(__file__).resolve().parents[1]
    site = root / '_build' / 'html'
    templates = root / 'homepage'
    rendering = Environment(loader=FileSystemLoader(templates), autoescape=select_autoescape(),
                            undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    copytree(root / 'course-materials', site / 'course-materials', dirs_exist_ok=True)
    course = read_homepage((root / 'index.md').read_text(encoding='utf-8'), site)
    html = rendering.get_template('index.html').render(course)
    (site / 'index.html').write_text(html, encoding='utf-8')
    for name in ('jupyterlite-guide', 'colab-guide', 'teacher-guide'):
        guide = site / name
        guide.mkdir(exist_ok=True)
        guide_html = rendering.get_template(f'{name}.html').render(course)
        (guide / 'index.html').write_text(guide_html, encoding='utf-8')
    copytree(templates / 'guide-images', site / 'jupyterlite-guide' / 'images', dirs_exist_ok=True)
    copyfile(templates / 'course-home.css', site / 'course-home.css')
    copyfile(root / 'assets' / 'favicon.png', site / 'course-home-icon.png')


if __name__ == '__main__':
    main()
