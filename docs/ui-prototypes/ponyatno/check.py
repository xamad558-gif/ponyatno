"""Small structural checks for the standalone concept pages."""
from html.parser import HTMLParser
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).parent
PAGES = sorted(ROOT.glob('0*.html'))


class Scan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.links = []
        self.root = None
        self.ru = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'html':
            self.root = attrs
        if 'id' in attrs:
            self.ids.append(attrs['id'])
        if tag == 'a' and attrs.get('href', '').startswith('#'):
            self.links.append(attrs['href'][1:])
        if attrs.get('lang') == 'ru':
            self.ru += 1


assert len(PAGES) == 5, f'Expected 5 concepts, found {len(PAGES)}'
assert (ROOT / 'index.html').exists()
for path in PAGES:
    html = path.read_text(encoding='utf-8')
    scan = Scan()
    scan.feed(html)
    assert scan.root == {'lang': 'ar', 'dir': 'rtl'}, path.name
    assert len(scan.ids) == len(set(scan.ids)), f'Duplicate IDs in {path.name}'
    assert set(scan.links) <= set(scan.ids), f'Broken anchor in {path.name}: {set(scan.links) - set(scan.ids)}'
    assert scan.ru > 0, f'Missing Russian language isolation in {path.name}'
    assert '@media(max-width:760px)' in html, f'Missing mobile layout in {path.name}'
    assert 'prefers-reduced-motion' in html, f'Missing motion preference in {path.name}'
    assert 'aria-live' in html, f'Missing live feedback in {path.name}'
    scripts = re.findall(r'<script>(.*?)</script>', html, re.DOTALL)
    assert len(scripts) == 1, f'Expected one interaction script in {path.name}'
    result = subprocess.run(['node', '--check', '-'], input=scripts[0], text=True, encoding='utf-8', capture_output=True)
    assert result.returncode == 0, f'Invalid JavaScript in {path.name}: {result.stderr}'
print('PASSED: five concepts, gallery, RTL, anchors, IDs, language, mobile CSS, motion, feedback, JavaScript syntax')
