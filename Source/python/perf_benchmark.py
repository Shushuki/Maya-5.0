"""Private synthetic inference trials. No imports from Maya in the worker."""
import asyncio
import json
import os
from pathlib import Path
import random
import re
import socket
import statistics
import subprocess
import sys
import time
from urllib.parse import urlsplit

import aiohttp
import psutil

CASES = [
    ('Arithmetic',['What is 100 times 6? Answer in digits.'],r'\b600\b'),
    ('Continuity',['I painted my room green.','Nice color.','What color was my room?'],r'\bgreen\b'),
    ('Attribution',['Ana burned garlic. Ben dropped a spoon. Who dropped the spoon?'],r'\bben\b'),
    ('Correction',['I bought pears.','Pears sound good.','Correction, apples. What did I buy?'],r'\bapples?\b'),
    ('Personality',['As a playful, kind host, respond to a nervous newcomer.'],''),
    ('Entertainment',['Start an improvised show about a robot vacuum seeking a raise.'],''),
    ('Humor',['Give a witty friendly comeback to "Your jokes need a software update."'],'')]
selected=set()
pair=None
process=None


def save(file,data):
    file.parent.mkdir(parents=True,exist_ok=True)
    tmp=file.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,indent=2),'utf8')
    tmp.replace(file)


def read(file):
    try:
        data=json.loads(file.read_text('utf8'))
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError):
        return {}


class UnreadableResults(ValueError):
    pass


def trials(file):
    # A missing history is a first run. A damaged history must never become one.
    try:
        results=json.loads(file.read_text('utf8'))
        if not isinstance(results,dict):
            raise ValueError()
        for row in results.values():
            for key in ('first','total','wrong','repetitions','load','unload','ram','vram','sentence','speed'):
                if row[key] is None and key in ('sentence','speed','vram'):
                    continue
                if type(row[key]) not in (int,float) or not 0<=row[key]<1e12:
                    raise ValueError()
            if len(row['rows'])!=len(CASES) or not all(isinstance(r['answer'],str) and isinstance(r['case'],str) for r in row['rows']):
                raise ValueError()
            if not all(type(n) is int and n>=0 for n in row.get('votes',{}).values()):
                raise ValueError()
        return results
    except FileNotFoundError:
        return {}
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as exc:
        raise UnreadableResults('Unreadable benchmark history. Preserve and check Data/brain-test/studio.json.') from exc


def safe_url(url):
    u=urlsplit(url)
    return u.scheme=='http' and u.hostname in ('127.0.0.1','::1','localhost') and not (u.username or u.password or u.query or u.fragment or u.path.strip('/'))


async def request(client,url,path,body=None):
    async with client.request('POST' if body is not None else 'GET',url+'/api/'+path,
                              json=body,allow_redirects=False) as r:
        if r.status!=200:
            raise RuntimeError('Ollama unavailable')
        return await r.json()


async def candidates(client,url):
    if not safe_url(url):
        return []
    tags=await request(client,url,'tags')
    async def check(row):
        name=row['name']
        if re.search(r'embed|whisper|tts|voice|:cloud|-cloud|rerank',name,re.I):
            return
        info=await request(client,url,'show',dict(model=name))
        if 'completion' in info.get('capabilities',[]) and not info.get('remote_host') and not info.get('remote_model'):
            return name
    return list(filter(None,await asyncio.gather(*(check(r) for r in tags['models']))))


def offline():
    for proc in psutil.process_iter(['name']):
        name=(proc.info['name'] or '').lower()
        if name in ('obs64.exe','obs32.exe','obs','streamlabs obs.exe') or 'tiktok' in name:
            return False
    return True


