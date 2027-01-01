"""Robin talks into her line, stops to think, and goes on: the real loop of the microphone with a pretend microphone."""
import asyncio
import time
import types
import unittest
from unittest.mock import AsyncMock,patch
import conftest
import conversation
import engine
import live
import main
import speech_gate
import test_conversation

class Over(unittest.TestCase):
    run_mic = next(c for c in vars(test_conversation).values() if isinstance(c,type) and 'run_mic' in vars(c)).run_mic
    def setUp(self):
        for p in (patch.object(engine,'_three',True),patch.object(conversation,'_mode',('auto',20)),patch.object(speech_gate,'now',None)):
            p.start();self.addCleanup(p.stop)
    def talk(self,script,**k):
        """H: she speaks, B: she speaks and Robin talks into it, S: Robin alone, I: she finished an answer."""
        k.setdefault('open_talk',lambda:True)
        rows = []
        def over(loud,speech):
            rows.append(speech)
            return len(rows)==3
        said,posts = self.run_mic(script,talks_over=over if k.pop('over',True) else lambda *a:False,**k)
        return said,posts
    def test_he_talks_into_her_line(self):
        said,posts = self.talk('H'*10+'S'*30+'.'*60)
        self.assertEqual([d[1] for _,d in said],['and what about you']);self.assertEqual(self.voice.unasked,said[0][1])      # judged, because he did not say her name
        self.assertFalse([p for p in posts if p[1]=='barge']);self.assertTrue([p for p in posts if p[1]=='record'])
        self.assertGreater(self.lengths[0],.6)                       # what he said before she stopped is in it
    def test_only_in_a_show_with_robin(self):
        v = self.voice_of()
        with patch.object(speech_gate,'now',([0.]*10,10,0)):
            for on in (False,True):
                v.open_talk,v.cutin = lambda:on,lambda *a:True
                self.assertEqual(v.talks_over(900,True),on)
            v.protected.set();self.assertFalse(v.talks_over(900,True))
        v.protected.clear();self.assertFalse(v.talks_over(900,True))        # she says nothing
    def voice_of(self):
        self.run_mic('...');return self.voice
    def test_the_window_is_longer_in_a_show(self):
        for on in (False,True):
            v = self.voice_of();v.open_talk,v.speaking = (lambda:on),lambda:False
            v.turned = time.monotonic()-30
            self.assertEqual(v.window(),on)

class Pauses(unittest.TestCase):
    def test_a_talk_gets_time_to_think(self):
        with patch.object(live,'sure',lambda t:False):
            for text in ('I was thinking','so yesterday','the thing is','I bought it because','what I really want'):
                self.assertGreaterEqual(live.pause(text,True),70,text)
            self.assertEqual(live.pause('I bought a chair',True),live.TALKING)
            self.assertLess(live.pause('why would you say that?',True),live.TALKING+1)
            # Whatever may belong to the health log ends exactly as before, also when it was heard badly
            for text in ('she is ceasing','it is over now','it lasted three minutes','it was a false alarm','is it over','how long has it been','she is turning blue','she stopped shaking','help','start the timer'):
                self.assertEqual(live.pause(text,True),live.pause(text),text)
        with patch.object(live,'sure',lambda t:True):
            self.assertEqual(live.pause('open the calendar',True),live.pause('open the calendar'))

class Halves(unittest.IsolatedAsyncioTestCase):
    async def test_two_halves_are_one_sentence(self):
        s = main.Session.__new__(main.Session)
        s.busy,s.gate = False,types.SimpleNamespace(pending=None)
        s.voice = types.SimpleNamespace(open_talk=lambda:True,speaking=lambda:False)
        s.task = asyncio.ensure_future(asyncio.sleep(5));self.addCleanup(s.task.cancel)
        s.part = 'it was fine.',time.monotonic()
        self.assertEqual(s.goes_on('until the rain started'),'it was fine until the rain started')
        self.assertEqual(s.goes_on('again'),'')                      # only once
        for part,at,text in (('open notepad',0,'and write hello'),('it was fine',9,'until the rain'),('she has a seizure',0,'please'),('it was fine',0,'she has a seizure')):
            s.part = part,time.monotonic()-at
            with patch.object(main.hearing,'urgent',lambda w:'seizure' in w):
                self.assertEqual(s.goes_on(text),'',part)
        s.part,s.voice.speaking = ('it was fine',time.monotonic()),lambda:True
        self.assertEqual(s.goes_on('until the rain'),'')             # she answers already
if __name__=='__main__':
    unittest.main()
