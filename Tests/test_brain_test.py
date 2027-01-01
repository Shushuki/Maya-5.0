"""The test of her brain itself: runs with a pretend Ollama, and changes nothing."""
import asyncio, json, random, unittest
from unittest.mock import patch
import conftest
import test_tiktok_show                      # the plugins
import brain_test as b, stage, director, hosting
WORDS = 'ladder spoon goose ticket lamp window bakery pilot carpet onion violin suitcase penguin elevator pirate coffee blanket'.split()
class Run(unittest.IsolatedAsyncioTestCase):
    async def test_a_whole_evening(self):
        r = random.Random(3)
        async def ask(rows, form=None, *a, **k):
            if form is stage.FORM: return '{"ok": true}'
            if form and 'jokes' in form['properties']: return json.dumps(dict(jokes=[f'My {r.choice(WORDS)} joined a gym and the {r.choice(WORDS)} asked for the money back.' for _ in range(4)], best=1))
            made = lambda: ''.join(r.choice('bdfgklmnprst') + r.choice('aeiou') for _ in range(3))
            return json.dumps(dict(angle='', line=r.choice(('The {} {} {} near {}.', 'No, {} and {} need {} {}.', 'Your {} {} {}, so {} wins.', '{} first, {} later, {} {} never.')).format(*(made() for _ in range(4))).capitalize(), mood='happy', gesture='', next='', then='done', worth=2, same=0, new=''))
        before = stage.model, stage.live, director.on_tiktok, stage.showing
        with patch.object(stage, 'ask', ask), patch.object(director.stream_memory, 'recall_rows', lambda *a, **k: asyncio.sleep(0, [])):
            rows = await b.evening('pretend', 'x', tell=lambda *a, **k: None)
        self.assertEqual(before, (stage.model, stage.live, director.on_tiktok, stage.showing)); self.assertFalse(hosting.away())
        self.assertEqual(len(rows), len(b.SINGLE) + sum(map(len, b.TALKS)) + 15); self.assertLess(sum(not x['line'] for x in rows), len(rows) * .25, [x for x in rows if not x['line']][:5])
        n = b.numbers(rows); text = b.report(dict(pretend=rows), dict(pretend=dict(n, card=5.2, outside=0)), 'today'); self.assertIn('| pretend |', text); self.assertIn('### alone', text)
    def test_what_is_wrong(self):
        for line, want, bad in (('600. Next.', '600', ''), ('It is 60.', '600', 'wrong number'), ('Blue, no doubt.', 'pick', ''), ('That steak is charcoal now.', 'garlic', 'another food'), ('The garlic is charcoal now.', 'garlic', ''), ('Hei, jeg heter Maya.', 'english', 'not English'), ('YES! You did it!', 'glad', ''), ('', '', 'no answer'), ('I ate a sandwich.', '', 'did something with a body')):
            self.assertEqual(b.check(line, want), bad, line)
    def test_the_choice(self):
        row = dict(wise=0, same_opening=0, nothing=0, wrong=2, middle_seconds=2., outside=0)
        self.assertEqual(b.verdict(dict(small=row, big=dict(row, wrong=0, middle_seconds=9.)))[1], 'small'); self.assertEqual(b.verdict(dict(small=row, big=dict(row, wrong=0, middle_seconds=2.5)))[1], 'big')
        self.assertEqual(b.verdict(dict(a=dict(row, outside=3)))[1], '')
if __name__ == '__main__': unittest.main()
