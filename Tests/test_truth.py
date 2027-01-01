"""Made-up deeds, corrections that are right and wrong, and requests that need a real answer. No brain: only what the program checks."""
import json
import random
import time
import unittest
from unittest.mock import AsyncMock,patch
import banter,chronicle,conversation,engine,maya_grounding,mind,practice,recollect,registry,stage,truth

registry.discover()

class Deeds(unittest.TestCase):
    def setUp(self):
        mind.past.clear(); self.addCleanup(mind.past.clear)
        for p in (patch.object(truth,'looking',lambda:False),patch.object(chronicle,'_show',None)): p.start(); self.addCleanup(p.stop)
    def test_claims(self):
        for s in ("I just tidied your folders.","I opened that file this morning.","I've read all your notes.","I saw you dance yesterday.","I heard you sigh.","I secretly renamed your playlist.","I have been counting your clicks all day.",
                  "I can hear your chair from here.","I'm watching you type.","I researched that for hours.","Yesterday I ate a whole cake.","I sent it to your sister already.","I found an old photo of yours."):
            self.assertTrue(truth.invented(s),s)
    def test_fine(self):
        for s in ("I told you so.","I thought you liked it.","I never opened that file.","I didn't see it.","I would have moved it.","If I opened it, I would laugh.","I imagined that I sailed to the moon.","I see what you mean.","I hear you.","I need a break.",
                  "I gave you two points for that.","I picked Steve.","I've been thinking about soup.","I like how you said that.","I want to read that one day.","You opened the wrong door.","I am tired of printers.","I see no reason to stop.","I was wrong.","I made that up.","I got it wrong, sorry.","I see it differently."):
            self.assertEqual(truth.invented(s),'',s)
    def test_proof(self):
        mind.note('open_app','open the paint program','Opening the paint program.')
        self.assertEqual(truth.invented('I opened the paint program for you.'),''); self.assertTrue(truth.invented('I deleted your holiday pictures.'))
        with patch.object(truth,'looking',lambda:True): self.assertEqual(truth.invented('I can see your red window.'),'')
    def test_story_is_free(self):
        self.assertEqual(truth.invented('I steered the ship into a cloud.',about="let's pretend we are pirates"),'')
        with patch.object(chronicle,'_show',dict(story=True)): self.assertEqual(truth.invented('I steered the ship into a cloud.'),'')
    def test_only_the_bad_sentence_goes(self):
        self.assertEqual(truth.honest('Soup is fine. I checked your fridge. Buy bread.'),'Soup is fine. Buy bread.')
    def test_real_history_is_no_invention(self):
        self.assertEqual(maya_grounding.rejection('You said you grew up in that street.','i grew up in that street'),'')
        self.assertTrue(maya_grounding.rejection('You grew up on a farm.','i grew up in that street')); self.assertTrue(maya_grounding.rejection('You used to collect stamps.'))

class Requests(unittest.TestCase):
    def test_wants(self):
        for s,want in {'give me three real benefits of gaming':(3,3),'name five animals that sleep standing':(5,5),'three reasons to visit a lighthouse':(3,3),'explain how a sail works':(2,4),'can you explain in detail how bread rises':(4,7),
                       'briefly explain gravity':(1,2),'what are the pros and cons of a tent':(2,4),'how does a compass work?':(2,4),'why do cats purr':(2,4),'tell me about volcanoes':(2,4),'give me some ideas for dinner':(3,3)}.items():
            self.assertEqual(truth.wants(s),want,s)
        for s in ('i have three cats','that is a good reason','how do you feel','why do you say that','tell me about yourself','you are weird','set a timer for five minutes','i bought two lamps today','why are you like this','how was that','two plus two is five, by the way','two cats sat on the sofa','three of them were wrong','how do i start practice','what do you think about soup'):
            self.assertIsNone(truth.wants(s),s)
    def test_disputes(self):
        for s in ("that's wrong","no, it was four","you mixed that up","i never said that","i said red, not blue","you made that up","are you sure","nope, it is a violin","that never happened","actually it was on tuesday","no you got that wrong"):
            self.assertTrue(truth.disputes(s,'You bought it on Monday.'),s)
        for s in ("no","your jokes are old","haha true","i like that","ok what now","no way","your voice is annoying","i was wrong about the lamp"):
            self.assertFalse(truth.disputes(s,'You bought it on Monday.'),s)
        self.assertFalse(truth.disputes("that's wrong",''))
    def test_only_names(self):
        for s in ('name five animals that are awake at night','ok, list three dutch cities'): self.assertTrue(truth.NAMES.match(s) and truth.wants(s),s)
        for s in ('name three reasons to get up early','list two ways to peel an egg','tell me three real benefits of gaming'): self.assertFalse(truth.NAMES.match(s),s)
    def test_same(self):
        self.assertTrue(truth.same('no, it was nine','You said she has nine hives.')); self.assertFalse(truth.same('no, it was eight','You said she has nine hives.')); self.assertFalse(truth.same('no, not nine','She has nine hives.'))
    def test_hard_moments(self):
        for s in ('my friend lied to me about something important again','my sister yelled at me in front of everybody','i just want to vent for a minute','im so done with everything','nothing works today','that hurt','that was not funny'):
            recollect.clear(); self.assertTrue(recollect.heard('Robin',s,False),s)
        for s in ('i bought a lamp','im done with dinner','my friend used my bike pump','that hurt, haha','your jokes are not funny enough for me lol','i am so done with this boss fight'):
            recollect.clear(); self.assertFalse(recollect.heard('Robin',s,False),s)
        self.assertIn('no advice, no question',recollect._more('i dont need advice, i just want to say it')); self.assertIn('trust them again',recollect._more('should i trust her again, she lied'))
        self.assertTrue(recollect.flippant('Only I understand you.')); self.assertTrue(recollect.flippant("You don't need them."))

