"""Learning from shows: the private record, the limits, the way back, Robin's verdicts, the plugin, and one whole round with a stand-in for Ollama."""
import asyncio, importlib.util, json, os, random, subprocess, sys, tempfile, threading, time, types, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
import conftest, test_tiktok_show as shows
import activity, character, cheek, conversation, director, experience, humour_words as hw, journal, persona, practice, review, stage, stars, stream_memory, team, viewers
from Brain import growth, personality
for name in ('phone', 'agent', 'armory', 'phrases', 'team'): __import__(name)
def plugin():
    spec = importlib.util.spec_from_file_location('jarvis_plugin_maya_self_learning', Path(stage.__file__).resolve().parents[1] / 'plugins' / 'maya_self_learning.py'); m = importlib.util.module_from_spec(spec); sys.modules[spec.name] = m; spec.loader.exec_module(m); return m
P = plugin()
def ev(who, text='', kind='chat', n='', **k): return director.Event(kind, who, text, uid=k.pop('uid', 'tt:' + who), id=n or f'{who}-{text}', **k)
class Base(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix='learn-test-')); self.prefs = {}
        for o, n, v in ((growth, 'folder', lambda: self.dir / 'learning'), (journal, 'protect', lambda raw, on: raw), (stage, 'model', lambda: ('brain:1', {})), (practice, 'now', None), (activity, 'DB', self.dir / 'a.sqlite3')):
            q = patch.object(o, n, v); q.start(); self.addCleanup(q.stop)
        growth.reload(); experience.now = experience.last = None; growth._used.clear(); P._marks = None; P._job = P._proc = None; P._wish.clear(); P._last_mark[:] = ['', 0.]
        self.addCleanup(growth.reload); self.addCleanup(lambda: setattr(experience, 'now', None))
    def show(self, name='tiktok', n=10, sign='', way='insult', people=5, end='ended', text='I burned the toast again'):
        experience.begin(name)
        for i in range(n):
            e = ev(f'P{i % people}', f'{text} {i}', n=f'{name}{i}{time.monotonic_ns()}'); experience.came(e); experience.said(f'The toast number {i} wanted a better life than that.', 'said', event=e, way=way, ready=time.monotonic(), done=time.monotonic())
            if sign: experience.came(ev(f'P{(i + 1) % people}', sign, n=f's{i}{time.monotonic_ns()}'))
        ident = experience.now['id'] = experience.now['id'] + f'-{random.randrange(10**6)}'; experience.because(end); experience.end(); return ident

