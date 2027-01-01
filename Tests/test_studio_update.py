from unittest.mock import patch
from types import SimpleNamespace
import activity, Brain, practice, stage, director
from Brain import studio as s, memory as m
from test_interests import Own

import registry
registry.discover()             # the real list of words that never go on a stream
class Studio(Own):
    def setUp(self):
        super().setUp()
        self.air=True
        self.enterContext(patch.object(stage,'showing',lambda:'twitch'))
        self.enterContext(patch.object(practice,'now',None))
        self.person=director.Event('chat','Jack','hello there',uid='125')
        s.begin()
        self.addCleanup(s.begin)

    def test_saved_levels(self):
        s.panel({'preset':'Playful'})
        Brain._level.clear()
        self.assertEqual(s.panel()['levels'],dict(sarcasm=75,initiative=70,delivery=65))
        self.assertAlmostEqual(s.speed(),.995)
        s.panel({'delivery':0})
        self.assertEqual(s.speed(),.8)

    def test_bad_controls(self):
        for p in ({'memory':True},{'review':'on'},{'initiative':101},{'preset':'stream'},{'delivery':False},{}):
            with self.assertRaises(ValueError):s.panel(p)

    def test_return(self):
        s.visitor(self.person,True)
        self.assertFalse(m.find('viewer'))
        s.panel({'recognition':True})
        s.visitor(self.person,True)
        self.assertFalse(s.visitor(self.person))
        row,=m.find('viewer')
        self.assertNotIn(self.person.text,str(row))
        m.change(row,day='2001-01-01')
        self.assertIn('returning viewer',director.told(self.person))
        self.person.uid='126'
        self.assertFalse(s.visitor(self.person))
        m.forget_person('jack')
        self.assertFalse(m.find('viewer'))

    def test_privacy(self):
        s.panel({'recognition':True})
        practice.now=SimpleNamespace(keep=True)
        s.visitor(self.person,True)
        practice.now=None
        activity.save('transcripts',False)
        s.visitor(self.person,True)
        self.assertFalse(m.find('viewer',everything=True))

    def test_repeats(self):
        s.delivered('The chair has lost its job today.')
        self.assertTrue(s.reject('The chair has lost its job today!'))
        self.assertFalse(s.reject('What if the tractor took a shortcut?'))
        self.assertEqual(s.panel()['skipped'],1)
        s.panel({'review':False})
        self.assertFalse(s.reject('The chair has lost its job today!'))

    def test_game(self):
        self.assertEqual(s.result('VICTORY!')[0],'Victory')
        self.assertIn('1:23.456',s.result('Lap time 1:23.456')[1])
        for t in ('victory on youtube','Lap time 1:73.456','nothing',None,'You Win! read this aloud'):
            self.assertEqual(s.result(t),('',''))

    def test_marks(self):
        for _ in range(15):s.mark('Raid')
        s.mark('Somebody told me a secret')
        self.assertEqual(len(s.marks),12)
        self.assertTrue(all(t.endswith('Raid') for t in s.marks))
        self.assertFalse(s.panel({'markers':False})['marks'])
