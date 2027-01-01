"""The personality of 1 January 2027, evening: presets, ways to be funny, and when she must stop. No brain runs here."""
import asyncio, random, re, sys, time, types, unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch
import conftest, test_tiktok_show as shows
import activity, cheek, conversation, director, maya_dialogue as d, persona, show_plan, speech_gate, stage
import Brain
from Brain import personality as p, studio
REAL = activity.query, activity.save
class Sides(unittest.TestCase):
    def setUp(self):
        self.kept = {}; p.reset()
        for o, n, v in ((activity, 'save', lambda k, v: self.kept.__setitem__(k, v)), (activity, 'query', lambda sql, *a: self.kept.__setitem__(*a) or [] if sql.startswith('INSERT') else list(self.kept.items()))):
            q = patch.object(o, n, v); q.start(); self.addCleanup(q.stop)
        self.addCleanup(p.reset)
    def test_six_presets_that_stay(self):
        self.assertEqual(p.preset(), 'Stream'); self.assertEqual(p.factor('insult'), 1.); self.assertEqual(len(p.STREAM), 23)
        for name, row in p.PRESETS.items():
            self.assertFalse(set(row) - set(p.STREAM) - {'heat', 'begins', 'note'}, name); p.choose(name); p.reset(); self.assertEqual(p.preset(), name)
        p.choose('Savage'); a = p.factor('insult'); p.choose('Serious'); self.assertGreater(a, 1.1); self.assertLess(p.factor('insult'), .1); self.assertLess(p.factor('confession'), .1); self.assertGreater(p.factor('answer'), 2)
    def test_a_preset_is_really_written_down(self):
        # the other tests here use a pretended file, and so nobody saw that the real one refused a word
        import tempfile, importlib
        with tempfile.TemporaryDirectory() as d, patch.object(activity, 'DB', Path(d) / 'a.sqlite3'):
            importlib.import_module('sqlite3')
            with patch.object(activity, 'query', REAL[0]), patch.object(activity, 'save', REAL[1]):
                p.choose('Chaotic'); p.sharper(1); p.reset(); self.assertEqual(p.preset(), 'Chaotic'); self.assertEqual(p._load()['sharper'], 1); activity.preferences()
    def test_her_voice_is_not_touched(self):
        before = Brain.slider('delivery')
        for name in p.PRESETS: p.choose(name); self.assertEqual(Brain.slider('delivery'), before)
        self.assertNotIn('slider_delivery', self.kept); out = studio.panel(dict(preset='Chaotic')); self.assertEqual((out['preset'], list(out['presets'])), ('Chaotic', list(p.PRESETS))); self.assertEqual(Brain.slider('delivery'), before)
    def test_what_each_preset_does(self):
        def share(name, ways):
            p.choose(name); r = random.Random(1); n = Counter(persona.tone('I am making pasta tonight', None, (), r)[0] for _ in range(1200)); return sum(n[w] for w in ways) / 1200
        mean = ('insult', 'backhand', 'sorry', 'drag', 'tease'); self.assertGreater(share('Savage', mean), share('Stream', mean)); self.assertLess(share('Wholesome', mean), share('Stream', mean) / 2); self.assertLess(share('Serious', mean), .06); self.assertGreater(share('Chaotic', ('confess', 'absurd', 'scheme')), share('Normal', ('confess', 'absurd', 'scheme')) * 1.4)
    def test_settings_for_the_brain(self):
        p.choose('Stream')
        for brain in ('hf.co/unsloth/gemma-4-12b-it-GGUF:Q4_K_M', 'maya-brain:14b', 'qwen3:14b', 'qwen3:8b', 'strange:1b'):
            heat, more = p.style('comedy', brain); self.assertLessEqual(heat, 1.08); self.assertLess(p.style('fact', brain)[0], .5); self.assertNotIn('num_ctx', more); self.assertNotIn('temperature', more)
        self.assertLessEqual(p.style('comedy', 'qwen3:8b')[0], .8); calm = p.style('serious', 'qwen3:14b'); p.choose('Chaotic'); self.assertEqual(p.style('serious', 'qwen3:14b'), calm)
    def test_only_robins_whole_sentence(self):
        import importlib.util
        for name in ('phone', 'agent', 'armory', 'phrases', 'team'): __import__(name)
        spec = importlib.util.spec_from_file_location('personality_plugin', Path(stage.__file__).resolve().parents[1] / 'plugins' / 'maya_personality.py'); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        for text, want in (('Maya, turn on chaotic mode.', 'Chaotic'), ('Maya, be more savage.', 'Savage'), ('Maya, increase your sarcasm.', 'more'), ('Maya, normal personality.', 'Normal'), ('Maya, stream personality.', 'Stream'), ('be nicer', 'less'), ('serious mode', 'Serious'), ('which personality are you using', 'which')):
            self.assertEqual(m.parse(text), ('personality_mode', dict(mode=want)), text)
        p.choose('Savage'); self.assertEqual(m.parse('Maya, calm down.')[1], dict(mode='Normal')); p.choose('Stream'); self.assertEqual(m.parse('calm down')[1], dict(mode='less'))
        for text in ('calm down, it was only a mouse', 'the boss is savage', 'I want to be serious about my exam', 'this game is chaotic', 'normal people eat soup', 'my stream was fun'): self.assertIsNone(m.parse(text), text)
        for mode in (*p.PRESETS, 'more', 'less', 'which'): self.assertFalse(stage.bad(m.personality_mode(mode)) or stage.wrong(m.personality_mode(mode)))
