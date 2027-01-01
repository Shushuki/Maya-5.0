"""When she goes on by herself with Robin alone, and when she says nothing. The last class starts the co-host as Robin does."""
import json
import os
import random
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch
import conftest
import conversation
import director
import flow
import intent
import pace
import recollect

def turn(at,who,text): return types.SimpleNamespace(at=at,who=who,text=text)
def look(**k): return flow.Look(**{**dict(pair=True,silent=99.,quiet=99.,topic='lamps'),**k})
class Alone(unittest.TestCase):
    def setUp(self):
        for p in (patch.object(pace,'LOG',Path(tempfile.mkdtemp())/'pace.log'),patch.object(director.stage,'bad',lambda text:'')):
            p.start();self.addCleanup(p.stop)
    def test_robin_tells_how_much_she_should_talk(self):
        lively = [turn(0,'Robin','i bought a lamp today and it is really very ugly'),turn(8,'','A crime.'),turn(14,'Robin','why do you think that lamps can be a crime?'),turn(20,'','Look at it.')]
        busy = [turn(0,'Robin','hey'),turn(5,'','Hello.'),turn(70,'Robin','ok'),turn(75,'','A thought.'),turn(110,'','Another one.')]
        a,b = pace.read(lively,25),pace.read(busy,120)
        self.assertGreater(a.engaged,.7);self.assertLess(b.engaged,.35);self.assertEqual((a.alone,b.alone,a.brief,b.brief),(0,1,False,True))
        self.assertLess(pace.read([],50).engaged,.5)
    def gaps(self,talk,out,line='Lamps are odd.',**k):
        rows = []
        for n in range(300):
            f = pace.Together(random.Random(n));f.talk,f.out = talk,dict(out)
            f.after('answer',line,look(**k),k.pop('hard',False) if 'hard' in k else False);rows.append((f.more,f.gap))
        return rows
    def test_the_wait_follows_the_moment(self):
        some = pace.Talk(.6)
        more = self.gaps(some,dict(then='more',next='the seller was odd',worth=3))
        self.assertGreater(sum(m for m,_ in more),140);self.assertTrue(all(g<4.6 for m,g in more if m))
        done = self.gaps(some,dict(then='done',next='',worth=2))
        self.assertLess(sum(m for m,_ in done),40);self.assertGreater(len({round(g) for _,g in done}),8)       # never a rhythm
        self.assertTrue(all(g>=12 for _,g in self.gaps(some,dict(then='waits',next='',worth=2),'Why that one?')))
        mean = lambda rows:sum(g for m,g in rows if not m)/sum(not m for m,_ in rows)
        self.assertLess(mean(self.gaps(pace.Talk(.9),{})),mean(self.gaps(pace.Talk(.2,3),{}))/2)
    def test_silence_is_a_choice_with_a_reason(self):
        ways = []
        for n in range(200):
            f = pace.Together(random.Random(n));f.talk = pace.Talk(.2,4,700);f.gap = 10
            ways.append(f.choose(look(item='x',parked=1)))
        self.assertGreater(ways.count('wait'),60)
        self.assertIn('chose silence',pace.LOG.read_text('utf-8'))
        f = pace.Together(random.Random(1));f.gap = 1
        self.assertEqual(f.choose(look(typing=True)),'listen')
        for n in range(200):                                      # an open question of hers, so no second one
            f = pace.Together(random.Random(n));f.talk = pace.Talk(.9,0,30,1);f.gap = 1
            self.assertNotEqual(f.choose(look()),'ask')
    def test_bad_habits(self):
        for line,about,found in (('So, how are you today?','',True),('How are you going to carry it home?','',False),("You're quiet tonight. Did I break you?",'',True),('Chat, what do you say?','',True),
                ('I like the lamp more than the chair.','',False),("You're the kind of guy who buys lamps.",'',True),('A quiet lamp is a good lamp.','',False),('Maybe Robin put something there.','',True),('Not today, Robin.','',False),
                ("It is honestly a bit rude to make me sit here and wait for you.",'',True),('I waited for the bus of files once.','',False)):
            self.assertEqual(pace.habit(line,[],1,True,about)[0]>.5,found,line)
        self.assertGreater(pace.habit('What would you do with a boat?',['What would you do with a horse?','Fine.'])[0],.5)
        self.assertGreater(pace.habit('Maybe it is the light.',['Maybe it is old.','A chair.','Maybe it rains.'])[0],.5)
        self.assertGreater(pace.habit("That button. You never press it.",['You know that button, the one you never press.'],0,True)[0],.5)
        self.assertEqual(pace.habit('The button makes a sound like a small door.',['You know that button, the one you never press.'],0,True)[0],0)
    def test_what_the_brain_adds(self):
        t = director.thought
        self.assertEqual(t(dict(line='Lamps are odd.',next='the seller had a parrot',then='more',worth=3)),dict(then='more',next='the seller had a parrot',worth=3))
        self.assertEqual(t(dict(line='Lamps are odd.',next='lamps are odd',then='more',worth=3))['then'],'done')
        self.assertEqual(t(dict(line='Why?',next='',then='done',worth=2))['then'],'waits')
        self.assertEqual(t(dict(line='No.',next='',then='waits',worth=2))['then'],'done')
        self.assertEqual(t(dict(line='No.')),{})
    def test_talk_is_no_request(self):
        for text in ('honestly i feel like it deserves a throne too. i should probably start looking for a tiny chair for it.','maybe it just wants to be forgotten','i keep laughing every time i look at it',
                'i watched a film yesterday and the ending was bad','do you like my folder names?','give me a break','make me laugh','i will open the window, it is hot in here'):
            self.assertFalse(intent.task(text),text)
        for text in ('open notepad','can you open notepad please','set a timer for ten minutes','what is the weather tomorrow?','search the web for cheap lamps','is obs running?','please save that as a note','make a clip of that','do i have new emails?'):
            self.assertTrue(intent.task(text),text)
    def test_a_lamp_is_nothing_sad(self):
        with patch.object(recollect,'_hard',{}):
            recollect.noticed('Robin',True,"it's been glowing since i got home, like it wants to tell me something")
            self.assertFalse(recollect.serious('Robin',True))
            recollect.noticed('Robin',True,'nobody came to my birthday and i waited all evening')
            self.assertTrue(recollect.serious('Robin',True))

