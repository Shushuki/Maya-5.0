"""Job 13 step 5: Voice, Highlights and Performance sit in the window."""
import unittest
from pathlib import Path
import conftest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Source" / "interface-src" / "maya4"
PAGES = SRC / "pages"


class Pages(unittest.TestCase):
    def test_the_three_pages_are_in_the_window_source(self):
        app = (SRC / "live" / "live-app.js").read_text(encoding="utf-8")
        self.assertIn("['voice','Voice','sound']", app)
        self.assertIn("['highlights','Highlights','star']", app)
        self.assertIn("['performance','Performance','sliders']", app)
        self.assertIn("MayaVoice.start", app)
        self.assertIn("MayaHighlights.start", app)
        self.assertIn("MayaPerformance.start", app)
        self.assertNotIn("DEMO", app)

    def test_pages_use_the_real_kit(self):
        for name in ("voice.js", "highlights.js", "performance.js"):
            text = (PAGES / name).read_text(encoding="utf-8")
            self.assertIn("from '../ui/kit.js'", text)
            self.assertNotIn("from './kit.js'", text)
        self.assertFalse((PAGES / "kit.js").exists())
        self.assertFalse((PAGES / "style.css").exists())

    def test_build_packs_the_pages_and_their_look(self):
        build = (SRC / "build.py").read_text(encoding="utf-8")
        for name in ("pages/rules.js", "pages/host.js", "pages/voice.js", "pages/highlights.js", "pages/performance.js", "pages/pages.css"):
            self.assertIn(name, build)

    def test_missing_numbers_stay_unknown_in_the_host(self):
        host = (PAGES / "host.js").read_text(encoding="utf-8")
        self.assertIn("demo: false", host)
        self.assertIn("not known yet", (PAGES / "rules.js").read_text(encoding="utf-8"))

    def test_the_window_forwards_only_graphics_memory_and_the_local_voice_name(self):
        text = (ROOT / "Source" / "python" / "window.py").read_text(encoding="utf-8")
        self.assertIn("kind=='stats'", text)
        self.assertIn("vram_total", text)
        self.assertIn("kind=='provider'", text)
        self.assertIn("local=data.get('local')", text)
