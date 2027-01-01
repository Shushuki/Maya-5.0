"""The seizure timer and its log: the sentences, what is kept, and that nothing of it goes anywhere else. Every entry here is invented."""
import asyncio
import sys
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock,MagicMock,patch
import activity
import journal
import main
import mind
import phone
import registry

if '--no-watch' not in sys.argv:
    sys.argv.append('--no-watch')
registry.discover()
t = sys.modules['jarvis_plugin_seizure_tracker']
t.join(main)

class Base(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        for p in (patch.object(activity,'DB',Path(folder.name)/'log.db'),patch.object(t.sfx,'play',return_value=True),patch.object(t,'windows_voice'),patch.object(t.reminders,'notify')):
            p.start()
            self.addCleanup(p.stop)
        t.waiting.clear();t.told.clear();t.unsaid,t.trouble = {},False
    def what(self,text):
        found = t.parse(text)
        return found and found[0]
    def begin(self,ago=60):
        t.act('start',dict(back=ago,note=''))
        return t.active()
    def end(self):
        return t.act('end',dict(at=None,note='',last=False))

class Words(Base):
    START = ('Maya, she has a seizure or an attack','she has a seizure','Hey Maya, she is having an attack, she fell','seizure!','she had a seizure','my girlfriend is having a seizure',
        "what do I do, she's having a seizure",'she has a Caesar','start the seizure timer','another attack','seizure started','Can you start a timer, she has an attack','she is seizing','Attack still ongoing')
    def test_start(self):
        for s in self.START:
            self.assertIn(self.what(s),('start','going'),s)
    def test_not_a_start(self):
        for s in ('what to do when she has a seizure','if she has a seizure call me','what is a seizure','search the web for epilepsy','she has a heart attack',"she's having a panic attack",'remind me when she has an attack',
                'does she have a seizure','she never has a seizure','play Attack on Titan','she has a season ticket','set a timer for 10 minutes','stop the timer','it is over','note buy milk','she is coming over at six','how long is the movie','tell me about epilepsy'):
            self.assertIsNone(t.parse(s),s)
    def test_while_it_runs(self):
        self.begin()
        for s,w in (('attack still ongoing','going'),("it's not over yet",'going'),('the attack is not finished','going'),('she is still having a seizure','going'),('is it over','status'),('how long has it been','status'),
                ('Attack is finished and what happened','end'),('the seizure stopped','end'),("it's over now she is sleeping",'end'),('she has stopped shaking','note'),('note she is turning blue','note'),('I called 113','note'),
                ('it was a false alarm','drop'),('Force alarm','drop'),('the attack started 2 minutes earlier','started'),('it lasted 3 minutes','lasted'),('play some music',None),('when it is over call me',None),("what's the weather",None)):
            self.assertEqual(self.what(s),w,s)
        self.assertEqual(t.parse('Attack is finished. She was shaking and bit her tongue.')[1]['note'],'She was shaking and bit her tongue')
        self.assertEqual(t.parse('Attack is finished and what happened')[1]['note'],'')
        self.assertEqual(t.parse('she has a seizure and attack')[1]['note'],'')
    def test_afterwards(self):
        now = datetime(2026,12,24,20,0)
        self.assertEqual(t.before('at 14:30',now),datetime(2026,12,24,14,30))
        self.assertEqual(t.before('at 9 in the evening',now),datetime(2026,12,23,21,0))
        self.assertEqual(t.before('yesterday at half past nine',now),datetime(2026,12,23,21,30))
        self.assertEqual(t.before('10 minutes ago',now),datetime(2026,12,24,19,50))
        self.assertEqual(t.before('on 3 december at 08:15',now),datetime(2026,12,3,8,15))
        d = t.parse('she had a seizure 10 minutes ago that lasted 3 minutes, she was tired')[1]
        self.assertEqual((d['seconds'],d['note'],d['past']),(180,'She was tired',True))
        self.assertAlmostEqual(d['at'],time.time()-600,delta=3)

class Log(Base):
    def test_kept_at_once_and_encrypted(self):
        t.act('start',dict(back=0,note='Invented note about a tongue'))
        self.assertNotIn(b'tongue',t.file().read_bytes())
        t._rows = None                                   # as after a crash
        row = t.active()
        self.assertAlmostEqual(row['start'],time.time(),delta=2)
        self.assertEqual(row['notes'][0]['text'],'Invented note about a tongue')
    def test_the_whole_way(self):
        self.begin(130)
        t.act('going',dict(note='Left arm shakes'))
        said,shown,extra = self.end()
        self.assertRegex(said,r'It lasted 2 minutes and 1\d seconds\. What happened\?')
        self.assertTrue(extra['ask'])
        self.assertNotIn('arm',shown)
        self.assertEqual(self.what('She was shaking and it was over quickly'),'note')
        t.act(*t.parse('She was shaking and it was over quickly'))
        self.assertEqual([n['text'] for n in t.last()['notes']],['Left arm shakes','She was shaking and it was over quickly'])
        self.assertEqual(self.what('nothing'),'nothing')
        self.assertIsNone(t.parse('play some music'))
    def test_correct_delete_and_bring_back(self):
        self.begin(60);self.end();t.waiting.clear()
        t.act(*t.parse('the attack lasted 4 minutes'))
        self.assertAlmostEqual(t.length(t.last()),240,delta=1)
        t.act(*t.parse('the attack started 2 minutes earlier'))
        self.assertAlmostEqual(t.length(t.last()),360,delta=1)
        self.assertIn('bring it back',t.act(*t.parse('delete the last attack'))[0])
        self.assertEqual(t.log(),[])
        t._rows = None
        t.act(*t.parse('bring it back'))
        self.assertEqual(len(t.log()),1)
        self.assertIn('not delete them all',t.act(*t.parse('delete all attacks'))[0])
    def test_false_start(self):
        self.begin(5)
        t.act(*t.parse('false alarm'))
        self.assertIsNone(t.active())
        t.act(*t.parse('bring it back'))
        self.assertIsNotNone(t.active())
    def test_a_second_one_soon(self):
        self.begin(600);t.act('lasted',dict(seconds=60,note=''))
        self.assertIn('If she did not recover in between, call 1 1 3',t.act('start',dict(back=0,note=''))[0])
        self.assertIn('second today' if datetime.now().hour or datetime.now().minute>11 else 'lasted',self.end()[0])
    def test_counts(self):
        now = datetime(2026,12,24,12,0)                  # a Thursday
        for d in ((2026,12,24,9),(2026,12,24,10),(2026,12,21,0),(2026,12,20,23),(2026,12,1,0),(2026,11,30,23)):
            t.store(t.new(datetime(*d).timestamp(),False,datetime(*d).timestamp()+90))
        self.assertEqual([len(t.within(w,now)) for w in ('today','yesterday','this week','last week','this month','last month','total')],[2,0,3,1,5,1,6])
        b = t.bars(now)
        self.assertEqual((b['day'][-1]['n'],b['week'][-1]['n'],b['month'][-1]['n'],b['month'][-2]['n']),(2,3,5,1))
        self.assertEqual((b['week'][-1]['label'],len(b['day']),len(b['week']),len(b['month'])),('21 Dec',14,12,12))
    def test_the_disk_refuses(self):
        with patch.object(t,'base',side_effect=OSError('full')):
            said = t.act('start',dict(back=0,note=''))[0]
        self.assertIn('Timer started',said);self.assertIn('write the time down',said)
        self.assertIsNotNone(t.active())
        t.store(t.active());t._rows = None
        self.assertIsNotNone(t.active())
    def test_the_call_after_five_minutes(self):
        row = self.begin(0);s = row['start']
        self.assertIsNone(t.due(row,s+299))
        self.assertEqual(t.due(row,s+300),'5 minutes. The usual advice is to call 1 1 3 now.')
        t.told.clear()
        t.set_limit(4)
        self.assertEqual(t.due(row,s+240),'4 minutes. This is the time you set for calling 1 1 3.')
        t.told.clear()
        t.set_limit(5)
        t.due(row,s+300)
        self.assertIsNone(t.due(row,s+301))
        self.assertIn('If nobody called',t.due(row,s+420))
        t.act(*t.parse('I called 113'))
        self.assertIsNone(t.due(row,s+540))
        self.assertIn('Is it over?',t.due(row,s+1800))
        t.act(*t.parse('set the seizure reminder to 3 minutes'));t._rows = None
        self.assertEqual(t.limit(),3)
    def test_not_called(self):
        self.begin();t.act(*t.parse('I have not called 113'))
        self.assertIsNone(t.active()['called'])
    def test_the_paper(self):
        for n in range(45):
            at = time.time()-86400*n*3-7200
            t.store(dict(t.new(at,False,at+60+n*9),notes=[dict(at=at+20,text='Invented: lå på gulvet, $5 & <b>shaking</b> in both arms. '*(1+n%4))]))
        with patch.object(t,'reports',return_value=activity.DB.parent/'r'):
            path = t.make_report(None)
            from pypdf import PdfReader
            text = '\n'.join(p.extract_text() for p in PdfReader(path).pages)
            self.assertIn('lå på gulvet',text);self.assertEqual(text.count('Not a')+text.count('Seizures per'),1)
            self.assertTrue(t.make_report(30).is_file())
    def test_the_page_can_edit(self):
        self.begin(60);self.end();row = t.last()
        self.assertIn('do not fit',t.change(dict(tracker='edit',id=row['id'],start=row['end'],end=row['start'],notes=[])))
        self.assertEqual(t.change(dict(tracker='edit',id=row['id'],start=row['start']-60,end=row['end'],notes=['New one'])),'Changed.')
        self.assertEqual(t.last()['notes'][0]['text'],'New one')
        self.assertIsNone(t.change(dict(tracker='edit',id='1; drop',start=1,end=2,notes=[])))

class Live(Base):
    async def asyncSetUp(self):
        self.ws = MagicMock(closed=False,send_json=AsyncMock())
        self.s = main.Session(self.ws)
        self.addCleanup(self.s.voice.close)
        self.s.voice.output = True
        self.heard = []
        self.s.voice.audio = MagicMock(put=self.heard.append,get=MagicMock(side_effect=lambda **k:time.sleep(.05) or (_ for _ in ()).throw(__import__('queue').Empty())))
        mind.past.clear()
    def sent(self,kind='tracker'):
        return [c.args[0]['data'] for c in self.ws.send_json.call_args_list if c.args[0]['kind']==kind]
    async def test_nothing_goes_anywhere_else(self):
        self.s.voice.fish = self.s.voice.private = True
        self.s.voice.service,self.s.voice.key = 'microsoft',dict(edge=True)
        with patch.object(main,'answer',AsyncMock()) as model,patch.object(phone,'mirror') as mirror:
            for text in ('She has a seizure','Attack still ongoing, zebra arm','Attack is finished, zebra tongue','How many attacks today?'):
                await self.s.receive('speech',(0,text))
            model.assert_not_called();mirror.assert_not_called()
        self.assertEqual((len(self.s.scroll),self.s.history,len(mind.past),journal.recent(),self.s.task),(0,[],0,[],None))
        self.assertNotIn('zebra',str(activity.recent())+str(self.sent())+str(self.sent('log')))
        self.assertEqual({row[2] for row in self.heard},{False})          # never the cloud voice
        self.assertEqual(self.sent()[0]['say'],'Timer started')
        self.assertNotIn('full',self.sent()[0])
    async def test_in_front_of_an_open_question_and_a_running_action(self):
        self.s.gate.pending = 'x',asyncio.get_running_loop().create_future()
        await self.s.receive('speech',(-5,'she has a seizure'))           # also a sentence that counts as too old
        self.assertIsNotNone(t.active())
        self.assertIsNotNone(self.s.gate.pending)
        self.s.gate.pending = None
        self.s.protect_action(True)
        await self.s.receive('question','attack finished')
        self.assertIsNone(t.active())
        # The microphone hears him while an action runs, the others still see that it is busy
        self.assertTrue(self.s.voice.protected.is_set())
        self.s.voice.reader = __import__('threading').current_thread()
        self.assertFalse(self.s.voice.protected.is_set())
        self.s.voice.reader = None
        await self.s.receive('question','open notepad')
        self.assertIn('Finish the current action',str(self.sent('log')))
    async def test_the_first_words_are_enough(self):
        await self.s.receive('partial','she has')
        self.assertIsNone(t.active())
        await self.s.receive('partial','she has a seizure')
        start = t.active()['start']
        await self.s.receive('speech',(0,'She has a seizure, she fell in the kitchen'))
        self.assertEqual((t.active()['start'],len(t.rows()),t.active()['notes'][0]['text']),(start,1,'She fell in the kitchen'))
    async def test_the_first_words_of_another_sentence(self):
        await self.s.receive('partial','she had a seizure')
        self.assertIsNone(t.active())
        await self.s.receive('speech',(0,'She had a seizure yesterday at 14:30 for 2 minutes'))
        self.assertEqual((t.active(),len(t.log())),(None,1))
    async def test_other_sentences_go_on_as_before(self):
        with patch.object(main,'answer',AsyncMock()) as model:
            await self.s.receive('question','What is a seizure?')
            await self.s.task
            model.assert_awaited_once()
        with patch.object(self.s,'show_reminders',AsyncMock()) as show:
            await self.s.receive('reminderGet',None);show.assert_awaited_once()
    async def test_phone_and_telegram(self):
        far = MagicMock(event=AsyncMock())
        await self.s.from_phone('she has a seizure',None,far)
        self.assertTrue(t.active()['far'])
        far.event.assert_awaited_once_with('token','Timer started.')
        await self.s.from_phone('how many attacks this week',None,far)
        self.assertIn('stays on the PC',far.event.call_args.args[1])
        with patch.object(phone,'mirror') as mirror,patch.object(phone.mouth,'say') as say:
            await self.s.from_phone('attack finished')
            self.assertIn('It lasted',str(mirror.call_args_list))
            self.assertIs(say.call_args.args[0],t.mine)
    async def test_after_a_restart_the_page_gets_the_clock(self):
        self.begin(100);t._rows = None
        with patch.object(main.brains,'begin',AsyncMock()):
            await self.s.restore(prefs_only=True)
        self.assertAlmostEqual(time.time()-self.sent()[-1]['timer']['start'],100,delta=3)
    async def test_the_log_opens_only_when_asked(self):
        self.begin();self.end();t.waiting.clear()
        await self.s.receive('question','show the seizure log')
        self.assertEqual((self.sent()[-1]['open'],len(self.sent()[-1]['full']['rows'])),(True,1))
        self.s.voice.output = False
        await self.s.receive('question','how many attacks this week')
        self.assertTrue(self.sent()[-1]['open'])
    async def test_the_spoken_call(self):
        row = self.begin(301)
        with patch.object(main,'present',self.s):
            self.s.voice.audio.put = lambda r:(self.heard.append(r),setattr(self.s.voice,'playing',True))       # his voice begins
            await asyncio.to_thread(t.call,t.due(row),row)
            t.windows_voice.assert_not_called()
            self.s.voice.playing = self.s.voice.output = False
            await asyncio.to_thread(t.call,'5 minutes.',row)
            t.windows_voice.assert_called_once()
        await asyncio.sleep(0)
        self.assertIn('call 1 1 3',self.heard[-1][1])
