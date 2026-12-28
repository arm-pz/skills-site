"""Compose shared layouts on the staged HTML, after generation and before hashing."""
from html import escape, unescape
from pathlib import Path
import json
import re

TOOLS = {"check", "prose", "seo-check", "resume", "list", "map"}
NAV = [("skills", "Skills"), ("workflows", "Workflows"), ("checks", "Free tools"),
       ("mods", "Mods"), ("story", "Story"), ("notes", "Notes"), ("mcp", "MCP"),
       ("work", "Work with us")]


def navigation(current):
    items = []
    for slug, name in NAV:
        active = ' aria-current="page"' if slug == current else ''
        items.append(f'<a href="/{slug}/"{active}>{name}</a>')
    return '<div class="nav-links" id="sections">' + '\n'.join(items) + '</div>'


def route(flow, example=False):
    items = []
    for step in flow["steps"]:
        links = ' <span>or</span> '.join(
            f'<a href="/{escape(name)}/">{escape(name)}</a>' for name in step["skills"])
        optional = '<small>Optional</small>' if step.get("optional") else ''
        items.append(f'<li>{links}{optional}</li>')
    slug = escape(flow["slug"])
    heading = (f'Example route · <a href="/workflows/{slug}/">{escape(flow["title"])}</a>'
               if example else 'Route overview')
    return (f'<aside class="blueprint"><h2>{heading}</h2><ol>{"".join(items)}</ol>'
            '</aside>')


def decorate(html, slug, flows):
    if '/assets/site.css' not in html and '/assets/skill.css' not in html:
        return html
    root = slug.split('/')[0]
    kind = 'tool' if root in TOOLS else root or 'home'
    if 'class="sk-hero"' in html:
        kind = 'skill'
    if '/assets/skill.css' in html:
        kind = 'manual'
    if 'data-workshop=' in html:
        return html
    html = html.replace('<body', f'<body data-workshop="{escape(kind)}"', 1)
    if kind == 'manual':
        return html.replace('</head>', '<link rel="stylesheet" href="/assets/manual-workshop.css">\n</head>', 1)
    html = html.replace('</head>', '<link rel="stylesheet" href="/assets/workshop.css">\n'
                        '<script defer src="/assets/workshop.js"></script>\n</head>', 1)
    html = re.sub(r'<div class="nav-links">.*?</div>', navigation(root), html, count=1, flags=re.S)
    html = re.sub(r'<script>if\(!matchMedia\([^<]+classList.add\("fx"\)</script>', '', html)
    if kind == 'skill':
        def with_copy(match):
            prompt = match[1]
            return (f'<code class="runp-say" id="try-prompt">{prompt}</code>'
                    f'<button type="button" class="btn copy-prompt" data-copy="{escape(unescape(prompt))}" '
                    'data-copy-from="try-prompt">Copy prompt</button>')
        html = re.sub(r'<code class="runp-say">([^<]+)</code>', with_copy, html, count=1)
        html = html.replace('<div class="install-line">', '<div class="install-line"><h2>Install</h2>', 1)
    if slug == 'workflow-router' and 'build-a-skill' in flows:
        html = html.replace('<!-- gen:run:start -->', route(flows['build-a-skill'], True) + '\n<!-- gen:run:start -->', 1)
    if slug.startswith('workflows/') and slug.split('/')[1] in flows:
        html = html.replace('</header>', '</header><div class="wrap">' + route(flows[slug.split('/')[1]]) + '</div>', 1)
    return html


def render(root):
    root = Path(root)
    flows = {w["slug"]: w for w in json.loads((root / 'map/skills.json').read_text(encoding='utf8'))['workflows']}
    for path in root.rglob('*.html'):
        raw = path.read_text(encoding='utf8')
        slug = path.parent.relative_to(root).as_posix() if path.parent != root else ''
        result = decorate(raw, slug if path.name == 'index.html' else path.stem, flows)
        if raw != result:
            path.write_text(result, encoding='utf8')


if __name__ == '__main__':
    render('dist')
