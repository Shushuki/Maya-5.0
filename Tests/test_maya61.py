"""Maya 6.1: she plays along, the two of them make things together, her plans end, and the way back to 6.0."""
import asyncio, json, random, time, types, unittest
from unittest.mock import patch
import conftest, test_learning as T, test_maya6 as M
import banter, character, conversation, director, humour_words, learn, maya_dialogue, persona, stage
from Brain import life, play, six
NS = types.SimpleNamespace
class Base(M.Base):
    def setUp(self):
        super().setUp(); six._force = 61; play.now.end(); self.addCleanup(play.now.end)
    def robin(self, rows, lines):
        """Robin on the show. (what she said, what the brain read each time)."""
        read, left = [], list(lines)
        async def ask(rows_, *a, **k):
            if rows_[-1]['content'].startswith('Line:'): return '{}'
            read.append(rows_[-1]['content']); return json.dumps(dict(line=left.pop(0) if left else 'A heron took the last biscuit.', mood='happy', gesture=''))
        async def go():
            work = learn.Work(dict(minutes=9, calls=99, temp=90, id='x', brain='b'), self.dir, 'http://x'); work.room = lambda: asyncio.sleep(0); out = []
            with patch.object(stage, 'ask', ask), learn.Theatre(work.job):
                for t in rows:
                    conversation.robin(t); p = conversation.Plan('Robin', t, []); got = await banter.reply(t, (), (), plan=p); conversation.said(got, 'Robin', t); out.append(got)
            return out
        return asyncio.run(go()), read

class Along(Base):
    def test_steps_of_a_joke(self):
        rows, t = [], 1000.
        for n in range(5):
            self.assertEqual(play.depth('Kai', rows, t), n); rows.append(NS(who='Kai', to='', text='x', at=t)); rows.append(NS(who='Mia', to='', text='other', at=t + 1)); rows.append(NS(who='Maya', to='Kai', text='y', at=t + 2)); t += 20
        self.assertEqual(play.depth('Mia', rows, t), 0); self.assertEqual(play.depth('Kai', rows, t + 500), 0)
        self.assertEqual([play.move(n)[0] for n in (1, 2, 3, 4, 9)], ['yes', 'then', 'turn', 'end', 'end'])
    def test_the_brain_reads_the_step(self):
        with patch.object(director.random, 'random', lambda: .1):
            _, read = self.play([('Kai', 'I am the king of soup'), ('Kai', 'my throne is a pot'), ('Kai', 'the crown is a noodle'), ('Kai', 'bow to the soup')], ['Then who washes the ladle?', 'Your pot has a lid, majesty.', 'I resign from the kitchen.', 'Fine. One spoon is mine.'])
        for n, part in ((1, 0), (2, 1), (3, 2)): self.assertTrue(any(w in read[n] for w in play.MOVES[part][1]), (n, read[n]))
        self.assertFalse(any(w in read[0] for _, r in play.MOVES for w in r))
    def test_not_when_it_matters(self):
        with patch.object(director.random, 'random', lambda: .1):
            for last in ('my dog died today', 'that last joke hurt a bit', 'that is not what I asked', 'I WON the race!!'):
                _, read = self.play([('Kai', 'I had soup'), ('Kai', last)], ['Soup is brave.', 'I am so sorry. YES! You did it, I misread that.']); self.assertFalse(any(w in read[-1] for _, r in play.MOVES for w in r), last)
    def test_examples_are_hers_and_never_said(self):
        rows = play.examples(); text = json.dumps(rows); self.assertLess(len(text), len(json.dumps(persona.examples())) * 1.15); self.assertNotIn('soup is a drink', text)
        for r in rows[1::2]: json.loads(r['content'])
        for spec in ('change your life', 'represent myself', 'bakery', 'When are you doing yours', 'contract'): self.assertNotIn(spec, text)
        out, read = self.play([('Ann', 'I bought a big plant today')], ['Good. What have you told it about me?', 'A plant! It will outlive the sofa.']); self.assertIn(out, (['A plant! It will outlive the sofa.'], ['Good.']))          # now and then she is dry on purpose, and then one word is the whole answer

    def test_a_contradiction_on_purpose(self):
        self.assertTrue(play.meant('I hate compliments. Say it again, I love it.')); self.assertTrue(play.meant('As I was saying, green is awful.')); self.assertFalse(play.meant('Green is awful.'))
    def test_switch(self):
        six._force = None; P = T.P; self.assertTrue(six.one()); self.assertIn('something silly', six.who()); P.self_learning('one_off'); self.assertFalse(six.one()); self.assertTrue(six.on()); self.assertEqual(six.who(), six.WHO); P.panel(dict(six_one=True)); self.assertTrue(P.panel()['six_one']); P.self_learning('six_off'); self.assertFalse(six.one())
        for text, want in (('turn off maya 6.1', 'one_off'), ('go back to maya 6', 'one_off'), ('turn on maya 6.1', 'one_on'), ('use maya 6', 'six_on'), ('turn off maya 6', 'six_off')): self.assertEqual(P.parse(text), ('self_learning', dict(do=want)), text)

