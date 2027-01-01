"""What the practice of 18:31 and the private chat of 18:19 showed."""
import ast, time, unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch
import conftest, test_tiktok_show
import banter, points, stage
class Names(unittest.TestCase):
    def test_no_name_is_used_twice(self):
        """A second SONGS in banter.py broke every private answer after a wish."""
        for path in Path(stage.__file__).parent.glob('*.py'):
            names = Counter()
            for n in ast.parse(path.read_text('utf-8-sig')).body:
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and not n.decorator_list: names[n.name] += 1
                elif isinstance(n, ast.Assign) and isinstance(n.value, (ast.Tuple, ast.Call, ast.List, ast.Dict)): names.update(t.id for t in n.targets if isinstance(t, ast.Name) and t.id.isupper())
            twice = {n for n, c in names.items() if c > 1}
            if path.name in ('banter.py', 'stage.py', 'director.py', 'maya_dialogue.py', 'lumi_voice.py', 'persona.py', 'points.py'): self.assertFalse(twice, path.name)
class Private(unittest.IsolatedAsyncioTestCase):
    async def test_an_answer_after_a_wish(self):
        async def ask(*a, **k): return '{"idea": "x", "line": "Soup is a drink with ambition.", "mood": "smug"}'
        banter.WISHES.append((time.time(), 'talk about soup')); self.addCleanup(banter.WISHES.clear)
        with patch.object(stage, 'ask', ask):
            with patch.object(banter, 'SONGS', ('a',)), self.assertRaises(AttributeError): await banter.reply('what do you think about soup')
            for text in ('what do you think about soup', 'tell me something about cats', 'hey how are you'): await banter.reply(text)
class Ranking(unittest.TestCase):
    def test_one_place_at_a_time(self):
        line = "I'm ranking the best places for a secret meeting. Number one is a crowded mall because nobody looks at you when they're shopping. Number three is a treehouse because it's too much work to climb up there."
        begin = 'Begin a ranking about this: meeting places. Say which one is in third place, and why.'
        self.assertEqual(points.one_place(line, begin), "I'm ranking the best places for a secret meeting. Number three is a treehouse because it's too much work to climb up there.")
        second = 'The ranking about x goes on. You said: "a" Now the second place, and why. Then tell chat to guess the first.'
        for s in ('Number two is a public library. It is so quiet. Now, tell me, who can guess my number one spot?', 'Second is a hug, because it is warm but too common. What is first?'): self.assertEqual(points.one_place(s, second), s)
        self.assertEqual(points.one_place('Second is a hug. It is warm. First place is a gift.', second), 'Second is a hug. It is warm.')
        first = 'The first place in the ranking about x. You said: "b" It is something that nobody expected, and you can explain it.'
        self.assertEqual(points.one_place('First is a gift with a note, because it shows you remembered.', first), 'First is a gift with a note, because it shows you remembered.')
        for s in ('Third is a handshake, because it is polite but forgettable.', 'The worst seat is the one over the wheel.'): self.assertEqual(points.one_place(s, begin), s)
if __name__ == '__main__': unittest.main()
