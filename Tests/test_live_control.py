"""The Live Control Center: updates while she runs, the way back, and parts that begin again. Nothing here is online, makes a sound or touches her real files: each test has a small program in a folder of its own.

"Test Live Control Center.bat" runs this file, also on Robin's PC. With the word "long" it changes the program for thirty minutes.
"""
import asyncio, contextlib, hashlib, importlib.util, json, os, shutil, subprocess, sys, tempfile, threading, time, types, unittest
from pathlib import Path
from unittest.mock import patch
os.environ['OLLAMA_URL'] = 'http://127.0.0.1:9'          # never the real brain
HERE = Path(__file__).resolve().parent.parent
if 'conftest' not in sys.modules:
    try: import conftest
    except Exception:
        os.environ.setdefault('MAYA_HOME', tempfile.mkdtemp(prefix='live-test-home-')); sys.path.insert(0, str(HERE / 'Source' / 'python')); sys.path.append(str(HERE))
import keeper, live_parts as parts, live_patch, live_update as U, stage
NS = types.SimpleNamespace
sha = lambda raw: hashlib.sha256(raw).hexdigest()
MIND = '''"""Her head in this test."""
import time
MOODS = ('calm','happy')
LINES = {'hello':'Hi.'}
NAMES = tuple(m.upper() for m in MOODS)
history = []
score = 0
def answer(text):
    history.append(text)
    return 'old: '+text
def point():
    global score
    score += 1
    return score
class Talk:
    def __init__(self): self.said = []
    def say(self,text):
        self.said.append(text)
        return 'old '+text
talk = Talk()
'''
SHOW = '''import lc_mind
from lc_mind import answer, NAMES
import asyncio
away = True
told = []
def turn(text): return answer(text)+'/'+','.join(NAMES)
async def loop(stop):
    while not stop.is_set():
        told.append(step())
        await asyncio.sleep(.005)
def step(): return 'old step'
async def long_turn(go):
    await go.wait()
    return 'ended as it began'
'''
PLUG = '''from registry import jarvis_tool, schema
@jarvis_tool('lc_tool','A tool.',schema(),'low')
def lc_tool(): return 'old tool'
'''
class Base(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='live-test-')).resolve(); self.addCleanup(shutil.rmtree, self.root, True)
        self.files = {'Source/python/lc_mind.py': MIND, 'Source/python/lc_show.py': SHOW, 'Source/plugins/lc_plug.py': PLUG, 'Source/interface/maya4/app.js': 'old page', 'Source/interface/maya4/style.css': 'old', 'README.md': 'old'}
        for rel, text in self.files.items(): p = self.root / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(text.encode())
        for n in ('live_check.py',): shutil.copy(HERE / 'Source' / 'python' / n, self.root / 'Source' / 'python' / n)
        shutil.copy(HERE / 'Source' / 'python' / 'registry.py', self.root / 'Source' / 'python' / 'registry.py')
        home = self.root / 'Data' / 'live'
        for k, v in dict(ROOT=self.root, HOME=home, INBOX=self.root / 'Updates', NEXT=home / 'next', POINTS=home / 'points', JOURNAL=home / 'switching.json', HISTORY=home / 'history.json', SETTINGS=home / 'settings.json', BUILD=home / 'installed.json', GIT=home / 'github.git', waiting={}, _bad={}, base={}, _times={}, _settled={}, last=None, again=None, tell=self.tell, _one=asyncio.Lock()).items():
            q = patch.object(U, k, v); q.start(); self.addCleanup(q.stop)
        home.mkdir(parents=True); self.notes = []; U._faults.clear(); self.busy = ''
        q = patch.object(U, 'busy', lambda: self.busy); q.start(); self.addCleanup(q.stop)
        self.trial = patch.object(U, '_trial', lambda u: ''); self.trial.start(); self.addCleanup(self.trial.stop)
        import registry; self.reg = registry
        q = patch.object(registry, 'PLUGINS', self.root / 'Source' / 'plugins'); q.start(); self.addCleanup(q.stop)
        for key, rel in (('lc_mind', 'Source/python/lc_mind.py'), ('lc_show', 'Source/python/lc_show.py'), ('jarvis_plugin_lc_plug', 'Source/plugins/lc_plug.py')):
            spec = importlib.util.spec_from_file_location(key, self.root / rel); m = importlib.util.module_from_spec(spec); sys.modules[key] = m; spec.loader.exec_module(m); self.addCleanup(sys.modules.pop, key, None)
        self.addCleanup(registry.tools.pop, 'lc_tool', None)
        self.mind, self.show = sys.modules['lc_mind'], sys.modules['lc_show']; U.remember()
    def tell(self, text, how): self.notes.append((text, how))
    def drop(self, id='one', card=True, **files):
        """An update in the folder, as Claude would put it there."""
        out = {}
        for rel, text in files.items():
            p = self.root / 'Updates' / id / 'files' / rel; p.parent.mkdir(parents=True, exist_ok=True); raw = text if isinstance(text, bytes) else text.encode(); p.write_bytes(raw); out[rel] = sha(raw)
        now = {r: sha((self.root / r).read_bytes()) if (self.root / r).is_file() else None for r in out}
        row = dict(title='Better ' + id, why='A fault.', by='Claude', files=out, base=now)
        if card is True: (self.root / 'Updates' / id / 'update.json').write_text(json.dumps(row))
        return row
    def mind_(self, **k): return {'Source/python/lc_mind.py': MIND.replace("'old: '", "'new: '").replace("('calm','happy')", "('calm','happy','proud')")}
    async def take(self, id='one', wait=3): U.scan(False); return await U.apply(id, wait=wait)
    def text(self, rel): return (self.root / rel).read_text()