class Answers(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        random.seed(3); recollect.clear(); banter.SAID.clear(); mind.past.clear()
        for p in (patch.object(engine,'three',lambda:True),patch.object(stage,'live',lambda:False),patch.object(chronicle,'on',False),patch.object(banter.learned,'rows',lambda:[])): p.start(); self.addCleanup(p.stop)
    async def ask(self,text,answers,before='You bought it on Monday.'):
        brain = AsyncMock(side_effect=[json.dumps(a) for a in answers])
        with patch.object(stage,'ask',brain):
            line = await banter.reply(text,[dict(role='user',content='x'),dict(role='assistant',content=before)])
        return line,brain
    async def test_robin_decides_in_a_shared_story(self):
        with patch.object(truth,'our_story',lambda:True):
            line,brain = await self.ask('no, it is called lanternhouse and it has seven rooms',[dict(check='x',verdict='maya',line='You were wrong. It is called Moonlight, with nine rooms.'),dict(check='x',verdict='robin',line='Lanternhouse with seven rooms, even better.')],'Moonlight sounds nice. Nine rooms.')
        self.assertEqual(line,'Lanternhouse with seven rooms, even better.'); self.assertIn('Robin decides',str(brain.call_args_list[0]))
    async def test_words_that_she_never_said(self):
        before = 'So it is the Lanternhouse, with seven rooms.'
        for s in ('you said the hotel has twelve rooms','but you told me that it has twelve rooms','maya, you said we sell umbrellas to pirates'): self.assertTrue(truth.misquoted(s,before),s)
        for s in ('you said it has seven rooms','you said the lanternhouse has rooms','what did you say about rooms','did i say twelve rooms','you said that funny joke again','the hotel has twelve rooms'): self.assertFalse(truth.misquoted(s,before),s)
        line,brain = await self.ask('you said the hotel has twelve rooms',[dict(check='x',verdict='robin',line='You are right, my mistake, it is twelve.'),dict(check='x',verdict='maya',line='I am sticking with twelve.'),
            dict(check='x',verdict='maya',line='I never said twelve. It is seven, and you set that yourself.')],before)
        self.assertEqual(line,'I never said twelve. It is seven, and you set that yourself.')
        self.assertIn('seven rooms',str(brain.call_args_list[0])); self.assertIn('did not say that',str(brain.call_args_list[0]))
    async def test_a_real_mistake_is_admitted(self):
        recollect.heard('Robin','i bought the drum on friday',False)
        line,brain = await self.ask('no, that was friday',[dict(check='',verdict='robin',line='Mondays are better anyway.'),dict(check='',verdict='robin',line='You are right, it was Friday. Monday had better light.')])
        self.assertIn('Friday',line); self.assertEqual(brain.await_count,2); self.assertIn('i bought the drum on friday',str(brain.await_args_list[0]))
    async def test_what_is_true_stays(self):
        line,brain = await self.ask('no, two and two is five',[dict(check='',verdict='maya',line="You're right, it is five."),dict(check='',verdict='maya',line='Four. Count your fingers, and leave the thumb out of it.')],'Two and two is four.')
        self.assertTrue(line.startswith('Four'))
    async def test_made_up_is_told(self):
        _,brain = await self.ask('did you really do that?',[dict(check='',verdict='robin',line='Caught. I made that up.')],'I tidied your folders last night.')
        self.assertIn('you made it up',str(brain.await_args_list[0]))
    async def test_three_means_three(self):
        two,three = [dict(opener='Finally, a serious question.',points=['It trains your eyes and hands together.','It keeps far friends close to each other.','It teaches you to fail and to try again.'][:n],closer='Now go outside.') for n in (2,3)]
        line,brain = await self.ask('give me three real benefits of gaming',[two,three])
        self.assertEqual(brain.await_count,2)
        for w in ('First,','Second,','Third,','eyes','friends','fail'): self.assertIn(w,line)
    async def test_a_joke_is_a_joke(self):
        import banter
        rows = dict(jokes=['Too short.','I respect geese. No job, no plan, and still everybody steps aside.','The dentist asked about my holiday and then put both hands in the way.','Birthday cake is the only food that one sets on fire first and then eats politely.'],best=1)
        line,brain = await self.ask('tell me a joke',[rows])
        self.assertIn(line,rows['jokes'][2:]); self.assertEqual(brain.await_count,1)          # not the short one, and not her own example
        self.assertTrue(banter.MORE.match('no, tell me another one')); self.assertFalse(banter.MORE.match('another day at work')); self.assertFalse(banter.WANTS_JOKE.search('was that a joke?'))
    async def test_invented_deed_is_asked_again(self):
        good = dict(about='Robin made soup',idea='soup',line='Soup is just wet salad, and you know it.')
        line,brain = await self.ask('i made soup',[dict(good,line='I watched you make it, and you cried.'),good])
        self.assertEqual(line,good['line'])

if __name__=='__main__':
    unittest.main()
