"""Puts checked work from the GitHub project into the real Maya 5.0. Runs on Robin's PC only, by hand. Maya has to be closed.

    python update.py            take the newest work (branch grok/ready, or main)
    python update.py --undo     put back what was there before the last update
    python update.py --look     only say what would change

The helper that wrote the work never sees the real folder. This program merges only the changed lines, keeps a copy, runs the tests, and puts
everything back when something is wrong. config.json (only on the PC) has: maya, work, python, names {placeholder: real word}, closed [files never touched], port.
"""
import json
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path,PurePosixPath
HERE = Path(__file__).resolve().parent
OPEN = ('Brain/','Source/python/','Source/plugins/','Source/interface-src/','Tests/','OBS/')         # nothing outside these is ever written
KINDS = {'.py','.json','.jsonl','.js','.mjs','.css','.html','.md','.txt'}
NEVER = re.compile(r'(^|/)\.|\.env|dpapi|secret|token|seizure|credential|places\.json|Maya 5\.0\.json',re.I)
# New lines with these are for a person to read first. Tests may have them.
STOP = [('starts or ends a stream',r'''["'](?:Start|Stop|Toggle)Stream["']|start_stream\('''),('the private log',r'seizure|private_plugin'),('keys or accounts',r'''\.env\b|dpapi|CryptUnprotect|oauth:|client_secret'''),
        ('runs text as a program',r'\b(?:eval|exec|__import__)\(|shell\s*=\s*True|powershell|cmd\.exe'),('deletes folders',r'rmtree|os\.removedirs|\bformat [a-z]:'),
        ('starts a program or loads one',r'subprocess|os\.system|os\.startfile|urlretrieve|pip install'),('changes this updater',r'pc-update'),('the whole desktop',r'monitor_capture|display_capture')]
class Stop(Exception): pass

def run(*a,cwd=None,ok=True,limit=600):
    r = subprocess.run([str(x) for x in a],cwd=cwd,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=limit)
    if ok and r.returncode:
        raise Stop(f'{Path(str(a[0])).name} {a[1] if len(a)>1 else ""} did not work: {(r.stderr or r.stdout).strip()[-300:]}')
    return r
def files(root):
    out = {}
    for p in root.rglob('*'):
        name = p.relative_to(root).as_posix()
        if p.is_file() and not p.is_symlink() and name.startswith(OPEN) and '__pycache__' not in name:
            out[name] = p.read_bytes().replace(b'\r\n',b'\n')
    return out
def real(data,names):
    for a,b in names.items():
        data = re.sub(rb'(?<![A-Za-z])'+re.escape(a.encode())+rb'(?![a-z])',lambda m:b.encode(),data)
    return data
def busy(port):
    with socket.socket() as s:
        s.settimeout(.5)
        return s.connect_ex(('127.0.0.1',port))==0

def plan(maya,old,new,cfg):
    """{name: bytes to write}. Raises Stop when a person has to look."""
    out,trouble = {},[]
    for name in sorted(set(old)|set(new)):
        a,b = old.get(name),new.get(name)
        if a==b:
            continue
        path = PurePosixPath(name)
        if '..' in path.parts or NEVER.search(name) or name in cfg.get('closed',[]):
            trouble.append(f'{name}: this file is closed for updates'); continue
        if b is None:
            trouble.append(f'{name}: was deleted in the new work, and the updater deletes nothing'); continue
        if path.suffix not in KINDS:
            trouble.append(f'{name}: this kind of file is not allowed'); continue
        there = maya/name
        if there.is_symlink() or not there.resolve().is_relative_to(maya.resolve()):
            trouble.append(f'{name}: leads out of the folder'); continue
        if not name.startswith('Tests/') and path.suffix in ('.py','.js','.mjs','.html','.json'):
            before = set((a or b'').decode('utf-8','replace').splitlines())
            for n,line in enumerate(b.decode('utf-8','replace').splitlines(),1):
                if line not in before:
                    trouble += [f'{name} line {n}: {why}' for why,pat in STOP if re.search(pat,line,re.I)]
        a,b = real(a,cfg['names']) if a is not None else None,real(b,cfg['names'])
        mine = there.read_bytes() if there.exists() else None
        crlf = mine is not None and b'\r\n' in mine
        flat = mine.replace(b'\r\n',b'\n') if mine is not None else None
        if flat is None or a is not None and flat==a:
            done = b
        elif flat==b:
            continue
        elif a is None:
            trouble.append(f'{name}: is new in the project, but another file with this name is there already'); continue
        else:
            with tempfile.TemporaryDirectory() as t:
                three = [Path(t)/x for x in ('mine','old','new')]
                for p,d in zip(three,(flat,a,b)): p.write_bytes(d)
                r = subprocess.run(['git','merge-file','-p',*map(str,three)],capture_output=True)
            if r.returncode:
                trouble.append(f'{name}: {r.returncode if 0<r.returncode<128 else "?"} place(s) were also changed on the PC'); continue
            done = r.stdout
        out[name] = done.replace(b'\n',b'\r\n') if crlf else done
    if trouble:
        raise Stop('Nothing was changed. Somebody has to look at this first:\n  '+'\n  '.join(trouble[:40]))
    return out

