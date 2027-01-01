"""Step 5 of Maya 4.0: her unfinished interests, and what she begins by herself. Everything here is invented."""
import ast
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import conversation
import hosting
import practice
import stage
import Brain
from Brain import continuity,director as d,interests as i,memory as m,mood
from test_continuity import Base

import registry
registry.discover()             # the real list of words that never go on a stream
class Own(Base,unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        super().setUp()
        for n in ('director','interests','humour','mood','character'): Brain._on[n] = True
        self.enterContext(patch.object(i,'time',m.time))
        self.enterContext(patch.object(mood,'_me',mood.Mood()))
        self.enterContext(patch.dict(Brain._level,{'initiative':50}))
class Interests(Own):
    def test_an_open_question_is_noticed(self):
        for who,s in (('boat_bo','I always wondered why flamingos stand on one leg'),('','Nobody knows why socks have no left and right.'),('Robin','maya you should find out why bread gets hard and cookies get soft')):
            self.assertTrue(i.noticed(who,s),s)
        self.assertTrue(i.rows()[-1]['wish'])
        for who,s in (('boat_bo','I wonder why you are so weird'),('boat_bo','I wonder what my boss thinks'),('Robin','find out why the printer in the office is so slow'),('boat_bo','you should find out why the moon is so bright'),('','I love bread.'),
                ('boat_bo','I wonder why flamingos are standing on one leg'),('Robin','I wonder why seizures happen at night')):
            self.assertIsNone(i.noticed(who,s),s)
    def test_order(self):
        i.add('challenge','finish the wooden track without a crash'); q = i.add('question','why flamingos stand on one leg'); w = i.add('question','why old bread gets hard',wish=True)
        self.assertEqual([r['id'] for r in i.order()][:2],[w['id'],q['id']])
    def test_not_more_than_six(self):
        for n in ('red kites like windy hills','old clocks are always late','blue paint dries slowly','small boats have big names','loud frogs live longer','tall lamps lean left','sweet apples float better'):
            i.add('debate',n); self.clock += 1
        self.assertEqual(len(i.rows()),i.MOST)
    def test_a_question_until_it_is_answered(self):
        q = i.add('question','why flamingos stand on one leg')
        self.assertIn('do not know',i.task(q))
        self.assertFalse(i.holds(q,'Flamingos do it because of 37 muscles.')); self.assertFalse(i.holds(q,'Bread is nice.')); self.assertTrue(i.holds(q,'Why do flamingos stand on one leg? I need to know.'))
        i.moved(q,'Why do flamingos stand on one leg?'); self.assertIsNone(i.due(),'not twice on one day')
        self.clock += 86400; self.assertIn('guess',i.task(i.due()))
        i.learned('Why do flamingos stand on one leg?','Flamingos use less muscle power on one leg than on two.')
        self.assertIn('less muscle power',i.task(i.due())); i.moved(i.due(),'I found out about the flamingos: it takes less muscle power on one leg.')
        self.assertEqual(i.rows(),[])
    def test_a_story_over_many_evenings(self):
        r = i.add('story','A teapot decides that it wants to become mayor of the shelf')
        for n in range(i.END['story']):
            t = i.task(i.due()); self.assertIn('made' if n else 'make up',t); self.assertEqual('end now' in t,n==i.END['story']-1)
            i.moved(i.due(),f'The teapot opened the door number {n}.'); self.clock += 86400
            if n<i.END['story']-1: self.assertIn(f'door number {n}',i.task(i.due()))
        self.assertIsNone(i.due())
    def test_she_lets_go(self):
        r = i.add('debate','a sandwich must be cut into triangles')
        for _ in range(3): i.failed(r)
        self.assertIsNone(i.due()); self.assertEqual(i.rows(),[])
        i.add('debate','cold tea is better than hot tea'); self.clock += 36*86400; self.assertIsNone(i.due())
    async def test_new_ones_at_most_once_a_day(self):
        calls = []
        async def ask(*a,**k): calls.append(1); return json.dumps(dict(question='why cats knock things from tables',story='A spoon runs away from home to see the sea',debate='The crust is the best part of the bread'))
        with patch.object(stage,'ask',ask):
            self.assertEqual(await i.refill(),3); self.assertEqual(await i.refill(),0); self.assertEqual(len(calls),1)
        self.assertEqual({r['sort'] for r in i.rows()},{'question','story','debate'})
    def test_it_cannot_do_anything_but_talk(self):
        import sys
        for f in ('interests','director','character','mood','continuity','memory','notes'):
            names = {a.name.split('.')[0] for n in ast.walk(ast.parse((Path(i.__file__).parent/(f+'.py')).read_text('utf-8'))) if isinstance(n,(ast.Import,ast.ImportFrom)) for a in n.names}
            self.assertFalse(names&{'registry','subprocess','aiohttp','requests','webbrowser','execute','socket','shutil'},f)
    def test_off_is_31(self):
        Brain._on['interests'] = False
        self.assertIsNone(i.add('question','why flamingos stand on one leg')); self.assertEqual(i.rows(),[]); self.assertIsNone(i.due())
class Ideas(Own):
    def ready(self): return patch.multiple(d,_next=0.,_sort='')
    def test_what_robin_wanted_goes_first(self):
        i.add('question','why flamingos stand on one leg'); row = continuity.note("I'm going to try the wooden wheel tomorrow"); self.assertEqual(d.pick(True).sort,'interest')
        self.clock = row['due']+60; self.assertEqual(d.pick(True).sort,'follow'); self.assertNotEqual(d.pick(False).sort,'follow','said at home, so not on a show')
    def test_during_a_show(self):
        i.add('question','why flamingos stand on one leg')
        with self.ready(),patch.object(hosting,'quiet',lambda:False),patch.object(conversation,'about_hard',lambda:False):
            item = d.supplier.next([],0); self.assertTrue(item.check('Why do flamingos stand on one leg?')); item.said('Why do flamingos stand on one leg?',1.)
            self.assertEqual(m.find('interest')[0]['step'],1); self.assertIsNone(d.supplier.next([],0),'then a while nothing')
        with self.ready(),patch.object(hosting,'quiet',lambda:True): self.assertIsNone(d.supplier.next([],0),'Robin concentrates')
        with self.ready(),patch.object(hosting,'quiet',lambda:False),patch.object(conversation,'about_hard',lambda:True): self.assertIsNone(d.supplier.next([],0),'a serious moment')
    def test_a_practice_uses_nothing_up(self):
        i.add('question','why flamingos stand on one leg'); offer = d.pick(True)
        with patch.object(practice,'now',SimpleNamespace(viewers=[],keep=False)): offer.said('Why do flamingos do that?')
        self.assertEqual(m.find('interest')[0]['step'],0)
    def test_the_slider(self):
        Brain._level['initiative'] = 0; low = d.drive(); Brain._level['initiative'] = 100
        self.assertLess(low,.5); self.assertGreater(d.drive(),1.5)

if __name__=='__main__':
    unittest.main()
