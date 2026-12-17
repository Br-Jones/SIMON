"""Keep section navigation and existing DOM API hooks intact."""
import re
import unittest
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

class PortalParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids=[]
        self.pages=[]
        self.nav=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a:self.ids.append(a['id'])
        if 'data-page' in a:self.pages.append(a['data-page'])
        if 'data-nav' in a:self.nav.append(a['data-nav'])

class PortalTests(unittest.TestCase):
    def test_sections_and_script_bindings(self):
        html=(Path(__file__).resolve().parents[1]/'web'/'index.html').read_text(encoding='utf-8')
        p=PortalParser();p.feed(html)
        self.assertEqual(p.pages,['overview','chat','tasks','knowledge','home','timers','benchmarks','settings'])
        self.assertEqual(p.pages,p.nav)
        self.assertTrue(all(n==1 for n in Counter(p.ids).values()))
        self.assertFalse(set(re.findall(r"\$\('([^']+)'\)",html))-set(p.ids))
        for path in ['/api/chat','/api/tasks','/api/home/state','/api/home/action','/api/knowledge','/api/benchmark','/api/timers','/api/privacy']:
            self.assertIn(path,html)

if __name__=='__main__':unittest.main()
