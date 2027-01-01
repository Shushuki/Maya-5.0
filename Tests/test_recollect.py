import asyncio
import json
import time
import unittest
from unittest.mock import patch
import conftest
import registry
registry.discover()
import agent
import banter
import character
import conversation
import director
import engine
import recollect
import stage

def brain(*lines):
    """Answers one after the other, the last one for ever. asked: what it was told."""
    rows,asked = list(lines),[]
    async def ask(messages,form=None,*a,**k):
        asked.append(messages)
        if 'ok' in (form or {}).get('properties',{}): return '{"ok":true}'
        line = rows.pop(0) if len(rows)>1 else rows[0]
        return json.dumps(dict(about='Robin says something.',idea='x',angle='x',line=line,mood='happy',gesture=''))
    ask.asked = asked
    return ask

class Base(unittest.TestCase):
    live = False
    def setUp(self):
        recollect.clear()
        conversation.clear()
        director.history.clear()
        banter.SAID.clear()
        banter.WISHES.clear()
        for p in (patch.object(stage,'live',lambda:self.live),patch.object(engine,'_three',True),patch.object(agent.longterm,'on',False),patch.object(character,'_save',lambda *a:None)):
            p.start()
            self.addCleanup(p.stop)
        self.history,self.memory,self.voice = [],{},[]
    def say(self,text,*lines):
        out = []
        async def emit(kind,data):
            if kind=='start': out.clear()
            elif kind=='token': out.append(data)
        async def no(*a): return False
        def speak(t,**k):
            self.voice.append(t)
            if self.live: director.told_robin(t)
        self.brain = brain(*lines)
        with patch.object(stage,'ask',self.brain):
            asyncio.run(agent.answer(text,self.history,emit,speak,no,speak,self.memory))
        return ''.join(out)

class Serious(Base):
    def test_what_is_hard_and_what_is_not(self):
        for text in ('my sister lost her bakery last week','i have to give up my flat in april','we had to say goodbye to our old cat','my uncle is in the hospital','i cant sleep anymore','everything feels heavy'):
            self.assertTrue(recollect.grave(text),text)
        for text in ('this boss fight is so hard, i died 14 times','i lost my keys','my dog stole a sock','my brother left me his old bike','my neighbour plays trumpet','i feel better lol','my dad died in the game'):
            self.assertFalse(recollect.grave(text),text)
    def test_short_words_belong_to_it(self):
        for live in (True,False):
            self.assertTrue(recollect.heard('Robin','my sister lost her bakery last week',live))
            for text in ("it's hard",'yeah','i dont know','she just sits there'):
                self.assertTrue(recollect.heard('Robin',text,live),text)
    def test_it_ends(self):
        for text in ('anyway, which pizza is the worst?','lol she also eats tuna','haha never mind','do you like rain?','lets talk about something else'):
            recollect.clear()
            recollect.heard('Robin','my sister lost her bakery last week',False)
            self.assertFalse(recollect.heard('Robin',text,False),text)
            self.assertFalse(recollect.heard('Robin','bananas are yellow',False))
    def test_a_question_about_maya(self):
        for text in ('how old are you','who is this','do you like rain'):
            recollect.heard('Robin','my sister lost her bakery last week',False)
            self.assertFalse(recollect.heard('Robin',text,False),text)
        recollect.heard('Robin','my sister lost her bakery last week',False)
        for text in ('what would you do?','do you think i should call her','is it stupid that i am sad?'):
            self.assertTrue(recollect.heard('Robin',text,False),text)
    def test_two_other_things_end_it_too(self):
        recollect.heard('Robin','my sister lost her bakery last week',False)
        self.assertTrue(recollect.heard('Robin','bananas are yellow',False))
        self.assertFalse(recollect.heard('Robin','trains are loud',False))
    def test_it_is_over_after_ten_minutes(self):
        recollect.heard('Robin','my sister lost her bakery last week',False,at=time.monotonic()-700)
        self.assertFalse(recollect.serious('Robin',False))
        self.assertFalse(recollect.heard('Robin','yeah',False))
    def test_her_own_line_tells_it(self):
        self.assertTrue(recollect.heard('Robin','it is, its hard',False,'That sounds like a heavy week.'))
        self.assertFalse(recollect.heard('Kim','it is a boss fight',False,'That sounds like a heavy week.'))
    def test_somebody_else_is_fine(self):
        recollect.heard('Robin','my sister lost her bakery last week',True)
        self.assertFalse(recollect.serious('Kim',True))
        self.assertFalse(recollect.serious('Robin',False))
    def test_private_no_joke_after_bad_news(self):
        self.say('my sister lost her bakery last week','That is a lot to lose.')
        line = self.say("it's hard",'Hard is just a word for a messy living room.','Your printer had worse weeks.','I believe you. Nine years do not go away in a week.')
        self.assertEqual(line,'I believe you. Nine years do not go away in a week.')
    def test_a_fixed_kind_line_at_last(self):
        self.say('my sister lost her bakery last week','That is a lot to lose.')
        self.assertIn(self.say("it's hard",'Hard is just a word for a messy living room.'),recollect.COMFORT)
    def test_no_remarks_by_herself(self):
        import sys
        small = sys.modules['jarvis_plugin_small_talk']
        recollect.heard('Robin','my sister lost her bakery last week',False)
        class Sess:
            where,far = 'pc',False
            free = staticmethod(lambda:True)
            class voice: output,quiet = True,False
        with patch.object(small,'talking',lambda:False),patch.object(small,'held',lambda:False),patch.object(small,'live',lambda:False),patch.object(small,'rest_until',0.):
            self.assertEqual(small.blocked(Sess),'serious')

