"""Makes an update for the folder Updates, from two states of the repository. For Claude, ChatGPT or Codex, see LIVE-UPDATE-GUIDE.md.

python Source/setup/make_update.py ID OUT FROM TO --title "..." --why "..." [--by Claude] [--restart]
FROM is the commit that is installed on the PC, TO the one with the change. It writes OUT/ID/files/... and, last of all, OUT/ID/update.json.
"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'python'))

def git(*a,ok=True):
    got = subprocess.run(['git',*a],capture_output=True)
    if ok and got.returncode:
        sys.exit(got.stderr.decode('utf-8','replace'))
    return got.stdout if not got.returncode else None
def make(id,out,old,new,title,why='',by='Claude',restart=False):
    import live_update
    files,base,left = {},{},[]
    place = Path(out)/id
    for rel in git('-c','core.quotepath=off','diff','--name-only','--no-renames',old,new).decode('utf-8').splitlines():
        raw = git('show',f'{new}:{rel}',ok=False)
        if raw is None or not live_update.rel_ok(rel):
            left.append(rel)                # taken away, or a kind of file that an update may not bring
            continue
        before = git('show',f'{old}:{rel}',ok=False)
        to = place/'files'/rel
        to.parent.mkdir(parents=True,exist_ok=True)
        to.write_bytes(raw)
        files[rel],base[rel] = hashlib.sha256(raw).hexdigest(),hashlib.sha256(before).hexdigest() if before is not None else None
    if not files:
        sys.exit('There is no file in this update.')
    card = dict(title=title,why=why,by=by,commit=git('rev-parse',new).decode().strip(),restart=restart,files=files,base=base)
    (place/'update.json').write_text(json.dumps(card,ensure_ascii=False,indent=1),'utf-8')
    return files,left

if __name__=='__main__':
    p = argparse.ArgumentParser()
    for name in ('id','out','old','new'):
        p.add_argument(name)
    p.add_argument('--title',required=True)
    p.add_argument('--why',default='')
    p.add_argument('--by',default='Claude')
    p.add_argument('--restart',action='store_true')
    a = p.parse_args()
    files,left = make(a.id,a.out,a.old,a.new,a.title,a.why,a.by,a.restart)
    print(f'{len(files)} files in {Path(a.out)/a.id}')
    for rel in left:
        print('not in it:',rel)
