"""Clips of the 3D visualizer: "make a 3D clip of a red panda". She looks the subject up, films her own page in a hidden browser while a hand
drags, turns and throws the pictures, and saves an MP4 in outputs/3d_clips. Add "for TikTok" for a standing video, or "in the star map look".

The pictures come from Wikipedia only, because those may be used by others when the makers are named. Next to every video lies a text file with
the makers and licences. The filming is python/clip_film.py, a program of its own. It gets the pictures and the numbers of the processor and
memory, and nothing else of the real page. The health log is left out, and its timer stops the filming at once."""
import asyncio
import contextlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import unquote,urlsplit
import psutil
import places
import activity
import agent
import armory
import fetching
import mind
import phrases
import registry
import sfx
import team
import visual
from config import BASE,CODE,INTERFACE
from registry import choice,jarvis_tool,schema

OUT = places.OUTPUT/'3d_clips'
VIEW = dict(wide=(1920,1080),tall=(1080,1920))
LOOKS = dict(star='star',noctilux='noctilux')
LIMIT = 150                     # seconds the filming may take
job = None                      # dict(subject,task) while a clip is being made

def P(name):
    return sys.modules.get('jarvis_plugin_'+name)

class Problem(RuntimeError):
    """A sentence for the user."""

# ---- what is in the picture ----

def of_wikipedia(url):
    """File:Name.jpg for an address of Wikipedia's picture store, else ''."""
    u = urlsplit(url)
    parts = unquote(u.path).split('/')
    if u.hostname not in ('upload.wikimedia.org','thumb.wikimedia.org') or len(parts)<4:
        return ''
    name = parts[-2] if 'thumb' in parts else parts[-1]
    return 'File:'+name.replace('_',' ')

def maker(url):
    file = of_wikipedia(url)
    if not file:
        return ''
    space = P('picture_space')
    with contextlib.suppress(OSError,ValueError,KeyError,TypeError,IndexError):
        more = space.info('en.wikipedia.org',titles=file)[0]['imageinfo'][0].get('extmetadata') or {}
        return ', '.join(x for x in (space.words_of((more.get('Artist') or {}).get('value'))[:80],space.words_of((more.get('LicenseShortName') or {}).get('value'))) if x)
    return ''

async def collect(subject):
    """(title, messages for the page, lines about who made the pictures)"""
    space = P('picture_space')
    page,picture = None,''
    for wait in (0,2,5):                    # Wikipedia sometimes says no to the first try
        await asyncio.sleep(wait)
        page = page or await visual.wiki(subject)
        picture = await asyncio.to_thread(fetching.picture,page['image']) if page and page['image'] else ''
        if picture or page and not page['image']:
            break
    if not page or not page['image'] or not space.fits(subject,page['title']):
        raise Problem(f'I found no picture of {subject} on Wikipedia, so I made no clip.')
    if not picture:
        raise Problem(f'The picture of {subject} did not load, so I made no clip.')
    title = visual.cut(page['title'],140)
    base = dict(id=1,mode='card',points=[],text='',best=None,reason='',url='',source='',save='Notes')
    messages = [dict(kind='visualizer',data=dict(base,title='Looking for '+title,items=[visual.item(title)],loading=True,save=''),wait=700),
                dict(kind='visualizer',data=dict(base,title=title,items=[visual.item(page['title'],text=page['text'],url=page['url'],picture=picture)],loading=False),wait=0)]
    deep = await space.deep(picture)
    if not deep:
        raise Problem('I could not work out the depth of the picture, so the clip would not be 3D.')
    messages.append(dict(kind='space',data=dict(id=1,n=0,depth=deep),wait=260))
    credit = [f'{title} (the large picture): {await asyncio.to_thread(maker,page["image"]) or "maker not found, look on the page"}']
    rows = await asyncio.to_thread(space.candidates,subject,page['url'])
    many = 0
    for row in rows:
        if many>=space.MORE:
            break
        data = await asyncio.to_thread(fetching.picture,row['image'],(800,600))
        if not data:
            continue
        many += 1
        messages.append(dict(kind='space',data=dict(id=1,pictures=[dict(title=row['title'],by=row['by'],data=data,**(await space.deep(data) or {}))]),wait=260))
        credit.append(f"{row['title']}: {row['by'] or 'maker not found, look on the page'}")
    return title,messages,credit+['','Page: '+page['url']]

