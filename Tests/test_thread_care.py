"""Answers to the right person, about the right thing, and not the same one again. The brain is a stand-in that makes the mistake first and the right answer after it.

"Test Maya Chat.bat" runs this file. No stream, no sound, nothing goes online.
"""
import asyncio, json, random, types, unittest
from unittest.mock import patch
import conftest, test_maya6 as B
import character, conversation as C, director, learn, maya_dialogue as D, stage, thread_care as K
from Brain import six
NS = types.SimpleNamespace
class Talk(B.Base):
    def talk(self, *rows, seed=3):
        """rows: (who, message, her ideas in turn). Returns (what she said, what the brain read for each message)."""
        read, now = [[] for _ in rows], [0]
        async def ask(rows_, *a, **k):
            if rows_[-1]['content'].startswith('Line:'): return '{}'
            n = now[0]; read[n].append(rows_[-1]['content']); ideas = rows[n][2]; line = ideas[min(len(read[n]), len(ideas)) - 1]; return json.dumps(dict(line=line, mood='happy', gesture=''))
        async def go():
            work = learn.Work(dict(minutes=9, calls=99, temp=90, id='x', brain='b'), self.dir, 'http://x'); work.room = lambda: asyncio.sleep(0); out = []
            with patch.object(stage, 'ask', ask), learn.Theatre(work.job):
                for n, (who, text, _) in enumerate(rows): now[0] = n; out.append((await learn.answer(work, who, text))[0])
            return out
        character._load().clear(); random.seed(seed); return asyncio.run(go()), read

class RightViewer(Talk):
    DOG, SHOE = ('Ben', 'my dog stole a shoe', ['One shoe is a hostage. Negotiate.']), ('Ann', 'I burned the garlic. again.', ['Garlic has declared war on your kitchen.'])
    def test_a_name_of_somebody_else(self):
        for seed in range(6): self.assertEqual(self.talk(self.DOG, ('Ann', 'I painted my fence', ['Ben, which colour did it deserve?', 'The neighbours will need a meeting about that.']), seed=seed)[0][1], 'The neighbours will need a meeting about that.')
    def test_a_thing_of_somebody_else(self):
        for seed in range(6): self.assertEqual(self.talk(self.DOG, ('Ann', 'I painted my fence', ['Your dog chose the colour, obviously.', 'The neighbours will need a meeting about that.']), seed=seed)[0][1], 'The neighbours will need a meeting about that.')
    def test_a_complaint_is_about_their_own_question(self):
        _, read = self.talk(('Ann', 'which is better, Mario or Zelda', ['Soup beats both of them.']), ('Ben', 'I like slow night trains', ['Trains are soup with wheels on.']), ('Ann', "that\u2019s not what I asked", ['Sorry, I dodged. Zelda, because the hat is honest.'])); last = read[2][0]
        self.assertIn('Their earlier message was "which is better, Mario or Zelda"', last); self.assertNotIn('You are talking about "I like slow night trains"', last)
    def test_a_follow_up_stays_with_its_own_thread(self):
        _, read = self.talk(self.SHOE, self.DOG, ('Ann', 'it is black now', ['Black garlic costs money. Call it luxury.'])); self.assertNotIn('You are talking about "my dog', read[2][0]); self.assertIn('I burned the garlic', read[2][0])
    def test_others_may_still_join_in(self):
        C.lines[:] = []; 
        with patch.object(stage, 'live', lambda: True): C._heard('Ann', 'pineapple belongs on pizza', '', 0); C.said('Pineapple on pizza is a brave crime.', 'Ann', 'pineapple belongs on pizza'); C._heard('Ben', 'yes exactly', '', 0); self.assertTrue(C.Plan('Ben', 'yes exactly').belongs); C._heard('Cy', 'pizza with fish is worse', '', 0); self.assertTrue(C.theirs('Cy', 'pizza with fish is worse'))
        C.clear()
    def test_rules(self):
        rows = [NS(who='Ben', text='my dog stole a shoe'), NS(who='Ann', text='I have a cat'), NS(who='Maya', text='Hm.')]
        for bad in ('Ben, hide it.', 'Hey Ben, hide it.', 'Hide it, Ben.'): self.assertTrue(K.misnamed(bad, rows, 'Ann', 'I have a cat'), bad)
        for good in ('Ben has a dog, you have a cat. This will end badly.', 'Hide it, Ann.', 'Benches are chairs, for friends.'): self.assertEqual(K.misnamed(good, rows, 'Ann', 'I have a cat'), '', good)
        self.assertEqual(K.misnamed('Ben, she means you.', rows, 'Ann', 'Ben is funny'), ''); self.assertEqual(K.borrowed('Ben, your dog is a thief.', rows, 'Ben', 'he did it again'), ''); self.assertEqual(K.borrowed('Keep it away from Ben, your dog lover.', rows, 'Ann', 'hm'), ''); self.assertEqual(K.borrowed('My dog would never.', rows, 'Ann', 'hm'), '')

    def test_a_memory_of_somebody_else(self):
        rows = [NS(who='Ann', text='hello again')]; old = [('Ben', 'Ben has a dog that steals shoes.'), ('Ann', 'Ann plays the trumpet at night.')]
        self.assertIn('Ben', K.borrowed('Did your dog behave this week?', rows, 'Ann', 'hello again', old)); self.assertEqual(K.borrowed('Is your trumpet still awake?', rows, 'Ann', 'hello again', old), ''); self.assertEqual(K.borrowed('Ben, is your dog in jail?', rows, 'Ann', 'how is Ben', old), ''); self.assertEqual(K.borrowed('Did your dog behave?', rows, 'Ann', 'my dog says hi', old), '')
        import stream_memory
        async def rows_(who, about, most=4): return [dict(who='Ben', text='Ben has a dog that steals shoes.', at=0, kind='claimed')]
        with patch.object(stream_memory, 'recall_rows', rows_): self.assertEqual(self.talk(('Ann', 'I am back from work', ['Your dog missed you more than I did.', 'Work has returned you in one piece. Suspicious.']))[0], ['Work has returned you in one piece. Suspicious.'])