class Live(Base):
    async def test_01_she_talks_on_and_keeps_everything(self):
        self.show.turn('a'); self.mind.point(); talk, hold = self.mind.talk, self.mind.answer; talk.say('x'); self.drop(**self.mind_()); self.assertIn('still running', await self.take())
        self.assertEqual(self.show.turn('b'), 'new: b/CALM,HAPPY,PROUD'); self.assertEqual(self.mind.history, ['a', 'b']); self.assertEqual(self.mind.score, 1); self.assertIs(hold, self.mind.answer); self.assertEqual(talk.said, ['x']); self.assertTrue(self.show.away)
        self.assertIn('new: ', self.text('Source/python/lc_mind.py')); self.assertEqual(U.history()[-1]['state'], 'done'); self.assertEqual(U.verify(U.Update('x', files={'Source/python/lc_mind.py': self.mind_()['Source/python/lc_mind.py'].encode()}), None), '')
    async def test_02_it_waits_for_the_end_of_her_sentence(self):
        self.busy = 'she is speaking'; self.drop(**self.mind_()); job = asyncio.ensure_future(self.take(wait=5)); await asyncio.sleep(.4); self.assertEqual(self.show.turn('a')[:3], 'old'); self.assertTrue(any('waits, because she is speaking' in t for t, _ in self.notes)); self.busy = ''; await job; self.assertEqual(self.show.turn('a')[:3], 'new')
    async def test_03_words_change_at_once_also_while_she_speaks(self):
        self.busy = 'she is speaking'; self.drop(**{'Source/python/lc_mind.py': MIND.replace("'Hi.'", "'Ahoy.'")}); held = self.mind.LINES; self.assertIn('applied', await self.take()); self.assertEqual(held, {'hello': 'Ahoy.'})
    async def test_04_a_turn_in_the_middle_ends_as_it_began(self):
        go = asyncio.Event(); job = asyncio.ensure_future(self.show.long_turn(go)); await asyncio.sleep(0); self.drop(**{'Source/python/lc_show.py': SHOW.replace("'ended as it began'", "'new end'")}); await self.take(); self.assertEqual(U.history()[-1]['waits'], ['long_turn']); go.set(); self.assertEqual(await job, 'ended as it began'); self.assertEqual(await self.show.long_turn(go), 'new end')
    async def test_05_the_picture_changes_without_her(self):
        self.drop(**{'Source/interface/maya4/style.css': 'new'}); await self.take(); self.assertIn(('', 'style'), self.notes); self.drop('two', **{'Source/interface/maya4/app.js': 'new'}); U.scan(False); u = U.waiting['two']; U.judge(u); self.assertEqual((u.level, u.parts), (4, ['window'])); await U.apply('two', True); self.assertIn(('', 'page'), self.notes)
    async def test_06_a_plugin_and_its_tool(self):
        tool = self.reg.tools['lc_tool'][2]; self.drop(**{'Source/plugins/lc_plug.py': PLUG.replace("'old tool'", "'new tool'").replace("'A tool.'", "'A better tool.'")}); await self.take(); self.assertEqual(self.reg.tools['lc_tool'][2](), 'new tool'); self.assertEqual(tool(), 'new tool'); self.assertEqual(self.reg.tools['lc_tool'][0]['function']['description'], 'A better tool.'); self.assertEqual(sum(n == 'lc_tool' for n in self.reg.tools), 1)
        self.drop('new', **{'Source/plugins/lc_more.py': PLUG.replace('lc_tool', 'lc_more')}); self.addCleanup(self.reg.tools.pop, 'lc_more', None); self.addCleanup(sys.modules.pop, 'jarvis_plugin_lc_more', None); await self.take('new'); self.assertEqual(self.reg.tools['lc_more'][2](), 'old tool')
    async def test_07_files_that_belong_together(self):
        self.drop(**{'Source/python/lc_mind.py': MIND + "\ndef wink(): return ';)'\n", 'Source/python/lc_show.py': SHOW.replace('import asyncio', 'from lc_mind import wink\nimport asyncio').replace("'old step'", 'wink()')}); await self.take(); self.assertEqual(self.show.step(), ';)')
    async def refused(self, word, **files):
        before = {r: self.text(r) for r in self.files}; self.drop(**files); text = await self.take(); self.assertIn(word, text); self.assertEqual({r: self.text(r) for r in self.files}, before); self.assertEqual(self.show.turn('a'), 'old: a/CALM,HAPPY'); self.assertFalse(any(r['state'] == 'done' for r in U.history()))
    async def test_08_bad_python(self): await self.refused('no valid Python', **{'Source/python/lc_mind.py': MIND + 'def ('})
    async def test_09_half_an_update(self): await self.refused('no such thing', **{'Source/python/lc_show.py': SHOW.replace("'old step'", 'lc_mind.wink()')})
    async def test_10_a_package_that_is_missing(self): await self.refused('nix_da_package', **{'Source/python/lc_mind.py': MIND + 'import nix_da_package\n'})
    async def test_11_a_tool_that_is_there_already(self):
        self.reg.tools['lc_taken'] = ({}, 'low', None); self.addCleanup(self.reg.tools.pop, 'lc_taken', None); await self.refused('tool called lc_taken already', **{'Source/plugins/lc_plug.py': PLUG + PLUG.split('\n', 1)[1].replace('lc_tool', 'lc_taken')})
    async def test_12_half_copied(self):
        row = self.drop(card=False, **self.mind_()); U.scan(False); self.assertEqual(U.waiting, {}); (self.root / 'Updates/one/files/Source/python/lc_mind.py').write_bytes(b'hal'); (self.root / 'Updates/one/update.json').write_text(json.dumps(row)); U.scan(False); self.assertEqual(U.waiting, {}); old = time.time() - 100; os.utime(self.root / 'Updates/one/update.json', (old, old)); U.scan(False); self.assertIn('not the file that was meant', U._bad['one'])
    async def test_13_paths_that_are_not_allowed(self):
        for n, rel in enumerate(('../out.py', 'Config/.env', 'Data/state/x.json', 'Source/python/../../x.py', 'C:/x.py', 'Source/python/x.exe', '/etc/x.md')): self.assertFalse(U.rel_ok(rel), rel); self.assertFalse(keeper.inside(rel) and rel != 'Source/python/x.exe', rel)
        row = dict(title='x', files={'Config/.env': 'a'}); p = self.root / 'Updates' / 'evil'; p.mkdir(parents=True); (p / 'update.json').write_text(json.dumps(row)); U.scan(False); self.assertIn('none that an update may change', U._bad['evil'])
    async def test_14_a_trial_in_a_program_of_its_own(self):
        self.trial.stop(); U.scan(False); good = U.Update('g', files={'Source/python/lc_mind.py': self.mind_()['Source/python/lc_mind.py'].encode()}); self.assertEqual(U._trial(good), ''); bad = U.Update('b', files={'Source/python/lc_mind.py': (MIND + "\nx = open('/no/such/file')\n").encode()}); self.assertIn('FileNotFoundError', U._trial(bad)); self.trial.start()
        self.assertFalse((U.HOME / 'trial').exists())

