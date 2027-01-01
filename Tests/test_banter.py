"""Small talk between Robin and Maya. With a pretend brain: no model, no sound, no file of the user."""
import json
import unittest
from unittest.mock import AsyncMock,patch
import conftest

from test_live_show import Base,body,character,stage
import agent,banter,learned,memory,registry

class Talk(Base):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.kept = []
        banter.recollect.clear();self.addCleanup(banter.recollect.clear)
        for p in (patch.object(banter,'SAID',banter.deque(maxlen=80)),patch.object(banter,'WISHES',banter.deque(maxlen=3)),
                  patch.object(learned,'rows',lambda:self.kept),patch.object(memory,'on',True)):
            p.start();self.addCleanup(p.stop)
    def brain(self,*lines):
        rows = iter(lines)
        self.answer = lambda asked:dict(about='x',line=next(rows))
    async def test_a_talk_is_no_duel(self):
        """Robin wanted to talk about a series. She teased and compared, and said nothing about it."""
        self.brain('It feels like a hamster wheel for tired people.','That is your fault for sitting there.','The bridges are the best part, because somebody had to plan every arch.')
        history = [dict(role='user',content='i like bridges'),dict(role='assistant',content='It feels like a wet sock.')]
        line = await banter.reply('can we talk about bridges?',history,['Your own opinion about it: talking about the weather is a way to say hello. Use it only when it fits to what was said.'])
        self.assertIn('best part',line); sent = str(self.asked[0])
        self.assertIn('Talk about the subject itself',sent); self.assertNotIn('duel of',sent); self.assertNotIn('wet sock',sent); self.assertNotIn('weather',sent); self.assertIn('i like bridges',sent)
    async def test_teasing_is_still_a_duel(self):
        self.brain('Cute. The spoon is quicker than you.','Your chair wins every race.','Snails send you postcards.'); await banter.reply("you're a slow robot")
        self.assertIn('Robin is your favourite target',str(self.asked[0]))
    async def test_a_bad_day_stays_a_bad_day(self):
        self.brain('I am sorry. That must have felt awful.','That sounds like a hard moment.')
        await banter.reply('today was awful, my boss yelled at me in front of everyone'); await banter.reply('i just stood there')
        self.assertIn('not in this moment',str(self.asked[-1]))
        for text,plays in (('my boss yelled at me',False),('my boss fight is awful',True),('that boss killed me',True)): self.assertEqual(bool(banter.recollect._plays(text)),plays,text)
    def test_what_is_aimed_at_her(self):
        for text,what in (('that film was boring','talk'),('my computer is slow','talk'),('you are boring','fault'),('ur just a computer lol','tease'),('useless','tease')): self.assertEqual(banter.kind(text),what,text)
    async def test_a_correction_gets_no_jab(self):
        self.brain('Got it. Ducks do have teeth-like edges.','Fine, edges then.','Right, edges.'); await banter.reply('that answer was wrong')
        self.assertIn('No jab at Robin',str(self.asked[0])); self.assertNotIn('favourite target',str(self.asked[0]))
    def test_which_notes_belong(self):
        note = 'You were asked about ducks before, at 07:00, and your answer was: %s You still think that.'
        self.assertFalse(banter._useful(note%'"Ducks are a wet hallway."','do you like ducks?')); self.assertTrue(banter._useful(note%'"Ducks are great, because they walk like a boss."','do you like ducks?'))
        self.assertTrue(banter._useful('Your own opinion about it: pineapple on pizza is fine.','i love pineapple')); self.assertTrue(banter._useful('Robin is back after 9 hours.','hi'))
    async def test_no_laughs_signs_or_emojis(self):
        self.brain("<laugh> Haha, you're not a librarian. <sigh> But fine 🥢")
        self.assertEqual(await banter.reply('hello again friend'),"You're not a librarian. But fine.")
    async def test_the_same_line_is_thought_over(self):
        self.brain('Typing is funnier than being ignored.','Typing is always funnier than being dared.','Your keys sound nervous.')
        await banter.reply('i am typing to you')
        self.assertEqual(await banter.reply('dare you'),'Your keys sound nervous.')
        self.assertEqual(len(self.asked),3)
    async def test_an_unwanted_word_is_not_said_and_not_named(self):
        self.kept = [dict(category='preferences',key='x',value='stop saying funnier all the time',saved='')]
        self.brain('That is funnier.','That is better.')
        self.assertEqual(await banter.reply('i bought a boat'),'That is better.')
        self.assertNotIn('funnier',str(self.asked))
        kept = dict(learned._empty(),preferences={'x':dict(value='stop saying funnier all the time',saved=''),'y':dict(value='always use short answers',saved='')})
        with patch.object(learned,'load',lambda:kept):
            self.assertNotIn('funnier',learned.prompt('hello'))
            self.assertIn('always use short answers',learned.prompt('hello'))
    async def test_a_wish_counts_for_the_next_answers(self):
        self.brain('Okay. Hello there.','The boat may stay.')
        await banter.reply('be nice and be shy')
        await banter.reply('i bought a boat')
        self.assertIn('be nice and be shy',self.asked[-1][-1]['content'])
    async def test_a_worn_out_answer_leaves_the_conversation(self):
        self.kept = [dict(category='preferences',key='x',value='never say toaster',saved='')]
        old = [dict(role='user',content='hi'),dict(role='assistant',content='The toaster says hi.'),dict(role='user',content='and you'),dict(role='assistant',content='I am fine.')]
        self.brain('Good.')
        await banter.reply('nice boat',old)
        self.assertNotIn('toaster',str(self.asked[-1]).lower())
        self.assertIn('I am fine.',str(self.asked[-1]))
    async def test_a_broken_answer_is_no_error(self):
        with patch.object(stage,'ask',AsyncMock(return_value='{"about":"x"')):
            self.assertEqual(await banter.reply('hi there friend'),'')
    def test_unwanted_words(self):
        for text,word in (('stop saying funnier all the time, its getting boring','funnier'),('dont say that again i dare you',''),('stop saying "to be honest"','to be honest'),
                          ('never say toaster again','toaster'),('stop it',''),('stop using that word',''),('you never say hello to me','')):
            self.assertEqual(banter.ban(text),word,text)
    def test_ways(self):
        for text,part in (('shut up','at most four words'),('no dont','Robin says no'),('dont say that again i dare you','last line again'),('dont laugh at my sentence','wants something'),('be nice and be shy','wants something'),
                          ('roast the shit out of me','roast'),('your lyrics doesnt make sence','does not like how'),('why you keep repeating','you repeat yourself'),('You are aware that the song didnt make sence?','does not like how'),
                          ('how tall is a giraffe','real answer first'),('i had a really bad day','honestly kind')):
            self.assertIn(part,banter.way(text),text)
    def test_her_name_is_no_no(self):
        self.assertEqual([banter.kind(t) for t in ('maya','please do it','no','stop it please')],['talk','talk','no','no'])
    async def test_quiet_comes_at_once(self):
        self.brain()
        lines = [await banter.reply('shush') for _ in range(4)]
        self.assertEqual((len(set(lines)),self.asked),(4,[]))
    async def test_no_made_up_clock_or_work(self):
        self.brain("It's 10:47.",'I saw your day.',"I'll delete the file.")
        self.assertIn(await banter.reply('i had a really bad day'),banter.SPARE['sad'])
        banter.recollect.clear()                   # another evening
        self.brain('Mine is old. I have been using it since 2016.','It squeaks, I hope.')
        self.assertEqual(await banter.reply('i bought a new mouse today'),'It squeaks, I hope.')
    async def test_a_complaint_gets_no_apology(self):
        self.brain("You're right, I'm sorry about the lyrics.",'The lyrics are fine. The listener is broken.')
        self.assertEqual(await banter.reply('your lyrics doesnt make sence'),'The lyrics are fine. The listener is broken.')
    async def test_praise_and_comfort_only_for_sad_people(self):
        self.brain("That's amazing, well done!",'The boss was tired. Rematch.')
        self.assertEqual(await banter.reply('i finally beat that boss'),'The boss was tired. Rematch.')
        self.brain("I'm sorry about your hamster. I'm here for you.",'Hamsters are small. Rematch.')
        self.assertEqual(await banter.reply('my hamster died this morning'),"I'm sorry about your hamster. I'm here for you.")
    async def test_a_wish_is_not_turned_down(self):
        self.brain("No, I won't do that.",'Meow. This is beneath me.')
        self.assertEqual(await banter.reply('talk like a cat'),'Meow. This is beneath me.')
    async def test_a_tease_stays_away_from_the_person(self):
        self.brain('Your face reminds me of a dented microwave.','Your spelling has a flat tyre.')
        self.assertEqual(await banter.reply('you are a toaster'),'Your spelling has a flat tyre.')
    def test_stop_talking_about(self):
        self.assertEqual(banter.ban('stop talking about toasters'),'toasters')
        self.assertTrue(banter.uses('My toaster is great.',{'toasters'}))
        self.assertFalse(banter.uses('My glass is empty.',{'toasters'}))
    async def test_never_the_same_line_twice(self):
        self.brain(*['The cheese was never there.']*4)
        self.assertNotEqual(await banter.reply('i bought a boat'),await banter.reply('i sold the boat'))
    async def test_a_song_wish_is_not_carried_along(self):
        self.brain('Okay. No song.','Three legs are plenty.')
        await banter.reply('i dont want you to make a new song')
        await banter.reply('my chair has three legs')
        self.assertNotIn('Robin asked',self.asked[-1][-1]['content'])
    def test_facts_go_to_the_tools(self):
        for text in ('Time?','what time is it','how tall is the eiffel tower?','what day is it today'):
            self.assertTrue(banter.wants_facts(text),text)
        for text in ('how old are you','when','why','how much?','do you like pizza?','where are you'):
            self.assertFalse(banter.wants_facts(text),text)
    def test_long_talk_needs_no_tool(self):
        self.assertTrue(banter.chatty('i dont think your lyrics make sence, wich is why i dont want you to make a new song'))
        for text in ('i want you to put all the pictures of my cat together with the ones of the dog','can you tell me how the thing we talked about last week was going to end',
                     'i am going to make dinner, so you can keep quiet while i make food ok?'):
            self.assertFalse(banter.chatty(text),text)