class SameThing(Talk):
    def test_garlic_from_the_first_answer_on(self): self.assertEqual(self.talk(('Ann', 'I burned the garlic. again.', ['That steak looks like coal.', 'The garlic has resigned.']))[0], ['The garlic has resigned.'])
    def test_garlic_after_three_messages(self):
        out, read = self.talk(('Ann', 'I burned the garlic. again.', ['The pan had a hard day.']), ('Ann', 'it is black now', ['Black is a colour for shoes.']), ('Ann', 'so what do I eat now', ['Eat the steak, it deserves it.', 'The garlic. Call it charcoal and eat with pride.'])); self.assertIn('garlic', out[2]); self.assertIn('I burned the garlic. again. / it is black now', read[2][0])
    def test_a_cat_is_no_dog(self): self.assertEqual(self.talk(('Ann', 'my cat fell off the couch', ['Gravity has one enemy.']), ('Ann', 'and then what', ['Then your dog filed a complaint.', 'Then your cat blamed the couch.']))[0][1], 'Then your cat blamed the couch.')
    def test_rules(self):
        for line, said in (('That steak is coal.', 'I burned the garlic'), ('Your brother again?', 'my sister plays the trumpet'), ('So the guitar at night?', '')): self.assertEqual(bool(K.swapped(line, said)), bool(said), line)
        for line, said in (('Toast is safer, and it knows its limits.', 'I burned the garlic'), ('The bread is innocent.', 'I burned my toast'), ('Your puppy is a criminal.', 'my dog ate it'), ("The neighbour's dog saw it.", 'my cat is gone'), ('That takes the cake.', 'I burned the garlic'), ('The garlic ruined the steak.', 'I burned the garlic'), ('My uncle is a lamp.', 'my dad is late')): self.assertEqual(K.swapped(line, said), '', line)
    def test_a_word_that_was_taken_back(self):
        about = 'no, the garlic, not the steak'; self.assertEqual(K.denied(about), 'steak'); self.assertTrue(K.swapped('Sorry. The steak then.', 'I burned the garlic', about)); self.assertEqual(K.swapped('Sorry, garlic. The steak was my invention.', '', about), '')
        out, _ = self.talk(('Ann', 'I burned the garlic. again.', ['The pan had a hard day.']), ('Ann', about, ['Sorry, the steak had it coming.', 'Sorry, garlic. I was hungry for something else.'])); self.assertEqual(out[1], 'Sorry, garlic. I was hungry for something else.')