def theme():
    """The colours and the background that his page has now."""
    with contextlib.suppress(Exception):
        import hud_theme
        if name := hud_theme.chosen()['now']:
            return hud_theme.for_page(hud_theme.load(name))
    return dict(name='',tone=None,wall='')

async def hello():
    """The first things the page hears: the real numbers of this PC and no names."""
    info = {}
    stats = P('system_stats')
    with contextlib.suppress(Exception):
        info = await asyncio.to_thread(stats.snapshot)
        info.update(await asyncio.to_thread(stats.gpu.reading))
    info = {k:v for k,v in info.items() if k in ('cpu','gpu','ram','vram','vram_total','temp') and isinstance(v,(int,float))}
    return [dict(first=True,kind=k,data=d) for k,d in (('stats',dict(info,brain='standard',model='',online=True,loaded=True,card='')),('provider',dict(enabled=False,ready=True,local='')),
            ('mic',True),('output',True),('team',[]),('reminders',[]),('theme',await asyncio.to_thread(theme)))]

# ---- the filming ----

def end(pid):
    """Stops the recorder with its hidden browser, and nothing else."""
    with contextlib.suppress(psutil.Error):
        top = psutil.Process(pid)
        for p in [*top.children(recursive=True),top]:
            with contextlib.suppress(psutil.Error):
                p.kill()