async def run_one(client,url,name,context,guard):
    async def resident():
        return (await request(client,url,'ps'))['models']
    if await resident():
        raise RuntimeError('Close other Ollama sessions and wait for an empty model list.')
    options=dict(num_ctx=context,num_predict=96,temperature=.3)
    body=dict(model=name,options=options,keep_alive='2m',stream=False)
    rows=[]
    guard()
    start=time.monotonic()
    try:
        if not (await request(client,url,'generate',body)).get('done'):
            raise RuntimeError('Load unconfirmed')
        loading=time.monotonic()-start
        memory=[]
        for title,lines,pattern in CASES:
            guard()
            models=await resident()
            if len(models)!=1 or models[0]['name']!=name:
                raise RuntimeError('Unexpected model residency')
            guard()  # Broadcast software may have opened during /api/ps.
            memory.append((models[0].get('size_vram'),psutil.virtual_memory().used))
            messages=[dict(role='assistant' if i%2 else 'user',content=t) for i,t in enumerate(lines)]
            start=time.monotonic()
            first=sentence=None
            answer=''
            done=False
            async with client.post(url+'/api/chat',json=dict(body,messages=messages,stream=True),
                                   allow_redirects=False) as r:
                if r.status!=200:
                    raise RuntimeError('Generation failed')
                async for line in r.content:
                    event=json.loads(line)
                    piece=event.get('message',{}).get('content','')
                    elapsed=time.monotonic()-start
                    if first is None and (piece or event.get('message',{}).get('thinking')):
                        first=elapsed
                    answer+=piece
                    if sentence is None and re.search(r'[.!?](?:\s|$)',answer):
                        sentence=elapsed
                    if event.get('done'):
                        done=True
                        break
            if not done or first is None or not answer.strip():
                raise RuntimeError('Incomplete answer')
            duration=event.get('eval_duration')
            speed=event['eval_count']*1e9/duration if duration and event.get('eval_count') else None
            words=answer.lower().split()
            grams=list(zip(words,words[1:],words[2:],words[3:]))
            rows.append(dict(case=title,answer=answer,first=first,sentence=sentence,total=elapsed,
                speed=speed,repeated=len(grams)-len(set(grams)),
                wrong=not bool(re.search(pattern,answer,re.I)) if pattern else None))
            print(f'{len(rows)}/{len(CASES)} · {title}',flush=True)
    finally:
        start=time.monotonic()
        await request(client,url,'generate',dict(body,keep_alive=0))
        async with asyncio.timeout(10):
            while await resident():
                await asyncio.sleep(.25)
        unloading=time.monotonic()-start
    result=dict(rows=rows,load=loading,unload=unloading,wrong=sum(r['wrong'] is True for r in rows),
                repetitions=sum(r['repeated'] for r in rows),ram=max(m[1] for m in memory)/2**30,
                vram=max((m[0]/2**30 for m in memory if m[0] is not None),default=None))
    for k in ('first','sentence','total','speed'):
        values=[r[k] for r in rows if r[k] is not None]
        result[k]=statistics.median(values) if values else None
    return result


async def worker(folder,url,context,port,parent):
    if not safe_url(url):
        raise ValueError()
    def guard():
        if (folder/'cancel').exists() or not offline():
            raise RuntimeError('Cancelled or broadcast software open')
    print('Close Maya, OBS and LIVE Studio. Ctrl+C cancels. Completed models are saved.',flush=True)
    with socket.socket() as lock:
        for _ in range(300):
            if (folder/'cancel').exists():
                raise RuntimeError('Cancelled')
            if psutil.pid_exists(parent):
                await asyncio.sleep(1)
                continue
            try:
                lock.bind(('127.0.0.1',port))
                break
            except OSError:
                await asyncio.sleep(1)
        else:
            raise RuntimeError('Maya still open')
        guard()
        file=folder/'studio.json'
        results=trials(file)
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=150)) as client:
            available=await candidates(client,url)
            names=read(folder/'queue.json')['names']
            for i,name in enumerate(names):
                if name in results:
                    continue
                if name not in available:
                    raise RuntimeError('Model unavailable')
                print(f'{i+1}/{len(names)} · {name}',flush=True)
                task=asyncio.create_task(run_one(client,url,name,context,guard))
                try:
                    while not task.done():
                        await asyncio.wait([task],timeout=.5)
                        guard()
                    results[name]=await task
                    save(file,results)
                finally:
                    if not task.done():
                        task.cancel()
                        await asyncio.gather(task,return_exceptions=True)


def recommendations(results):
    # Workload-specific tradeoffs. Missing VRAM excludes a candidate from memory rankings.
    for mode,latency,memory in [('Maximum Intelligence',.01,0),('Normal Streaming',.5,0),
                               ('Gaming Mode',.5,.25),('Heavy Gaming',.3,.7),('Emergency Lightweight Mode',.1,2)]:
        scores={}
        for name,r in results.items():
            if memory and r['vram'] is None:
                continue
            quality=3*r['wrong']+.2*r['repetitions']-sum(r.get('votes',{}).values())*.2
            scores[name]=quality+latency*(r['first']+r['total'])+memory*(r['vram'] or 0)
        if scores:
            yield [mode,min(scores,key=scores.get)]


def facts(r):
    return [[label,'Unavailable' if r[k] is None else str(round(r[k],3))]
            for k,label in [('first','First token (s)'),('sentence','First sentence (s)'),('total','Generation (s)'),
                            ('speed','Tokens/s'),('load','Load (s)'),('unload','Unload (s)'),('vram','Model VRAM GiB'),
                            ('ram','System RAM used GiB'),('wrong','Keyword misses / 4'),('repetitions','Repeated four-word phrases')]]


def folder():
    from config import DATA
    return DATA/'brain-test'


available=[]