class NotWhatIAsked(Talk):
    YES = ("that's not what I asked", 'thats not what i asked', 'not what i asked', 'that wasnt what I asked', "that isn\u2019t what I asked", "I didn't ask that", 'answer my question', 'you didnt answer my question', 'wrong question', 'no, I said garlic', 'I said garlic not steak', 'you got me wrong', 'I was asking about the game', "that wasn't my question", 'you mixed me up with Ben', 'still not what i asked', 'no, the garlic, not the steak', 'Det var ikke det jeg spurte om')
    NO = ('no, I am not hungry', 'no, the boss is not hard', 'not me', "that wasn't me", "I didn't ask for this life", 'no, not today', 'my question is why', 'I asked my mom about it', 'I said hello', 'he got the wrong answer', 'she is not my sister', 'no, probably not true', 'I love pizza, not work', 'what was the question')
    def test_how_people_say_it(self):
        for t in self.YES: self.assertEqual(D.intent(t), 'repair', t)
        for t in self.NO: self.assertNotEqual(D.intent(t), 'repair', t)
    def test_the_question_comes_back_each_time(self):
        q = 'which is better, Mario or Zelda'; out, read = self.talk(('Ann', q, ['Soup beats both of them.']), ('Ann', 'thats not what i asked', ['My mistake. Soup is what I wanted.', 'Sorry. A tough one for a soup person.', 'Sorry, I drifted off.']), ('Ann', 'still not what i asked', ['Sorry. Zelda, because the hat is honest.']))
        for r in read[1][:1] + read[2][:1]: self.assertIn(f'Their earlier message was "{q}"', r); self.assertNotIn('earlier message was "that', r)
        self.assertNotIn('Soup', out[1]); self.assertEqual(out[2], 'Sorry. Zelda, because the hat is honest.')
    def test_the_same_wrong_answer(self):
        self.assertTrue(K.same_miss('My bad. Soup is the thing.', ['Soup is better.'], 'Mario or Zelda', character.subjects)); self.assertEqual(K.same_miss('Sorry, Zelda. Soup was a detour.', ['Soup is better.'], 'Mario or Zelda', character.subjects), ''); self.assertEqual(K.same_miss('Sorry, I made it up.', ['Truth is an umbrella.'], 'was it true?', character.subjects), '')
    def test_nothing_good_came_three_times(self):
        out, _ = self.talk(('Ann', 'which is better, Mario or Zelda', ['Soup beats both of them.']), *[('Ann', "that's not what I asked", ['Soup beats both of them.'])] * 3); self.assertEqual(len(set(out[1:])), 3, out); self.assertTrue(all(l in K.LOST for l in out[1:]))
    def test_a_complaint_does_not_answer_her_question(self):
        with patch.object(stage, 'live', lambda: True):
            C.clear(); C.said('Do you like soup?', 'Ann'); C._heard('Ann', "that's not what I asked", '', 0); self.assertFalse(C.question['answered']); C.said('Which part did you mean?', 'Ann'); C._heard('Ann', 'I meant the second part', '', 0); self.assertTrue(C.question['answered']); C.clear()
    def test_on_twitch_and_from_robin(self):
        """Outside of TikTok there was no rule for it at all."""
        import test_playground as P
        for who, owner in (('Ann', False), ('Robin', True)):
            read = []
            async def ask(rows, *a, **k): read.append(rows[-1]['content']); return json.dumps(dict(line='Sorry, I dodged. Zelda.', mood='happy', gesture=''))
            with patch.object(stage, 'live', lambda: True), patch.object(stage, 'ask', ask), patch.object(director, 'audience_show', lambda: False):
                C.clear(); say = C.robin if owner else lambda t: C._heard(who, t, '', 0); say('which is better, Mario or Zelda'); C.said('Soup beats both of them.', who, 'which is better, Mario or Zelda'); say("that's not what I asked"); e = director.Event('chat', who, "that's not what I asked", owner=owner)
                out = asyncio.run(director.think(director.told(e), False, e.text, who, by='Robin' if owner else '', event=e)); C.clear()
            self.assertIn('Their earlier message was "which is better, Mario or Zelda"', read[0], who); self.assertEqual(out['line'], 'Sorry, I dodged. Zelda.')

class NotAgain(Talk):
    def test_the_same_answer_for_two_people(self):
        out, _ = self.talk(('Ann', 'do you like rain?', ['Yes, it makes the pigeons look guilty.']), ('Ben', 'do you like snow?', ['Yes, it makes the pigeons look guilty.', 'Snow is rain with a career.'])); self.assertEqual(out[1], 'Snow is rain with a career.')
    def test_fixed_lines_take_turns(self): self.assertEqual(K.fixed(K.WON, [K.WON[0]]), K.WON[1]); self.assertEqual(K.fixed(K.LOST, list(K.LOST)), K.LOST[0])
if __name__ == '__main__': unittest.main()