class Back(Base):
    async def test_20_back_again(self):
        self.drop(**self.mind_()); await self.take(); self.show.turn('a'); self.assertIn('taken back', await U.undo()); self.assertEqual(self.show.turn('b'), 'old: b/CALM,HAPPY'); self.assertEqual(self.text('Source/python/lc_mind.py'), MIND); self.assertEqual(self.mind.history, ['a', 'b']); self.assertIn('nothing to take back', await U.undo())
    async def test_21_back_also_when_it_is_long_ago(self):
        self.drop(**self.mind_()); await self.take(); self.drop('two', **{'Source/python/lc_show.py': SHOW.replace("'old step'", "'two'")}); await self.take('two'); U.last = None; await U.undo(); self.assertEqual(self.show.step(), 'old step'); self.assertEqual(self.show.turn('a')[:3], 'new'); await U.undo(); self.assertEqual(self.show.turn('a')[:3], 'old')
    async def test_22_it_breaks_in_the_middle(self):
        self.drop(**{**self.mind_(), 'Source/python/lc_show.py': SHOW.replace("'old step'", "'x'")}); real, n = live_patch.Patch._file, []
        def file(self_, f): n.append(1); real(self_, f) if len(n) < 2 else (_ for _ in ()).throw(RuntimeError('pretend'))
        with patch.object(live_patch.Patch, '_file', file): text = await self.take()
        self.assertIn('everything is as before', text); self.assertEqual(self.show.turn('a'), 'old: a/CALM,HAPPY'); self.assertEqual(self.text('Source/python/lc_mind.py'), MIND); self.assertFalse(U.JOURNAL.exists()); self.assertEqual(U.history()[-1]['state'], 'failed')
    async def test_23_the_disk_is_full(self):
        self.drop(**self.mind_())
        with patch.object(shutil, 'disk_usage', lambda p: NS(free=1000)): self.assertIn('too little room', await self.take())
        U.waiting.clear()
        with patch.object(U, 'put', side_effect=OSError(28, 'No space left')): self.assertIn('as before', await self.take())
        self.assertEqual(self.show.turn('a')[:3], 'old')
    async def test_24_the_power_goes(self):
        self.drop(**self.mind_()); U.scan(False); u = U.waiting['one']; place = U._point(u); U._write(U.JOURNAL, dict(point=place.name, id='one')); U.put(u.files); self.assertIn('new: ', self.text('Source/python/lc_mind.py'))
        with patch.object(keeper, 'ROOT', self.root), patch.object(keeper, 'HOME', U.HOME): self.assertEqual(keeper.run([], lambda a: 0), 0)
        self.assertEqual(self.text('Source/python/lc_mind.py'), MIND); self.assertFalse(U.JOURNAL.exists())
    async def test_25_a_way_back_that_fails(self):
        self.drop(**self.mind_()); await self.take(); (self.root / 'Source/python/lc_mind.py').write_text('# Robin wrote this'); self.assertIn('changed again since then', await U.undo()); self.assertEqual(self.text('Source/python/lc_mind.py'), '# Robin wrote this'); (self.root / 'Source/python/lc_mind.py').write_bytes(self.mind_()['Source/python/lc_mind.py'].encode())
        with patch.object(U, 'put', side_effect=OSError('no')): self.assertIn('She goes on as she is', await U.undo())
        self.assertEqual(self.show.turn('a')[:3], 'new'); self.assertIn('taken back', await U.undo())
    async def test_26_your_own_change_stays(self):
        self.drop(**self.mind_()); (self.root / 'Source/python/lc_mind.py').write_text(MIND + '# mine\n'); self.assertIn('do not write over your change', await self.take()); self.assertTrue(self.text('Source/python/lc_mind.py').endswith('# mine\n'))
    async def test_27_faults_take_it_back(self):
        self.drop(**{'Source/python/lc_show.py': SHOW.replace("return 'old step'", 'return [][1]')}); await self.take()
        for _ in range(3):
            try: self.show.step()
            except IndexError as exc: U.problem(exc)
        await asyncio.sleep(.3); self.assertEqual(self.show.step(), 'old step'); self.assertTrue(any('makes faults' in t for t, _ in self.notes))
        self.assertFalse(U.problem(ValueError('from somewhere else')))
    async def test_28_only_the_last_ones_are_kept(self):
        for n in range(15): (U.POINTS / f'2027010{n // 10}-{n:02d}').mkdir(parents=True)
        self.drop(**self.mind_()); await self.take(); self.assertEqual(len(list(U.POINTS.iterdir())), U.KEEP)

