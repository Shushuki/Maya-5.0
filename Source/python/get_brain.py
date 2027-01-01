"""Brings the smaller copy of her funniest brain to this PC, so that it fits on the graphics card together with Lumi Spark. "Get The Small Funny Brain.bat" runs this.

It is qwen3:14b with smaller numbers inside (Q3_K_M, 7.3 instead of 9 GB), from unsloth on Hugging Face, licence Apache 2.0. The way of talking to it is copied from the qwen3:14b that is here already.
Ollama does the download. Nothing else is changed: Robin switches to it by saying so.
"""
import hashlib
import http.client
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from config import DATA,URL

FILE = 'https://huggingface.co/unsloth/Qwen3-14B-GGUF/resolve/main/Qwen3-14B-Q3_K_M.gguf'
SOURCE = 'hf.co/unsloth/Qwen3-14B-GGUF:Q3_K_M'
LIKE = 'qwen3:14b'
NAME = 'maya-brain:14b'

def call(path,body=None,limit=600):
    """The answers of Ollama, one dict after the other."""
    ask = urllib.request.Request(URL.rstrip('/')+path,json.dumps(body).encode() if body is not None else None,{'Content-Type':'application/json'})
    with urllib.request.urlopen(ask,timeout=limit) as r:
        for line in r:
            if line.strip():
                row = json.loads(line)
                if row.get('error'):
                    raise RuntimeError(str(row['error'])[:200])
                yield row
def here(digest):
    """Does Ollama have this file already?"""
    try:
        with urllib.request.urlopen(urllib.request.Request(f'{URL.rstrip("/")}/api/blobs/{digest}',method='HEAD'),timeout=30) as r:
            return r.status==200
    except urllib.error.HTTPError:
        return False

def percent(now,total,old=[-1]):
    if total>1e8 and (new := int(100*now/total))!=old[0]:
        old[0] = new
        print(f'\r   {new} %   ',end='',flush=True)

def pull():
    """Ollama fetches the big file. On 1 January 2027 it then failed on a small file beside it ("no Location header in response"), but the big one is all that is needed."""
    digest,wrong = '',None
    try:
        for row in call('/api/pull',dict(model=SOURCE,stream=True)):
            if row.get('total',0)>1e8:
                digest = row.get('digest') or digest
                percent(row.get('completed',0),row['total'])
    except (OSError,RuntimeError) as exc:
        wrong = exc
    if digest and here(digest):
        return digest
    print(f'\r   Ollama could not fetch it ({wrong or "file not found"}). I get it directly now.')
    return direct()

def direct():
    """Without Ollama: the file comes to Data/workspace, goes on where it stopped, and is then given to Ollama."""
    part = DATA/'workspace'/'small-brain.part'
    part.parent.mkdir(parents=True,exist_ok=True)
    had = part.stat().st_size if part.exists() else 0
    try:
        r = urllib.request.urlopen(urllib.request.Request(FILE,headers={'Range':f'bytes={had}-','User-Agent':'Maya'}),timeout=60)
    except urllib.error.HTTPError as exc:
        if exc.code!=416:                                  # 416: nothing is missing any more
            raise
    else:
        with r,open(part,'ab' if r.status==206 else 'wb') as out:
            had = had if r.status==206 else 0
            total = had+int(r.headers.get('Content-Length') or 0)
            while piece := r.read(1<<20):
                out.write(piece)
                had += len(piece)
                percent(had,total)
        if had<total:
            raise RuntimeError('the internet connection stopped. Start this again, it goes on from there')
    print('\r   Downloaded. Giving it to Ollama, this takes a minute.')
    with open(part,'rb') as f:
        digest = 'sha256:'+hashlib.file_digest(f,'sha256').hexdigest()
    if not here(digest):
        to = urllib.parse.urlsplit(URL)
        link = http.client.HTTPConnection(to.hostname,to.port or 11434,timeout=900)
        with open(part,'rb') as f:
            link.request('POST',f'/api/blobs/{digest}',body=f,headers={'Content-Length':str(part.stat().st_size)})
            got = link.getresponse()
            if got.status not in (200,201):
                raise RuntimeError(f'Ollama did not take the file: {got.status}')
    part.unlink(missing_ok=True)                           # only this copy. Ollama has its own now
    return digest

def settings(text):
    """What "ollama show" writes as lines, as a dict. stop may come more than once."""
    out = {}
    for key,value in re.findall(r'^(\w+)\s+(.+?)\s*$',text or '',re.M):
        value = value.strip('"')
        if key=='stop':
            out.setdefault('stop',[]).append(value)
        else:
            try:
                out[key] = json.loads(value)
            except ValueError:
                out[key] = value
    return out

def main():
    print('The small copy of her funny brain\n\nIt is 7.3 GB, so this takes a while. You can close this window and start again later: it goes on from there.\n')
    try:
        names = [m['name'] for m in next(call('/api/tags',limit=10))['models']]
    except (OSError,ValueError,KeyError,StopIteration):
        return print('Ollama does not answer. Start the Ollama app and try again.')
    try:
        digest = pull()
        print('\r   Downloaded. Making her brain from it.   ')
        body = dict(model=NAME,stream=True,files={'Qwen3-14B-Q3_K_M.gguf':digest})
        if LIKE in names:
            shown = next(call('/api/show',dict(model=LIKE)))
            body.update(template=shown['template'],parameters=settings(shown.get('parameters')))
            body.update({key.lower():value for key,value in re.findall(r'^(RENDERER|PARSER) +(\S+)',shown.get('modelfile') or '',re.M)})
        for _ in call('/api/create',body):
            pass
        said = next(call('/api/chat',dict(model=NAME,stream=False,think=False,messages=[dict(role='user',content='Say hello in five words. Answer as JSON.')],
            format=dict(type='object',properties=dict(line=dict(type='string')),required=['line']),options=dict(num_predict=60)),180))['message']['content']
        line = json.loads(said)['line']
    except (OSError,RuntimeError,ValueError,KeyError,StopIteration) as exc:
        return print('\nThat did not work:',str(exc)[:200] or type(exc).__name__,'\nNothing of Maya was changed. Send Claude a picture of this.')
    finally:
        try:
            list(call('/api/generate',dict(model=NAME,keep_alive=0),30))
        except Exception:
            pass
    print(f'   It answers: {line}\n\nReady. Start Maya and say: Switch brain to {NAME} and make it my default')

if __name__=='__main__':
    try:
        main()
    except KeyboardInterrupt:
        sys.exit('\nStopped. Start it again, and it goes on from there.')
