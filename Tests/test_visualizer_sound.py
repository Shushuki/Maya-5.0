"""python -m unittest test_visualizer_sound   No sound is played: the loudspeaker is replaced."""
import asyncio
import sys
import tempfile
import time
import unittest
import wave
from pathlib import Path
from unittest.mock import patch
import registry
registry.discover()
import main
import sfx
import visual
plugin = sys.modules['jarvis_plugin_visualizer_sound']
if not hasattr(main.Session,'_card_sound'):
    plugin.join(main.Session)

class Sound(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        file = Path(self.home.name)/'visualizer.wav'
        with wave.open(str(file),'wb') as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(8000); w.writeframes(b'\x00\x20'*2*8000)
        self.played,self.beeps = [],[]
        self.patches = [patch.object(plugin,'FILE',file),patch.object(plugin,'sound',lambda:self.played.append(1)),patch.object(sfx,'play',lambda n:self.beeps.append(n) or True),
                        patch.object(sfx,'on',lambda n='':True),patch.object(visual,'current',None),patch.object(plugin,'_last',None),patch.object(sfx,'quiet',False)]
        for p in self.patches: p.start()
        async def emit(kind,data):
            if kind=='visualizer': plugin.dress(); plugin.opened(data)
        self.token = visual.out.set(emit)
    def tearDown(self):
        visual.out.reset(self.token)
        for p in self.patches: p.stop()
        self.home.cleanup()

    async def test_one_card_one_sound(self):
        number = await visual.show('card','Looking',[visual.item('Sample')],loading=True)
        await visual.show('card','Found',[visual.item('Sample')],keep=number)
        await visual.close(number)
        time.sleep(.05)
        self.assertEqual((len(self.played),self.beeps),(1,[]))
        await visual.show('card','Another',[visual.item('Sample')])
        time.sleep(.05)
        self.assertEqual((len(self.played),self.beeps),(2,[]))

    async def test_only_cards(self):
        plugin.opened(None); plugin.opened(dict(mode='stream',id=7)); plugin.opened(dict(mode='stream',id=None)); plugin.opened(dict(mode='render',id=8,open=False))
        time.sleep(.05)
        self.assertEqual(self.played,[])
        sfx.play('scan')                                   # looking at the screen keeps its beep
        self.assertEqual(self.beeps,['scan'])
        token = plugin.live.set(True)
        try: visual.sfx.play('scan')                       # and so has a live stream
        finally: plugin.live.reset(token)
        self.assertEqual(self.beeps,['scan','scan'])
        visual.sfx.play('done')
        self.assertEqual(self.beeps[-1],'done')

    async def test_without_the_file_all_is_as_before(self):
        with patch.object(plugin,'FILE',Path(self.home.name)/'none.wav'):
            await visual.show('card','Sample',[visual.item('Sample')])
            time.sleep(.05)
        self.assertEqual((self.played,self.beeps),([],['scan']))

    async def test_switched_off(self):
        with patch.object(sfx,'on',lambda n='':False):
            await visual.show('card','Sample',[visual.item('Sample')])
            time.sleep(.05)
        self.assertEqual(self.played,[])

    def test_the_weather_too(self):
        plugin.dress()
        for name in ('jarvis_plugin_weather_visualizer','jarvis_plugin_video_factory'):
            self.assertIs(sys.modules[name].sfx,plugin.cards)

    def test_the_session(self):
        self.assertTrue(main.Session._card_sound)

if __name__=='__main__':
    unittest.main()
