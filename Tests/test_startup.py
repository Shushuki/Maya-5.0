"""Before she starts. Nothing is started, stopped or shown in here."""
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import places,startup

class Start(unittest.TestCase):
    def run_check(self,**k):
        out = io.StringIO()
        with redirect_stdout(out): ok = startup.check('http://127.0.0.1:9',**k)
        return ok,out.getvalue()
    def setUp(self):
        self.shown,self.closed = [],[]
        for p in (patch.object(startup,'tell',lambda t,window=True:(print(t),self.shown.append((t,window)))),patch.object(startup,'ears',lambda:None),patch.object(startup,'ollama',lambda *a:True),patch.object(startup,'missing',lambda:[]),
                  patch.object(startup,'close',lambda f:self.closed.append(f))): p.start(); self.addCleanup(p.stop)
    def test_all_well(self):
        with patch.object(startup,'others',lambda:[]): self.assertEqual(self.run_check(),(True,''))
    def test_another_one_runs(self):
        other = [(object(),'the old Maya')]
        with patch.object(startup,'others',lambda:other):
            ok,text = self.run_check(asks=False)
            self.assertFalse(ok); self.assertIn('The old Maya is running',text); self.assertEqual(self.closed,[])
            with patch.object(startup,'ask',lambda names:False): self.assertFalse(self.run_check()[0]); self.assertEqual(self.closed,[])
        left = [other,[]]
        with patch.object(startup,'others',lambda:left.pop(0)),patch.object(startup,'ask',lambda names:True):
            self.assertTrue(self.run_check()[0]); self.assertEqual(self.closed,[other])
    def test_missing_things(self):
        with patch.object(startup,'missing',lambda:['Her voice is missing: x.']):
            ok,text = self.run_check(); self.assertFalse(ok); self.assertIn('voice is missing',text)
    def test_whose_process(self):
        import psutil
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        def make(name,plugin=True):
            b = Path(d.name)/name; (b/'python').mkdir(parents=True); (b/'plugins').mkdir()
            if plugin: (b/'plugins/maya_vtuber.py').write_text('')
            return b
        rows = [(1,make('jarvis'),'python\\main.py'),(2,make('Maya-4.0/Source'),str(Path(d.name)/'Maya-4.0/Source/python/main.py')),(3,make('ComfyUI',False),'python/main.py'),(4,make('other'),'server.py')]
        class P:
            def __init__(self,pid=99,cwd=None,script=''): self.pid,self.c,self.info = pid,cwd,dict(cmdline=['python.exe','-B',script],name='python.exe')
            def cwd(self): return str(self.c)
            def ppid(self): return 0
            def parents(self): return []
        with patch.object(psutil,'Process',P),patch.object(psutil,'process_iter',lambda *a:[P(*r) for r in rows]):
            self.assertEqual([(p.pid,n) for p,n in startup.others()],[(1,'the old Maya'),(2,'Maya 4.0')])
    def test_a_fault_is_told_plainly(self):
        with redirect_stdout(io.StringIO()): startup.broken(OSError(10048,'x'))
        self.assertIn('Another program already uses',self.shown[-1][0]); self.assertTrue((places.LOGS/'last-crash.txt').is_file())

if __name__=='__main__':
    unittest.main()
