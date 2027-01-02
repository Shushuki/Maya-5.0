"""My Creations: the websites, games and memes that Maya made, with every version. In Data/playground/creations, only on this PC. Nothing in here is ever run by Maya.

Each creation is a folder: card.json and v1, v2, ... with index.html or picture.png. A version is never changed afterwards, so what Robin allowed for the stream stays what he saw.
"""
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import time
import zipfile
from pathlib import Path
import places

HOME = places.DATA/'playground'
KINDS = ('website','game','quiz','meme','graphic')
MOST,VERSIONS = 400,30
SIZE = 600_000                   # bytes of one page. Her own pages are 5 to 40 thousand
FILE = dict(website='index.html',game='index.html',quiz='index.html',meme='picture.png',graphic='picture.png')

def read(path,usual):
    try:
        got = json.loads(path.read_text('utf-8'))
        return got if isinstance(got,type(usual)) else usual
    except (OSError,ValueError):
        return usual
def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    part = path.with_name(path.name+'.part')
    part.write_text(json.dumps(data,ensure_ascii=False,indent=1),'utf-8')
    os.replace(part,path)
def words(text,n):
    return ' '.join(str(text or '').split())[:n]

def box():
    return HOME/'creations'
def place(id):
    """The folder of this creation. Only names that this file gave itself."""
    if not isinstance(id,str) or not re.fullmatch(r'[a-z0-9]{10}',id):
        raise KeyError('There is no such creation.')
    return box()/id
def card(id):
    got = read(place(id)/'card.json',{})
    if not got:
        raise KeyError('There is no such creation.')
    return got
def rows(search='',kind=''):
    out = []
    if box().is_dir():
        for p in box().iterdir():
            c = read(p/'card.json',{})
            if c and (not kind or c['kind']==kind) and (not search or search.casefold() in (c['title']+' '+c['about']).casefold()):
                out.append(c)
    return sorted(out,key=lambda c:(not c.get('star'),-c['changed']))

def new(kind,title,about='',origin='',asked='',practice=False):
    """An empty creation. origin: Maya, Robin, a viewer or an example."""
    if kind not in KINDS:
        raise ValueError('This kind of creation is not known.')
    old = rows()
    if len(old)>=MOST:
        raise OSError('There are 400 creations. Delete some first.')
    id = secrets.token_hex(5)
    c = dict(id=id,kind=kind,title=words(title,70) or 'Untitled',about=words(about,400),origin=words(origin,60),asked=words(asked,300),practice=bool(practice),made=time.time(),changed=time.time(),star=False,now=0,versions=[],says=[])
    write(place(id)/'card.json',c)
    return c
def save(id,raw,note='',by='',ok=True,errors=()):
    """One more version. Returns its number."""
    c = card(id)
    raw = raw.encode('utf-8') if isinstance(raw,str) else bytes(raw)
    if not raw or len(raw)>(SIZE if FILE[c['kind']].endswith('html') else 12_000_000):
        raise ValueError('This is empty, or too big.')
    n = max((v['n'] for v in c['versions']),default=0)+1
    to = place(id)/f'v{n}'/FILE[c['kind']]
    to.parent.mkdir(parents=True,exist_ok=True)
    to.write_bytes(raw)
    c['versions'].append(dict(n=n,at=time.time(),note=words(note,200),by=words(by,60),sha=hashlib.sha256(raw).hexdigest(),size=len(raw),ok=bool(ok),errors=[words(e,200) for e in errors][:8]))
    c['now'],c['changed'] = n,time.time()
    for v in c['versions'][:-VERSIONS]:
        shutil.rmtree(place(id)/f'v{v["n"]}',ignore_errors=True)
    c['versions'] = c['versions'][-VERSIONS:]
    write(place(id)/'card.json',c)
    return n
def version(c,n):
    got = next((v for v in c['versions'] if v['n']==n),None)
    if not got:
        raise KeyError('This version is not there any more.')
    return got
def content(id,n=None,sure=''):
    """The bytes of a version. sure: the fingerprint that it must have."""
    c = card(id)
    v = version(c,n or c['now'])
    raw = (place(id)/f'v{v["n"]}'/FILE[c['kind']]).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=(sure or v['sha']):
        raise KeyError('The file was changed outside of Maya, so it is not shown.')
    return raw
def picture(id,n,raw=None):
    """The small picture of a version, or None. raw: keep this one."""
    path = place(id)/f'v{int(n)}'/'small.png'
    if raw is not None:
        path.write_bytes(raw)
        return raw
    return path.read_bytes() if path.is_file() else None

def change(id,**what):
    c = card(id)
    if 'title' in what:
        c['title'] = words(what['title'],70) or c['title']
    if 'star' in what:
        c['star'] = bool(what['star'])
    if 'about' in what:
        c['about'] = words(what['about'],400)
    if 'say' in what:
        c['says'] = (c['says']+[dict(at=time.time(),text=words(what['say'],300))])[-20:]
    for k in ('scores','meme','fine','credit','link'):
        if k in what:
            c[k] = what[k]
    write(place(id)/'card.json',c)
    return c
def restore(id,n):
    """An older version becomes the newest. Nothing is lost by it."""
    return save(id,content(id,n),f'Version {n} again','Robin',version(card(id),n)['ok'])
def copy(id):
    old = card(id)
    c = new(old['kind'],old['title']+' (copy)',old['about'],old['origin'],old['asked'])
    n = save(c['id'],content(id),'Copied','Robin',version(old,old['now'])['ok'])
    small = picture(id,old['now'])
    if small:
        picture(c['id'],n,small)
    return card(c['id'])
def delete(id):
    """Into the bin of the playground, where the last twenty stay."""
    c,bin_ = card(id),HOME/'deleted'
    bin_.mkdir(parents=True,exist_ok=True)
    os.replace(place(id),bin_/f'{int(time.time())}-{id}')
    for p in sorted(bin_.iterdir())[:-20]:
        shutil.rmtree(p,ignore_errors=True)
    return c
def file_name(c,end):
    return (re.sub(r'[^\w \-]','',c['title']).strip()[:50] or 'Creation')+' '+time.strftime('%Y-%m-%d %H-%M-%S')+end
def export(id,how='zip'):
    """A file for Robin in Data/output/Playground. Only the newest version, without who asked for it."""
    c = card(id)
    to = places.OUTPUT/'Playground'
    to.mkdir(parents=True,exist_ok=True)
    raw = content(id)
    if how=='image':
        raw = raw if FILE[c['kind']].endswith('png') else picture(id,c['now'])
        if not raw:
            raise KeyError('There is no picture of it yet. Test it once.')
        path = to/file_name(c,'.png')
        path.write_bytes(raw)
        return path
    data = io.BytesIO()
    with zipfile.ZipFile(data,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr(FILE[c['kind']],raw)
        z.writestr('about.txt',f'{c["title"]}\n{c["about"]}\nMade by Maya, an AI.\n')
    path = to/file_name(c,'.zip')
    path.write_bytes(data.getvalue())
    return path