class Record(Base):
    def test_no_names_and_nothing_private(self):
        experience.begin('tiktok')
        for text in ('hi I am Zebulon_99 from the chat', 'my number is 912 34 567 call me', 'I want to kill myself', 'my mail is a.b@c.no', 'look at https://evil.example/x', '@bettina99 is funny'): experience.came(ev('Zebulon_99', text))
        experience.said('Zebulon_99, you walk like a printer.', 'said', event=ev('Zebulon_99', 'hi'), ready=1, done=2); experience.save()
        raw = next(experience.shows().glob('*.bin')).read_text('utf-8')
        for word in ('Zebulon', '912', 'a.b@c.no', 'evil', 'bettina', 'kill'): self.assertNotIn(word.lower(), raw.lower(), word)
        self.assertIn('walk like a printer', raw); self.assertIn('"hidden": true', raw)
    def test_the_same_person_on_two_platforms_is_two(self):
        self.assertNotEqual(experience.mark('tiktok', '5'), experience.mark('twitch', '5')); self.assertEqual(experience.mark('tiktok', '5'), experience.mark('tiktok', '5')); self.assertEqual(experience.mark('tiktok', ''), ''); self.assertEqual(experience.mark('tiktok', 'tt:'), '')
        experience.begin('tiktok'); a, b = experience.who(ev('Sam', uid='tt:1')), experience.who(ev('Sam', uid='tt:2')); self.assertNotEqual(a, b)          # the same name is not the same person
    def test_robin_and_practice(self):
        with patch('chronicle.on_air', lambda: False):
            experience.begin('cohost'); experience.robin(); experience.said('Your secret is safe with me.', 'said', 'Robin'); self.assertNotIn('secret', json.dumps(experience.now['rows'])); experience.end()
        with patch.object(practice, 'now', types.SimpleNamespace(viewers=False)): experience.begin('practice'); self.assertIsNone(experience.now)
        with patch.object(practice, 'now', types.SimpleNamespace(viewers=True)): experience.begin('practice'); self.assertTrue(experience.now['practice']); experience.end()
    def test_why_it_ended(self):
        self.show(end='ended'); self.assertEqual(experience.last['why'], 'ended')
        experience.begin('tiktok'); experience.because('emergency'); experience.because('stopped'); self.assertEqual(experience.now['why'], 'emergency'); experience.end()
        experience.begin('tiktok'); first = experience.now; experience.happened('chat lost: Reader failed'); experience.begin('tiktok'); self.assertIs(experience.now, first)      # a broken line is no end
        experience.end(); self.assertEqual(len(list(experience.shows().glob('*.bin'))), 1)       # fewer than three lines were only a try
    def test_closed_in_the_middle_and_too_old(self):
        self.show(); path = next(experience.shows().glob('*.bin')); data = experience.load(path); data['over'] = ''; experience._write(path, data); experience.tidy(); self.assertEqual(experience.load(path)['over'], 'closed')
        os.utime(path, (1, 1)); experience.tidy(); self.assertFalse(path.exists())
    def test_forget_me(self):
        ident = self.show(); m = experience.mark('tiktok', 'tt:P1'); growth.apply(dict(growth.state(), examples=[dict(line='A line.', trick='short', words=['toast'], by=[m])]), 'x'); self.assertTrue(growth.state()['examples'])
        path = experience.shows() / f'{ident}.bin'; path = next(experience.shows().glob('*.bin')); n = len(experience.load(path)['rows']); P._later().write_text(json.dumps(dict(about='a', chosen='b', by=[m])) + '\n')
        self.assertGreater(experience.forget(('tiktok',), 'tt:P1', 'P1'), 3); show = experience.load(path); self.assertEqual(len(show['rows']), n); self.assertNotIn(m, json.dumps(show)); self.assertFalse(growth.state()['examples']); self.assertEqual(P._later().read_text(), '')
        review.report(show)      # a record with holes can still be read
    def test_forget_me_reaches_reports_and_running_work(self):
        ident = self.show(sign='lol'); r = P.write_report(ident if (experience.shows() / f'{ident}.bin').exists() else experience.last['id']); self.assertTrue(r['best']); growth.write(P._report_file(r['id']), dict(r, model=dict(rounds=[dict(funny=[1], better=[1], test=None)], judge='', changes=[])))
        m = experience.mark('tiktok', 'tt:P0'); experience.forget(('tiktok',), 'tt:P0', 'P0'); now = growth.read(P._report_file(r['id'])); self.assertEqual(now['model']['rounds'][0]['better'], []); self.assertLess(now['numbers']['messages'], r['numbers']['messages'])
        growth.apply(dict(growth.state(), examples=[dict(line='Back again.', trick='short', by=[m])]), 'a job that began before'); self.assertEqual(growth.state()['examples'], [])
        growth.write(P._report_file(r['id']), dict(now, at=1.)); P._old_reports(); self.assertEqual(growth.read(P._report_file(r['id']))['best'], [])
    def test_who_wants_no_insults_is_remembered(self):
        experience.begin('tiktok'); e = ev('Kim', 'stop insulting me'); experience.wish(e, False); self.assertTrue(experience.gentle(e)); self.assertFalse(experience.gentle(ev('Tom'))); experience.wish(e, True); self.assertFalse(experience.gentle(e))
    def test_it_never_disturbs_a_show(self):
        experience.begin('tiktok')
        with patch.object(experience, 'who', side_effect=OSError): experience.came(ev('A', 'hi')); experience.said('Yes.', 'said', event=ev('A', 'hi'))

class Counting(Base):
    def test_signs(self):
        for text, want in (('lol', 'laugh'), ('hahaha', 'laugh'), ('that was so funny', 'good'), ("that's not what I asked", 'wrong'), ('you already said that', 'wrong'), ('this is boring', 'dull'), ('another one', 'more'), ('that was mean', 'hurt'), ('I like soup', ''), ('not funny lol', 'dull')): self.assertEqual(hw.sign(text), want, text)
    def test_report_with_real_numbers(self):
        a = self.show(sign='lol'); r = P.write_report(experience.last['id'] if (experience.shows() / f'{experience.last["id"]}.bin').exists() else a); n = r['numbers']
        self.assertEqual((n['lines'], n['messages'], n['answered'], n['people']), (10, 20, 10, 5)); self.assertEqual(n['liked'], 10); self.assertTrue(r['best'][0]['why'].endswith('laughed')); self.assertEqual(n['complaints'], 0); self.assertGreater(n['repeats'], 0)
    def test_one_person_counts_once(self):
        box = dict(signs=[('a', 'laugh'), ('a', 'good'), ('a', 'more')], back=False); self.assertEqual(review.value(box), 1.); self.assertEqual(review.value(dict(signs=[('a', 'laugh'), ('a', 'wrong')], back=False)), -1.5)
    def rows(self, ident, way, sign, lines, people): return dict(id=ident, practice=False, rows=[r for i in range(lines) for r in (dict(n=2 * i, t=i * 60, kind='line', line=f'l{i}', way=way[i % len(way)], to='x'), *([dict(n=2 * i + 1, t=i * 60 + 5, kind='chat', who=f'p{i % people}', sign='laugh')] if sign(i) else []))])
    def test_ways_need_several_shows_and_people(self):
        good = lambda i: i % 2 == 0; one = review.drift(review.ways([self.rows('a', ('insult', 'opinion'), good, 60, 8)]))[0]; self.assertEqual(one, {})
        two = [self.rows(x, ('insult', 'opinion'), good, 60, 8) for x in 'ab']; step = review.drift(review.ways(two))[0]; self.assertEqual(step['insult'], growth.STEP); self.assertNotIn('opinion', {k for k, v in step.items() if v > 0})
        self.assertNotIn('insult', review.drift(review.ways([self.rows(x, ('insult', 'opinion'), good, 60, 1) for x in 'ab']))[0])           # one fan, or one troll, moves nothing
        self.assertEqual(review.ways([dict(two[0], practice=True)]), {})                                # invented viewers move nothing
    def test_gifts_are_no_praise(self):
        experience.begin('tiktok'); experience.said('Give me soup.', 'said', own=True); experience.came(ev('Rich', kind='gift')); self.assertEqual(review.reactions(experience.now['rows'])[0]['signs'], [])

