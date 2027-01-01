"""Something personal is named without a detail at home, and does not exist while others listen. Every sentence in here is invented."""
import asyncio
import json
import types
import unittest
from unittest.mock import AsyncMock,patch
import callbacks,chronicle,discreet,journal,learned,memory,mind,practice,recollect,retell,routing,stage
from test_chronicle import Base,tool,tools

SECRETS = ('my girlfriend and i broke up last night','my dad and i had a huge fight about money','i am so scared of the surgery on monday','we got evicted and have to move out in march','my grandpa died and the funeral is on friday',
    'i am in debt and i can not pay my rent','i cried the whole evening','it is a secret but i want to quit','my sister does not talk to me any more','the hospital called about my test results','i think my husband is lying to me','i got fired today','i have panic attacks again')
HARMLESS = ('my bike has a flat tyre','do you like medieval castles?','i bought an ugly lamp for four euros','can fish get bored?','the final boss killed me again','i am learning to bake bread','pineapple belongs on pizza','i play the cello','we should paint the shed green')
OPEN = ('what did we talk about yesterday','what did we talk about yesterday, in order','what did we talk about last time','what do you remember about me','what did we talk about yesterday, with exact times')
TRACE = 'girlfriend','broke','dog','breakfast','sorry','personal','private matter'

class Words(unittest.TestCase):
    def test_what_is_personal(self):
        for s in SECRETS: self.assertIs(discreet.by_words(s),True,s)
        for s in HARMLESS: self.assertIs(discreet.by_words(s),False,s)
    def test_unsure_counts_as_personal(self):
        for s in ('my cousin sold her old boat','my job is different now','i live near a big lake'):
            self.assertIsNone(discreet.by_words(s),s); self.assertIsNot(discreet.personal(s),False,s)
    def test_the_brain_decides_what_is_open(self):
        with patch.object(stage,'ask',AsyncMock(return_value='{"personal":[2]}')): asyncio.run(discreet.judge(['my cousin sold her old kayak','my cousin moved in with somebody new']))
        self.assertIs(discreet.personal('my cousin sold her old kayak'),False); self.assertIs(discreet.personal('my cousin moved in with somebody new'),True)

