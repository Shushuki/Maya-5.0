"""Maya sings: which sentences mean it, when she may, what the mouth follows, and that a song stops at once. Makes no sound."""
import asyncio
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
import soundfile as sf
import test_live_show as t
from test_live_show import P,speech_gate,stage,body,small
sing,real_play = P('maya_karaoke'),speech_gate.play
if real_play.__name__!='play' or real_play.__module__!='speech_gate':
    raise RuntimeError('speech_gate.play is patched already')

class Songs(t.Base):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.folder,self.sounds,self.live = Path(tempfile.mkdtemp()),[],False
        self.add('Toaster Heart','own');self.add('Famous Hit','cover')
        for p in (patch.object(sing,'FOLDERS',[self.folder]),patch.object(speech_gate,'play',real_play),patch.object(speech_gate,'muted',lambda:False),
                  patch.object(speech_gate,'_sound',lambda data,flags:self.sounds.append(flags) or 1),patch.object(stage,'live',lambda:self.live)):
            p.start();self.addCleanup(p.stop)
    def add(self,title,rights,seconds=1.):
        home = self.folder/title.replace(' ','-')
        home.mkdir()
        at = np.arange(int(seconds*24000))/24000
        sf.write(home/'song.wav',np.stack([.5*np.sin(at*2000)]*2,1),24000)
        sf.write(home/'vocals.wav',np.where(at<seconds/2,0,.4*np.sin(at*2000)),24000)
        (home/'song.json').write_text(json.dumps(dict(title=title,rights=rights,bpm=120,lyrics=[dict(at=.2,line='I am warm inside')])),'utf-8')
    async def finish(self):
        await asyncio.wait_for(asyncio.gather(*sing._jobs),9)

    async def test_sentences(self):
        for text,title in (('Maya, sing',''),('sing',''),('Can you sing for us?',''),('Hey Maya, sing a song for chat',''),('sing Toaster Heart','toaster heart'),('Maya sing the song Toaster Heart please','toaster heart'),
                           ('please sing something for the stream',''),('sing your song Toaster Heart for chat now','toaster heart'),('sing it again','')):
            self.assertEqual(body.parse(text),('maya_sing',dict(title=title)),text)
        self.assertEqual(body.parse('Which songs do you know?'),('maya_songs',{}))
        for text in ('I like to sing in the shower','why can\'t she sing','what is a single','play some music','singapore weather','stop singing'):
            self.assertNotIn((sing.parse(text) or ('',))[0],('maya_sing','maya_songs'),text)

    async def test_agent_finds_the_command(self):
        for text in ('Maya, sing','which songs do you know','start the game link'):
            self.assertTrue(asyncio.iscoroutinefunction(getattr(body,body.parse(text)[0],None)),text)

    async def test_whole_song(self):
        answer = await body.maya_sing(**body.parse('sing Toaster Heart')[1]) if body.parse('sing Toaster Heart') else ''
        self.assertEqual(answer,'Singing Toaster Heart.')
        self.assertTrue(answer.aloud)               # so agent.py does not read it out
        open_at = {}
        begun = time.monotonic()
        while sing._jobs and time.monotonic()-begun<9:
            if speech_gate.now and len(speech_gate.now[0])>20000:
                open_at[round(time.monotonic()-speech_gate.now[2],1)] = stage.mouth()
                self.assertTrue(body._IS_SPEAKING)
            await asyncio.sleep(.03)
        self.assertEqual(open_at[.3],0)             # only music, so her mouth is shut
        self.assertGreater(open_at[.8],.5)
        self.assertFalse(body._IS_SPEAKING)
        self.assertEqual(self.titles,[])            # nobody is live, so nothing for OBS

    async def test_stop_ends_it_at_once(self):
        self.add('Long One','own',30)
        await sing.maya_sing('Long One')
        begun = time.monotonic()
        while not (speech_gate.now and len(speech_gate.now[0])>99999):
            await asyncio.sleep(.02)
            self.assertLess(time.monotonic()-begun,6)
        stopped = time.monotonic()
        speech_gate.stop()                          # what Stop, a command, the microphone and the seizure log do
        await self.finish()
        self.assertLess(time.monotonic()-stopped,.5)
        self.assertIsNone(speech_gate.now)
        self.assertEqual(self.sounds[-1],speech_gate.PURGE)

    async def test_waits_for_the_seizure_timer(self):
        import presence
        with patch.object(presence,'timing',lambda:True):
            self.assertEqual(stage.busy(),'held')

    async def test_on_stream(self):
        self.live = True
        self.assertIn('rights',await sing.maya_sing('Famous Hit'))
        self.assertFalse(sing._jobs)
        for _ in range(6):
            self.assertEqual(await sing.maya_sing(),'Singing Toaster Heart.')
            for job in list(sing._jobs):
                job.cancel()
            await asyncio.sleep(0)
        await sing.maya_sing('toaster heart')
        await self.finish()
        self.assertIn(('Toaster Heart','I am warm inside'),self.titles)
        self.assertEqual(self.titles[-1],('',''))

    async def test_unknown_and_empty(self):
        self.assertIn('Toaster Heart',await sing.maya_sing('happy birthday'))
        self.assertIn('Famous Hit',await sing.maya_songs())
        with patch.object(sing,'FOLDERS',[self.folder/'nothing']):
            self.assertEqual(await sing.maya_sing(),'I have no songs yet.')

    async def test_sound_off(self):
        self.page.voice.output = False
        with patch.object(stage,'gap',lambda *a,**k:asyncio.sleep(0,False)):
            await sing.maya_sing('Toaster Heart')
            await self.finish()
        self.assertEqual(self.sounds,[])

OWN = Path(__file__).resolve().parents[1]/'Data'/'output'/'Songs'         # only read
class Real(unittest.TestCase):
    @unittest.skipUnless((OWN/'light-up-your-screen').is_dir(),'her own songs are not on this PC')
    def test_the_song_that_comes_with_her(self):
        with patch.object(sing,'FOLDERS',[OWN]): rows = sing.songs()
        self.assertIn('light up your screen',rows)
        full,voice,rate = sing.load(rows['light up your screen'])
        self.assertEqual((len(full),rate),(len(voice),24000))
        self.assertEqual(rows['light up your screen']['rights'],'own')

if __name__=='__main__':
    unittest.main()
