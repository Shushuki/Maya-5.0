"""Offline preflight and reversible code-only update from d1d3b72."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import secrets
import socket
import subprocess
import sys
import tempfile
import urllib.request

SOURCE=Path(__file__).resolve().parents[2]
FILES=json.loads(Path(__file__).with_name('update.json').read_text('utf8'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def safe(root,name):
    path=root/name
    if path.resolve()!=path or not path.is_relative_to(root) or path.is_symlink():
        raise ValueError('Unexpected linked path')
    return path


def check(root,index):
    for name,hashes in FILES.items():
        if not name.startswith(('Source/python/','Source/avatar/','Source/plugins/','Brain/')) or '..' in name or Path(name).suffix not in ('.py','.js','.mjs','.cjs','.html'):
            raise ValueError('Invalid manifest')
        if digest(safe(root,name))!=hashes[index]:
            raise ValueError('Version mismatch or local modification · '+name)


def replace(src,dst,expected,*,remove=False):
    if digest(dst)!=expected:
        raise ValueError('File changed during operation')
    if remove:
        if src.exists():
            raise ValueError('Unexpected source file')
        dst.unlink()
        return
    dst.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile(dir=dst.parent,delete=False) as f:
        tmp=Path(f.name)
    try:
        shutil.copy2(src,tmp)
        tmp.replace(dst)
    finally:
        tmp.unlink(missing_ok=True)


def change(root,restore=False):
    if root==SOURCE:
        raise ValueError('Use a separate review checkout')
    backup=safe(root,'Backups/avatar-d1d3b72')
    with socket.socket() as lock:
        lock.bind(('127.0.0.1',8766))
        check(root,int(restore))
        if restore:
            check(backup,0)
        else:
            check(SOURCE,1)
            if shutil.disk_usage(root).free<3*sum((SOURCE/f).stat().st_size for f in FILES):
                raise OSError('Insufficient space')
            backup.mkdir(parents=True,exist_ok=False)
            for name,(old,_) in FILES.items():
                if old:
                    replace(root/name,backup/name,None)
            check(backup,0)
        origin,target=(SOURCE,backup) if restore else (backup,SOURCE)
        done=[]
        try:
            for name,hashes in FILES.items():
                replace(target/name,root/name,hashes[int(restore)],remove=hashes[int(not restore)] is None)
                done.append(name)
            check(root,int(not restore))
        except BaseException:
            for name in reversed(done):
                replace(origin/name,root/name,FILES[name][int(not restore)],remove=FILES[name][int(restore)] is None)
            raise
        if restore:
            backup.rename(backup.with_name('restored-'+secrets.token_hex(6)))


def preflight(root):
    print('Python 3.11+',sys.version_info>=(3,11),'Free GiB',round(shutil.disk_usage(root).free/2**30,2))
    for package in ('aiohttp','psutil','numpy','tkinter'):
        print(package,bool(importlib.util.find_spec(package)))
    for port in (8766,21326,11434):
        with socket.socket() as sock:
            sock.settimeout(.5)
            print(port,'in use' if not sock.connect_ex(('127.0.0.1',port)) else 'no listener')
    class LocalOnly(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args):
            return None
    try:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),LocalOnly())
        with opener.open('http://127.0.0.1:11434/api/tags',timeout=3) as r:
            print('Ollama installed models',len(json.load(r)['models']))
    except (OSError,ValueError,KeyError):
        print('Ollama unavailable at default port')
    live=root/'Data/avatar/openllm'
    try:
        sys.path.insert(0,str(SOURCE/'Source/python'))
        import avatar_import as wizard
        info=wizard.inspect_model(live/'model/model.model3.json')
        print('Missing model files',len(info['missing']))
        sdk=wizard.setup.LOCK
        print('Pinned runtime present',all((live/'sdk'/Path(n).with_suffix('.mjs')).is_file() for n in sdk['files'])
              and (live/'runtime/live2dcubismcore.min.js').is_file()
              and (live/'revision.txt').read_text('ascii')==sdk['commit'])
    except Exception:
        print('No readable WebSDK export')
    for index,label in enumerate(('Baseline','Updated')):
        try:
            check(root,index)
            print(label,'matches')
        except ValueError as exc:
            print(label,exc)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['check','apply','verify','restore','diagnose'],default='check',nargs='?')
    parser.add_argument('target',type=Path,nargs='?',default=SOURCE)
    args=parser.parse_args()
    root=args.target.resolve(strict=True)
    if args.action=='check':
        preflight(root)
    elif args.action=='verify':
        check(root,1)
    elif args.action=='diagnose':
        subprocess.run([sys.executable,'-I',str(SOURCE/'Source/python/perf_simulator.py'),'60','12288'],check=True)
    else:
        if input('Maya closed, default port 8766, separate verified checkout? Type YES to continue: ')!='YES':
            sys.exit('Cancelled')
        change(root,args.action=='restore')
    print('Done')