class Commands(Base):
    def test_roast_me_is_no_viewer(self):
        for text in ('roast the shit out of me','roast me','Maya, roast the hell out of me please'):
            self.assertIsNone(body.parse(text),text)
        self.assertEqual(body.parse('roast the hell out of Kari')[1]['viewer_name'],'kari')
        self.assertEqual(body.parse('say hi to Kari')[1]['viewer_name'],'kari')
    def test_the_reason_is_no_part_of_the_wish(self):
        for text,kept in (('stop saying funnier all the time, its getting boring just like your brain','stop saying funnier all the time'),('stop calling me sir','stop calling me sir'),
                          ('always use short answers','always use short answers')):
            self.assertEqual(learned.telling(text)[1]['value'],kept)
    def test_what_a_tool_needs_must_be_filled_in(self):
        for name,(spec,_,fn) in registry.tools.items():
            fields = spec['function']['parameters']
            for key,p in registry.inspect.signature(fn).parameters.items():
                if p.default is p.empty and key in fields.get('properties',{}):
                    self.assertIn(key,fields['required'],name)
        self.assertEqual(registry.tools['remember_fact'][0]['function']['parameters']['required'],['fact'])
    def test_she_knows_her_song(self):
        row = dict(title='Midnight Munch',lyrics=[dict(at=1,line='The cheese is bright')])
        with patch.object(stage,'find',lambda n:type('S',(),dict(newest=staticmethod(lambda:row)))):
            self.assertIn('The cheese is bright',agent.song_note('your lyrics make no sense')[0])
            self.assertEqual(agent.song_note('hello'),[])

if __name__=='__main__':
    unittest.main()
