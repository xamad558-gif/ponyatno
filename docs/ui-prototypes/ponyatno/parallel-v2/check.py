"""Structural and content checks for the Parallel micro-lesson."""
from html.parser import HTMLParser
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).parent
FILES = sorted(ROOT.glob('0*.html'))
EXPECTED = {f'{i:02d}-{name}.html' for i,name in enumerate(['home','lesson','vocabulary','verb','grammar','teacher','review-mobile'],1)}


class Scan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.root = None
        self.ids = []
        self.links = []
        self.current = 0

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == 'html':
            self.root = attrs
        if 'id' in attrs:
            self.ids.append(attrs['id'])
        if tag == 'a':
            self.links.append(attrs.get('href',''))
            if attrs.get('aria-current') == 'page':
                self.current += 1


assert {p.name for p in FILES} == EXPECTED
assert (ROOT/'index.html').exists()
for path in FILES:
    source = path.read_text(encoding='utf-8')
    scan = Scan()
    scan.feed(source)
    assert scan.root == ({'lang':'ru','dir':'ltr'} if path.name == '06-teacher.html' else {'lang':'ar','dir':'rtl'}), path.name
    assert len(scan.ids) == len(set(scan.ids)), f'Duplicate IDs: {path.name}'
    assert scan.current == 1, f'Current navigation state: {path.name}'
    assert all(href and href != '#' and (ROOT/href.split('#')[0]).exists() for href in scan.links), f'Broken/placeholder link: {path.name}'
    assert 'في المكتبة' in source or path.name == '06-teacher.html', f'Lesson topic missing: {path.name}'
    assert 'prefers-reduced-motion' in source and '@media(max-width:500px)' in source, path.name
    for script in re.findall(r'<script>(.*?)</script>',source,re.DOTALL):
        result = subprocess.run(['node','--check','-'],input=script,text=True,encoding='utf-8',capture_output=True)
        assert result.returncode == 0, f'JS error in {path.name}: {result.stderr}'

lesson=(ROOT/'02-lesson.html').read_text(encoding='utf-8')
grammar=(ROOT/'05-grammar.html').read_text(encoding='utf-8')
review=(ROOT/'07-review-mobile.html').read_text(encoding='utf-8')
verb=(ROOT/'04-verb.html').read_text(encoding='utf-8')
vocab=(ROOT/'03-vocabulary.html').read_text(encoding='utf-8')
assert re.search(r'data-answer="correct"[^>]*>في المكتبة', lesson)
assert 'data-answer="correct"' in grammar and 'библиоте́ке' in grammar and 'библиоте́ку' in grammar
assert 'cards=[[' in review and 'библиоте́ка' in review and 'кни́га' in review
assert 'next.focus()' in review and 'reveal.focus()' in review
assert 'أساس الفعل' in verb and 'هو يقرأ / هي تقرأ' in verb
assert "normalize('NFD').replace(/\\u0301/g,'')" in vocab
assert '<p lang="ar" dir="rtl">أقرأ كتابًا في المكتبة.</p>' in (ROOT/'01-home.html').read_text(encoding='utf-8')
assert '<span class="eyebrow" lang="ar" dir="rtl">اسم مؤنث</span>' in vocab
assert '<span class="eyebrow" lang="ar" dir="rtl">الجملة المركزية</span>' in verb
assert '<span class="eyebrow" lang="ar" dir="rtl">بالروسية</span>' in review
print('PASSED: seven pages, links, navigation, RTL/LTR, IDs, coherent lesson, answer keys, responsive CSS, JS syntax')