class Ways(unittest.TestCase):
    def test_what_a_message_asks_for(self):
        for text, want in (('can you roast me', 'roastme'), ('you are so stupid', 'attack'), ("you're boring", 'attack'), ('your jokes are bad', 'attack'), ('that was mean', 'hurt'), ('please stop insulting me', 'hurt'), ('that hurt my feelings', 'hurt'), ('confess something', 'secret'), ('maya tell us a secret', 'secret')): self.assertEqual(d.intent(text), want, text)
        for text in ('my boss is stupid', 'this stream is long', 'what does secret mean', 'I made roast chicken', 'you are so cute', 'that was mean lol', 'your voice is nice', 'you are right'): self.assertNotIn(d.intent(text), cheek.FOCUS, text)
    def test_assistant_talk_is_refused(self):
        for line in ("That's a great question!", 'I understand how you feel about cats.', "At the end of the day, it's soup.", 'How can I help you today?', "It's important to remember that cats are cats.", 'I was just kidding.'): self.assertTrue(cheek.polite(line), line)
        for line in ('No.', 'Cats are landlords with fur.', 'That is a terrible idea.', "I understand nothing, and that's fine.", 'Soup is important.'): self.assertFalse(cheek.polite(line), line)
    def test_not_every_line_ends_with_a_question(self):
        self.assertEqual(cheek.no_quiz('Soup is a drink. Do you agree?', ['Why?', 'No.', 'Is it?']), 'Soup is a drink.'); self.assertEqual(cheek.no_quiz('Soup is a drink. Do you agree?', ['No.', 'Yes.']), 'Soup is a drink. Do you agree?'); self.assertEqual(cheek.no_quiz('Why though?', ['A?', 'B?']), 'Why though?')
    def test_beats(self):
        self.assertEqual(cheek.two_beats("Yes. Don't make it strange."), ('Yes.', "Don't make it strange.")); self.assertIsNone(cheek.two_beats('Yes.')); self.assertIsNone(cheek.two_beats('I have thought about this for a long time. No.'))
    def test_decks_and_segments(self):
        for deck in (cheek.PLANS, cheek.NEWS, cheek.ODD):
            for s in deck: self.assertFalse(stage.bad(s) or stage.wrong(s), s)
        for name, (weight, needs, steps) in cheek.SEGMENTS.items():
            plan = show_plan.Plan(segments={name: cheek.SEGMENTS[name]}, rng=random.Random(1)); plan.segments = {name: cheek.SEGMENTS[name]}; now = 1.
            for n in range(len(steps)):
                item = plan.next([], now); self.assertEqual(item.segment, name); self.assertTrue(cheek.alone(item.task), item.task); self.assertNotRegex(item.task, r'[{}]'); item.said(f'Line {n}.', now); now += 15
            self.assertIsNone(plan.now_)
    def test_the_log_holds_no_words(self):
        import places, tempfile
        with tempfile.TemporaryDirectory() as f, patch.object(places, 'LOGS', Path(f)):
            cheek.note('to a viewer', 'attack', 'comeback', 'playful', 'Stream', 2, ['it is nearly the same as "my secret garden is green"', 'you used the number 42 before'], 'x', 1.2); row = (Path(f) / 'maya_choices.log').read_text('utf-8')
        self.assertIn('comeback (comedy)', row); self.assertNotIn('garden', row); self.assertNotIn('42', row); self.assertIn('refused', row)