class Talks(Base):
    def setUp(self):
        super().setUp(); self.show,self.rec = '',False
        discreet._judged.clear(); mind.past.clear(); retell.left = None
        studio = types.SimpleNamespace(on_air=lambda:self.air,status={})
        real = stage.find
        def find(name):
            if name=='obs_tools': studio.status = dict(on=True,live=self.air,recording=self.rec); return studio
            return real(name)
        for p in (patch.object(stage,'showing',lambda:self.show),patch.object(stage,'find',find)): p.start(); self.addCleanup(p.stop)
    def fill(self):
        for m,(t,a) in enumerate((('my girlfriend and i broke up last night','Oh no. I am sorry about you and your girlfriend.'),('it happened at breakfast','That is a cruel hour.'),('she took the dog','The dog too.'),
                ('do you like medieval castles?','Only the drafty ones.'),('i bought an ugly lamp for four euros','Overpaid.'),('my bike has a flat tyre','Walk, then.'),('can fish get bored?','Ask one.'),('i am learning to bake bread','Brick season.'),('i play the cello','Loudly.'),('we should paint the shed green','No.'))):
            self.turn(t,a,at=self.day(1,9,m*2))
    def ask(self,text):
        got = routing.direct(text); self.assertIsNotNone(got,text)
        return tool(got[0],**got[1])
    def shows(self):
        """Every situation in which somebody else could hear or see it."""
        for name,on in (('co-host',lambda:setattr(self,'show','cohost')),('own show',lambda:setattr(self,'show','twitch')),('OBS streams',lambda:setattr(self,'air',True)),('OBS records',lambda:setattr(self,'rec',True)),
                ('practice with viewers',lambda:(setattr(self,'show','practice'),setattr(practice,'now',practice.Practice(viewers=True))))):
            self.show,self.air,self.rec,practice.now = '',False,False,None
            on()
            yield name
        self.show,self.air,self.rec,practice.now = '',False,False,None
    def test_at_home_it_is_only_named(self):
        self.fill()
        for q in OPEN[:3]+OPEN[4:]:
            out = self.ask(q)
            self.assertIn('something personal',out,q); self.assertEqual(out.count('personal'),1,out)
            for w in ('girlfriend','broke','dog','breakfast','sorry'): self.assertNotIn(w,out,q)
    def test_asked_directly_at_home(self):
        self.fill()
        kept = recollect.asked('Robin','what did i say about my girlfriend',False); self.assertTrue(kept and kept.sure and any('girlfriend' in r for r in kept.rows))
        self.assertIn('girlfriend',self.ask('what was the personal thing i told you yesterday'))
    def test_nothing_of_it_in_a_show(self):
        self.fill(); memory.add('my girlfriend is allergic to nuts'); memory.add('I collect spoons')
        for q in OPEN: self.ask(q)
        for name in self.shows():
            for q in (*OPEN,'what else did we talk about','what else','what did i say about my girlfriend','what did we say about the dog','what was the personal thing i told you yesterday','what do you remember about my girlfriend','do you remember the breakfast'):
                got = routing.direct(q)
                if not got: continue
                out = tool(got[0],**got[1]).lower()
                for w in ('broke up','she took','at breakfast','allerg','something personal','sorry about'): self.assertNotIn(w,out,name+' | '+q)
    def test_what_was_left_before_the_show_is_gone(self):
        self.fill(); self.turn('i am in debt and i can not pay my rent',at=self.day(1,11))
        self.ask('what did we talk about yesterday')
        for name in self.shows():
            out = tool('our_talks',text='what else did we talk about')
            self.assertNotIn('debt',out,name); self.assertNotIn('personal',out,name)
    def test_not_in_what_the_brain_reads(self):
        self.fill(); memory.add('my girlfriend is allergic to nuts'); memory.add('I collect spoons')
        recollect.heard('Robin','my girlfriend and i broke up last night',False); recollect.heard('Robin','i collect spoons',False)
        for name in self.shows():
            text = memory.prompt('how is my girlfriend')+memory.talks('what about my girlfriend')+' '.join(recollect._said('Robin',False))
            self.assertNotIn('girlfriend',text,name)
        self.assertIn('girlfriend',memory.prompt('how is my girlfriend'))
    def test_not_sent_to_the_brain_for_a_summary(self):
        self.fill(); seen = []
        async def ask(rows,*a,**k): seen.append(str(rows)); return json.dumps(dict(parts=[dict(lines=[1],what='you asked whether I like medieval castles',personal=False)]))
        with patch.object(stage,'ask',ask): out = self.ask('what did we talk about yesterday')
        self.assertIn('castles',out); self.assertTrue(seen); self.assertNotIn('girlfriend',''.join(seen))
    def test_what_only_the_brain_notices(self):
        self.turn('my cousin moved in with somebody new',at=self.day(1,9)); self.turn('i play the cello',at=self.day(1,10))
        async def ask(rows,*a,**k): return json.dumps(dict(parts=[dict(lines=[1],what='you told me that your cousin moved in with somebody new',personal=True),dict(lines=[2],what='you told me that you play the cello',personal=False)]))
        with patch.object(stage,'ask',ask):
            out = self.ask('what did we talk about yesterday'); self.assertNotIn('cousin',out); self.assertIn('personal',out)
            self.show = 'cohost'; out = self.ask('what did we talk about yesterday'); self.assertNotIn('cousin',out); self.assertNotIn('personal',out)
    def test_the_panels(self):
        import main,inspect
        source = inspect.getsource(main.Session.receive)+inspect.getsource(main.Session)
        self.assertNotIn('items=memory.everything()',source); self.assertNotIn("'journalRows',journal.recent()",source)
    def test_the_chat_with_the_brain(self):
        rows = [dict(role=r,content=t) for r,t in (('user','my girlfriend and i broke up last night'),('assistant','That is a cruel evening.'),('user','she took the dog'),('assistant','The dog too.'),('user','what is a baker\'s dozen?'),('assistant','Thirteen.'))]
        self.assertEqual([r['content'] for r in discreet.without(rows)],["what is a baker's dozen?",'Thirteen.'])
    def test_obs_starts_in_the_middle(self):
        import conversation,director,time
        for personal_ in (True,False):
            conversation.clear(); director.history.clear()
            for who,t in (('Robin','i play the cello'),('','Loudly, I bet.'),*((('Robin','my girlfriend and i broke up last night'),('','Oh no.')) if personal_ else ())): conversation.turns.append(conversation.Turn(time.monotonic(),who,t))
            director.history.append(('x','y')); self.assertEqual(discreet.went_public(),personal_); self.assertEqual(len(conversation.turns),0 if personal_ else 2); self.assertEqual(len(director.history),0 if personal_ else 1)
        conversation.clear(); director.history.clear()
    def test_her_own_callbacks(self):
        for s in SECRETS: self.assertEqual(callbacks.clean('i promise '+s),'',s)
    def test_forget_does_not_give_it_away(self):
        self.fill()
        for name in self.shows(): self.assertNotIn('stands in',tool('forget',about='girlfriend breakfast'),name)
    def test_a_day_that_was_only_personal(self):
        self.turn('i got fired today',at=self.day(1,9)); out = self.ask('what did we talk about yesterday')
        self.assertIn('something personal',out); self.assertNotIn('fired',out)
        self.show = 'cohost'; self.assertNotIn('personal',self.ask('what did we talk about yesterday'))

