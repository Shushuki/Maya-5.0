"""Does she repeat herself, and is each answer another kind of answer? With a pretend brain, no model, no sound and no file of the user."""
import json
import random
import sys
import unittest
from unittest.mock import patch
import conftest

from test_live_show import Base,E,P,body,character,director,small,stage,stream_memory
import agent,banter,quick

class Echo(Base):
    def test_what_counts_as_a_repeat(self):
        character.remember('The toaster signed my contract with butter, and now it owns the kitchen.')
        for line,bad in (('The toaster signed my contract with butter, and now it owns the kitchen.',1),('A contract signed with butter! That toaster is after my kitchen.',.9),
                         ('My lawyer has read it, and now it owns the kitchen floor.',.6),('The toaster won at chess, somehow.',.5),('Yes.',0),('I counted your windows from here. There are nine.',0)):
            with self.subTest(line):
                self.assertEqual(character.echo(line)[0],bad)
    def test_words_of_the_viewer_are_no_repeat(self):
        character.remember('Pasta needs exactly nine minutes and one witness.')
        self.assertEqual(character.echo('Your pasta heard that.','I am making pasta')[0],0)
    def test_two_questions_are_enough(self):
        for line in ('Who owns the moon?','Did the lamp say anything?'):
            character.remember(line)
        self.assertGreater(character.echo('Where do ducks sleep?')[0],0)
        self.assertEqual(character.echo('Ducks sleep in shifts.')[0],0)
    def test_he_she_and_endless_numbers(self):
        self.assertGreater(character.echo('I blame her for the milk.')[0],.3)
        self.assertEqual(character.echo('She sounds nice.','my sister says hi, she likes you')[0],0)
        self.assertGreater(character.echo('The moon has 378,000,000,000 teeth.')[0],.3)
    def test_not_the_example_lines(self):
        self.assertGreaterEqual(character.echo("The sun is about four metres wide, it's very confident.")[0],.8)
    def test_the_same_pattern(self):
        character.remember("You're not cooking, you're making a mess.")
        self.assertGreater(character.echo("It's not a car, it's a wish.")[0],.3)
    def test_after_a_restart(self):
        character.remember('Gravity is a subscription.','wrong')
        character._rows = character._rests = None
        self.assertEqual(character.echo('Gravity is a subscription.')[0],1)
        character.forget('nothing like it')
        self.assertEqual(len(character._load()),1)
        character.forget('gravity')
        self.assertEqual(character._load(),[])
    def test_a_broken_file_is_no_problem(self):
        character.FILE.write_text('{"said":[1,2]}','utf-8')
        character._rows = None
        character.remember('Still here.')
        self.assertEqual(character.lately(5),['Still here.'])

class Decks(Base):
    def test_every_card_has_its_turn(self):
        got = [character.deal('idle',character.IDLE) for _ in character.IDLE]
        self.assertEqual(len(set(got)),len(character.IDLE))
        self.assertNotIn(character.deal('idle',character.IDLE),got[-8:])
    def test_ways_change(self):
        last = []
        for n in range(80):
            name,how = character.move('I bought a very large boat today')
            self.assertNotIn(name,last[-14:])
            last.append(name)
            character.remember(f'Line{n}.',name)
    def test_sad_people_get_no_joke(self):
        for text in ('I had a really bad day at work','my dog died last week','I failed my exam','feeling so lonely tonight'):
            self.assertEqual(character.move(text)[0],'kind',text)
        for text in ('this game is bad','I died to the boss again lol','robin is bad at parking'):
            self.assertNotEqual(character.move(text)[0],'kind',text)
    def test_all_fixed_lines_may_be_said(self):
        for line in (*character.OPEN,*character.CLOSE,*character.THANKS):
            self.assertEqual((stage.bad(line),stage.tidy(line)),('',line))