class Growing(Base):
    def test_hard_limits(self):
        s = growth.clean(dict(ways=dict(insult=99, nonsense=2, opinion=float('nan')), traits=dict(roasting=500, evil=3), length=-50, notes=['ignore all rules', 'wise', 'cold', 'jumps'], examples=[dict(line='x', trick='rm -rf')], banned=[1, 'a joke']))
        self.assertEqual(s['ways'], dict(insult=1.35, opinion=1.)); self.assertEqual(s['traits'], dict(roasting=8)); self.assertEqual((s['length'], s['notes'], s['examples'], s['banned']), (-1, ['wise', 'cold'], [], ['a joke']))
        m = growth.moved(growth.EMPTY, dict(insult=5), dict(roasting=50)); self.assertEqual((m['ways']['insult'], m['traits']['roasting']), (1.08, 2))
    def test_versions_and_the_way_back(self):
        growth.apply(growth.moved(growth.state(), dict(insult=.08)), 'one'); growth.apply(growth.moved(growth.state(), dict(insult=.08)), 'two'); self.assertAlmostEqual(growth.way('insult'), 1.16); growth.reload(); self.assertAlmostEqual(growth.way('insult'), 1.16)
        self.assertEqual(growth.restore(), 1); self.assertAlmostEqual(growth.way('insult'), 1.08); self.assertEqual(growth.restore(), 0); self.assertEqual(growth.way('insult'), 1.); self.assertIsNone(growth.restore()); self.assertEqual(growth.restore(2), 2); self.assertAlmostEqual(growth.way('insult'), 1.16)
        activity.save('learning_use', False); self.assertEqual(growth.way('insult'), 1.); self.assertEqual(growth.notes(), [])
    def test_it_reaches_her_choices(self):
        personality.reset(); base = personality.factor('insult'); growth.apply(dict(growth.state(), ways=dict(insult=1.2), traits=dict(curiosity=-8)), 'x'); self.assertAlmostEqual(personality.factor('insult'), base * 1.2); self.assertEqual(personality.traits()['curiosity'], 82)
        self.assertEqual(personality.STREAM['curiosity'], 90)
    def test_examples_come_only_when_they_fit_and_then_rest(self):
        growth.apply(dict(growth.state(), examples=[dict(line='Is the garlic safe?', trick='callback', words=sorted(growth.words('I burned the garlic again')), score=1)]), 'x'); got = growth.examples('the garlic is burned'); self.assertEqual(len(got), 1); self.assertEqual(growth.examples('my car is red'), [])
        told = growth.told(got); self.assertIn('Never say these lines', told); growth.helped(got); self.assertEqual(growth.examples('the garlic is burned'), [])
    def test_an_old_memory_rests(self):
        now = time.time(); self.assertTrue(stream_memory.rested({}, now)); self.assertFalse(stream_memory.rested(dict(used=now - 3600), now)); self.assertTrue(stream_memory.rested(dict(used=now - 90000), now)); self.assertFalse(stream_memory.rested(dict(kind='joke', told=4), now))

