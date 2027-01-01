"""Short answers about what she knows, a real summary of the day, and: asking is no proof. Every sentence in here is invented."""
import asyncio
import json
import re
import time
import unittest
from unittest.mock import patch
import activity,chronicle,journal,learned,memory,plugins_text,retell,routing,stage
from test_chronicle import Base,tool,tools

KEPT = [dict(category=c,key=k,value=v) for c,k,v in (
    ('folders','trucks','D:\\Games\\Trucks\\Mods'),('workflows','film time','close firefox | turn the volume up'),('rules','.stl','Prints'),
    ('preferences','a','say good evening to the parrot'),('preferences','b','that was a good one'),('preferences','c','hahaha again'),('preferences','d','what is that?'),
    ('preferences','e','answer in short sentences'),('preferences','f','never call me captain'),('preferences','g','open https://www.example.com/watch?v=abc123 when I say film'))]

class About(Base):
    def setUp(self):
        super().setUp()
        for p in (patch.object(learned,'rows',lambda:[dict(r) for r in KEPT]),): p.start(); self.addCleanup(p.stop)
    def ask(self,text='what do you remember about me'):
        name,args = routing.direct(text)
        self.assertEqual(name,'recall',text)
        return tool(name,**args)
    def test_every_way_to_ask(self):
        for s in ('what do you remember about me','What do you know about me?','tell me everything you know about me','hey maya, what do you remember about me'):
            self.assertEqual(routing.direct(s),('recall',{}),s)
    def test_short_and_spoken(self):
        for t in ('my boat is blue','I play the cello','my bike is called Rudolf','I am afraid of geese','my favourite soup is leek'): memory.add(t)
        out = self.ask()
        self.assertLessEqual(len(out.split()),70,out)
        self.assertLessEqual(len(re.findall(r'[.!?](?:\s|$)',out)),6,out)
        self.assertIn('leek',out)                                    # the newest first
        for never in ('Trucks','film time','parrot','hahaha','stl','good one','http','\\','what is that'):
            self.assertNotIn(never,out)
        more = self.ask('what else')
        self.assertIn('boat',out+more)
        self.assertNotEqual(out,more)
    def test_a_line_to_say_is_no_wish(self):
        for s in ('say good evening to the parrot','that was a good one','hahaha','what is that?','tell chat hello','maya say cheese','nice','oh no','not that one'):
            self.assertFalse(learned.standing(s),s)
        for s in ('answer in short sentences','never call me captain','stop saying sir','always knock first','I prefer tea','call me boss','from now on be shorter','say hello when I come home','no more puns','keep answers short'):
            self.assertTrue(learned.standing(s),s)
    def test_the_rest_reaches_no_prompt(self):
        data = {c:{r['key']:dict(value=r['value']) for r in KEPT if r['category']==c} for c in ('folders','files','preferences','workflows','rules')}
        with patch.object(learned,'load',lambda:data): text = learned.prompt('good evening, how is the parrot')
        self.assertNotIn('good evening to the parrot',text); self.assertNotIn('hahaha',text); self.assertNotIn('good one',text)
        self.assertIn('answer in short sentences',text)
    def test_asked_by_name(self):
        self.assertIn('trucks',self.ask('which folders do you know').lower())
        self.assertIn('film time',self.ask('which commands do you know'))
        self.assertIn('Prints',self.ask('what rules do you have'))
    def test_no_address_aloud(self):
        self.assertEqual(plugins_text.aloud('open https://www.example.com/watch?v=abc123 now'),'open Example page now')
        self.assertEqual(plugins_text.aloud('it is in D:\\Games\\Trucks\\Mods'),'it is in Mods')
    def test_nothing_is_changed(self):
        self.ask(); self.ask('what else')
        self.assertEqual(len(learned.rows()),len(KEPT))

