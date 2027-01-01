"""Step 3 of Maya 4.0: her own memory and her sense of time. The privacy tests come first. Every person, plan and number here is invented."""
import json
import tempfile
import time
import unittest
from datetime import datetime,timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import activity
import chronicle
import discreet
import memory as facts
import practice
import Brain
from Brain import continuity as c,memory as m

HOUR = 3600
class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(patch.object(activity,'DB',Path(folder.name)/'assistant.sqlite3'))
        self.enterContext(patch.object(facts,'on',True))
        self.air,self.others = False,False
        self.enterContext(patch.object(chronicle,'on_air',lambda:self.air))
        self.enterContext(patch.object(discreet,'alone',lambda:not self.air and not self.others))
        self.clock = 1_800_000_000.
        self.enterContext(patch.object(c,'_now',lambda:self.clock))
        self.enterContext(patch.object(m,'time',SimpleNamespace(time=lambda:self.clock)))
        for name,value in dict(_talk=None,_last=None,_away=0.,_told=False,_question=None).items():
            self.enterContext(patch.object(c,name,value))
        self.addCleanup(Brain._on.clear)
        for n in ('memory','continuity'): Brain._on[n] = True
        self.addCleanup(m._kept.clear)

class Door(Base):
    """What may never get in."""
    def test_health_and_secrets_never(self):
        for text in ('she had a seizure this morning','Robin takes medication for it','the password is hunter2 for the router','my therapist diagnosed depression'):
            for kind in m.KINDS:
                for origin in ('heard','said','seen','counted'):
                    self.assertIsNone(m.keep(kind,text,origin=origin),(kind,text))
        self.assertIsNone(m.keep('joke','the funny lamp',quote='he said she had a seizure'),'also not in a side field')
    def test_personal_things_do_not_shape_her(self):
        for text in ('Robin cried about the divorce','my girlfriend is angry with me','we cannot pay the rent this month','my dad passed away in spring'):
            for kind in ('joke','taste','interest','viewer','moment','game','part'):
                self.assertIsNone(m.keep(kind,text),(kind,text))
    def test_not_sure_counts_as_personal(self):
        with patch.object(discreet,'personal',lambda t:None):
            self.assertIsNone(m.keep('joke','something that nobody could judge'))
            self.assertTrue(m.keep('promise','something that nobody could judge')['personal'])
    def test_robins_switches(self):
        with patch.object(facts,'on',False):
            self.assertIsNone(m.keep('joke','the lamp joke'))
        with patch.object(activity,'preferences',lambda:dict(transcripts=False)):
            self.assertIsNone(m.keep('joke','the lamp joke'))
    def test_practice_is_thrown_away_or_marked(self):
        with patch.object(practice,'now',SimpleNamespace(viewers=[],keep=False)),patch.object(chronicle,'keeps_practice',lambda:False),patch.object(chronicle,'kept',lambda:False):
            self.assertIsNone(m.keep('joke','the lamp joke'))
        with patch.object(practice,'now',SimpleNamespace(viewers=[],keep=True)),patch.object(chronicle,'kept',lambda:True):
            self.assertEqual(m.keep('joke','the lamp joke')['space'],'practice')
    def test_viewers_hear_only_what_was_public(self):
        m.add('joke','the private lamp'); self.air = True; m.add('joke','the public lamp')
        self.assertEqual([r['text'] for r in m.find('joke')],['the public lamp'])
        self.air = False
        self.assertEqual(len(m.find('joke')),2)
    def test_personal_plans_only_alone(self):
        m.add('promise','tomorrow I have to talk with my landlord',about='talk with my landlord',due=0)
        self.assertEqual(len(m.find('promise')),1)
        self.others = True
        self.assertEqual(m.find('promise'),[])
    def test_nothing_readable_on_the_disk(self):
        m.add('joke','the velvet lighthouse')
        self.assertNotIn(b'lighthouse',m.file().read_bytes())
        m._kept.clear()
        self.assertEqual(m.find('joke')[0]['text'],'the velvet lighthouse')
    def test_a_changed_text_goes_through_the_door_again(self):
        row = m.add('joke','the lamp joke')
        with self.assertRaises(m.Refused):
            m.change(row,text='the seizure joke')
        self.assertEqual(m.one(row['id'])['text'],'the lamp joke')
    def test_switched_off(self):
        Brain._on['memory'] = False
        self.assertIsNone(m.keep('joke','the lamp joke'))
        self.assertEqual(m.find('joke'),[])

