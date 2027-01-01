"""The list of the old installation: every program file with its SHA-256. "save" writes it once, "check" compares.
Private files (.env, *.dpapi, learned_data, databases, logs) are listed with size and time only and are never opened."""
import hashlib,json,os,re,sys,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
OLD = Path(r'C:\Users\robin\Documents\Jarvis\Jarvis-2.1-Results\jarvis'); W = Path(r'C:\Users\robin\Documents\Jarvis\maya-3-work')
LIST = Path(__file__).resolve().parents[1]/'Documentation'/'old-installation-hashes.json'
SKIP = {'node_modules','.venv','.venv-realtime','__pycache__','.gev-cache','.gev-logs','.git'}
PRIVATE = re.compile(r'(^|/)\.env(?!\.example$)|\.dpapi$|learned_data/|\.sqlite3|\.log$|token|secret|credential|seizure(?!_tracker\.py|\.js|\.css)',re.I)
def files(top):
    for d,ds,fs in os.walk(top):
        ds[:] = [x for x in ds if x not in SKIP and not (top==W and x in ('restart','sim','undotest'))]
        for f in fs: yield Path(d)/f
def one(x):
    top,f = x; r = f.relative_to(top).as_posix(); s = f.stat()
    if PRIVATE.search(r) or s.st_size>300_000_000: return r,['',s.st_size,int(s.st_mtime)]
    h = hashlib.sha256()
    with open(f,'rb') as g:
        while b:=g.read(1<<20): h.update(b)
    return r,[h.hexdigest(),s.st_size,int(s.st_mtime)]
def scan(top):
    with ThreadPoolExecutor(8) as p: return dict(p.map(one,((top,f) for f in files(top))))
if __name__=='__main__':
    now = {'old':scan(OLD),'old_git_head':(OLD/'.git/refs/heads/main').read_text().strip() if (OLD/'.git/refs/heads/main').exists() else ''}
    if sys.argv[1]=='save':
        if LIST.exists(): sys.exit('There is a list already. It stays.')
        now['at'] = time.strftime('%Y-%m-%d %H:%M:%S'); LIST.write_text(json.dumps(now,indent=0),'utf-8'); print('saved',len(now['old']),'files',round(sum(v[1] for v in now['old'].values())/1e9,2),'GB')
    else:
        was = json.loads(LIST.read_text('utf-8')); a,b = was['old'],now['old']
        print('changed',[k for k in a if k in b and a[k][0]!=b[k][0]],'\nmissing',[k for k in a if k not in b],'\nnew',[k for k in b if k not in a],'\nprivate or big files with another size or time:',sum(1 for k in a if k in b and not a[k][0] and a[k]!=b[k]),'\nhead same',was['old_git_head']==now['old_git_head'])
