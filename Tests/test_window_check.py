"""Final job, part 8: pages, buttons, and numbers that must not be invented."""
import json
import subprocess
import unittest
from pathlib import Path
import conftest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'Source' / 'interface-src' / 'maya4'
APP = (SRC / 'live' / 'live-app.js').read_text(encoding='utf-8')
PAGES = SRC / 'pages'


class Window(unittest.TestCase):
    def test_every_page_in_the_menu_has_a_place(self):
        for key in ('home', 'studio', 'voice', 'highlights', 'performance', 'memory', 'care', 'settings'):
            self.assertIn(f"['{key}'", APP, key)
            self.assertIn(f'{key}:', APP, key)

    def test_the_three_pages_say_not_known_yet(self):
        rules = (PAGES / 'rules.js').read_text(encoding='utf-8')
        self.assertIn("not known yet", rules)
        for name in ('voice.js', 'highlights.js', 'performance.js'):
            text = (PAGES / name).read_text(encoding='utf-8')
            self.assertTrue('UNKNOWN' in text or 'not known yet' in text, name)
            self.assertNotIn('Math.random', text, name)
            self.assertNotIn('demo: true', text, name)

    def test_the_host_does_not_invent_a_number(self):
        host = (PAGES / 'host.js').read_text(encoding='utf-8')
        self.assertIn('demo: false', host)
        self.assertNotIn('Math.random', host)
        script = r'''
import {emptyState, voiceData, highlightsData, performanceData} from './host.js'
const empty = emptyState()
const voice = voiceData(empty)
const high = highlightsData(empty)
const perf = performanceData(empty)
if (voice.voiceName || voice.speed !== null || voice.volume !== null) throw new Error('voice invented')
if (high.moments !== null) throw new Error('highlights invented')
if (perf.graphicsMemory || perf.answerTime || perf.errors) throw new Error('performance invented')
console.log('ok')
'''
        got = subprocess.run(['node', '--input-type=module', '-e', script], cwd=PAGES, capture_output=True, text=True)
        self.assertEqual(got.returncode, 0, got.stderr)
        self.assertIn('ok', got.stdout)

    def test_page_text_is_not_tiny(self):
        css = (PAGES / 'pages.css').read_text(encoding='utf-8')
        self.assertIn('font-size: 16px', css)
        self.assertIn('font-size: 14px', css)
        self.assertNotIn('font-size: 11px', css)

    def test_a_picture_without_lines_can_live_without_the_3d_figure(self):
        link = (SRC / 'live' / 'live-link.js').read_text(encoding='utf-8')
        self.assertIn('if(!a)', link)
        self.assertIn('this.spirit&&this.spirit.done()', link)


if __name__ == '__main__':
    unittest.main()