def cards():
    try:
        results=trials(folder()/'studio.json')
    except UnreadableResults as exc:
        return [dict(title='Benchmark paused',text=str(exc))]
    rows=[dict(title=n,control=dict(kind='switch',act='pick.'+str(i),on=n in selected)) for i,n in enumerate(available[:60])]
    choices=[dict(text='Detect models',act='detect'),dict(text='Find My Best Brain',act='run',main=True,off=not selected,
             sure='Start an isolated console? Close Maya within five minutes. Existing results are reused.'),
             dict(text='Cancel queued run',act='cancel',off=not process or process.poll() is not None)]
    if results:
        choices.append(dict(text='Export report',act='export'))
    if len(results)>=2:
        choices.extend(dict(text=case[0]+' A/B',act='blind',value=i) for i,case in enumerate(CASES) if not case[2])
    out=[dict(title='Find My Best Brain',rows=rows,buttons=choices,
        text='Local synthetic prompts only. Empty Ollama first. Close Maya and broadcast apps after launch. Watch the console for progress or press Ctrl+C to cancel. Re-select unfinished models to resume.')]
    if pair:
        names,i=pair
        out=[dict(title=CASES[i][0],text='\n\n'.join(letter+' · '+results[n]['rows'][i]['answer'][:900] for letter,n in zip('AB',names)),
            buttons=[dict(text=v,act='vote',value=v) for v in ('A','B','Skip')])]
    elif results:
        out.append(dict(title='Provisional picks',facts=list(recommendations(results)),
            text='Small synthetic suite. Uses keyword misses, repetition, latency, measured VRAM and your votes. No automatic changes.'))
        out.extend(dict(title=n,facts=facts(r)+list(r.get('votes',{}).items())) for n,r in results.items())
    return out


async def act(key,value):
    try:
        return await _act(key,value)
    except UnreadableResults as exc:
        return str(exc)


async def _act(key,value):
    import stage
    import config
    global available,process,pair
    root=folder()
    if key=='cancel':
        if process and process.poll() is None:
            (root/'cancel').touch()
        return 'Cancellation requested.'
    if process and process.poll() is None:
        return 'Worker pending. Close Maya or cancel.'
    if key=='detect':
        if stage.live():
            return 'Wait until off air.'
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12)) as client:
            available=await candidates(client,config.URL)
        selected.intersection_update(available)
        return f'{len(available)} local completion models.'
    if key.startswith('pick.') and key[5:] in map(str,range(len(available))) and type(value) is bool:
        (selected.add if value else selected.discard)(available[int(key[5:])])
        return 'Selection updated.'
    if key=='run' and selected and safe_url(config.URL) and not stage.live() and not stage.busy() and not stage.asking:
        remaining=selected-set(trials(root/'studio.json'))
        if not remaining:
            return 'All selected models have saved results.'
        save(root/'queue.json',dict(names=sorted(remaining)))
        save(root/'status.json',dict(status='Queued. Close Maya to start.'))
        (root/'cancel').unlink(missing_ok=True)
        try:
            process=subprocess.Popen([sys.executable,'-I',str(Path(__file__).resolve()),str(root),config.URL,
                str(stage.CONTEXT),str(config.PORT),str(os.getpid())],creationflags=getattr(subprocess,'CREATE_NEW_CONSOLE',0))
        except OSError:
            message='Benchmark launch failed. Check the Maya Python environment.'
            save(root/'status.json',dict(status=message))
            return message
        return 'Close Maya within five minutes. Watch the benchmark console.'
    file=root/'studio.json'
    results=trials(file)
    if key=='blind' and len(results)>=2 and type(value) is int and 4<=value<len(CASES):
        pair=random.sample(list(results),2),value
        return 'Choose the better answer.'
    if key=='vote' and pair and value in ('A','B','Skip'):
        names,i=pair
        if value!='Skip':
            votes=results[names['AB'.index(value)]].setdefault('votes',{})
            label=CASES[i][0]
            votes[label]=votes.get(label,0)+1
            save(file,results)
        pair=None
        return 'Comparison closed.'
    if key=='export' and results:
        lines=['Synthetic local trials · median times · owner votes only',*[' · '.join(r) for r in recommendations(results)]]
        for name,r in results.items():
            lines.extend(['',name,*[' · '.join(row) for row in facts(r)],str(r.get('votes',{}))])
            lines.extend(row['case']+' · '+row['answer'] for row in r['rows'])
        (root/'studio-report.txt').write_text('\n'.join(lines),'utf8')
        return 'Saved Data/brain-test/studio-report.txt privately.'
    return 'Check your selection and wait until idle and off air.'


if __name__=='__main__':
    root=Path(sys.argv[1])
    try:
        asyncio.run(worker(root,sys.argv[2],int(sys.argv[3]),int(sys.argv[4]),int(sys.argv[5])))
        status='Worker finished. Check completed models.'
    except (Exception,KeyboardInterrupt) as exc:
        status='Stopped · '+(str(exc) if type(exc) is RuntimeError else type(exc).__name__)
    save(root/'status.json',dict(status=status))
    print(status)