class TheWholeWay(unittest.TestCase):
    """start co-hosting, three messages, and then nothing: in a program of its own, because its clock jumps."""
    def test_she_goes_on_alone_and_knows_why(self):
        here = Path(__file__).resolve().parent/'simulator'
        with tempfile.TemporaryDirectory() as d:
            env = dict(os.environ,MAYA_PRACTICE=d,PYTHONDONTWRITEBYTECODE='1')
            code = f"import sys,os;sys.path.insert(0,{str(here)!r});import two,json;w,g=two.main_(['--seeds','5','--minutes','4','--over','--out','paced']);open({str(Path(d)/'out.json')!r},'w').write(json.dumps([w,g]));sys.stdout.flush();os._exit(0)"
            r = subprocess.run([sys.executable,'-c',code],env=env,capture_output=True,text=True,timeout=300,encoding='utf-8',errors='replace')
            self.assertTrue((Path(d)/'out.json').exists(),r.stderr[-1500:]+r.stdout[-500:])
            whole,gaps = json.loads((Path(d)/'out.json').read_text())
        self.assertGreaterEqual(len(gaps),6)
        stopped = 0
        for evening in whole:
            rows = evening['rows']
            own = [r for r in rows if r['kind']=='own']
            self.assertTrue(own,evening['seed'])                                    # she did speak by herself
            broke = next(r['at'] for r in rows if r['kind']=='broke in')
            cut = [r for r in rows if r['kind'] in ('own','answer') and r['start']<broke<=r['at']]
            if cut:                                                                 # she may just have finished
                stopped += 1
                self.assertFalse(cut[-1]['whole'],evening['seed'])
                self.assertTrue(any(broke<=r['at']<broke+.2 for r in rows if r['kind']=='silent at once'),evening['seed'])       # and was silent at once
            # Every long silence has a reason in the log
            times = sorted([r.get('start',r['at']) for r in rows if r['kind'] in ('own','answer','robin')])
            why = [r['at'] for r in rows if r['kind']=='pace']
            for a,b in zip(times,times[1:]):
                if b-a>45 and b<broke: self.assertTrue(any(a-1<=w<=b for w in why),(evening['seed'],a,b))
        self.assertGreaterEqual(stopped,2)

if __name__=='__main__':
    unittest.main()