class Forget(Base):
    def test_words_people_and_days(self):
        m.add('joke','the squeaky lamp'); m.add('viewer','likes pumpkins',who='gravel_greta',origin='counted'); m.add('viewer','likes boats',who='boat_bo',origin='counted')
        self.assertEqual(m.forget_words(facts.words('squeaky lamp')),1)
        self.assertEqual(m.forget_person('Gravel_Greta'),1)
        self.assertEqual([r['who'] for r in m.find('viewer')],['boat_bo'])
        day = datetime.fromtimestamp(self.clock).astimezone()
        self.assertEqual(m.forget(day-timedelta(hours=1),day+timedelta(hours=1)),1)
    def test_the_other_ways_of_forgetting_reach_it(self):
        with patch.object(chronicle,'on',True):
            m.add('joke','the squeaky lamp'); chronicle.forget_words('the squeaky lamp'); self.assertEqual(m.find('joke'),[])
            m.add('joke','the squeaky lamp'); chronicle.forget(None); self.assertEqual(m.find('joke'),[])
            m.add('joke','the squeaky lamp'); chronicle.clear(); self.assertEqual(m.find('joke'),[])
            m.add('joke','the squeaky lamp'); facts.clear(); self.assertEqual(m.find('joke'),[])
    def test_old_things_go(self):
        m.add('moment','a good evening'); m.add('joke','an old one')
        self.clock += 86400*70; m.tidy()
        self.assertEqual((len(m.find('moment')),len(m.find('joke'))),(0,1))
    def test_there_is_a_limit(self):
        with patch.dict(m.KINDS,part=(3,None,False)):
            for n in 'abcde':
                self.clock += 1; m.add('part','round '+n)
            self.assertEqual([r['text'] for r in m.find('part')],['round c','round d','round e'])

class Time(Base):
    def test_how_long_away(self):
        c.heard(); self.clock += 600; c.heard(); self.clock += 9*HOUR; c.heard()
        k = c.answer('how long was I gone?')
        self.assertIn('9 hours',k.truth)
        self.assertTrue(k.right('You left me for about nine hours. Rude.'))
        self.assertFalse(k.right('You were gone for about three hours.'))
        self.assertFalse(k.right('Forever, it felt like nine hours, or 12.'))
        self.assertIn('9 hours',c.notes('hey')[0])
        self.assertEqual(c.notes('and another thing'),[])
        c._told = False
        self.assertEqual(c.notes('Can we talk about trains?'),[])          # no "welcome back" in front of a subject
    def test_away_survives_a_restart(self):
        c.heard(); self.clock += 31*HOUR
        c._talk = c._last = None; m._kept.clear()
        c.heard()
        self.assertIn('day',c.answer('when did we last talk?').truth)
    def test_a_short_break_is_no_absence(self):
        c.heard(); self.clock += 900; c.heard(); self.clock += 900; c.heard()
        self.assertEqual(c.notes('hi'),[])
        self.assertIn('30 minutes',c.answer('how long have we been talking now?').truth)
    def test_nothing_happened_in_between(self):
        c.heard(); self.clock += 9*HOUR; c.heard()
        k = c.answer('what did you do while I was asleep?')
        self.assertTrue(k.right('Nothing at all. You close the lid and I am off.'))
        self.assertFalse(k.right('Not much, I watched the clouds and counted your socks.'))
        self.assertTrue(k.right(k.said))
        self.assertTrue(k.right("I wasn't anywhere. You left, you came back, that is all I have."))
        self.assertFalse(k.right('No idea. Ask me something easier.'))
    def test_yesterday_is_an_answer(self):
        c.heard(); self.clock += 30*HOUR; c.heard()
        k = c.answer('when did we last talk?')
        self.assertIn('yesterday',k.truth)
        self.assertTrue(k.right('Yesterday, and you still owe me an apology.'))
        self.assertFalse(k.right('Last week I think.'))
    def test_other_questions_are_not_for_it(self):
        for s in ('how long is a football match','what did you do','how long have dogs lived with people','when was the last ice age','did you ask my brother that','what is the time','how long will the pasta take','were you live yesterday'):
            self.assertIsNone(c.answer(s),s)
    def test_every_fixed_answer_is_right(self):
        c.heard(); self.clock += 26*HOUR; c.heard(); self.clock += 1500; 
        for s in ('how long have we been talking','how long was I away','when did we last talk','what were you doing while I was at work','what is still unfinished','how long have you been running'):
            k = c.answer(s); self.assertTrue(k.right(k.said),(s,k.said,k.need))