class Start(Base):
    async def test_30_what_needs_a_start_waits(self):
        text = MIND + "\nprint('at the start')\n"; self.drop(**{'Source/python/lc_mind.py': text}); U.scan(False); U.judge(U.waiting['one']); self.assertEqual(U.waiting['one'].level, 6); self.assertIn('next start', await U.apply('one')); self.assertEqual(self.text('Source/python/lc_mind.py'), MIND); self.assertEqual(self.show.turn('a')[:3], 'old'); U.scan(False); self.assertEqual(U.waiting, {})
        with patch.object(keeper, 'ROOT', self.root), patch.object(keeper, 'HOME', U.HOME): keeper.run([], lambda a: 0)
        self.assertEqual(self.text('Source/python/lc_mind.py'), text); self.assertEqual(U.history()[-1]['state'], 'done'); self.assertFalse(any(U.NEXT.iterdir()))
    def keep(self, codes, **kept):
        U._write(U.SETTINGS, kept); left, calls = list(codes), []
        def launch(args): calls.append(list(args)); return left.pop(0) if left else 0
        with patch.object(keeper, 'ROOT', self.root), patch.object(keeper, 'HOME', U.HOME), patch.object(keeper.time, 'sleep', lambda s: None): return keeper.run(['--x'], launch), calls
    def test_31_closed_is_closed(self):
        for code in (0, 15, 3, 0xC000013A, -2): self.assertEqual(len(self.keep([code], reopen=True)[1]), 1, code)
    def test_32_again_only_when_he_wants_it(self): code, calls = self.keep([75, 0]); self.assertEqual(calls, [['--x'], ['--x', '--no-open']])
    def test_33_a_crash(self): self.assertEqual(len(self.keep([1])[1]), 1); self.assertEqual(len(self.keep([1, 1, 1, 1, 1, 1], reopen=True)[1]), 4)
    def test_34_she_falls_over_after_an_update(self):
        self.drop(**{'Source/python/lc_mind.py': MIND + "\nprint('x')\n"}); U.scan(False); U.later(U.waiting['one']); code, calls = self.keep([1, 0]); self.assertEqual(len(calls), 2); self.assertEqual(self.text('Source/python/lc_mind.py'), MIND); self.assertEqual(U.history()[-1]['state'], 'back')
    async def test_35_after_the_stream(self):
        left = []; U.again = 'stream'
        with patch.object(stage, 'live', lambda: True), patch.object(U, 'leave', lambda: left.append(1)): await U.turn()
        self.assertEqual(left, []); U.quiet_since = time.monotonic() - 100
        with patch.object(stage, 'live', lambda: False), patch.object(stage, 'showing', lambda: ''), patch.object(U, 'leave', lambda: left.append(1)): await U.turn()
        self.assertEqual(left, [1])