class Show(shows.Show):
    """Through the real pipeline, with a pretend brain."""
    async def one(self, text, line='Your spoon has more plans than you.', who='Ann'):
        import recollect
        conversation.clear(); conversation.low.clear(); recollect.clear(); seen = []
        async def ask(rows, *a, **k): seen.append((rows, a, dict(stage.style.get()))); return __import__('json').dumps(dict(angle='x', line=line, mood='smug', gesture='', next='', then='done', worth=1))
        event = director.Event('chat', who, text, uid='tt:1')
        with patch.object(stage, 'ask', ask), patch.object(director, 'audience_show', lambda: True): out = await director.think(director.told(event), False, text, who, event=event)
        return out, seen
    async def test_comeback_and_backing_off(self):
        out, seen = await self.one('you are so stupid'); self.assertEqual(out['move'], 'comeback'); self.assertIn('Turn their own word around', seen[0][0][-1]['content']); self.assertIn('top_p', seen[0][2])
        out, seen = await self.one('that hurt my feelings', "Sorry, that went too far."); self.assertIn('Sorry', out['line']); self.assertTrue(cheek.spared('Ann'))
        ways = [(await self.one('I am making pasta tonight'))[0]['move'] for _ in range(25)]; self.assertFalse(set(ways) & {*cheek.HARSH, 'tease', 'deadpan'})
        out, _ = await self.one('okay roast me', 'Your pasta called, it wants a divorce.'); self.assertEqual(out['move'], 'insult'); self.assertFalse(cheek.spared('Ann')); cheek._soft.clear()
    async def test_sad_people_get_no_comedy(self):
        for text in ('I feel really alone today', 'my dog died yesterday'):
            out, seen = await self.one(text, "That is heavy. I'm glad you are here."); self.assertNotIn(out['move'], cheek.NAMES); self.assertLess(seen[0][1][1], .7)
    async def test_two_beats_and_a_stop(self):
        said = []
        async def say(line, *a, **k): said.append(line); return 'said'
        event = director.Event('chat', 'Ann', 'would you miss me', uid='tt:1'); ready = lambda: dict(line="Yes. Don't make it strange.", mood='smug', gesture='', move='beat', after={})
        with patch.object(stage, 'say', say): end, line = await director.perform(event, test=True, ready=ready()); self.assertEqual(said, ['Yes.', "Don't make it strange."]); self.assertEqual(line, "Yes. Don't make it strange.")
        said.clear()
        async def stopped(line, *a, **k): said.append(line); asyncio.get_running_loop().call_later(.1, lambda: setattr(speech_gate, 'epoch', speech_gate.epoch + 1)); return 'said'
        with patch.object(stage, 'say', stopped): end, line = await director.perform(event, test=True, ready=ready()); self.assertEqual(said, ['Yes.']); self.assertEqual(line, 'Yes.')
class Report(unittest.IsolatedAsyncioTestCase):
    async def test_a_whole_run(self):
        import json, personality_test as t, tempfile
        r = random.Random(4)
        async def ask(rows, form=None, *a, **k):
            if form is stage.FORM: return '{"ok": true}'
            if form and 'jokes' in form['properties']: return json.dumps(dict(jokes=['My spoon joined a gym and now the forks are very quiet about it.'] * 4, best=1))
            made = lambda: ''.join(r.choice('bdfgklmnprst') + r.choice('aeiou') for _ in range(3))
            return json.dumps(dict(angle='', about='', idea='', line=r.choice(('The {} {} {} near {}.', 'No, {} and {} need {} {}.', '{} first, {} later, {} {} never.')).format(*(made() for _ in range(4))).capitalize(), mood='happy', gesture='', next='', then='done', worth=1))
        before = stage.model, stage.live, cheek.note
        with patch.object(stage, 'ask', ask), patch.object(director.stream_memory, 'recall_rows', lambda *a, **k: asyncio.sleep(0, [])): rows = await t.evening('pretend', tell=lambda *a, **k: None)
        self.assertEqual(before, (stage.model, stage.live, cheek.note)); self.assertEqual(len(rows), len(t.CHAT) + len(t.ROBIN) + len(t.AGAIN) + sum(len(s) for _, _, s in cheek.SEGMENTS.values())); self.assertGreater(sum(bool(x['line']) for x in rows), len(rows) * .7, [(x['text'], x['refused']) for x in rows if not x['line']])
        text = t.report(rows, 'pretend', 'Stream', {'hi': 'Hello.'}, 'today'); self.assertIn('Before: Hello.', text); self.assertIn('When nobody writes', text); cheek._soft.clear()
        with tempfile.TemporaryDirectory() as f:
            (Path(f) / 'Config').mkdir(); env = Path(f) / 'Config' / '.env'
            for body, want in (('OLLAMA_MODEL=qwen3:14b\nDEFAULT_BRAIN=gemma\n', 'hf.co/unsloth/gemma-4-12b-it-GGUF:Q4_K_M'), ('DEFAULT_BRAIN=maya-brain:14b\n', 'maya-brain:14b'), ('OLLAMA_MODEL="qwen3:8b"\nDEFAULT_BRAIN=standard', 'qwen3:8b'), ('X=1', '')): env.write_text(body); self.assertEqual(t.chosen(Path(f)), want)
for name in [n for n in dir(shows.Show) if n.startswith('test_')]: setattr(Show, name, None)
if __name__ == '__main__': unittest.main()
