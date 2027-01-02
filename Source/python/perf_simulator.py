"""Private, isolated synthetic load exercise. No stream adapters or viewer storage."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
import time
import types

job=None
minutes=5
status='Synthetic signals and load, measured local socket timing. No real stream or GPU load test.'


def card():
    running=job and not job.done()
    return dict(title='Offline stream simulator',text=status,rows=[
        dict(title='Duration',control=dict(kind='slider',act='sim.minutes',value=minutes,low=1,high=180,step=1,unit=' min'))],
        buttons=[dict(text='Cancel simulation',act='sim.cancel')] if running else [
            dict(text=f'{n} min',act='sim.run',value=n) for n in (5,15,30,60)]+[
            dict(text='Run custom duration',act='sim.run',value=minutes)])


async def monitor(duration):
    global status
    import stage
    import sections
    from config import DATA
    proc=None
    try:
        proc=await asyncio.create_subprocess_exec(sys.executable,'-I',str(Path(__file__).resolve()),
            str(duration),str(stage.CONTEXT),stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
        start=time.monotonic()
        while proc.returncode is None:
            if stage.live() or time.monotonic()-start>duration+30:
                status='Stopped for show or timeout.'
                return
            await asyncio.sleep(.5)
        result=json.loads(await proc.stdout.read())
        import perf_benchmark
        perf_benchmark.save(DATA/'diagnostics/simulation.json',result)
        status=f"Synthetic · {result['frames']} frames · {result['recoveries']} recoveries · {result['p95_ms']} ms p95 interval · {len(result['failures'])} failures. Data/diagnostics/simulation.json"
    except asyncio.CancelledError:
        status='Simulation cancelled.'
        raise
    except Exception as exc:
        status='Simulation failed · '+type(exc).__name__
    finally:
        if proc and proc.returncode is None:
            proc.terminate()
            await proc.wait()
        sections.refresh()


async def act(key,value):
    global job,minutes,status
    import stage
    if job and not job.done():
        if key=='sim.cancel':
            job.cancel()
            await asyncio.gather(job,return_exceptions=True)
            status="Simulation cancelled."
        return status
    if type(value) not in (float,int) or not 1<=value<=180 or stage.live():
        return 'Select an offline duration from 1 to 180 minutes.'
    if key=='sim.minutes':
        minutes=int(value)
        return 'Duration saved for this session.'
    if key=='sim.run':
        status=f'Running {int(value)} minutes of synthetic events in a separate process.'
        job=asyncio.create_task(monitor(int(value)*60))
    return status


async def exercise(folder,duration,context):
    # Executed only in an isolated child. No real config, plugin discovery or network clients.
    import aiohttp
    from collections import deque
    from urllib.parse import urljoin
    ns=types.SimpleNamespace
    team=ns(game=None,gaming=False)
    sys.modules.update(config=ns(DATA=folder,MODEL='fixture',VISION='picture',URL='',
        env=lambda key,d='':'small' if key=='OLLAMA_FAST_MODEL' else d),
        stage=ns(CONTEXT=context,live=lambda:False,busy=lambda:'',asking=0),
        team=team,activity=ns(event=lambda *a:None),Brain=ns(mood=ns(FACES={})))
    sys.modules['Brain.mood']=sys.modules['Brain'].mood
    import avatar_output as avatar
    import brains
    import perf_center as perf
    import signals
    async def installed():
        return ['fixture','small']
    async def release(old,allowed):
        return allowed()
    async def warm(new):
        return True
    brains.installed,brains.release,brains.warm=installed,release,warm
    perf.targets['gaming']='fast'
    speech=None
    signals.speech=lambda:speech
    for name in ('open.png','closed.png'):
        (folder/name).touch()
    out=avatar.Output()
    url=urljoin(await out.start(folder),'pose')
    start=time.monotonic()
    interval=min(2,duration/24)
    step=-1
    times=deque(maxlen=3600)
    failures=[]
    frames=recovered=switches=0
    ws=None
    last=None
    slowest=0
    try:
        async with aiohttp.ClientSession() as client:
            while time.monotonic()-start<duration:
                now=time.monotonic()
                index=int((now-start)/interval)
                phase=index%24
                if index!=step:
                    step=index
                    if phase in (1,2):
                        for i in range(2 if phase==1 else 60):
                            signals.send('viewer',kind='chat',who=f'Fixture{i%6}',practice=True)
                    elif phase==3:
                        signals.send('gift',kind='gift',practice=True)
                        signals.send('face',name='happy',seconds=1)
                    elif phase==4:
                        speech=dict(public=True,line=index,level=.8)
                        signals.send('speech.start',public=True,line=index)
                    elif phase==5:
                        speech=None
                        signals.send('speech.end',stopped=True,line=index-1)
                    elif phase in (6,7):
                        signals.send('mute',on=phase==6)
                    elif phase==8 and ws:
                        await ws.close()
                        ws=None
                        last=None
                        async with asyncio.timeout(3):
                            while out.socket:
                                await asyncio.sleep(.01)
                        if signals.renderer!='vtube':
                            failures.append('fallback')
                    elif phase in (9,21):
                        team.gaming=phase==9
                        signals.send('game',gaming=team.gaming)
                        perf.apply()
                        if perf.job:
                            await perf.job
                        if brains.model()!=('small' if team.gaming else 'fixture'):
                            failures.append('model switch')
                        else:
                            switches+=1
                    elif phase in (22,23):
                        signals.send('show',hosting='alone' if phase==22 else 'with Robin')
                        signals.send('microphone',on=phase==23)
                    perf.tick(dict(gpu=98,ram=97 if 10<=phase<=12 else 50))
                    if interval>=1 and phase==12 and not perf.pressure:
                        failures.append("pressure detection")
                if ws is None:
                    ws=await client.ws_connect(url,origin='http://'+out.host)
                frame=await ws.receive_json(timeout=3)
                if frame['mouth'] and frame['rest']:
                    failures.append('mouth open at rest')
                await ws.send_str('drawn')
                now=time.monotonic()
                if last is not None:
                    gap=(now-last)*1000
                    times.append(gap)
                    slowest=max(slowest,gap)
                elif frames:
                    recovered+=1
                last=now
                frames+=1
    finally:
        await out.stop()
    if signals._ears or avatar.DRAWING:
        failures.append('renderer cleanup')
    p95=sorted(times)[int(.95*len(times))] if times else 0
    return dict(synthetic='Chat, gifts, speech, GPU pressure, renderer acknowledgements and model loads',
        measured='Local Python and WebSocket frame intervals, latest 3600 samples',
        frames=frames,recoveries=recovered,switches=switches,p95_ms=round(p95,2),max_ms=round(slowest,2),
        bottleneck='Investigate delayed frame acknowledgements' if p95>100 else 'No sustained socket delay observed',
        failures=failures[:30])


if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    with tempfile.TemporaryDirectory() as temp:
        print(json.dumps(asyncio.run(exercise(Path(temp),float(sys.argv[1]),int(sys.argv[2])))))