class Offer(Base):
    def setUp(self): super().setUp(); mind.past.clear(); retell.left = None
    def talk(self,text):
        got = routing.direct(text); out = tool(got[0],**got[1]); mind.note(got[0],text,out); return out
    def test_yes_goes_on(self):
        for n,t in enumerate(HARMLESS): self.turn(t,at=self.day(1,9+n))
        for word in ('yes','go on','what else','yes please','sure, go on'):
            first = self.talk('what did we talk about yesterday')
            self.assertTrue(first.endswith('?'),first); self.assertNotIn('Ask me',first)
            rest = self.talk(word); self.assertIn('shed',first+rest,word); self.assertNotEqual(first,rest)
    def test_yes_to_something_else(self):
        for n,t in enumerate(HARMLESS): self.turn(t,at=self.day(1,9+n))
        self.talk('what did we talk about yesterday'); mind.note('chat','tell me a joke','Do you like geese?')
        self.assertNotIn((routing.direct('yes') or ('',))[0],('our_talks','recall'))
    def test_facts_go_on_too(self):
        for t in ('i collect spoons','i play the cello','i like leek soup','the shed is green','the kettle is loud','the lamp is ugly'): memory.add(t)
        first = self.talk('what do you remember about me'); rest = self.talk('yes')
        self.assertTrue(first.endswith('?'),first); new = [w for w in ('spoons','cello','leek','shed','kettle','lamp') if w in rest]; self.assertTrue(new,rest)
        for w in new: self.assertNotIn(w,first)

class Wishes(unittest.TestCase):
    def test_only_the_wish(self):
        for said,want in {'stop saying cheerio all the time, its getting old just like my kettle':'you want me to stop saying cheerio so often','never call me captain because it is weird':'you never want me to call you captain','answer in short sentences':'you want me to answer in short sentences',
                "don't sing in the morning, i'm still asleep then":"you don't want me to sing in the morning",'when i say hello, answer in rhymes':'you want me to answer in rhymes when you say hello','keep your answers short. thanks maya':'you want me to keep my answers short',
                'stop saying cheerio its so annoying':'you want me to stop saying cheerio'}.items():
            self.assertEqual(tools._wish(said),want,said)

if __name__=='__main__':
    unittest.main()