class Alone(Base):
    async def turn(self, mode, live=False, hushed=False):
        U.choose('mode', mode)
        with patch.object(stage, 'live', lambda: live), patch.object(stage, 'showing', lambda: 'tiktok' if live else ''), patch.object(stage, 'hushed', lambda: hushed): await U.turn(1)
    async def test_40_modes(self):
        self.drop(**self.mind_()); await self.turn('manual'); self.assertEqual(U.waiting['one'].state, 'ready'); self.assertEqual(self.show.turn('a')[:3], 'old'); self.assertIn(('Update available: 1 file changed.', 'new'), self.notes); await self.turn('idle', True); self.assertEqual(self.show.turn('a')[:3], 'old'); await self.turn('safe', True, hushed=True); self.assertEqual(self.show.turn('a')[:3], 'old'); await self.turn('stream', True); self.assertEqual(self.show.turn('a')[:3], 'new')
    async def test_41_nothing_that_interrupts_while_live(self):
        self.drop(**{'Source/interface/maya4/app.js': 'new'}); await self.turn('safe', True); self.assertEqual(self.text('Source/interface/maya4/app.js'), 'old page'); await self.turn('safe', False); self.assertEqual(self.text('Source/interface/maya4/app.js'), 'new')
    async def test_42_files_changed_in_the_folder(self):
        p = self.root / 'Source/python/lc_mind.py'; p.write_bytes(self.mind_()['Source/python/lc_mind.py'].encode()); await self.turn('dev'); self.assertEqual(self.show.turn('a')[:3], 'old', 'somebody may still be copying'); old = time.time() - 30; os.utime(p, (old, old)); await self.turn('dev'); self.assertEqual(self.show.turn('a')[:3], 'new'); await U.undo(); self.assertEqual(p.read_text(), MIND); self.assertEqual(self.show.turn('a')[:3], 'old')
    async def test_43_the_health_log_never_by_itself(self):
        self.drop(**{'Source/plugins/seizure_tracker.py': 'x = 1\n'}); await self.turn('safe'); self.assertFalse((self.root / 'Source/plugins/seizure_tracker.py').exists()); self.assertTrue(U.waiting['one'].row()['care'])
    async def test_44_two_at_once(self):
        self.busy = 'she is speaking'; self.drop(**self.mind_()); self.drop('two', **{'Source/python/lc_show.py': SHOW.replace("'old step'", "'two'")}); U.scan(False); a = asyncio.ensure_future(U.apply('one', wait=3)); await asyncio.sleep(.3); self.assertIn('Another update', await U.apply('two')); self.busy = ''; await a; await U.apply('two'); self.assertEqual(self.show.step(), 'two')
    @unittest.skipUnless(shutil.which('git'), 'no git here')
    async def test_45_github(self):
        src = self.root / 'hub'; src.mkdir(); git = lambda *a: subprocess.run(['git', '-C', str(src), '-c', 'user.name=t', '-c', 'user.email=t@t', *a], check=True, capture_output=True).stdout.decode().strip()
        for rel, text in self.files.items(): p = src / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(text.encode())
        git('init', '-q', '-b', 'good'); git('add', '-A'); git('commit', '-qm', 'first'); U._write(U.BUILD, dict(commit=git('rev-parse', 'HEAD'))); (src / 'Source/python/lc_mind.py').write_bytes(self.mind_()['Source/python/lc_mind.py'].encode()); (src / 'evil.exe').write_bytes(b'x'); git('add', '-A'); git('commit', '-qm', 'Better moods')
        real = U._git; go = lambda *a, **k: real(*[str(src) if str(x).startswith('https://') else x for x in a], **k)
        with patch.object(U, '_git', go):
            self.assertFalse(U.choose('repo', 'evil/repo')); self.assertTrue(U.choose('branch', 'bad')); self.assertIn('not there', U.github()); U.choose('branch', 'good'); (self.root / 'Source/python/lc_show.py').write_text(SHOW + '# mine\n'); self.assertIn('Better moods. 1 file.', U.github()); self.assertEqual(self.show.turn('a')[:3], 'old'); id, = U.waiting; await U.apply(id); self.assertEqual(self.show.turn('a')[:3], 'new'); self.assertTrue(self.text('Source/python/lc_show.py').endswith('# mine\n')); self.assertIn('newest', U.github())
            U._write(U.BUILD, dict(commit=git('rev-parse', 'HEAD~1'))); (self.root / 'Source/python/lc_mind.py').write_text('# mine'); self.assertIn('do not write over', U.github())

    @unittest.skipUnless(shutil.which('git'), 'no git here')
    async def test_46_the_tool_that_packs_an_update(self):
        hub = self.root / 'hub'; hub.mkdir(); git = lambda *a: subprocess.run(['git', '-C', str(hub), '-c', 'user.name=t', '-c', 'user.email=t@t', '-c', 'core.autocrlf=false', *a], check=True, capture_output=True)
        for rel, text in self.files.items(): p = hub / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(text.encode())
        git('init', '-q'); git('add', '-A'); git('commit', '-qm', 'a'); (hub / 'Source/python/lc_mind.py').write_bytes(self.mind_()['Source/python/lc_mind.py'].encode()); (hub / 'x.exe').write_bytes(b'x'); git('add', '-A'); git('commit', '-qm', 'b')
        out = subprocess.run([sys.executable, '-B', str(HERE / 'Source/setup/make_update.py'), 'packed', str(self.root / 'Updates'), 'HEAD~1', 'HEAD', '--title', 'Packed'], cwd=hub, capture_output=True, text=True); self.assertEqual(out.returncode, 0, out.stderr); self.assertIn('not in it: x.exe', out.stdout)
        self.assertIn('applied', await self.take('packed')); self.assertEqual(self.show.turn('a')[:3], 'new'); self.assertEqual(len(U._read(U.BUILD, {})['commit']), 40)