async def film(messages,look,shape,out):
    page = INTERFACE/'hud'/'looks'/look
    if not (page/'index.html').is_file():
        raise Problem('The files of that look are not there.')
    tools = P('subtitle_tools')
    folder = Path(tempfile.mkdtemp(prefix='maya-clip-'))
    proc = None
    try:
        (folder/'job.json').write_text(json.dumps(dict(page=str(page),view=VIEW[shape],messages=messages,ffmpeg=tools.program())),'utf-8')
        proc = await asyncio.create_subprocess_exec(sys.executable,str(CODE/'clip_film.py'),str(folder),creationflags=tools.QUIET,
            stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        try:
            said,_ = await asyncio.wait_for(proc.communicate(),LIMIT)
        except asyncio.TimeoutError:
            raise Problem('The filming took too long, so I stopped it.') from None
        try:
            answer = json.loads(said.decode('utf-8','replace').strip().splitlines()[-1])
        except (ValueError,IndexError):
            raise Problem('The recorder stopped halfway.') from None
        if not answer.get('ok'):
            raise Problem('The filming did not work. '+str(answer.get('why') or '')[:200])
        OUT.mkdir(parents=True,exist_ok=True)
        shutil.move(folder/'clip.mp4',out)
        return answer
    finally:
        if proc and proc.returncode is None:
            await asyncio.to_thread(end,proc.pid)
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(asyncio.shield(proc.wait()),5)
        await asyncio.to_thread(shutil.rmtree,folder,True)

def name_for(title,look,shape):
    plain = re.sub(r'[^\w -]','',title).strip()[:60] or 'clip'
    stem = f"{plain} 3D{' tall' if shape=='tall' else ''}"
    n,path = 1,OUT/(stem+'.mp4')
    while path.exists():
        n += 1
        path = OUT/f'{stem} ({n}).mp4'
    return path

async def make(subject,look,shape):
    """Returns the path of the finished clip."""
    title,messages,credit = await collect(subject)
    out = name_for(title,look,shape)
    answer = await film(await hello()+messages,look,shape,out)
    out.with_suffix('.txt').write_text('Name these makers when you post the video. The pictures were cut out and shown in 3D.\n\n'+'\n'.join(credit)+'\n','utf-8')
    if answer.get('wrong'):
        print('Clip page:',answer['wrong'][0],flush=True)
    return out,title

async def work(subject,look,shape):
    global job
    studio,began,said,out = P('image_studio'),time.monotonic(),'',None
    try:
        out,title = await make(subject,look,shape)
        activity.event('visualizer_clip','finished',round((time.monotonic()-began)*1000))
    except asyncio.CancelledError:
        activity.event('visualizer_clip','cancelled')
        raise
    except Problem as exc:
        said = str(exc)
    except Exception as exc:
        said = f'The clip did not work out ({type(exc).__name__}).'
    job = None
    if not out:
        activity.event('visualizer_clip','failed')
        return await studio.say(said)
    row = dict(kind='video',path=str(out),prompt=title+' in 3D',when=time.time())
    studio.keep(video=row)
    where = 'It is in the folder outputs, 3d clips, with a text file that names the makers of the pictures.'
    if studio.urgent() or not studio.room():
        return await studio.say('Your 3D clip is ready. Say: show the last video. '+where)
    await studio.show(row)
    sfx.play('done')
    await studio.say('Your 3D clip is on the screen. '+where)

def over(task):
    """Also when it was stopped before it really began."""
    global job
    if job and job['task'] is task:
        job = None

async def give_way(task):
    """The timer of the health log goes before everything: the filming stops within a quarter of a second."""
    while not task.done():
        if P('image_studio').urgent():
            task.cancel()
            return
        await asyncio.wait({task},timeout=.25)

@jarvis_tool('make_visualizer_clip',"Film a short video of Maya's own 3D visualizer: she looks a subject up, and its pictures are dragged, turned and thrown in 3D. Only when the user asks for a clip or video of the 3D visualizer. "
             'Returns at once, the video follows after about a minute. Not for AI video (generate_video), a 3D model, or a video with a voice.',
             schema(['subject'],subject=dict(type='string',minLength=2,maxLength=120,description='What the pictures show, such as red panda'),look=choice('star','noctilux'),shape=choice('wide','tall')),'low')
async def make_visualizer_clip(subject,look='',shape=''):
    global job
    studio,space = P('image_studio'),P('picture_space')
    if studio.urgent():
        return 'Not while the timer is running.'
    if job:
        return f"I am still filming the clip of {job['subject']}."
    if not space or not space.MODEL.is_file():
        return 'The 3D part of the visualizer is not installed, so I cannot make that clip.'
    if space.playing():
        return 'Not while you are playing a game. Ask me again after it.'
    if studio.job:
        return 'I am still making a picture or video. Ask me again when that is done.'
    switch = P('look_switch')
    look = LOOKS.get(look) or (switch and switch.current()) or 'noctilux'
    task = asyncio.create_task(work(subject.strip(),look,shape or 'wide'))
    job = dict(subject=subject.strip(),task=task,guard=asyncio.create_task(give_way(task)))
    task.add_done_callback(over)
    return f"I'm filming {subject.strip()} in 3D now. That takes about a minute, and I will show you the video."

@jarvis_tool('stop_visualizer_clip','Stop filming the 3D clip.',schema(),'low')
async def stop_visualizer_clip():
    if not job:
        return 'I am not filming a clip now.'
    task = job['task']
    task.cancel()
    await asyncio.wait({task},timeout=15)
    return 'I stopped filming.'

# ---- sentences ----

DO = re.compile(r'(?:please )?(?:can you |could you |will you )?(?:please )?(?:make|create|record|film|render|produce|capture|shoot|generate|do|give)(?: me| us)?\b',re.I)
CLIP = r'(?:clips?|videos?|films?|recordings?)'
OURS = re.compile(r'\b(?:3-?d|three d|visuali[sz]er|holograms?)\b',re.I)
OTHER = re.compile(r'\b(?:blender|models?|simulation|script|edit|resolve|subtitles?|captions?|voice ?over|meme|animations?|youtube short|explain\w*|episode)\b',re.I)
IN = re.compile(r'(?:please )?(?:film|record|shoot|capture) (?P<what>.+?) (?:in|on|with) (?:the |your |my )?(?:3-?d )?visuali[sz]er$',re.I)
OF = re.compile(rf'\b{CLIP}\b.*?\b(?:of|about|with|showing|on)\s+(?P<what>.+)$',re.I)
STAR = re.compile(r'(?: (?:in|with|using|on))?(?: the)?(?: new)? star ?map(?: look| style| design)?\b',re.I)
OLD = re.compile(r'(?: (?:in|with|using|on))?(?: the)? (?:noctilux|old|violet|purple)(?: look| style| design)\b|(?: (?:in|with|using|on))?(?: the)? noctilux\b',re.I)
TALL = re.compile(r'(?: for| to)?(?: my| the)? (?:tik ?tok|shorts|reels?|insta(?:gram)?|phone)\b|(?<= )(?:tall|vertical|upright|standing) ',re.I)
TAIL = re.compile(r'(?: (?:again|now|please|like (?:that|this|the last one)|in (?:the |your )?(?:3-?d )?visuali[sz]er|in 3-?d))+$',re.I)
STOP = re.compile(rf'(?:stop|cancel|abort)(?: (?:filming|recording|making))?(?: (?:the|that|this|my))?(?: 3-?d| visuali[sz]er)*(?: {CLIP})?',re.I)

def parse(text):
    """(tool, arguments), else None."""
    s = phrases.tidy(text).strip(' .?!')
    if job and STOP.fullmatch(s):
        return 'stop_visualizer_clip',{}
    # "Another one" below a clip of ours is one more clip, and not an AI video
    now,studio = visual.current,P('image_studio')
    if now and now['mode']=='render' and not now['loading'] and (OUT/str(now.get('file') or '?')).is_file() and studio.AGAIN.fullmatch(s):
        return 'make_visualizer_clip',dict(subject=now['title'].removesuffix(' in 3D')[:120],**({'shape':'tall'} if ' tall' in now['file'] else {}))
    if not DO.match(s) or not OURS.search(s) or OTHER.search(s):
        return None
    more = {}
    if STAR.search(s):
        more['look'],s = 'star',STAR.sub('',s)
    elif OLD.search(s):
        more['look'],s = 'noctilux',OLD.sub('',s)
    if TALL.search(s):
        more['shape'],s = 'tall',TALL.sub('',s)
    m = IN.match(s) or re.search(rf'\b{CLIP}\b',s,re.I) and OF.search(s)
    if m:
        what = re.sub(r'^(?:an?|the|some|my)\s+','',TAIL.sub('',m['what']).strip(' .?!,'),flags=re.I)
        if len(what)>1 and not re.fullmatch(r'(?:it|that|this|them|(?:3-?d )?visuali[sz]er|pictures?|photos?)',what,re.I):
            return 'make_visualizer_clip',dict(subject=what[:120],**more)
    if not re.search(rf'\b{CLIP}\b',s,re.I):
        return None
    # No subject: the card that is open
    if now and now['mode']=='card' and not now.get('loading') and now['items'] and now['items'][0].get('picture'):
        return 'make_visualizer_clip',dict(subject=now['title'][:120],**more)
    return None

_direct = agent.direct
def direct(text):
    return (parse(text) if len(text)<300 and not registry.away() else None) or _direct(text)
agent.direct = direct

registry.PC_ONLY |= {'make_visualizer_clip'}
team.HIDDEN += ('stop_visualizer_clip',)
armory.INSIDE |= {'stop_visualizer_clip','make_visualizer_clip'}
mind.DONE.update(make_visualizer_clip='made a 3D clip')
