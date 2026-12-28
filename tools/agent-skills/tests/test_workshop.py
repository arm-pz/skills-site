import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/agent-skills"))
import workshop


class WorkshopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = json.loads((ROOT / 'site/skills.json').read_text(encoding='utf8'))
        cls.flows = {f["slug"]: f for f in data["workflows"]}

    def test_pages_retain_install_commands_and_metadata(self):
        for slug in ('', 'skills', 'workflows', 'workflow-router', 'mods', 'story', 'notes',
                     'mcp', 'checks', *workshop.TOOLS):
            with self.subTest(slug=slug):
                source = (ROOT / slug / 'index.html').read_text(encoding='utf8')
                result = workshop.decorate(source, slug, self.flows)
                self.assertEqual(workshop.decorate(result, slug, self.flows), result)
                self.assertEqual(result.count('/assets/workshop.css'), 1)
                self.assertEqual(result.count('id="sections"'), 1)
                for value in re.findall(r'data-copy="[^"]+"|<script type="application/ld\+json">.*?</script>', source, re.S):
                    self.assertIn(value, result)
                for route, _ in workshop.NAV:
                    self.assertIn(f'href="/{route}/"', result)

    def test_router_uses_the_manifest_and_keeps_no_install(self):
        source = (ROOT / 'workflow-router/index.html').read_text(encoding='utf8')
        result = workshop.decorate(source, 'workflow-router', self.flows)
        self.assertIn('data-copy-from="try-prompt"', result)
        self.assertIn('class="blueprint"', result)
        for flow in self.flows.values():
            diagram = workshop.route(flow)
            self.assertEqual(diagram.count('<li>'), len(flow['steps']))
            self.assertEqual(diagram.count('<small>Optional</small>'),
                             sum(bool(step.get('optional')) for step in flow['steps']))
            for step in flow['steps']:
                for name in step['skills']:
                    self.assertIn(f'href="/{name}/"', diagram)

    def test_sample_code_and_escaping(self):
        sample = ('<head><link href="/assets/site.css"></head><body><header class="sk-hero">'
                  '<code class="runp-say">Use &quot;A &amp; B&quot;</code></header></body>')
        self.assertIn('data-copy="Use &quot;A &amp; B&quot;"', workshop.decorate(sample, 'demo', {}))
        self.assertEqual(workshop.decorate('<body>standalone</body>', 'demo', {}), '<body>standalone</body>')
