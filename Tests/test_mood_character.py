"""Step 4 of Maya 4.0: ten moods, and tastes and opinions that stay. Everything and everybody here is invented."""
import asyncio
import random
import unittest
from unittest.mock import patch
import persona
import places
import Brain
from Brain import character as c,memory as m,mood,notes
from test_continuity import Base

class Moods(Base):
    def setUp(self):
        super().setUp()
        for n in ('mood','character','events'): Brain._on[n] = True
        self.enterContext(patch.object(mood,'time',m.time))
        self.enterContext(patch.object(mood,'_me',None))
    def test_calm_at_the_start(self):
        self.assertEqual((mood.Mood().name,mood.Mood().strength,mood.Mood().tone()),('',0.,''))
        self.assertEqual(set(mood.NAMES),set(mood.REST)&set(mood.HALF)&set(mood.TONE)&set(mood.WAYS)&set(mood.FACES))
    def test_it_needs_a_cause_and_goes_by_itself(self):
        x = mood.Mood()
        for _ in range(4): self.clock += 5; x.felt('laugh')
        self.assertEqual(x.strong(),'playful')
        self.clock += 7200
        self.assertEqual((x.strong(),x.strength),('',0.))
    def test_one_message_changes_nothing_to_see(self):
        for what in ('chat','question','laugh','mean','praise','story','quiet'):
            x = mood.Mood(); x.felt(what); self.assertEqual(x.name,'',what)
    def test_no_jumping(self):
        rng,x,changes,before = random.Random(4),mood.Mood(),0,''
        for _ in range(600):         # an hour with a message every six seconds
            self.clock += 6; x.felt(rng.choice(['chat','laugh','question','story','mean','praise','argue','deep']))
            changes += x.name!=before; before = x.name
        self.assertLess(changes,25)
        self.assertTrue(all(0<=v<=1 for v in x.values.values()))
    def test_serious_comes_at_once_and_stops_the_jokes(self):
        x = mood.Mood(); x.felt('raid'); self.assertEqual(x.strong(),'excited')
        x.felt('sad'); self.assertEqual(x.strong(),'serious')
        got = [persona.tone('it is a bad day',x)[0] for _ in range(300)]
        self.assertGreater(sum(n in ('answer','honest','opinion','curious','own','think','point','against') for n in got),220)
    def test_it_changes_how_she_answers(self):
        x = mood.Mood(); 
        for _ in range(5): x.felt('deep')
        self.assertEqual(x.strong(),'thoughtful')
        count = lambda f:sum(persona.tone('people name their cars',f)[0]=='think' for _ in range(1500))
        self.assertGreater(count(x),count(mood.Mood())*1.3)
    def test_private_talk_moves_nothing(self):
        x = mood.me(); before = dict(x.values)
        for text in ('my girlfriend had a seizure','I cried all night about the divorce','we cannot pay the rent','my mom is in hospital','I feel so sad and alone today'):
            mood.home(text)
        self.assertEqual(before,x.values)
        mood.home('lol that is so funny'); self.assertNotEqual(before,x.values)
    def test_it_survives_a_restart_and_fades_meanwhile(self):
        x = mood.me(); self.clock += 100; x.felt('raid'); x.save()
        mood._me = None; m._kept.clear(); self.assertEqual(mood.me().strong(),'excited')
        mood._me = None; self.clock += 86400; self.assertEqual(mood.me().strong(),'')
    def test_the_names_of_31_still_work(self):
        x = mood.Mood()
        for k in ('energy','amusement','curiosity','frustration','boredom'): self.assertTrue(0<=x[k]<=1)
        x.felt('raid'); self.assertGreater(x['energy'],.7)
        self.assertEqual(x.face('sad'),'sad')
    def test_off_is_31(self):
        Brain._on['mood'] = False
        self.assertIsNone(mood.begin()); self.assertIsNone(mood.now()); self.assertEqual(mood.pace(),1.)
    def test_waiting_changes_only_a_little(self):
        for n in mood.NAMES:
            self.assertTrue(.8<=mood.WAIT.get(n,1)<=1.5)