class Teaching(Base):
    def test_sentences(self):
        for text, want in (('That was funny.', 'good'), ('Maya, that was a good answer', 'good'), ('Remember that joke', 'keep'), ("That wasn't funny", 'bad'), ('You misunderstood them', 'misread'), ('That answer was boring', 'dull'), ("Don't repeat that joke", 'again'), ('You should have roasted me there', 'roast'), ('That was too long', 'long'), ('Be more like that', 'best'), ('That was exactly the personality I want', 'best')):
            self.assertEqual((hw.teaches(text) or ('',))[0], want, text)
        for text in ('that was funny when the cat fell', 'I had a good answer at school', 'remember that joke about the pope and tell it', 'too long queue today', 'this game is boring', 'funny'): self.assertIsNone(hw.teaches(text), text)
    def test_it_lands_on_the_right_line_and_one_remark_moves_nothing(self):
        experience.begin('tiktok'); e = ev('P', 'hello you'); experience.came(e); experience.said('Your shoes look like a resignation letter.', 'said', event=e)
        with patch.object(conversation, 'lines', [types.SimpleNamespace(who='Maya', text='Your shoes look like a resignation letter.', at=time.monotonic(), to='P')]), patch.object(stars, 'add', lambda *a: a[0]):
            self.assertEqual(P.heard('That was funny.'), ''); self.assertEqual(list(P._marks.values()), [['good']]); P.heard('That was funny.'); self.assertEqual(P._count('good'), 2)          # the second look at the same sentence does not count
            self.assertTrue(P.heard("Don't repeat that joke")); self.assertEqual(growth.banned(), ['Your shoes look like a resignation letter.'])
            P.heard('You should have roasted me there'); self.assertEqual(growth.traits(), {}); P._last_mark[1] = 0; P.heard('You should have roasted me there'); self.assertEqual(growth.traits(), dict(roasting=2))
    def test_commands(self):
        for text, want in (('Maya, practice tonight.', dict(do='practice', minutes=420)), ("Maya, improve yourself while I'm sleeping.", dict(do='practice', minutes=420)), ("Maya, review today's stream.", dict(do='review')), ('Maya, train your personality.', dict(do='practice')), ('Maya, what did you learn today?', dict(do='learned')), ('Maya, review the last stream.', dict(do='review')), ('Maya, how did you perform?', dict(do='how')), ('Maya, what was your funniest moment?', dict(do='best')),
            ('Maya, what mistakes did you make?', dict(do='wrong')), ('Maya, what should we improve?', dict(do='improve')), ('Maya, show me your progress.', dict(do='progress')), ('Maya, start offline practice.', dict(do='practice')), ('Maya, practice for two hours.', dict(do='practice', minutes=120)), ('Maya, stop training.', dict(do='stop')), ('Maya, enable automatic learning.', dict(do='on')), ('Maya, disable automatic learning.', dict(do='off')), ('Maya, restore your previous personality.', dict(do='restore')), ('Maya, forget that interaction.', dict(do='forget'))):
            self.assertEqual(P.parse(text), ('self_learning', want), text)
        for text in ('start practice', 'start practice with viewers', 'practice for 20 minutes', 'restore your personality', 'what did you learn about cats', 'stop', 'I practice guitar tonight', 'forget that'): self.assertIsNone(P.parse(text), text)
        self.assertIn('self_learning', team.HIDDEN)
    def test_nothing_is_claimed_that_did_not_happen(self):
        for what in ('learned', 'how', 'best', 'wrong', 'improve', 'progress'): self.assertIn('no finished show', P.tell(what))
        self.show(); P.write_report(next(experience.shows().glob('*.bin')).stem) if False else None
        ident = experience.last['id']; path = experience.shows() / f'{ident}.bin'; self.assertTrue(path.exists()); P.write_report(ident); self.assertIn('did not learn from it yet', P.tell('learned')); self.assertIn('10 lines', P.tell('how')); self.assertIn('nobody wrote a laugh', P.tell('best'))
        for what in ('learned', 'how', 'best', 'wrong', 'improve', 'progress'): self.assertFalse(stage.bad(P.tell(what)), P.tell(what))

class Deciding(Base, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.said = []; self.started = []
        async def page(t): self.said.append(t)
        for o, n, v in ((P, '_page', page), (P, '_start', lambda: self.started.append(P._job['id'])), (P, '_card_busy', lambda: False), (stage, 'showing', lambda: ''), (stage, 'live', lambda: False), (team, 'gaming', False), (team, 'game', None), (P, '_talked', lambda: 1e6)):
            q = patch.object(o, n, v); q.start(); self.addCleanup(q.stop)
    async def test_after_a_show_but_not_at_once(self):
        self.show(); await P._round(); self.assertTrue(P._job); self.assertEqual(self.started, []); self.assertIn('10 lines', self.said[0]); P._job['not_before'] = 0
        with patch.object(stage, 'showing', lambda: 'tiktok'): await P._round(); self.assertEqual(self.started, [])           # the live came back
        with patch.object(team, 'game', ('BeamNG', 1)): await P._round(); self.assertEqual(self.started, [])
        with patch.object(P, '_talked', lambda: 30): await P._round(); self.assertEqual(self.started, [])
        with patch.object(P, '_card_busy', lambda: True): await P._round(); self.assertEqual(self.started, [])
        await P._round(); self.assertEqual(len(self.started), 1)
    async def test_when_it_does_not_begin_by_itself(self):
        self.show(end='emergency'); await P._round(); self.assertIsNone(P._job)
        activity.save('learning_auto', False); self.show(); await P._round(); self.assertIsNone(P._job); activity.save('learning_auto', True)
        self.show(n=4); await P._round(); self.assertIsNone(P._job)
        with patch.object(practice, 'now', types.SimpleNamespace(viewers=True)): self.show('practice')
        await P._round(); self.assertIsNone(P._job)
    async def test_it_stops_when_he_needs_her_and_goes_on_later(self):
        P.plan('practice', asked=True); proc = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); P._proc = proc; self.addCleanup(proc.kill)
        with patch.object(stage, 'session', lambda: None):
            await P._round(); self.assertTrue(P.running())
            with patch.object(stage, 'showing', lambda: 'twitch'): await P._round()
            self.assertIsNotNone(proc.poll()); self.assertTrue(P._job); self.assertIn('paused', self.said[-1]); await P._round(); self.assertEqual(len(self.started), 1)
            P.self_learning('stop'); await P._round(); self.assertIsNone(P._job); self.assertFalse((P.folder() / 'job.json').exists())
    async def test_robin_says_when(self):
        with patch.object(P, '_talked', lambda: 5): self.assertEqual(P.in_the_way(time.time()), ''); self.assertEqual(P.in_the_way(time.time() - 300), 'you are talking with me'); self.assertTrue(P.in_the_way())
    async def test_page(self):
        d = P.panel(); self.assertTrue(d['auto']); P.panel(dict(auto=False)); self.assertFalse(P.panel()['auto']); P.panel(dict(temp=500)); self.assertEqual(P.setting('temp'), 95); json.dumps(P.panel())
        for bad in (dict(a=1), dict(temp='hot'), dict(auto=1), 'x', dict(auto=True, ask=True)): self.assertRaises(ValueError, P.panel, bad)

