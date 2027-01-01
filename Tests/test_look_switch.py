"""Swapping the look of the page: which sentences, what is copied, and what stops it. Works in a temporary folder."""
import asyncio
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import registry
registry.discover()
import agent
look = sys.modules['jarvis_plugin_look_switch']

class Look(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.addCleanup(self.box.cleanup)
        self.hud = Path(self.box.name)
        for name in look.NAMES:
            folder = self.hud/'looks'/name
            folder.mkdir(parents=True)
            for f in look.FILES:
                (folder/f).write_text(f'<meta name="look" content="{name}"> {f}','utf-8')
        look.put(self.hud/'looks/star',self.hud)
        for p in (patch.object(look,'HUD',self.hud),patch.object(look.presence,'timing',lambda:False)):
            p.start()
            self.addCleanup(p.stop)
    def ask(self,which):
        return asyncio.run(look.hud_look(which))
    def test_sentences(self):
        for text,which in (('Maya, switch to the old look.','noctilux'),('go back to the old design','noctilux'),('use the Noctilux look','noctilux'),('Switch to the star map','star'),
                           ('show me the new look','star'),('swap the look','other'),('change your look','other')):
            self.assertEqual(agent.direct(text),('hud_look',dict(look=which)),text)
        for text in ('show me the star map of tonight','what is a star map','look at my screen','switch to the standard mode','Standard theme','noctilux mode','use the cyberpunk rain theme','switch to the old brain'):
            found = agent.direct(text)
            self.assertFalse(found and found[0]=='hud_look',text)
    def test_there_and_back(self):
        self.assertIn('old look',self.ask('noctilux'))
        self.assertEqual(look.current(),'noctilux')
        self.assertIn('already',self.ask('noctilux'))
        self.assertIn('star map',self.ask('other'))
        self.assertEqual((self.hud/'hud.js').read_text('utf-8'),'<meta name="look" content="star"> hud.js')
        self.assertFalse(list(self.hud.rglob('*.part')))
    def test_changes_are_kept(self):
        (self.hud/'style.css').write_text('changed later','utf-8')
        self.ask('noctilux');self.ask('star')
        self.assertEqual((self.hud/'style.css').read_text('utf-8'),'changed later')
    def test_what_stops_it(self):
        with patch.object(look.presence,'timing',lambda:True):
            self.assertIn('timer',self.ask('noctilux'))
        (self.hud/'looks/noctilux/hud.js').unlink()
        self.assertIn('not complete',self.ask('noctilux'))
        self.assertEqual(look.current(),'star')
        (self.hud/'index.html').write_text('<html>an update','utf-8')
        self.assertIn('update',self.ask('noctilux'))
        self.assertEqual((self.hud/'index.html').read_text('utf-8'),'<html>an update')

if __name__=='__main__':
    unittest.main()
