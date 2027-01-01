"""The practice show itself: is it really shut in, and does it end? Each one in a process of its own, because the guard can not be taken off again. python -m unittest test_simulator"""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
HERE = Path(__file__).resolve().parent/'simulator'
APP = HERE.parent.parent

class Simulator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(cls.box.cleanup)
    def sub(self,code,timeout=110):
        r = subprocess.run([sys.executable,'-B','-c','import sys;sys.path.insert(0,%r);sys.stdout.reconfigure(encoding="utf-8")\nimport run as r,sandbox\n'%str(HERE)+code],capture_output=True,text=True,encoding='utf-8',timeout=timeout,cwd=self.box.name,env=dict(os.environ,MAYA_PRACTICE=self.box.name))
        self.assertEqual(r.returncode,0,r.stderr[-1500:])
        return r.stdout
    def test_shut_in(self):
        out = self.sub('''
import socket,subprocess,os,sqlite3
from pathlib import Path
sandbox.HERE = Path('.').resolve()
sandbox.arm()
def t(name,f):
    try: f(); print(name,'OPEN')
    except Exception as e: print(name,type(e).__name__)
s = lambda a:socket.create_connection(a,timeout=1)
t('twitch',lambda:s(('irc.chat.twitch.tv',6697)))
for p in (4455,8001,8766,8188): t('port%d'%p,lambda p=p:s(('127.0.0.1',p)))
t('ip',lambda:socket.socket().connect(('1.1.1.1',443)))
t('program',lambda:subprocess.run(['cmd','/c','ver']))
t('system',lambda:os.system('ver'))
t('keys',lambda:__import__('pyautogui'))
t('sound',lambda:__import__('sounddevice'))
t('beep',lambda:__import__('winsound'))
t('write',lambda:open(r'C:/Users/Public/x.txt','w'))
app = APP_HERE
t('training',lambda:open(app+'/Data/state/maya_training_data.jsonl'))
t('soul',lambda:open(app+'/Data/state/maya_soul.json'))
t('env',lambda:open(app+'/Config/.env'))
t('said',lambda:open(app+'/Data/said.json'))
t('base',lambda:sqlite3.connect(app+'/Data/assistant.sqlite3'))
'''.replace('APP_HERE',repr(str(APP))))
        self.assertNotIn('OPEN',out)
        self.assertEqual(len(out.split('\n'))-1,17,out)
        self.assertGreaterEqual(out.count('Blocked'),16,out)
    def test_the_same_seed_gives_the_same_chat(self):
        code = "text,log,info = r.main(['--minutes','8','--seed','%s','--out','s']);print('LOG',[(x['kind'],x.get('user'),x['at']) for x in log if x['kind']=='chat'])"
        a,b,c = (self.sub(code%n).split('LOG')[1] for n in (5,5,6))
        a,b,c = (eval(x) for x in (a,b,c))
        self.assertEqual([x[:2] for x in a],[x[:2] for x in b])
        self.assertLess(max(abs(x[2]-y[2]) for x,y in zip(a,b)),4)       # the time that this PC works counts as it is, so not to the tenth of a second
        self.assertNotEqual(a,c)
    def test_two_hours_in_both_engines(self):
        for engine in ('3','classic'):
            began = time.perf_counter()
            out = self.sub("text,log,info = r.main(['--minutes','120','--viewers','30','--engine','%s','--out','long']);print('LOG',len(log),max(x['at'] for x in log),sandbox.blocked)"%engine).split('LOG')[1].split(None,2)
            self.assertGreater(int(out[0]),300,engine)
            self.assertGreater(float(out[1]),7100,engine)
            self.assertEqual(out[2].strip(),'[]',engine)
            self.assertLess(time.perf_counter()-began,100)
    def test_talks_with_robin(self):
        """The talks go through the same door as the page. With a pretend brain only the program is looked at."""
        r = subprocess.run([sys.executable,'-B',str(HERE/'talks.py'),'--brain','pretend','--only','sister,lamp','--out','pretend'],capture_output=True,text=True,encoding='utf-8',env={**os.environ,'MAYA_PRACTICE':self.box.name,'PYTHONIOENCODING':'utf-8'},timeout=110)
        self.assertEqual(r.returncode,0,r.stderr[-1500:])
        self.assertIn('== lamp, private',r.stdout)
        self.assertNotIn('NO ANSWER',r.stdout)
        self.assertRegex(r.stdout,r'(?s)what did i say about the lamp\n  MAYA  [^\n]*ugly')        # out of the record, because the brain says nonsense

if __name__=='__main__':
    unittest.main()