class Follow(Base):
    def test_what_counts_as_a_plan(self):
        for s,about in (("I'm going to try the wooden wheel tomorrow",'wooden wheel'),('ask me tomorrow how the soup turned out','soup turned out'),("I'll tell you about the lighthouse later",'lighthouse'),
                ('Tomorrow I want to paint the shed.','paint the shed'),('wish me luck with the chess final tonight','chess final'),('ask me on friday about the kite','kite'),("I'll show you the new skin in ten minutes",'new skin')):
            got = c.wanted(s)
            self.assertTrue(got and about in got[0],(s,got))
        for s in ('I will not do it tomorrow','see you tomorrow','I tell you later','can we play tomorrow?','remind me to drink water in ten minutes','tomorrow is monday','I go to bed soon','if it rains I will paint tomorrow','I love soup'):
            self.assertIsNone(c.wanted(s),s)
    def test_once_and_only_after_the_time(self):
        row = c.note("I'm going to try the wooden wheel tomorrow")
        self.assertIsNone(c.follow())
        self.clock = row['due']+60
        self.assertEqual(c.follow()['about'],row['about'])
        self.assertIn('wooden wheel',c.follow_task(c.follow()))
        m.used(c.follow())
        self.assertIsNone(c.follow())
    def test_robin_told_it_already(self):
        row = c.note("I'm going to try the wooden wheel tomorrow")
        self.clock = row['due']+60
        c.note('the wooden wheel is amazing by the way')
        self.assertIsNone(c.follow())
    def test_too_late_is_gone(self):
        row = c.note("I'll tell you about the lighthouse later")
        self.clock = row['until']+60
        self.assertIsNone(c.follow())
    def test_the_same_plan_twice_is_one(self):
        c.note("I'm going to try the wooden wheel tomorrow"); c.note('tomorrow I will try the wooden wheel')
        self.assertEqual(len(m.find('promise')),1)
    def test_personal_is_never_brought_up_by_her(self):
        row = c.note('tomorrow I have to talk with my landlord about the rent')
        self.clock = row['due']+60
        self.assertIsNone(c.follow())
    def test_health_is_not_kept(self):
        self.assertIsNone(c.note('ask me tomorrow how the medication works'))
        self.assertEqual(m.find('promise'),[])
    def test_what_is_open(self):
        self.assertIn('nothing',c.answer('what is still unfinished?').truth)
        c.note("I'm going to try the wooden wheel tomorrow")
        k = c.answer('what did I want to tell you?')
        self.assertIn('wooden wheel',k.truth); self.assertTrue(k.right(k.said))
    def test_when(self):
        noon = datetime(2027,3,3,12).timestamp()          # a Wednesday
        day = lambda w:datetime.fromtimestamp(c.due(w,noon)[0])
        self.assertEqual((day('tomorrow').day,day('on friday').day,day('this weekend').weekday(),day('next week').day),(4,5,6,10))
        self.assertEqual(day('wednesday').day,10)
        self.assertEqual(c.due('in ten minutes',noon)[0]-noon,600)

class Asked(Base):
    def test_not_twice_in_two_weeks(self):
        c.asked('Quick one. Would you rather fight a hundred ducks or one angry swan?')
        self.assertTrue(c.asked_before('So, would you rather fight one angry swan or a hundred ducks?'))
        self.assertIsNone(c.asked_before('What is the worst pizza you ever had?'))
        self.clock += 15*86400
        self.assertIsNone(c.asked_before('Would you rather fight a hundred ducks or one angry swan?'))
    def test_did_you_ask_that_before(self):
        q = 'Which animal would run the worst restaurant?'
        c.asked(q); self.assertIsNone(c.answer('did you already ask me that?'))
        self.clock += 3*86400; c.asked(q)
        k = c.answer("didn't you ask me that before?")
        self.assertTrue(k.right(k.said))

if __name__=='__main__':
    unittest.main()