class Parts(Base):
    def setUp(self): super().setUp(); q = patch.dict(parts.rows, {}, clear=True); q.start(); self.addCleanup(q.stop); parts.healed.clear()
    async def heal(self, id, good=False, rounds=12):
        calls, clock = [], [1000.]
        async def again(): calls.append(clock[0]); return good, 'Tried.'
        row = list(parts.BY[id]); row[4] = again; row[3] = lambda: (parts.RED, 'gone')
        with patch.dict(parts.BY, {id: tuple(row)}), patch.object(parts, '_needs', lambda i: i == id), patch.object(parts.time, 'monotonic', lambda: clock[0]), patch.object(parts, 'PARTS', (tuple(row),)):
            for _ in range(rounds * 20): await parts.heal(); clock[0] += 5
        return calls
    async def test_50_voice_and_brain_are_tried_three_times(self):
        for id in ('voice', 'brain', 'ears'): calls = await self.heal(id); self.assertEqual(len(calls), 3, id); self.assertGreater(calls[2] - calls[1], calls[1] - calls[0]); self.assertIn('leave it alone', self.notes[-1][0])
    async def test_51_a_mute_is_no_fault(self):
        import team; switch = NS(chosen=lambda: 'normal', _back=None)
        with patch.object(parts, '_find', lambda n: switch): self.assertFalse(parts._needs('voice'))
        with patch.object(stage, 'session', lambda: NS(voice=NS(enabled=False, output=False, lost=()))): self.assertEqual(parts._ears()[0], parts.OFF); self.assertEqual(parts._sound()[0], parts.OFF)
        with patch.object(stage, 'showing', lambda: 'tiktok'), patch.object(stage, 'hushed', lambda: True): self.assertEqual(parts._show()[0], parts.OFF)
    async def test_52_green_needs_proof(self):
        import lumi_voice
        with patch.object(lumi_voice, 'state', 'ready'), patch.object(lumi_voice, 'engine', NS(proc=NS(poll=lambda: 1))): self.assertEqual(parts._voice()[0], parts.RED)
        rows = await parts.look(['brain']); self.assertEqual(rows['brain']['state'], parts.RED); self.assertIn('does not answer', rows['brain']['text'])
    async def test_53_twitch_again_and_no_message_twice(self):
        import twitch_chat as T
        got, doors = [], []; line = '@id={};user-id=7;display-name=Ann :ann!ann@ann.tmi.twitch.tv PRIVMSG #robin :{}\r\n'
        class Out:
            def __init__(self, r): self.r = r
            def write(self, b): pass
            async def drain(self): pass
            def close(self): self.r.feed_eof()
        async def open_(*a, **k):
            r = asyncio.StreamReader(); doors.append(r); r.feed_data((':x 366 x #robin :End\r\n' + line.format('a1', 'hello') + (line.format('a2', 'again') if len(doors) > 1 else '')).encode()); return r, Out(r)
        stop = []; fast = asyncio.sleep
        with patch.object(T.asyncio, 'open_connection', open_), patch.object(T.asyncio, 'sleep', lambda s: fast(0)):
            job = asyncio.ensure_future(T.read('robin', lambda e: got.append(e.text), lambda: bool(stop))); await fast(.05); self.assertTrue(T.joined); self.assertEqual((await parts._again_twitch())[0], True); await fast(.05); stop.append(1); T.again(); await asyncio.wait_for(job, 3)
        self.assertEqual(got, ['hello', 'again']); self.assertGreaterEqual(len(doors), 2); self.assertEqual(T.joined, 0.)
    async def test_54_tiktok_again_keeps_the_room(self):
        import tiktok_feed
        feed = tiktok_feed.Feed(lambda p: None); ended = []; feed.proc = NS(poll=lambda: None, terminate=lambda: ended.append(1)); tik = NS(FEED=feed, ROOM='the room')
        with patch.object(parts, '_find', lambda n: tik): good, text = await parts._again_tiktok()
        self.assertTrue(good and ended); self.assertEqual(tik.ROOM, 'the room'); self.assertIn('not taken twice', text)
    async def test_55_the_voice_again_without_a_word(self):
        import lumi_voice; did = []; switch = NS(chosen=lambda: 'lumi')
        def begin(): did.append('begin'); lumi_voice.state = 'ready'; return ''
        with patch.object(parts, '_find', lambda n: switch), patch.object(lumi_voice, 'end', lambda: did.append('end')), patch.object(lumi_voice, 'begin', begin), patch.object(lumi_voice, 'state', 'off'), patch.object(lumi_voice, 'tell', lambda t: did.append(t)): good, _ = await parts._again_voice()
        self.assertTrue(good); self.assertEqual(did, ['end', 'begin']); lumi_voice.hello = True
    async def test_56_the_page_and_the_report(self):
        d = await parts.panel(None); json.dumps(d); self.assertEqual(len(d['parts']), len(parts.PARTS)); self.assertIsNone(d['numbers']['first']); d = await parts.panel(dict(mode='safe')); self.assertEqual(d['settings']['mode'], 'safe'); self.assertTrue(d['settings']['apply']); self.assertIn('not possible', (await parts.panel(dict(repo='x/y')))['said']); self.assertIn('nobody could open her', (await parts.panel(dict(do='restart')))['said'])
        with patch.object(parts.places, 'OUTPUT', self.root / 'out'): text = parts.report().read_text('utf-8')
        self.assertNotIn(str(Path.home()) + os.sep, text); self.assertNotIn('Updates', text)

