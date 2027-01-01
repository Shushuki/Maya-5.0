"""The short sounds, and how he talks."""
import tempfile
import time
import unittest
import wave
from pathlib import Path
from unittest.mock import MagicMock,Mock,patch
import numpy as np
import config,phrases,quick,registry,sfx,team

class Sounds(unittest.TestCase):
    def setUp(self):
        self.values = dict(HUD_SFX='1',HUD_SFX_MIC='1')
        for p in (patch.object(sfx,'env',lambda k,d='':self.values.get(k,d)),patch.dict(sfx._last,clear=True),patch.dict(sfx._made,clear=True),patch.object(sfx,'_until',0)):
            p.start()
            self.addCleanup(p.stop)

    def test_short_and_soft(self):
        self.assertEqual(set(sfx.CUES),{'wake','ack','scan','done','error'})
        for name in sfx.CUES:
            data = sfx.make(name)
            self.assertLess(len(data)/sfx.RATE,.25,name)
            self.assertLessEqual(float(np.abs(data).max())*sfx.loudness(),.25,name)
            self.assertLess(abs(float(data[0]))+abs(float(data[-1])),.05,name)        # no click

    def play(self,name='wake'):
        sd,done = MagicMock(),[]
        sd.OutputStream.return_value.__enter__.return_value.write.side_effect = done.append
        with patch.dict('sys.modules',sounddevice=sd):
            begun = time.monotonic()
            told = sfx.play(name)
            self.assertLess(time.monotonic()-begun,.05)           # the caller never waits
            for _ in range(100):
                if done or not told:
                    break
                time.sleep(.01)
        return done

    def test_plays_in_the_background(self):
        done = self.play()
        self.assertEqual(done[0].shape[1],1)
        self.assertTrue(sfx.sounding())
        self.assertFalse(sfx.play('wake'))             # one beep is enough
        time.sleep(.3)
        self.assertFalse(sfx.sounding())

    def test_switch(self):
        self.values['HUD_SFX'] = '0'
        self.assertFalse(sfx.play('ack'))
        self.values.update(HUD_SFX='1',HUD_SFX_VOLUME='0')
        self.assertFalse(sfx.play('ack'))
        for text,want in (('9',1),('-1',0),('loud',.25)):
            self.values['HUD_SFX_VOLUME'] = text
            self.assertEqual(sfx.loudness(),want)
        self.values['HUD_SFX_VOLUME'] = '.25'
        seat = registry.device.set('phone')
        try:
            self.assertFalse(sfx.play('ack'))
        finally:
            registry.device.reset(seat)

    def test_the_microphone_is_silent(self):
        del self.values['HUD_SFX_MIC']
        for name in sfx.CUES:
            self.assertEqual(sfx.on(name),name not in ('wake','ack'),name)
        self.assertFalse(sfx.play('wake'))

    def test_own_file(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(sfx,'FOLDER',Path(folder)):
            with wave.open(str(Path(folder)/'done.wav'),'wb') as w:
                w.setparams((2,2,8000,0,'NONE',''))
                w.writeframes(np.full(8000*2*3,16384,'<i2').tobytes())
            data,rate = sfx.samples('done')
            self.assertEqual((len(data),rate,float(data[0])),(8000,8000,.5))        # at most one second
            (Path(folder)/'ack.wav').write_text('not a sound')
            self.assertEqual(sfx.samples('ack')[1],sfx.RATE)

class Manner(unittest.TestCase):
    def test_title(self):
        for values,want in ((dict(USER_TITLE='Captain',HONORIFIC='Sir'),'Captain'),(dict(HONORIFIC='Boss'),'Boss'),({},'Sir'),(dict(USER_TITLE='  '),'Sir')):
            with patch.object(config,'env',lambda k,d='':values.get(k,d)):
                self.assertEqual(config.title(),want)
                self.assertIn('user as '+want,phrases.manner())

    def test_answers_differ(self):
        with patch.object(team,'gaming',False),patch.object(team,'game',None):
            for kind in phrases.SAID:
                self.assertEqual(len({phrases.said(kind,'X') for _ in range(3)}),len(phrases.SAID[kind]),kind)
                self.assertNotIn('{',phrases.said(kind,'X'))
        with patch.object(team,'gaming',True):
            self.assertEqual({phrases.said('start') for _ in range(3)},{phrases.SAID['start'][0]})

    def test_gaming_is_brief(self):
        for on in (True,False):
            with patch.object(team,'gaming',on):
                for bot in ('jarvis','gaming','vision'):
                    self.assertEqual(phrases.TACTICAL in team.system(team.BOTS[bot]),on,bot)
                self.assertNotIn(phrases.TACTICAL,team.system(team.BOTS['research']))      # its report needs the facts
                self.assertEqual(phrases.TACTICAL in quick.prompt(),on)

if __name__=='__main__':
    unittest.main()