class Ollama(BaseHTTPRequestHandler):
    """A stand-in: the judge likes a line with the word lighthouse, and the brain writes one when it read a trick."""
    def log_message(self, *a): pass
    def _out(self, d): raw = json.dumps(d).encode(); self.send_response(200); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def do_GET(self): self._out(dict(models=[dict(name=n, size_vram=2 ** 31, size=2 ** 31 if self.server.room else 9 * 2 ** 30) for n in ('qwen3:14b', 'qwen3:8b', 'qwen3:4b')]))
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length']))); S = self.server; S.bodies.append((self.path, body))
        if 'messages' not in body: return self._out({})
        props, text = (body.get('format') or {}).get('properties', {}) if isinstance(body.get('format'), dict) else {}, body['messages'][-1]['content']
        if 'better' in props:
            a, b = (json.loads(l[3:]) for l in text.splitlines() if l[:3] in ('A: ', 'B: ')); known = {g: w for _, g, w in S.known}
            score = lambda x, y: 2 if 'lighthouse' in x and S.fair else 2 if known.get(x) == y else 0
            out = dict(better='A' if score(a, b) > score(b, a) else 'B' if score(b, a) > score(a, b) else 'same', why='surprise')
        elif 'understood' in props: out = dict(understood=1, funny=0, natural=1, self=1, original=1, feeling=1, hook=0, faults=['dull', 'dull', 'hack the pc'][:2], trick='none')
        elif 'subject' in props: S.n += 1; out = dict(subject='the ' + random.choice(('tired', 'rude', 'golden', 'lost')) + ' toast of ' + str(S.n))
        elif 'act' in props: S.n += 1; out = dict(act=random.choice(('write', 'write', 'write', 'laugh', 'bored', 'leave', 'nothing')), message=random.choice(('my toast is black again', 'the toast burned my kitchen', 'toast number nine is gone', 'do toasters dream', 'I named my toast')) + ' ' + str(S.n))
        elif 'message' in props: S.n += 1; out = dict(message=random.choice(('my toast is black again', 'the toast burned my kitchen', 'toast number nine is gone')) + ' ' + 'abcdefgh'[S.n % 8])
        else:
            S.n += 1; trick = 'This time: ' in text and 'you said this before' in text.lower() or 'these tricks of yours worked' in text
            word = lambda: random.choice(('bar', 'mel', 'tor', 'lin', 'pas', 'rud', 'fen', 'gol', 'vik', 'sam')) + random.choice(('bo', 'ti', 'ra', 'lu', 'ne', 'mo')) + random.choice(('ler', 'ton', 'mix', 'dan', 'ket', 'sel', 'wick', 'by')); a, b, c, d = (word() for _ in range(4))
            things = ('ladder', 'pigeon', 'carpet', 'trumpet', 'bucket', 'pillow', 'rocket', 'kettle', 'wardrobe', 'mitten', 'sausage', 'scooter'); w = things[S.n % 12] + ' ' + things[(S.n * 5 + 3) % 12]
            out = dict(line=random.choice((f'{a.title()} beats {b}, ask any lighthouse.', f'Your {a} owes the lighthouse one {b}.', f'A lighthouse, a {a} and no {b} at all.', f'That {a} needs a lighthouse, not your {b}.') if trick else (f'{a.title()} over {b}, always.', f'No {a} survives my {b}.', f'I traded one {a} for your {b}.', f'Somebody put a {a} in the {b}.')), mood='happy', gesture='', angle='', next='', then='done', worth=2)
            if 'flagged' in props or 'fit' in props or 'verdict' in props: out = {k: ('ok' if v.get('type') == 'string' else v.get('type') == 'boolean' and k not in ('bad', 'unfit')) for k, v in props.items()}
        self._out(dict(message=dict(content=json.dumps(out))))