class Character(Base):
    def setUp(self):
        super().setUp()
        for n in ('mood','character'): Brain._on[n] = True
        self.enterContext(patch.object(c,'time',m.time))
        self.enterContext(patch.object(places,'DATA',m.file().parent))
    def test_what_she_begins_with(self):
        self.assertGreaterEqual(len({v[0] for v in c.TASTES.values()}),7)
        for q,key in (("what's your favourite animal?",('pigeons','geese')),('do you like pigeons?',('pigeons',)),('what do you think about maps',('maps',)),("what's your dream?",('ambition','museum')),('do you like pineapple on pizza',('pineapple',))):
            self.assertIn(c.about(q,1)[0].key,key,q)
            self.assertTrue(c.notes(q),q)
    def test_no_note_without_a_reason(self):
        for s in ('open the door','I had a long day at work and then went to buy some bread','turn it up','how are you'):
            self.assertEqual(c.notes(s),[],s)
    def test_a_new_opinion_stays(self):
        q = 'what do you think about umbrellas?'
        self.assertTrue(c.said(q,'Umbrellas are roofs for people who could not commit to a house.'))
        self.clock += 5*86400; m._kept.clear()
        self.assertIn('roofs for people',c.notes('do you like umbrellas')[0])
        self.assertIsNone(c.said(q,'I hate umbrellas, they are all liars and thieves.'),'the first one stays')
    def test_what_never_becomes_an_opinion(self):
        self.assertIsNone(c.said('what do you think about my girlfriend','She sounds like somebody who hides the remote.'))
        self.assertIsNone(c.said('do you like seizures','That is a strange question to ask me.'))
        self.assertIsNone(c.said('do you like skiing',"Yesterday I went skiing and it was cold."))
        self.assertIsNone(c.said('do you like skiing',"Why, do you want to take me with you?"))
    def test_one_good_reason_a_day_and_several_to_turn_it(self):
        def give(text):
            o = c.argued(text); self.assertTrue(o,text)
            m.add('taste',text,who='boat_bo',key=o.key,side='against'); return c.about('cats',1)[0].moved()
        self.assertEqual(give('cats are great because they catch mice in the whole street'),1)
        self.assertIsNone(c.argued('but cats are clever because they open doors with their paws'),'not twice a day')
        self.clock += 86401; self.assertIsNone(c.argued('cats are great because they catch mice in the whole street'),'not the same one')
        self.assertEqual(give('but cats are clever because they open doors with their paws'),1)
        self.clock += 86401; self.assertEqual(give('cats kept the grain on old ships safe because rats were afraid'),2)
        self.assertIn('changed your mind',c.about('cats',1)[0].told())
        m.forget_words({'mice','catch'}); self.assertEqual(c.about('cats',1)[0].moved(),1)
    def test_robin_can_set_one(self):
        self.assertTrue(c.told('from now on your favourite game is chess'))
        self.assertIn('chess',c.about('what is your favourite game?',1)[0].text)
        self.assertTrue(c.told('your new favourite game is Tetris'))
        self.assertNotIn('chess',' '.join(o.text for o in c.every()))
        for s in ('you hate me','you like pigeons','is your favourite game chess?','I think you love this'): self.assertIsNone(c.told(s),s)
        self.assertIsNone(c.argued('tetris is boring because the blocks never stop falling down'),'only Robin changes it')
    def test_opinions_from_home_stay_at_home(self):
        c.said('what do you think about umbrellas?','Umbrellas are roofs for people who could not commit.')
        self.air = True
        self.assertEqual(c.notes('do you like umbrellas'),[])
        self.assertTrue(c.notes('do you like pigeons'))
    def test_copy_back_and_reset(self):
        c.said('what do you think about umbrellas?','Umbrellas are roofs for people who could not commit.')
        m.add('promise','tomorrow I try the wheel',about='wheel',due=0)
        file = c.backup(); self.assertNotIn(b'umbrella',file.read_bytes())
        c.reset(); self.assertEqual(len(c.every()),len(c.TASTES)); self.assertEqual(len(m.find('promise')),1)
        self.assertEqual(c.restore(file),1); self.assertTrue(c.notes('do you like umbrellas'))
        self.assertIn('umbrellas',c.look())
    def test_off_is_31(self):
        Brain._on['character'] = False
        self.assertEqual((c.notes('do you like pigeons'),c.said('do you like umbrellas','They are small roofs, honestly.')),([],None))
    def test_a_fault_costs_nothing(self):
        with patch.object(c,'notes',side_effect=RuntimeError):
            self.assertIsInstance(notes.before('Robin','do you like pigeons'),list)

if __name__=='__main__':
    unittest.main()
