"""Every test file in a process of its own, several at a time, without touching the outside.

    python Tests/run_tests.py                 all of them (about three minutes)
    python Tests/run_tests.py test_memory     only these
Failures that were there in the old installation too are in known_failures.txt; what is new is printed.
"""
import os,re,subprocess,sys,threading,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent; OUT = HERE.parent/'Logs'/'tests'
FIRST = ('test_stream_safety','test_solo_show','test_small_talk','test_simulator')
DIRECT = ('test_hud','test_phone','test_browser','test_results_dom')          # these open a real browser and are started directly
def inside(ids):
    """In the child process: no uploads, no hooks of the keyboard, no sound, nothing to other programs."""
    os.environ.update(OLLAMA_URL='http://127.0.0.1:9',OLLAMA_BASE_URL='http://127.0.0.1:9',TELEGRAM_BOT_TOKEN='',TELEGRAM_TOKEN='',PORT='8799',OBS_HOST='127.0.0.1',OBS_PORT='9',GITHUB_TOKEN='',PYTHONDONTWRITEBYTECODE='1')
    sys.dont_write_bytecode = True; os.chdir(HERE); sys.path[:0] = [str(HERE),str(HERE.parent/'Source'/'python')]
    start = threading.Thread.start
    def quiet(self):
        mod = getattr(getattr(self,'_target',None),'__module__','') or ''
        return None if mod in tuple('jarvis_plugin_'+n for n in ('github_sync','text_polisher','maya_vtuber')) else start(self)
    threading.Thread.start = quiet
    import winsound; winsound.Beep = winsound.PlaySound = winsound.MessageBeep = lambda *a,**k:None
    import unittest; unittest.main(module=None,argv=['one','conftest',*ids],verbosity=2)
def one(name):
    log = OUT/f'{name}.log'
    with open(log,'w',encoding='utf-8') as f:
        try: subprocess.run([sys.executable,'-B',__file__,'--inside',name],stdout=f,stderr=subprocess.STDOUT,timeout=420,env=dict(os.environ,PYTHONIOENCODING='utf-8'))
        except subprocess.TimeoutExpired: f.write('\nTIME IS UP\n')
    text = log.read_text('utf-8','replace'); ran = re.search(r'^Ran (\d+) test',text,re.M)
    return name,int(ran[1]) if ran else 0,sorted(set(re.findall(r'^((?:ERROR|FAIL): .+)$',text,re.M))) or ([] if ran else [f'ERROR: {name} did not run'] if 'SkipTest' not in text and 'skipped' not in text else [])
if __name__=='__main__':
    if sys.argv[1:2]==['--inside']: inside(sys.argv[2:]); sys.exit()
    OUT.mkdir(parents=True,exist_ok=True); began = time.time()
    names = sys.argv[1:] or [*FIRST,*sorted(p.stem for p in HERE.glob('test_*.py') if p.stem not in FIRST)]
    with ThreadPoolExecutor(8) as pool: done = list(pool.map(one,names))
    known = set((HERE/'known_failures.txt').read_text('utf-8').splitlines()) if (HERE/'known_failures.txt').exists() else set()
    bad = [b for _,_,bs in done for b in bs]; new = [b for b in bad if b not in known]
    print(f'{len(done)} files, {sum(n for _,n,_ in done)} tests, {time.time()-began:.0f} s. Failures: {len(bad)}, of them new: {len(new)}'); print('\n'.join(new))