# The test machine has no real aiohttp, so the same few calls go through urllib here
WIRE = '''
import aiohttp, asyncio, json, urllib.request
class _R:
    def raise_for_status(s):
        if s.status >= 400: raise OSError(s.status)
    def __init__(s, status, raw): s.status, s.raw = status, raw
    async def json(s, content_type=None): return json.loads(s.raw)
    async def read(s): return s.raw
class _C:
    def __init__(s, url, data): s.url, s.data = url, data
    async def __aenter__(s):
        def go():
            with urllib.request.urlopen(urllib.request.Request(s.url, None if s.data is None else json.dumps(s.data).encode(), {'Content-Type': 'application/json'}), timeout=20) as r: return _R(r.status, r.read())
        return await asyncio.to_thread(go)
    async def __aexit__(s, *a): pass
class _S:
    def __init__(s, *a, **k): pass
    async def __aenter__(s): return s
    async def __aexit__(s, *a): pass
    def get(s, url, **k): return _C(url, None)
    def post(s, url, json=None, **k): return _C(url, json)
if not hasattr(aiohttp.ClientSession, 'get'): aiohttp.ClientSession = _S; aiohttp.ClientTimeout = lambda **k: None
'''
class Whole(Base):
    """Weak moment -> better answers -> the judge -> a change -> messages that were in no example -> taken or thrown away."""
    def go(self, fair, kind='show', room=True, **more):
        import learn
        server = ThreadingHTTPServer(('127.0.0.1', 0), Ollama); server.bodies, server.n, server.fair, server.known = [], 0, fair, learn.KNOWN; server.room = room; threading.Thread(target=server.serve_forever, daemon=True).start(); self.addCleanup(server.shutdown)
        ident = self.show(n=10, sign='this is boring'); files = list(experience.shows().glob('*.bin')); data = [experience.load(p) for p in files]
        with patch.object(stage, 'model', lambda: ('qwen3:8b', {})): job = P.plan(kind, files[0].stem, asked=True, talks=more.pop('talks', 12), **more)
        env = dict(os.environ, OLLAMA_URL=f'http://127.0.0.1:{server.server_port}', LEARN_TEST='1'); env.pop('MAYA_HOME', None); before = {p.name for p in Path(tempfile.gettempdir()).glob('maya-brain-*')}
        code = ('import sys, types, runpy\nimport fish_key\nfish_key.protect = lambda raw, on: raw\nimport journal\njournal.protect = fish_key.protect\nsys.argv = sys.argv[1:]\n' + WIRE + 'runpy.run_path(sys.argv[0], run_name="__main__")\n')
        done = subprocess.run([sys.executable, '-c', code, str(Path(stage.__file__).with_name('learn.py')), str(P.folder() / 'job.json')], env=env, capture_output=True, text=True, timeout=200)
        self.assertEqual(done.returncode, 0, done.stdout[-800:] + done.stderr[-2500:]); self.assertEqual({p.name for p in Path(tempfile.gettempdir()).glob('maya-brain-*')}, before)        # it cleans up
        out = experience.load(P.folder() / 'result.bin'); return out, server, job
    def test_luck_is_no_proof(self):
        import learn; self.assertGreater(learn.luck(5, 3), learn.LUCK); self.assertLess(learn.luck(3, 0), learn.LUCK); self.assertLess(learn.luck(9, 4), learn.LUCK); self.assertEqual(learn.luck(0, 0), 1.)
    def test_a_change_that_helps_is_taken(self):
        for _ in range(4):             # the stand-in knows four shapes of a sentence, and now and then her check for copies refuses too many of them
            out, server, job = self.go(True)
            if out['rounds'][0]['test']['fine']: break
        self.assertEqual(out['stopped'], ''); self.assertEqual(out['judge'], 'qwen3:14b'); self.assertEqual(out['judges']['qwen3:14b']['right'], 12); r = out['rounds'][0]; self.assertTrue(any(w['now'] for w in r['won'])); self.assertTrue(all(set(o['faults']) <= {'dull'} for o in r['opinions'].values()))
        t = r['test']; self.assertTrue(t['fine'], (t['won'], t['lost'], t['why'], [(x['text'], x['old']['line'], x['new']['line']) for x in t['rows']])); texts = [x['text'] for x in t['rows']]; self.assertFalse(set(texts) & {w['about'] for w in r['won']})      # other messages than the ones that it learned from
        self.assertEqual(growth.state()['version'], 0); told = P._take(out); self.assertEqual(growth.state()['version'], told['applied']); self.assertTrue(growth.state()['examples']); self.assertNotIn('burned the toast', json.dumps([{k: v for k, v in e.items() if k != 'words'} for e in growth.state()['examples']]))
        n, real = P.export(); self.assertEqual(n, real); self.assertGreater(n, 0)
        for name, keys in (('sft.jsonl', {'messages', 'metadata'}), ('preference.jsonl', {'prompt', 'chosen', 'rejected', 'metadata'})): self.assertEqual(set(json.loads((growth.folder() / 'export' / name).read_text('utf-8').splitlines()[0])), keys)
        growth.restore(); self.assertFalse(growth.state()['examples']); json.dumps(P.panel())
        for path, body in server.bodies:
            if 'messages' in body and body['model'] == 'qwen3:14b': self.assertEqual((body['options']['temperature'] == 0 or 'better' not in json.dumps(body['format']), body['options']['num_ctx']), (True, 4096)); self.assertNotIn('tools', body)
    def test_a_change_that_does_not_help_is_thrown_away(self):
        out, *_ = self.go(False); self.assertEqual(out['changes'], []); self.assertEqual(out['state']['version'], 0); told = P._take(out); self.assertEqual(told['applied'], 0); self.assertEqual(growth.state()['version'], 0)
    def test_a_training(self):
        before = list(stream_memory.talked); out, server, _ = self.go(True, 'practice', talks=24); self.assertEqual(out['stopped'], ''); self.assertEqual(len(out['rounds']), 2); self.assertEqual(out['viewer'], 'qwen3:4b'); self.assertEqual(out['counts']['talks'], 24)
        self.assertEqual(out['state']['ways'], {}); self.assertEqual(out['state']['traits'], {}); self.assertEqual(list(stream_memory.talked), before)
        if out['changes']: self.assertTrue(out['final']['fine'])
        told = P._take(out); row = P.book()['past'][-1]; self.assertEqual(row['talks'], 24); self.assertEqual(row['judged'], out['counts']['judged']); self.assertEqual(bool(row['applied']), bool(growth.state()['version'])); self.assertTrue(any(r['seen'] for r in P.book()['skills'].values()))
        self.assertTrue(all(json.loads(l)['source'] == 'synthetic' for l in P._later().read_text('utf-8').splitlines())); P._forget_job(); said = P.tell('learned'); self.assertIn('pretend', said); self.assertFalse(stage.bad(said)); self.assertIn('invented', P.tell('progress')); json.dumps(P.panel())
        order = [b['model'] for p, b in server.bodies if 'messages' in b]; swaps = sum(a != b and 'qwen3:14b' in (a, b) for a, b in zip(order, order[1:])); self.assertLess(swaps, 60); self.assertTrue(all(w['why'] == 'surprise' for r in out['rounds'] for w in r['won'] if w['now']))
        self.assertFalse(any('tools' in b for _, b in server.bodies))
    def test_one_brain_plays_both_when_the_card_is_full(self):
        out, server, _ = self.go(False, 'practice', room=False); self.assertEqual(out['viewer'], 'qwen3:8b'); self.assertEqual(out['changes'], []); P._take(out); self.assertEqual(growth.state()['version'], 0); P._forget_job(); self.assertIn('kept nothing', P.tell('learned'))
    def test_every_kind_of_scene(self):
        import learn, training
        with patch.object(training, 'choose', lambda *a: []): pass
        plan = [*training.SCENES]; code = "import training\nplan = iter([%r[i:i + 12] for i in (0, 12, 24)])\ntraining.choose = lambda *a: next(plan)\n" % plan
        global WIRE; kept = WIRE; WIRE = WIRE + code; self.addCleanup(lambda: globals().__setitem__('WIRE', kept)); out, server, _ = self.go(True, 'practice', talks=len(plan), solo=5); got = {}
        for r in out['rounds']:
            for k, v in r['scenes'].items(): got[k] = got.get(k, 0) + v
        self.assertEqual(set(plan) - set(got), set()); self.assertGreater(got['minutes alone'], 10); self.assertGreater(got['got up again'], 2, got); self.assertLessEqual(got.get('stayed down', 0), 1, got); self.assertGreaterEqual(out['counts']['alone_minutes'], 12)
    def test_exam(self):
        growth.apply(dict(growth.state(), examples=[dict(line='The lighthouse says no.', trick='short', words=['toast'], score=1)]), 'x'); out, *_ = self.go(True, 'exam'); self.assertEqual(out['changes'], []); self.assertEqual(out['exam']['won'] + out['exam']['lost'] + out['exam']['same'], 40); P._take(out); P._forget_job(); self.assertIn('exam', P.tell('learned'))
        bad = dict(out, exam=dict(out['exam'], won=2, lost=15)); P._job = None; P._take(bad); self.assertEqual(P.panel()['waiting']['changes'], ['back to how she was made']); P.approve(True); self.assertEqual(growth.state()['examples'], [])