class Memory(Base):
    def lamp(self):
        for text in ('i bought a really ugly lamp today','it looks like a pineapple with a job','it was 4 euros at a flea market','bananas are yellow'):
            self.say(text,'Fine.')
    def test_real_words_in_view(self):
        self.lamp()
        line = self.say('what did i say about the lamp?','You said it was ugly and looks like a pineapple.')
        self.assertIn('pineapple',line)
        self.assertIn('ugly lamp',self.brain.asked[0][-1]['content'])
        self.assertNotIn('bananas',self.brain.asked[0][-1]['content'])
    def test_invented_answer_is_not_heard(self):
        self.lamp()
        line = self.say('what did i say about the lamp?','You said it was a dumpster fire. My memory is sharp.')
        self.assertIn('ugly lamp',line)
        self.assertNotIn('dumpster',' '.join(self.voice))
    def test_do_you_remember(self):
        self.lamp()
        self.assertIn('ugly',self.say('do you remember what i said about the lamp','You said it was really ugly.'))
    def test_what_did_i_buy(self):
        self.lamp()
        self.assertIn('lamp',self.say('what did i buy?','A car.','A house.','A boat.'))
    def test_never_told(self):
        self.lamp()
        line = self.say('what did i say about my boss?','You said your boss is an idiot.')
        self.assertRegex(line,r"didn't|don't|Not that")
    def test_not_as_if_she_were_robin(self):
        self.say('a colleague of mine called jonte got the job that i wanted','That stings.')
        line = self.say('what did i say about jonte','You said a colleague of mine called jonte got the job that i wanted.','You said that Jonte, your colleague, got the job you wanted.')
        self.assertEqual(line,'You said that Jonte, your colleague, got the job you wanted.')
        self.assertRegex(self.say('what did i say about my mom?','You told me you feel bad.'),r"didn't|don't|Not that")
    def test_other_words_of_comfort(self):
        self.say('my sister lost her bakery last week','That is a heavy thing to carry.')
        self.assertEqual(self.say("it's hard",'It is so heavy.','Nine years, and then nothing. I get that.'),'Nine years, and then nothing. I get that.')
        self.assertEqual(self.say('she just sits there','That is heavy too.','Heavy, all of it.','A heavy week.'),'That is heavy too.')
    def test_not_only_an_echo(self):
        self.assertEqual(self.say('my sister lost her bakery last week','Your sister lost her bakery last week.','It is gone.','Losing that must feel unreal.'),'Losing that must feel unreal.')
    def test_claims(self):
        recollect.heard('Robin','i bought a really ugly lamp today',False)
        for line in ('You said they were a dumpster fire.','You told me your sister moved to Spain.','You called the lamp stupid.'):
            self.assertTrue(recollect.claims(line,'Robin',False),line)
        for line in ('You said the lamp is ugly.','You said it yourself.','If you said that to me, I would leave.','You bought it, I only live here.','As you said, a lamp.',*(l for v in banter.SPARE.values() for l in v)):
            self.assertFalse(recollect.claims(line,'Robin',False),line)
        self.assertEqual(recollect.honest('Nice day. You told me your sister moved to Spain. Bye.','Robin',False),'Nice day. Bye.')
    def test_ordinary_questions_are_not_for_the_record(self):
        self.lamp()
        for text in ('what should i eat','what would you wear','why do you think that?','what is the capital of france','how do i open a folder'):
            self.assertIsNone(recollect.asked('Robin',text,False),text)