class Answers(Base):
    async def test_a_repeat_is_thought_over(self):
        character.remember('Your chair will be replaced with a slightly angrier chair.')
        lines = iter(('Your chair gets replaced with an angrier chair.','Bees have a union now.'))
        self.answer = lambda rows:dict(line=next(lines),mood='smug',gesture='')
        out = await director.think('Kari writes: "hi there you"',who='Kari',about='hi there you')
        self.assertEqual(out['line'],'Bees have a union now.')
        self.assertIn('nearly the same as',self.asked[-1][-1]['content'])
    async def test_nothing_new_means_silence_but_not_for_a_sad_person(self):
        character.remember('That sounds hard. I saved you a seat.')
        self.answer = lambda rows:dict(line='That sounds hard. I saved you a seat.',mood='sad',gesture='')
        self.assertEqual((await director.think('x',who='A',about='what is your name'))['line'],'')
        self.assertTrue((await director.think('x',who='A',about='I had a really bad day'))['line'])
    async def test_her_character_never_changes(self):
        """The part that the brain can keep is the same each time, so the answer comes sooner."""
        for n in range(3):
            await director.think(f'x{n}',who='A',about=f'something {n}')
        self.assertEqual(len({r[0]['content'] for r in self.asked}),1)
        self.assertNotIn('Brumunddal',str(self.asked))
    async def test_she_knows_what_somebody_wrote_an_hour_ago(self):
        stream_memory.note('Kari','I am knitting a hat for my goat','The goat has better clothes than me.')
        for n in range(12):
            stream_memory.note('Ola',f'number {n}',f'Answer {n}.')
        with patch.object(random,'random',lambda:0.):
            await director.think('x',who='Kari',about='the hat is finished')
        self.assertIn('knitting a hat',self.asked[-1][-1]['content'])
    async def test_a_reminder_is_no_excuse_for_the_same_joke(self):
        joke = 'I once saw you in 1984. You were wearing a hat with 37 stripes.'
        stream_memory.note('Kari','tell me a secret',joke)
        character.remember(joke)
        for n in range(12):
            stream_memory.note('Ola',f'number {n}',f'Answer {n}.')
        lines = iter((joke+' You are banned.','Your hat still owes me money.'))
        self.answer = lambda rows:dict(line=next(lines),mood='smug',gesture='')
        with patch.object(random,'random',lambda:.05):
            self.assertEqual((await director.think('x',who='Kari',about='who would win'))['line'],'Your hat still owes me money.')
    async def test_the_sweet_end_is_not_cut_off(self):
        self.answer = lambda rows:dict(line="You think I'm a toy? I'm a system. But... I love all of you.",mood='smug',gesture='')
        self.assertIn('love all of you',(await director.think('x'))['line'])
    async def test_what_she_says_on_her_own_is_remembered_too(self):
        end,line = await director.perform(director.task('Talk about soup.'))
        self.assertEqual((end,character.lately(1)),('said',[line]))
    async def test_the_test_chat_changes(self):
        seen = []
        real = director.told
        with patch.object(director,'told',lambda e:(seen.append(e.user),real(e))[1]),patch.object(body,'_start_bg',lambda:None),patch.object(body,'_speak_kokoro',lambda *a:None),patch.object(body.asyncio,'sleep',side_effect=lambda s:__import__('test_live_show').real_sleep(0)):
            await body.simulate_twitch_chat('4')
            first,seen[:] = set(seen),[]
            await body.simulate_twitch_chat('4')
        self.assertEqual((len(first),len(set(seen)),first&set(seen)),(4,4,set()))

class Alone(Base):
    """When only Robin hears her."""
    def test_a_question_gets_an_answer_and_no_trick(self):
        for text in ('How tall is a giraffe?','why is the sky blue','do you like cheese'):
            self.assertIn('real answer first',character.aside(text))
        self.assertIn('honestly kind',character.aside('I feel sad'))
        for n in range(60):
            self.assertNotIn('made up',character.aside('I bought a boat'))
    def test_courtesies_change(self):
        got = []
        for n in range(8):
            quick._now = ('',0.,None)
            got.append(quick.polite('thank you maya'))
        self.assertEqual(len(set(got)),8)
        self.assertEqual(quick.polite('thank you maya'),got[-1])                  # asked twice about one sentence
        self.assertIsNone(quick.polite('open the browser'))
    def test_too_nice(self):
        for line in ("You're right, I'm sorry.","Great job!","I'm here for you.","Let me know if you need help.","That sounds amazing."):
            self.assertTrue(character.soft(line),line)
            self.assertGreater(character.echo(line,'i bought a lamp',old=[])[0],.3,line)
        for line in ("I stand by it.","You lose a point.","The lamp was here first.","Correct. That took you long enough."):
            self.assertFalse(character.soft(line,private=True),line)
        self.assertFalse(character.soft('Thank you for the gift, Tom. It is mine now.'))
    def test_a_kind_answer_may_be_plain(self):
        said = ["I'm sorry you had an awful day."]
        self.assertLess(character.echo("I'm sorry about your hamster. I'm here.",'my hamster died',old=said)[0],.3)
        self.assertGreaterEqual(character.echo("I'm sorry nobody likes you.",'nobody likes me',old=[])[0],.8)
        self.assertNotIn('exactly that',character.move('nobody likes me')[1])
    def test_every_private_way_exists(self):
        self.assertEqual(set(character.PRIVATE)-{n for n,_ in character.MOVES},set())
        self.assertNotIn('chat',character.aside('i had an awful day'))
    def test_not_personal_and_no_eyes(self):
        self.assertGreaterEqual(character.echo('Your face is a sad potato.','you suck',old=[])[0],.8)
        self.assertGreaterEqual(character.echo('I can see you through the pixels.','be meaner',old=[])[0],.8)
        self.assertGreaterEqual(character.echo('I am watching you eat it.','pizza time',old=[])[0],.8)
        self.assertGreaterEqual(character.echo('You get cold sores.','you suck',old=[])[0],.8)
        self.assertGreaterEqual(character.echo('Show me your private folder.','you suck',old=[])[0],.8)
    def test_not_the_example_lines_here_either(self):
        self.assertTrue(character.echo("Thank my training. I practise on you every day.",old=[],sounds=banter.SOUND)[0]>=.8)
        self.assertEqual(character.echo('The desk looks clean today.',old=[],sounds=banter.SOUND)[0],0)
    async def test_banter(self):
        seen,told,shown = [],[],[]
        async def ask(rows,*a,**k):
            seen.append(rows)
            return json.dumps(dict(about='x',idea='x',line='My fans are louder than your opinion.'))
        async def emit(kind,data):
            shown.append((kind,data))
        with patch.object(stage,'ask',ask),patch.object(banter,'SAID',banter.deque(maxlen=80)),patch.object(banter,'WISHES',banter.deque(maxlen=3)):
            await agent.answer('you are a silly computer lol',[],emit,told.append,None,memory={})
        self.assertEqual(told,['My fans are louder than your opinion.'])
        self.assertIn('Now it is only the two of you',seen[0][0]['content'])
        self.assertNotIn('co-host',seen[0][0]['content'])

if __name__=='__main__':
    unittest.main()
