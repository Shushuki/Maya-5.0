"""Brings the smaller copy of her funniest brain to this PC, so that it fits on the graphics card together with Lumi Spark. "Get The Small Funny Brain.bat" runs this.

It is qwen3:14b with smaller numbers inside (Q3_K_M, 7.3 instead of 9 GB), from unsloth on Hugging Face, licence Apache 2.0. The way of talking to it is copied from the qwen3:14b that is here already.
Ollama does the download. Nothing else is changed: Robin switches to it by saying so.
"""
import json
import re
import sys
import urllib.error
import urllib.request
from config import URL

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
        old = -1
        for row in call('/api/pull',dict(model=SOURCE,stream=True)):
            if row.get('total',0)>1e8 and (now := int(100*row.get('completed',0)/row['total']))!=old:
                old = now
                print(f'\r   {now} %   ',end='',flush=True)
        print('\r   Downloaded.   ')
        body = dict(model=NAME,stream=True,**{'from':SOURCE})
        if LIKE in names:
            shown = next(call('/api/show',dict(model=LIKE)))
            body.update(template=shown['template'],parameters=settings(shown.get('parameters')))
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