class OnAShow(Base):
    live = True
    def test_robin_talks_with_maya_3(self):
        self.say('cats are better than dogs','Dogs tell you when somebody is at the door.')
        self.assertIn(' and hosts the Twitch stream together with Robin',self.brain.asked[0][0]['content'])
    def test_kind_and_true(self):
        self.say('my sister lost her bakery last week','That is a lot to lose.')
        self.assertEqual(self.say("it's hard",'Hard is just a word for a messy living room.','I believe you.'),'I believe you.')
        self.assertIn('bakery',self.say('what did i say about my sister?','You said she was a dumpster fire.'))
    def test_what_was_private_stays_private(self):
        self.live = False
        self.say('i bought a really ugly lamp today','Fine.')
        self.live = True
        line = self.say('what did i say about the lamp?','You did not tell me.')
        self.assertNotIn('ugly',line)
        self.assertNotIn('ugly',json.dumps(self.brain.asked))
    def test_a_viewer_too(self):
        conversation.viewer('kim','my grandpa is in the hospital since sunday')
        conversation.viewer('kim','its hard')
        self.assertTrue(conversation.Plan('kim','its hard').sad)
        plan = conversation.Plan('kim','what did i say about my grandpa?')
        self.assertIn('hospital',plan.recall.rows[0])
        conversation.viewer('kim','anyway, do you like rain?')
        self.assertFalse(conversation.Plan('kim','anyway, do you like rain?').sad)
        self.assertFalse(conversation.gentle('kim'))
    def test_no_new_idea_into_a_hard_moment(self):
        recollect.heard('Robin','my sister lost her bakery last week',True)
        host = director.Host(director.Lineup(),robin=True)
        self.assertFalse(host.may())
    def test_a_rehearsal_and_a_stream(self):
        """The brain says that this is too private for viewers. On a stream that counts. Before it, only Robin listens."""
        studio = stage.find('obs_tools')
        for on_air in (True,False):
            recollect.clear();conversation.clear();self.history.clear()
            with patch.object(studio,'status',dict(on=True,live=on_air,recording=False)),patch.object(studio,'_seen_live',on_air),patch.object(stage,'allowed',new=lambda text,go_on=None:self.no(text)):
                self.say('my sister lost her bakery last week','That is a lot to lose.')
                line = self.say('what did i say about my sister?','You said your sister lost her bakery last week.')
            self.assertEqual('bakery' in line,not on_air,line)
            self.assertEqual(line in banter.LATER,on_air)
        with patch.object(studio,'status',dict(on=False)),patch.object(studio,'_seen_live',False):
            self.assertFalse(stage.unseen())             # nobody knows, so it counts as a stream
    async def no(self,text):
        return False
    def test_no_label_in_her_line(self):
        shown = []
        class Page:
            async def emit(self,kind,data): shown.append((kind,data))
        import inspect
        self.assertNotIn('[{label}]',inspect.getsource(stage.say))

if __name__=='__main__':
    unittest.main()