def tests(maya,python,names):
    """The tests that fail, as a set."""
    bad = set()
    for name in names:
        if not (maya/'Tests'/f'{name}.py').exists():
            continue
        try:
            r = run(python,'-c','import conftest,unittest,sys;unittest.main(module=None,argv=["x",sys.argv[1]])',name,cwd=maya/'Tests',ok=False,limit=420)
        except subprocess.TimeoutExpired:
            bad.add(name+': took too long'); continue
        found = {f'{name}: {m}' for m in re.findall(r'^(?:FAIL|ERROR): (.+)$',r.stderr,re.M)}
        bad |= found or ({name+': did not run'} if r.returncode else set())
    return bad
def keep(maya,names):
    box = HERE/'before'/f'{time.strftime("%Y%m%d-%H%M%S")}-{time.time_ns()%10**6:06}'; (box/'files').mkdir(parents=True)
    was = [n for n in names if (maya/n).exists()]
    for n in was:
        (box/'files'/n).parent.mkdir(parents=True,exist_ok=True); shutil.copy2(maya/n,box/'files'/n)
    (box/'list.json').write_text(json.dumps(dict(all=list(names),was=was)),'utf-8')
    return box
def back(maya,box):
    d = json.loads((box/'list.json').read_text('utf-8'))
    for n in d['all']:
        if n in d['was']: shutil.copy2(box/'files'/n,maya/n)
        else: (maya/n).unlink(missing_ok=True)

def main(argv):
    cfg = json.loads((HERE/'config.json').read_text('utf-8')); maya,work,python = Path(cfg['maya']),Path(cfg['work']),cfg['python']
    if '--look' not in argv and busy(cfg.get('port',8766)):
        raise Stop('Maya is still running. Close her black window first, then start this again.')
    state = HERE/'state.json'; seen = json.loads(state.read_text('utf-8'))
    if '--undo' in argv:
        if not seen.get('undo'):
            raise Stop('There is no update to undo.')
        back(maya,Path(seen['undo'])); build(maya,python); state.write_text(json.dumps(dict(at=seen['was'],undo='')),'utf-8')
        return 'The last update is undone. Maya is as she was before it.'
    run('git','fetch','-q','origin','+refs/heads/*:refs/remotes/origin/*',cwd=work)
    ready = run('git','rev-parse','-q','--verify','origin/grok/ready',cwd=work,ok=False).stdout.strip()
    top = run('git','rev-parse','origin/main',cwd=work).stdout.strip()
    if ready and run('git','merge-base','--is-ancestor',top,ready,cwd=work,ok=False).returncode==0:
        top = ready
    if top==seen['at']:
        return 'There is nothing new.'
    with tempfile.TemporaryDirectory() as t:
        for name,commit in (('old',seen['at']),('new',top)):
            run('git','worktree','add','-q','--detach',Path(t)/name,commit,cwd=work)
        try: old,new = files(Path(t)/'old'/'code'),files(Path(t)/'new'/'code')
        finally:
            for name in ('old','new'): run('git','worktree','remove','--force',Path(t)/name,cwd=work,ok=False)
    todo = plan(maya,old,new,cfg)
    if '--look' in argv or not todo:
        if not todo: state.write_text(json.dumps(dict(seen,at=top)),'utf-8')
        return f'{len(todo)} files would change:\n  '+'\n  '.join(todo) if todo else 'The new work changes nothing in Maya.'
    check = list(dict.fromkeys([*cfg['tests'],*(PurePosixPath(n).stem for n in todo if re.fullmatch(r'Tests/test_\w+\.py',n))]))
    print(f'{len(todo)} files change. First I run the tests as she is now. This takes a few minutes.'); before = tests(maya,python,check)
    box = keep(maya,todo)
    try:
        for n,d in todo.items():
            (maya/n).parent.mkdir(parents=True,exist_ok=True); (maya/n).write_bytes(d)
        for n in todo:
            if n.endswith('.py'): compile((maya/n).read_bytes(),n,'exec')
            if n.endswith('.json'): json.loads((maya/n).read_text('utf-8'))
        build(maya,python)
        print('The files are in. Now the same tests again.'); fresh = tests(maya,python,check)-before
        if fresh: raise Stop('New faults in the tests:\n  '+'\n  '.join(sorted(fresh)[:20]))
    except BaseException as exc:
        back(maya,box); build(maya,python,False)
        raise Stop('I put everything back as it was. '+(str(exc) or type(exc).__name__)) from None
    state.write_text(json.dumps(dict(at=top,was=seen['at'],undo=str(box))),'utf-8')
    return f'DONE. {len(todo)} files are updated and no test got worse. Start Maya 5.0 as usual.\nIf something is wrong with her, close her and start "Undo last update".'
def build(maya,python,ok=True):
    page = maya/'Source'/'interface-src'/'maya4'/'build.py'
    if page.exists(): run(python,page,ok=ok)

if __name__=='__main__':
    try: text,code = main(sys.argv[1:]),0
    except Stop as exc: text,code = 'STOPPED. '+str(exc),1
    print('\n'+text); (HERE/'last-result.txt').write_text(text,'utf-8'); sys.exit(code)