class Together(Base):
    def test_what_begins_it(self):
        t = play.Together()
        for text, want in (("let's make a commercial for our stream", 'advert'), ('help me advertise our livestream', 'advert'), ('Maya, can we do a job interview?', 'interview'), ("let's invent something", 'product'), ('let us plan a holiday', 'holiday'), ("ok maya, let's make a new rule", 'rule')): self.assertEqual(t.wants(text), want, text)
        for text in ('I made a commercial once', "let's play minecraft", 'open the product page', 'what is a holiday', "let's make dinner", 'remind me of the job interview on monday', 'the rule is stupid'): self.assertEqual(t.wants(text), '', text)
        self.assertEqual(t.wants('yes', 'Shall we make a commercial together?'), 'advert'); self.assertEqual(t.wants('yes', 'Do you like rain?'), '')
    def test_to_the_end_with_robin(self):
        said = ['Maya: the stream that fixes your posture.', 'It may also fix your neighbours.', 'Side effects include owning a second spoon.', 'A lamp plays Robin. It listens better.', 'Maya. Posture, neighbours, one lamp. Sit up.', 'Good rain tonight.']
        out, read = self.robin(["let's make a commercial", 'that is a bit much', 'ok add a warning', 'who plays me?', 'read it out', 'what a day'], said); self.assertEqual(out[:5], said[:5]); self.assertIn('first sentence of the commercial', read[0]); self.assertIn('that is a bit much', read[1]); self.assertIn('small print', read[2]); self.assertIn('fixes your posture', read[4]); self.assertIn('Read the finished', read[4]); self.assertFalse(play.now.kind); self.assertNotIn('commercial', read[5].split('Only for you')[0])
    def test_it_stops(self):
        t = play.Together(); t.robin("let's make a commercial", now=0.); t.said('One.', now=1.); self.assertIn('Let it go', t.robin('enough, something else', now=2.)); self.assertFalse(t.kind)
        t.robin("let's make a commercial", now=0.); self.assertEqual(t.robin('my grandmother died', bad=character.hard, now=5.), ''); self.assertFalse(t.kind); t.robin("let's make a commercial", now=0.); self.assertFalse(t.on(1000.))
    def test_a_second_try_is_no_second_step(self):
        t = play.Together(); t.robin("let's make a commercial", now=0.); t.said('One.', now=1.); t.robin('louder', now=2.); t.said('Two.', now=3.); a = t.step; t.robin('louder', now=4.); t.said('Two again.', now=5.); self.assertEqual(t.step, a); self.assertEqual([w for _, w in t.facts], ['One.', 'louder', 'Two again.'])
    def test_viewers_may_join(self):
        play.now.robin("let's invent something", now=time.monotonic()); self.assertIn('let them join', play.now.viewer('give it a tiny hat and a horn')); self.assertIn('tiny hat', play.now.robin('go on', now=time.monotonic())); play.now.viewer('my dad died last week', character.hard); self.assertNotIn('dad', play.now.idea)
    def test_all_kinds_have_an_end(self):
        for kind, (what, rule, steps) in play.KINDS.items():
            self.assertEqual(len(steps), 5); t = play.Together(); t.begin(kind, 0.)
            for n in range(5): self.assertTrue(t.robin(f'word {n}', now=n + 1.)); t.said(f'line {n}', now=n + 1.)
            self.assertFalse(t.kind)

class Rest(Base):
    def test_a_plan_has_an_end(self):
        for n in range(6): self.assertIn(play.ARC[n], life.arc('cones')); life.told('cones', f'Part {n}.', now=1e6)
        self.assertNotIn('cones', {life.pick(now=1e6 + life.REST * 3, rng=random.Random(n)) for n in range(80)}); self.assertIn('cones', {life.pick(now=1e6 + life.REST * 9, rng=random.Random(n)) for n in range(300)}); six._force = True; self.assertEqual(life.arc('cones'), '')
    def test_words_of_robin(self):
        for text, want in (('that was unexpected', 'best'), ("I didn't see that coming", 'best'), ('too predictable', None), ('that was too predictable', 'dull'), ("you're getting repetitive", 'dull'), ('missed opportunity', 'roast'), ('good reaction', 'good'), ('that was sweet', 'good'), ('that was a good reaction', 'good')): self.assertEqual((humour_words.teaches(text) or (None,))[0], want, text)
    def test_avatar(self):
        import importlib; V = stage.find('maya_vtuber') or importlib.import_module('jarvis_plugin_maya_vtuber')
        with patch.dict(V._VTS, dict(connected=True, look=dict(model='Mimi', inputs=['FaceAngleX', 'FaceAngleY', 'FaceAngleZ', 'MouthOpen', 'MouthSmile'], keys=['wave'], expressions=['Blush.exp3.json'], parts=[]))): text = V.avatar_words(); self.assertIn('no input for', text); self.assertIn('Blush', text); self.assertEqual(V.parse('avatar report'), ('avatar_report', {}))
if __name__ == '__main__': unittest.main()
