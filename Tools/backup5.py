"""A checked copy of 4.0 and 3.1 before 5.0 begins: hashes first, then the archive, then every file in the archive is hashed again. Contents are never printed."""
import hashlib,json,sys,tarfile,time
from pathlib import Path
M=Path('C:/Users/robin/Documents/Maya'); out=M/'Backups'/'2026-12-30-before-5.0'; out.mkdir(parents=True,exist_ok=True)
SKIP={'.venv','.venv-realtime','__pycache__','node_modules'}
def files(root):
    for p in sorted(root.rglob('*')):
        r=p.relative_to(root)
        if not SKIP&set(r.parts) and p.is_file() and p.name!='Maya-4.0.rar': yield p,r.as_posix()
def sha(f):
    h=hashlib.sha256()
    while b:=f.read(1<<20): h.update(b)
    return h.hexdigest()
for name in ('Maya-4.0','Maya-3.1'):
    root=M/name; book={}
    for p,r in files(root):
        with p.open('rb') as f: book[r]=sha(f)
    (out/f'{name}.sha256.json').write_text(json.dumps(book,indent=0),'utf-8')
    with tarfile.open(out/f'{name}.tar','w') as t:
        for p,r in files(root): t.add(p,r,recursive=False)
    bad=[]; seen=0
    with tarfile.open(out/f'{name}.tar') as t:
        for m in t:
            seen+=1
            if sha(t.extractfile(m))!=book.get(m.name): bad.append(m.name)
    print(name,len(book),'files, in the archive',seen,'different',len(bad),bad[:5],round((out/f'{name}.tar').stat().st_size/1e6),'MB')
