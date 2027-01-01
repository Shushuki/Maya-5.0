"""The version status and the diagnostics say what is really so, and nothing secret."""
import asyncio
import os
import unittest
from pathlib import Path
from unittest.mock import patch
import conftest
import registry
import stage
if not stage.find('small_talk'): registry.discover()
import agent,main,places,status

class Status(unittest.TestCase):
    def test_words(self):
        for s in ('Maya version status','version status','hey maya, version status','Show me your version status.'): self.assertEqual(status.parse(s),'version',s)
        for s in ('Maya diagnostics','run diagnostics','run a self test'): self.assertEqual(status.parse(s),'health',s)
        for s in ('what is the version status of my graphics driver','diagnostics of the car','which version of windows is this'): self.assertIsNone(status.parse(s),s)
    def test_what_runs(self):
        text,line = status.version()
        for w in ('Maya '+places.VERSION,'Brain:','Conversation engine:','Recall 2','Practice: off','Screen commentary: off','OBS: not connected',f'of {len(status.NEW)} loaded from this folder'): self.assertIn(w,text)
        self.assertFalse([ch for r in text.splitlines() if not r.startswith('Her data') for ch in r if ch in '\\_~*#'],text)
        self.assertIn('everything new is loaded',line); self.assertNotIn(Path.home().name,text)
    def test_a_file_that_changed(self):
        with patch.dict(status.at_start,{'retell':'00000000'}): text,line = status.version()
        self.assertIn('retell: changed since she started',text); self.assertIn('1 of my files is',line)
    def test_no_secret(self):
        env = (places.CONFIG/'.env')
        with patch.dict(os.environ,{'TWITCH_TOKEN':'verysecret123'}):
            text = status.version()[0]+asyncio.run(status.health())[0]
        self.assertNotIn('verysecret123',text)
    def test_diagnostics(self):
        with patch('config.URL','http://127.0.0.1:9'): text,line = asyncio.run(status.health())
        self.assertIn('Ollama does not answer',text); self.assertIn('Start Ollama',text); self.assertIn('not right',line)
        self.assertIn('Free disk space',text)

if __name__=='__main__':
    unittest.main()