class Day(Base):
    def fill(self):
        for h,m,t in ((0,1,'do you think fish dream when they sleep?'),(0,2,'i sold the old boat to a dentist'),(0,3,'I play the cello')):
            self.turn(t,at=self.day(1,9+m))
    def ask(self,text='what did we talk about yesterday, in order'): return asyncio.run(retell.overview(text))
    def test_plain_without_a_brain(self):
        self.fill(); out = self.ask()
        places = [out.find(w) for w in ('fish','boat','cello')]
        self.assertEqual(places,sorted(places),out); self.assertNotIn(-1,places,out)
        self.assertNotRegex(out,r'\d\d:\d\d')                      # loose times
        self.assertNotIn('"',out)
        self.assertRegex(self.ask('what did we talk about yesterday, with exact times'),r'\d\d:\d\d')
    def test_what_the_brain_invents_is_not_said(self):
        self.fill()
        async def liar(*a,**k):
            return json.dumps(dict(parts=[dict(lines=[1],what='we planned a wedding in Portugal',personal=False),dict(lines=[2],what='you told me that you sold the old boat to a dentist',personal=False),dict(lines=[3],what='you won a cello contest in Vienna',personal=False)]))
        with patch.object(stage,'ask',liar): out = self.ask()
        for lie in ('wedding','Portugal','contest','Vienna'): self.assertNotIn(lie,out)
        self.assertIn('dentist',out)
    def test_a_slow_brain(self):
        self.fill()
        limit = []
        async def slow(messages,form=None,temperature=.9,tokens=120,seconds=25,**k): limit.append(seconds); raise asyncio.TimeoutError
        with patch.object(stage,'ask',slow): out = self.ask()
        self.assertEqual(limit,[retell.SLOW]); self.assertLessEqual(limit[0],15); self.assertIn('cello',out)
    def test_small_talk_and_orders_are_left_out(self):
        self.fill(); self.turn('hahaha that was good',at=self.day(1,13)); self.turn('open spotify',at=self.day(1,14),trace=['open_app · direct'])
        out = self.ask().lower()
        self.assertNotIn('haha',out); self.assertNotIn('spotify',out)
    def old(self,text,at):
        """A row as it was written before 3.1: it does not say where it was said."""
        journal.init(); activity.query('INSERT INTO conversations(payload) VALUES (?)',journal.protect(json.dumps(dict(stamp=at.isoformat(timespec='seconds'),source='typed',ms=900,status='finished',command=text,reply='Fine.',trace=[])).encode(),True))
    def test_old_practice_is_practice(self):
        self.fill()
        for h,t in ((14,'start practice'),(14.1,'pineapple belongs on pizza'),(14.2,'stop practice'),(16,'my kettle whistles in tune')): self.old(t,self.day(1,int(h),round(h%1*60)))
        got = {r.text:r.space for r in chronicle.rows() if r.who=='Robin'}
        self.assertEqual(got['pineapple belongs on pizza'],'practice'); self.assertNotEqual(got['my kettle whistles in tune'],'practice')

class AskingIsNoProof(Base):
    ASK = 'do you remember our balloon ride over Iceland?'
    def test_the_question_becomes_no_memory(self):
        self.turn(self.ASK,'No, and I would remember that.',at=self.day(1,10)); self.turn('I play the cello',at=self.day(1,11))
        self.assertEqual({r.text:r.kind for r in chronicle.rows() if r.who=='Robin'}[self.ASK],'question')
        for q in ('what did we talk about yesterday','what did we say about the balloon','what did we say about Iceland'):
            out = asyncio.run(retell.overview(q))
            self.assertNotRegex(out,r"(?i)\b(?:we (?:rode|flew|went|did)|our story|you said .*balloon|you told me .*balloon)",q+' | '+out)
        self.assertEqual([r for r in memory.everything() if 'alloon' in r['text']],[])
    def test_other_ways_to_ask(self):
        for s in ('remember our trip to the moon?','did I ever tell you about the lighthouse?','have we talked about the flood?','can you still recall the parade in Oslo?'):
            self.assertEqual(chronicle.kind('Robin',s,False),'question',s)
        for s in ('remember that I play the cello','I remember the flood well'):
            self.assertNotEqual(chronicle.kind('Robin',s,False),'question',s)

if __name__=='__main__':
    unittest.main()