class Words(Base):
    def test_60_only_his_words(self):
        spec = importlib.util.spec_from_file_location('lc_words', HERE / 'Source' / 'plugins' / 'live_control.py'); keep = {k: self.reg.tools.pop(k) for k in ('live_control', 'live_control_change') if k in self.reg.tools}; import agent; was = agent.direct; C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C); self.assertEqual(agent.direct('Maya, check for updates'), ('live_control', dict(do='check'))); agent.direct = was
        for text, want in (('Maya, open Live Control Center.', 'open'), ('Maya, check for updates.', 'check'), ('scan for local changes', 'scan'), ('Maya, apply safe updates', 'safe'), ('install compatible updates', 'all'), ('Maya, what still needs updating?', 'pending'), ('check your system health', 'health'), ('Maya, restart your voice engine', 'voice'), ('reconnect Twitch', 'twitch'), ('Maya, reconnect TikTok', None), ('reload your personality', 'personality'), ('reload your activities', 'activities'), ('undo the last update', 'undo'), ('restore your last working version', 'working'), ('install the remaining updates after the stream', 'later'), ('Maya, how long have you been running?', 'running'), ('I had to restart my voice lessons', None), ('check for updates on the war', None), ('what do you think of updates', None)):
            got = C.parse(text); self.assertEqual(got and got[1]['do'], want, text)
        self.assertEqual(self.reg.tools['live_control_change'][1], 'high'); self.reg.tools.update(keep)
        # nothing that reads chat knows these tools
        for name in ('director', 'viewers', 'twitch_chat', 'tiktok_feed', 'practice', 'training'): self.assertNotIn('live_control', (HERE / 'Source/python' / (name + '.py')).read_text('utf-8-sig')); self.assertNotIn('live_update', (HERE / 'Source/python' / (name + '.py')).read_text('utf-8-sig'))
        with patch.object(stage, 'live', lambda: True): self.assertEqual(C._private('The voice fell over.'), 'Done. Look at your window.')
        self.assertIn(('The voice fell over.', 'ok'), self.notes)

