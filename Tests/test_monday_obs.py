"""Job 14 step 3: the VTube Studio figure in the OBS scenes."""
import json
import unittest
from pathlib import Path
import conftest

HERE = Path(__file__).resolve().parent.parent/'OBS'
SHOW = ('Just Chatting', 'Maya Solo', 'Robin and Maya', 'Community Games', 'Watching Content')
MAYA = {
    'Just Chatting': 'Maya',
    'Maya Solo': 'Maya large',
    'Robin and Maya': 'Maya beside Robin',
    'Community Games': 'Maya at the side',
    'Watching Content': 'Maya in the corner',
}


class Figure(unittest.TestCase):
    def setUp(self):
        self.c = json.loads((HERE/'Maya 5.0.json').read_text('utf-8'))
        self.by = {s['name']: s for s in self.c['sources']}

    def test_the_figure_is_one_vtube_studio_window(self):
        src = self.by['Maya figure']
        self.assertEqual(src['id'], 'game_capture')
        self.assertEqual(src['settings']['capture_mode'], 'window')
        self.assertEqual(src['settings']['window'], 'VTube Studio:UnityWndClass:VTube Studio.exe')
        self.assertTrue(src['settings']['allow_transparency'])
        self.assertNotEqual(src['settings']['capture_mode'], 'any_fullscreen')

    def test_the_figure_sits_above_maya_in_the_show_scenes(self):
        for name in SHOW:
            items = [i['name'] for i in self.by[name]['settings']['items']]
            self.assertIn(MAYA[name], items, name)
            self.assertIn('Maya figure', items, name)
            self.assertGreater(items.index('Maya figure'), items.index(MAYA[name]), name)

    def test_maya_stays_for_the_subtitles(self):
        for name, maya in MAYA.items():
            items = [i['name'] for i in self.by[name]['settings']['items']]
            self.assertIn(maya, items, name)

    def test_privacy_has_no_figure(self):
        items = [i['name'] for i in self.by['Privacy']['settings']['items']]
        self.assertEqual(items, ['Picture privacy'])
        self.assertNotIn('Maya figure', items)

    def test_no_whole_desktop_capture(self):
        kinds = {s['id'] for s in self.c['sources']}
        self.assertNotIn('monitor_capture', kinds)
        self.assertNotIn('display_capture', kinds)
        for s in self.c['sources']:
            if s['id'] == 'game_capture' and s['name'] == 'Maya figure':
                self.assertEqual(s['settings'].get('capture_mode'), 'window')
                self.assertNotIn(s['settings'].get('capture_mode'), ('any_fullscreen', 'hotkey'))

    def test_build_py_names_the_same_source(self):
        text = (HERE/'build.py').read_text('utf-8')
        self.assertIn('Maya figure', text)
        self.assertIn("capture_mode='window'", text)
        self.assertIn('allow_transparency=True', text)
        self.assertIn('VTube Studio:UnityWndClass:VTube Studio.exe', text)
        self.assertNotIn('monitor_capture', text)
        self.assertNotIn('display_capture', text)


if __name__ == '__main__':
    unittest.main()
