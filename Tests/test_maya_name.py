"""Her name is Maya. "Jarvis" does nothing any more, except for the seizure log. Every entry here is invented."""
import sys
import unittest
from datetime import datetime
from unittest.mock import patch
if '--no-watch' not in sys.argv:
    sys.argv.append('--no-watch')
import hearing,ms_tts,phrases,registry,sfx
import test_live
registry.discover()
care = sys.modules['jarvis_plugin_seizure_tracker']
SPEECH = [False]*30+[True]*40+[False]*100

class Name(unittest.TestCase):
    def test_how_her_name_is_heard(self):
        for s in ('Hey Maya, go back','Hey Maia, go back','Hi Maja, go back','Hey, Maya. go back','Haymaya, go back','Hemeyer go back','Hey Meyer, go back','Hey my ah, go back','Imaya, go back','Maya, go back','Maja go back','Okay Maya, go back'):
            self.assertEqual(hearing.command(s),'go back',s)
    def test_other_words_stay(self):
        for s in ('My app is slow','May I go back','Maybe later','The Maya calendar is old','Maya civilization','who was Maya Angelou','What is a Mayan temple','my mail','Hey man, look','buy a Meyer lemon'):
            self.assertEqual(hearing.command(s),s)
    def test_the_old_name_is_no_name(self):
        for s in ('Hey Jarvis, go back','Jarvis, go back'):
            self.assertEqual(hearing.command(s),s)
            self.assertEqual(hearing.old_command(s),'go back')
    def test_who_she_is(self):
        self.assertIn('You are Maya',phrases.manner())
        self.assertNotRegex(phrases.manner(),r'(?i)jarvis|J\.A\.R')
        self.assertNotRegex(hearing.PROMPT+' '.join(hearing.PHRASES),'(?i)jarvis')

class Microphone(test_live.Listening):
    """Only the loop; the tests of the parent run in their own file."""
    def test_maya(self):
        said,_,_ = self.run_mic(SPEECH,[None],wake_at=40,whisper='Hey Maya, go back')
        self.assertEqual(said,['go back'])
    def test_jarvis_does_nothing(self):
        with patch.object(sfx,'play') as sound:
            said,_,events = self.run_mic(SPEECH,[None],wake_at=40,whisper='Hey Jarvis, go back',name='hey_jarvis')
        self.assertEqual(said,[])
        self.assertIn(('log','I only answer to Maya now.'),events)
        self.assertFalse([v for k,v in events if k=='partial' and v])
        self.assertNotIn('wake',[c.args[0] for c in sound.call_args_list])
    def test_jarvis_for_the_seizure_log(self):
        for s in ('she has a seizure','she is having an attack','it is over'):
            said,_,_ = self.run_mic(SPEECH,[None],wake_at=40,whisper='Hey Jarvis, '+s,name='hey_jarvis')
            self.assertEqual(len(said),1 if care.parse(s) else 0,s)
    def test_jarvis_then_a_pause(self):
        """The second half after a pause must not open the door for other commands."""
        long = SPEECH+[False]*40+[True]*40+[False]*100
        for s,want in (('open YouTube',[]),('she has a seizure',['she has a seizure'])):
            said,_,_ = self.run_mic(long,[None],wake_at=40,whisper=['Hey Jarvis.',s],name='hey_jarvis')
            self.assertEqual(said,want,s)
        said,_,_ = self.run_mic(long,[None],wake_at=40,whisper=['Hey Maya.','open YouTube'])
        self.assertEqual(said,['open YouTube'])
for n in [n for n in dir(test_live.Listening) if n.startswith('test_') and n not in vars(Microphone)]:
    setattr(Microphone,n,None)

class Emergency(unittest.TestCase):
    def test_every_name_and_none(self):
        for s in ('she has a seizure','she is having an attack','my girlfriend is having a seizure','seizure!'):
            want = care.parse(s)
            self.assertTrue(want,s)
            for lead in ('Maya, ','Hey Maya, ','Maja, ','Jarvis, ','Hey Jarvis, ','Hey, Jarvis! '):
                self.assertEqual(care.parse(lead+s),want,lead+s)
                self.assertTrue(hearing.urgent(hearing.old_command(lead+s)),lead+s)
    def test_other_sentences_are_not_urgent(self):
        for s in ('go back','what time is it','open YouTube',''):
            self.assertFalse(hearing.urgent(s),s)

class WakeWord(unittest.TestCase):
    @unittest.skipUnless(hearing.WAKE.is_file(),'hey_maya.onnx is not here')
    def test_the_file_works_next_to_the_old_name(self):
        import numpy as np
        from openwakeword.model import Model
        m = Model(wakeword_models=[str(hearing.WAKE),'hey_jarvis'],inference_framework='onnx')
        for _ in range(20):
            p = m.predict(np.zeros(1280,np.int16))
        self.assertEqual(set(p),{'hey_maya','hey_jarvis'})
        self.assertLess(max(p.values()),.3)

if __name__=='__main__':
    unittest.main()