def rounds(t, many, seconds=0):
    """Changes the program again and again, and looks whether something is left behind."""
    import gc
    async def go():
        stop = asyncio.Event(); loop = asyncio.ensure_future(t.show.loop(stop)); await asyncio.sleep(.02); held = t.show.turn; n, end = 0, time.monotonic() + seconds; marks = []; slow = 0.
        while n < many or time.monotonic() < end:
            n += 1; new = {'Source/python/lc_mind.py': MIND.replace("'old: '", f"'v{n}: '").replace("('calm','happy')", "('calm','happy')" if n % 2 else "('calm','happy','proud')"), 'Source/python/lc_show.py': SHOW.replace("'old step'", f"'step {n}'"), 'Source/plugins/lc_plug.py': PLUG.replace("'old tool'", f"'tool {n}'").replace("'A tool.'", f"'A tool {n}.'")}
            u = U.Update(f'r{n}', files={k: v.encode() for k, v in new.items()}); U.waiting[u.id] = u; text = await U.apply(u.id); assert 'applied' in text, text
            b = time.perf_counter(); p = U.last[1]; p.undo(); p.apply(); slow = max(slow, (time.perf_counter() - b) / 2)
            t.assertTrue(held('x').startswith(f'v{n}: x')); await asyncio.sleep(.012); t.assertEqual(t.show.told[-1], f'step {n}'); t.assertEqual(t.reg.tools['lc_tool'][2](), f'tool {n}')
            if n in (many // 5, many) or n > many and n % many == 0: gc.collect(); marks.append((sum(not x.name.startswith('asyncio_') for x in threading.enumerate()), len(asyncio.all_tasks()), len(t.reg.tools), len(gc.get_objects())))
        stop.set(); await loop; return n, marks, slow
    return go()
class Many(Base):
    async def test_70_a_hundred_times(self):
        n, marks, slow = await rounds(self, 100); a, b = marks[0], marks[1]; self.assertEqual(a[:3], b[:3]); self.assertLess(b[3], a[3] * 1.05 + 3000, 'something piles up'); self.assertEqual(len(self.mind.history), 100); self.assertLess(slow, .25)
        print(f'\n100 rounds: threads {a[0]} -> {b[0]}, jobs {a[1]} -> {b[1]}, tools {a[2]} -> {b[2]}, objects {a[3]} -> {b[3]}, longest switch {slow * 1000:.1f} ms')

class Real(unittest.TestCase):
    """The real program: her files are loaded, then changed while they run. In a program of its own, with a copy of the files."""
    def test_80_her_own_files(self):
        root = Path(tempfile.mkdtemp(prefix='live-real-')).resolve(); self.addCleanup(shutil.rmtree, root, True)
        for part in ('Source/python', 'Source/plugins', 'Source/interface/maya4', 'Brain'): shutil.copytree(HERE / part, root / part, ignore=shutil.ignore_patterns('__pycache__', '*.js', '*.css'))
        code = '''
import asyncio, sys, time, json
sys.path.insert(0, sys.argv[1]+'/Source/python'); sys.path.append(sys.argv[1])
import live_update as U, stage, director, banter, conversation, hosting, maya_dialogue
from Brain import six, play, life
U.remember()
def update(id, rel, *changes):
    text = U.text_of(rel)
    for a, b in changes: assert text.count(a) == 1, (rel, a); text = text.replace(a, b)
    u = U.waiting[id] = U.Update(id, title=id, files={rel: text.encode('utf-8')}); return u
async def main():
    conversation.viewer('Ann', 'my bike is called Gerald', 'n1'); conversation.said('Gerald needs a hat.', 'Ann', 'my bike is called Gerald'); hosting.begin('away', 0); play.now.begin('advert'); six.happened('I love you maya'); book = life.book()
    lines, show, kept = conversation.lines, hosting.now, len(conversation.lines)
    u = update('words', 'Brain/six.py', ('rude, funny and shameless', 'rude, funny and very shameless')); t = time.perf_counter(); said = await U.apply('words'); assert 'applied' in said, (said, u.reason); first = time.perf_counter()-t
    assert 'very shameless' in six.VOICE and director is sys.modules['director']
    u = update('joke', 'Brain/play.py', ("AGAIN = 150", "AGAIN = 200"), ("    return name,rng.choice(rows)", "    return name,rows[0]")); said = await U.apply('joke'); assert 'applied' in said, (said, u.reason); assert play.AGAIN == 200 and play.move(1) == ('yes', play.MOVES[0][1][0])
    u = update('big', 'Source/python/director.py', ('def on_tiktok():\\n', 'def on_tiktok():\\n    """Changed while she runs."""\\n')); said = await U.apply('big'); assert 'applied' in said, (said, u.reason); assert director.on_tiktok.__doc__ == 'Changed while she runs.'
    assert conversation.lines is lines and len(lines) == kept and hosting.now is show and play.now.kind == 'advert' and six.spark() == 'flattered' and life.book() is book
    said = await U.undo(); assert 'taken back' in said, said; assert director.on_tiktok.__doc__ != 'Changed while she runs.'
    print(json.dumps(dict(ok=True, first=round(first, 2), modules=len(U.loaded()), files=len(U.base))))
asyncio.run(main())
'''
        env = dict(os.environ, MAYA_HOME=tempfile.mkdtemp(prefix='live-real-home-')); self.addCleanup(shutil.rmtree, env['MAYA_HOME'], True); out = subprocess.run([sys.executable, '-B', '-c', code, str(root)], env=env, capture_output=True, text=True, timeout=240)
        self.assertEqual(out.returncode, 0, out.stdout[-500:] + out.stderr[-1800:]); print('\nHer own files:', out.stdout.strip().splitlines()[-1])

if __name__ == '__main__':
    if 'long' in sys.argv:
        sys.argv.remove('long')
        async def _long(self): n, marks, slow = await rounds(self, 200, 1800); print(f'\n{n} rounds in 30 minutes.', marks[0], marks[-1]); self.assertEqual(marks[0][:3], marks[-1][:3]); self.assertLess(marks[-1][3], marks[0][3] * 1.1 + 5000)
        Many.test_70_a_hundred_times = _long
        unittest.main(defaultTest='Many')
    unittest.main()
