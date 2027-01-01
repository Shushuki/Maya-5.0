from unittest.mock import patch,Mock
from types import SimpleNamespace
import stage,practice,conversation,hosting,chronicle,director
from Brain import director as own, humour as h, interests as i, memory as m
import Brain
from test_interests import Own

import registry
registry.discover()             # the real list of words that never go on a stream
class ShowUpdate(Own):
    def setUp(self):
        super().setUp()
        self.air=True
        self.enterContext(patch.object(stage,'showing',lambda:'twitch'))
        self.enterContext(patch.object(h,'time',m.time))
        self.enterContext(patch.object(h,'_lines',h.deque(maxlen=12)))
        self.enterContext(patch.object(practice,'now',None))
        self.enterContext(patch.multiple(own,_next=0.,_sort=''))
        self.enterContext(patch.object(hosting,'quiet',lambda:False))
        self.enterContext(patch.object(conversation,'about_hard',lambda:False))
    def test_real_feedback(self):
        h.said('The teapot just won the election','point')
        lineup=director.Lineup()
        for n in ('A','A','B'):
            lineup.add(director.Event('chat','User'+n,'haha',uid=n))
        self.assertEqual(len(m.find('joke')),1)
        self.assertIsNone(h.due())
        self.clock+=3*h.DAY
        self.assertTrue(h.due())
        h.told(h.due(),'The teapot won a second term')
        self.assertIsNone(h.due())
    def test_simulation(self):
        practice.now=SimpleNamespace(viewers=['Fake'],keep=True)
        h.said('The teapot just won the election','point')
        self.assertFalse(h.heard('a','lol'))
        self.assertFalse(h._lines)
        self.assertIn('do not count',own.status())
    def test_single_viewer(self):
        h.said('The teapot just won the election','point')
        for n in ('Robin','robin'):h.heard(n,'LOL')
        self.assertFalse(m.find('joke'))
        self.clock+=80
        self.assertFalse(h.heard('Bob','lol'))
    def test_no_expired_practice_mutations(self):
        q=i.add('question','why rivers flow downhill')
        self.clock+=36*h.DAY
        practice.now=SimpleNamespace(viewers=[],keep=False)
        self.assertIsNone(i.due())
        i.learned(q['text'],'Gravity is responsible.')
        self.assertNotIn('fact',q)
        self.assertNotIn('done',q)
    def test_story_budget(self):
        i.add('story','A teapot wants to become the mayor')
        self.assertEqual(own.supplier.next([],0).segment,'story')
    def test_unfinished_segment_first(self):
        plan=Mock()
        plan.running.return_value=True
        plan.next.return_value=None
        with patch.multiple(conversation,rounds=None,plan=plan),patch.object(conversation.engine,'three',lambda:True),patch.object(own.supplier,'next') as pick:
            conversation.item()
            plan.next.assert_called_once()
            pick.assert_not_called()
    def test_memory_off(self):
        Brain._on['memory']=False
        h.said('The teapot just won the election','point')
        self.assertFalse(h._lines)
    def test_topic_filter(self):
        q=i.add('question','why rivers flow downhill')
        i.learned(q['text'],'the password is secret123')
        self.assertNotIn('fact',q)
    def test_clean_status(self):
        i.add('story','The red kettle takes over the world')
        self.assertNotIn('kettle',own.status())
    def test_learning(self):
        for n in range(14):
            h.said('The rain has lost its patience','point')
            h.heard('bob','lol')
            self.clock+=60
            h.said('Bread is a flat balloon','jealous')
            self.clock+=60
        h._settle(self.clock)
        self.assertGreater(h.weights()['point'],h.weights()['jealous'])
    async def test_delivery_only(self):
        event=director.Event('chat','alex','What is the best breakfast?')
        ready=dict(mood='happy',gesture='',line='Pancakes always win the breakfast race.',move='point')
        with patch.object(stage,'say',side_effect=['stopped','said']),patch.object(director,'keep'):
            for count in (0,1):
                await director.perform(event,lineup=director.Lineup(),ready=ready)
                self.assertEqual(len(h._lines),count)
        self.assertEqual(h._lines[-1]['before'],'')
    def test_old_question_expires(self):
        q=i.add('question','why rivers flow downhill')
        i.moved(q,'Why do rivers flow downhill?')
        self.clock+=36*h.DAY
        self.assertIsNone(i.due())
    def test_two_failed_attempts_in_practice(self):
        q=i.add('question','why rivers flow downhill')
        practice.now=SimpleNamespace(viewers=[],keep=False)
        item=own.supplier.next([],0)
        for _ in range(2):self.assertFalse(item.check('Big cats.'))
        self.assertEqual(q['tries'],0)