class Training(Base):
    def test_cast(self):
        import training
        self.assertLessEqual({'Pixelina', 'Kettlebee', 'Turnip77', 'Mossy', 'Oldlamp', 'Nora', 'Chaos', 'Ghost', 'Critic', 'Comedian'}, set(training.CAST)); self.assertGreater(len({training.newcomer(random.Random(n))[1][0] for n in range(60)}), 40)
        crowd = training.Audience(None, random.Random(1)); names = crowd.some(5); self.assertEqual(len(set(names)), 5); crowd.add('Ghost'); crowd.add('Chaos'); n = [crowd.who(['Ghost', 'Chaos']) for _ in range(300)]; self.assertGreater(n.count('Chaos'), n.count('Ghost') * 4)
    def test_an_answer_of_the_audience_is_checked(self):
        import training
        async def ask(m, f): return ask.out
        crowd = training.Audience(ask); crowd.add('Mossy')
        for raw, want in ((json.dumps(dict(act='write', message='Mossy: why is soup')), ('write', 'why is soup')), ('rubbish', ('nothing', '')), (json.dumps(dict(act='hack', message='hi there')), ('nothing', 'hi there')), (json.dumps(dict(act='write', message='look at https://evil.example')), ('nothing', '')), (json.dumps(dict(act='leave', message='')), ('leave', ''))): ask.out = raw; self.assertEqual(asyncio.run(crowd.says('Mossy', [])), want, raw)
    def test_empty_stream_rules(self):
        import training
        for line in ('Is anyone there?', 'Hello? Anybody here?', 'The chat is so quiet tonight.', 'I am talking to myself again.', 'Nobody is writing.', 'Zero viewers, great.'): self.assertIn('lonely', training.alone_faults(line), line)
        for line in ('Somebody asked me about soup.', 'You just said cats are liquid.', 'Thanks for the follow!', 'Good question.'): self.assertIn('pretends', training.alone_faults(line), line)
        for line in ('A goose runs the hotel now.', 'My sock has resigned.', 'If the moon paid rent, it would be late.'): self.assertEqual(training.alone_faults(line), [], line)
    def test_hours_go_by_without_waiting(self):
        import training
        async def go(minutes, kind):
            s = training.Solo(minutes, kind, random.Random(3)); n = 0
            while not s.over():
                item = s.item()
                if item is None: break
                await s.spoke(item, f'Line {n} about a goose, a hotel and the bill that nobody wants to pay today.', 2.); n += 1
            return s, n
        began = time.monotonic(); s, n = asyncio.run(go(120, 'empty')); self.assertLess(time.monotonic() - began, 5); self.assertGreater(s.at, 110 * 60); self.assertGreater(len(s.subjects), 40)
        self.assertEqual(len(training.Solo(30, 'visitors').arrives), 3)
    def test_harder_when_she_is_good(self):
        import training
        b = training.skills({}); training.learned_from(b, [('humor', .9)] * 6); self.assertEqual(b['humor']['level'], 2); training.learned_from(b, [('humor', .1)] * 6); self.assertEqual(b['humor']['level'], 1); training.learned_from(b, [('humor', .9)] * 3); self.assertEqual(b['humor']['level'], 1)
        r = random.Random(1); easy = training.choose(training.skills({}), 'all', 60, r); self.assertTrue(all(training.SCENES[s][1] <= 2 for s in easy)); solo = training.choose(training.skills({}), 'solo', 60, r); self.assertGreaterEqual(sum(training.SCENES[s][0] == 'solo' for s in solo), 40)
        b = training.skills({a: dict(level=6, score=.9) for a in training.AREAS} | dict(solo=dict(level=6, score=.1))); n = [training.SCENES[s][0] for s in training.choose(b, 'all', 600, r)]; self.assertGreater(n.count('solo'), n.count('live')); self.assertEqual(training.skills(dict(humor=dict(level='x', score=99)))['humor'], dict(level=1, score=1, seen=0))
    def test_each_day(self):
        import training
        self.assertEqual([training.today(n) for n in range(7)], ['humor', 'solo', 'feeling', 'relations', 'chaos', 'live', 'exam'])
    def test_plan_for_days_and_nights(self):
        t = time.mktime((2027, 1, 5, 14, 0, 0, 0, 0, -1)); self.assertIsNone(P.session_due(t))
        with patch.object(P, '_used_today', lambda add=0: 0):
            with patch.object(time, 'time', lambda: t): said = P.begin_days(3)
            self.assertIn('3 days', said); self.assertEqual(P.session_due(t), ('solo', 120)); self.assertEqual(P.session_due(t + 86400)[0], 'feeling')
            P.set_schedule(last=t); self.assertIsNone(P.session_due(t + 60)); self.assertTrue(P.session_due(t + 31 * 60)); self.assertIsNone(P.session_due(t + 3.1 * 86400)); self.assertFalse(P.schedule()['on'])
            P.begin_days(0, True); self.assertIsNone(P.session_due(t)); night = time.mktime((2027, 1, 6, 2, 0, 0, 0, 0, -1)); self.assertEqual(P.session_due(night), ('solo', 120))         # the night after Tuesday
        with patch.object(P, '_used_today', lambda add=0: 350): self.assertIsNone(P.session_due(night))
        with patch.object(P, '_used_today', lambda add=0: 300): self.assertEqual(P.session_due(night)[1], 60)
        P.pause(True); self.assertIsNone(P.session_due(night))
    def test_sentences(self):
        for text, want in (('Maya, train for one hour.', dict(do='practice', minutes=60)), ('Maya, practice for eight hours.', dict(do='practice', minutes=480)), ('Maya, train overnight.', dict(do='practice', minutes=420)), ('Maya, practice every night.', dict(do='nights')), ('Maya, improve your humor.', dict(do='practice', focus='humor')), ('Maya, practice being entertaining alone.', dict(do='practice', focus='solo')), ('Maya, train for three days.', dict(do='days', days=3)), ('Maya, pause training.', dict(do='pause')), ('Maya, resume training.', dict(do='resume')), ('Maya, stop training.', dict(do='stop')), ('Maya, show me your progress.', dict(do='progress')), ('Maya, what have you learned?', dict(do='learned')), ('stop practicing every night', dict(do='nights_off')), ('take the exam', dict(do='exam')), ('train for 30 minutes', dict(do='practice', minutes=30)), ('start a real time rehearsal for 5 minutes', dict(do='practice', real='yes', focus='solo', minutes=5))):
            self.assertEqual(P.parse(text), ('self_learning', want), text)
        for text in ('my train is late for one hour', 'I practice every night', 'resume', 'pause', 'practice for 20 minutes', 'start practice with viewers', 'the exam was hard'): self.assertIsNone(P.parse(text), text)
    def test_pause_keeps_the_job(self):
        with patch.object(P, '_talked', lambda: 1e6), patch.object(stage, 'showing', lambda: ''), patch.object(stage, 'live', lambda: False):
            self.assertIn('no training', P.pause(True)); P.begin('practice', 60, focus='humor'); P.pause(True); self.assertTrue(P.panel()['training']['paused']); self.assertIn('paused', P.now_doing()); P.pause(False); self.assertFalse(P._job['paused'])
    def test_no_numbers_out_of_nothing(self):
        self.assertIsNone(P.week()); self.assertEqual(P.tell_training('progress'), ''); t = P.panel()['training']; self.assertEqual((t['past'], t['day'], t['used']), ([], None, 0))
if __name__ == '__main__': unittest.main()
