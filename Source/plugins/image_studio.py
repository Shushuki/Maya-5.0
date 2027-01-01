"""Pictures and short videos from a sentence, made by ComfyUI on this PC and shown on the page.

"Draw a wolf in the snow", "create a video of a car in the rain", "animate the last image". The answer comes at once and the work goes on
by itself, so he keeps listening. A card, or a small line when another card is open, shows how far it is. When it is done the picture opens,
or the video plays on a loop, and he says so. One thing at a time, because the graphics card holds no more.
comfy_hub.py talks to ComfyUI, comfy_tools.py starts it and frees the card. The words go nowhere else.
Workflows: image_workflow_api.json and video_workflow_api.json in the folder workflows. Results: the folder outputs, next to Start.cmd."""
import asyncio
import contextlib
import dataclasses
import json
import re
import secrets
import sys
import time
from pathlib import Path
import psutil
import places
import activity
import agent
import armory
import comfy_hub
import mind
import phrases
import registry
import sfx
import team
import visual
from config import BASE,DATA
from registry import choice,jarvis_tool,schema

OUTPUTS = places.OUTPUT
KEPT = DATA/'last_render.json'          # the newest picture, and how long things take
MIME = {'.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp','.gif':'image/gif','.mp4':'video/mp4','.webm':'video/webm'}
FILMS = ('.mp4','.webm')
OURS = ('card','compare','brief','weather','render','skill')      # cards that may make room for a finished picture. Anything else stays
NAME = dict(image='picture',video='video')
ROOM = dict(image=22,video=28)          # GB that Windows must be able to give, paging file included, before the work starts. Measured on this PC
FLOOR = 2.5                             # GB: with less than this the work stops, before Windows closes something
NOT_YOURS = ('','system','registry','memory compression','memcompression','msmpeng','dwm','explorer','svchost','python','pythonw','ollama','llama-server','ollama app')
CALLED = dict(resolve='DaVinci Resolve',obs64='OBS')

job = None              # what is being made: kind, prompt, task, began, share, text, card
served = {}             # key: file that the page may load
seen = {}               # key: set when the page really asked for that file

def comfy():
    return sys.modules['jarvis_plugin_comfy_tools']
def session():
    for name in ('__main__','main'):
        found = getattr(sys.modules.get(name),'present',None)
        if found:
            return found

def kept():
    try:
        data = json.loads(KEPT.read_text(encoding='utf-8'))
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError):
        return {}

def keep(**new):
    data = {**kept(),**new}
    with contextlib.suppress(OSError):
        KEPT.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')

def last(kind=''):
    """The newest picture or video that is still there: dict(kind,path,prompt), or None."""
    rows = [r for k in ((kind,) if kind else NAME) if isinstance(r := kept().get(k),dict) and Path(str(r.get('path') or '')).is_file()]
    return max(rows,key=lambda r:r.get('when') or 0,default=None)

# ---- the page ----

def offer(path):
    """A key with which only the page can load this file."""
    key = secrets.token_hex(16)
    served[key],seen[key] = Path(path),asyncio.Event()
    for old in list(served)[:-6]:
        served.pop(old),seen.pop(old)
    return key

def door(main):
    """The page asks for /media/<key>. That door belongs to the video coach, so its own keys still go there."""
    old = main.media
    async def media(request):
        key = request.match_info['key']
        path = next((p for k,p in served.items() if secrets.compare_digest(k,key)),None)
        if path is None:
            return await old(request)
        if request.host!=main.ORIGIN[7:] or request.headers.get('Sec-Fetch-Site','same-origin')!='same-origin':
            raise main.web.HTTPForbidden()
        if not path.is_file():
            raise main.web.HTTPNotFound()
        seen[key].set()
        return main.web.FileResponse(path,headers={'Content-Type':MIME[path.suffix.lower()],'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
    main.media = media                  # this file is loaded before main.py makes its routes

for _name in ('__main__','main'):
    if hasattr(sys.modules.get(_name),'media') and hasattr(sys.modules[_name],'ORIGIN'):
        door(sys.modules[_name])

def card(number,kind,prompt,**more):
    return dict(dict(id=number,mode='render',kind=kind,title=visual.cut(prompt,140),loading=False,share=1,text='',seconds=0,key='',file='',open=True,
                     items=[],points=[],best=None,reason='',url='',source='',save=''),**more)

async def send(data):
    here = session()
    if here:
        with contextlib.suppress(ConnectionError,RuntimeError):         # a page that just closed never stops the work
            await here.emit('visualizer',data)

def room():
    """False while a card is open that must stay: something that is still running, or a card that this file does not know."""
    now = visual.current
    return not now or now['mode']=='render' or now['mode'] in OURS and not now.get('loading')

async def progress(share,text):
    """The card, or the small line on the page when the card was closed or another one is open."""
    if not job:
        return
    changed = text!=job['text'] or share-job['share']>=.01 or time.monotonic()-job['told']>1.5
    job.update(share=share,text=text)
    if changed:
        job['told'] = time.monotonic()
        mine = bool(visual.current) and visual.current['id']==job['card']
        data = card(job['card'],job['kind'],job['prompt'],loading=True,share=round(share,3),text=text,seconds=round(time.monotonic()-job['began']),open=mine)
        if mine:
            visual.current = data
        await send(data)

async def show(row):
    """Opens a finished picture or video. Returns the key."""
    visual._number += 1
    path = Path(row['path'])
    key = offer(path)
    visual.current = card(visual._number,row['kind'],row['prompt'],key=key,file=path.name)
    await send(visual.current)
    return key

async def quiet_moment(most):
    """Until nobody is talking or being answered."""
    until = time.monotonic()+most
    while (here := session()) and not here.free() and time.monotonic()<until:
        await asyncio.sleep(.25)

def urgent():
    """True while the timer of the health log runs. That goes before everything here: the work stops and he does not talk through it."""
    care = sys.modules.get('jarvis_plugin_seizure_tracker')
    try:
        return bool(care and care.active())
    except Exception:
        return False

async def say(text):
    here = session()
    if here and urgent():
        return await here.emit('log',text[:300])
    if here:
        await quiet_moment(30)
        await here.announce(text,private=False)

# ---- the work ----

def largest():
    """The program that holds the most memory, such as "DaVinci Resolve, with 10 gigabytes", or ''. Windows, ComfyUI and Jarvis do not count."""
    rows = {}
    for p in psutil.process_iter(['name','memory_info']):
        name = (p.info['name'] or '').removesuffix('.exe')
        if name.lower() not in NOT_YOURS and p.info['memory_info']:
            rows[name] = rows.get(name,0)+getattr(p.info['memory_info'],'private',p.info['memory_info'].rss)
    name,size = max(rows.items(),key=lambda r:r[1],default=('',0))
    return f'{CALLED.get(name.lower(),name[:1].upper()+name[1:])}, with {round(size/2**30)} gigabytes' if size>2*2**30 else ''

def tight(kind):
    """Why this cannot start now, or ''. When Windows has no memory left it closes programs, also ones with unsaved work."""
    free = comfy_hub.left()
    if free is None or free>=ROOM[kind]:
        return ''
    most = largest()
    return (f'There is not enough free memory for a {NAME[kind]} now. It needs about {ROOM[kind]} gigabytes and there are {round(free)}.'
            +(f' The largest program is {most}. Save your work there, close it, and ask me again.' if most else ' Close some programs and ask me again.'))

def check():
    what = NAME[job['kind'] if job else 'image']
    if urgent():
        raise comfy().Trouble(f'I stopped making the {what}, because the timer is running.')
    if comfy().playing():
        raise comfy().Trouble(f'I stopped making the {what}, because {comfy().playing()}.')
    if (comfy_hub.left() or 99)<FLOOR:
        raise comfy().Trouble(f'I stopped making the {what}, because this PC is almost out of memory. Close some programs and ask me again.')

async def work(flow,picture):
    """Makes it, shows it and tells it. Runs by itself, next to the conversation."""
    global job
    me,kind,prompt = job,job['kind'],job['prompt']
    said,row = '',None
    try:
        # First the answer that is being given now. It may still need the language model that is about to leave the graphics card
        here = session()
        if here and here.task and not here.task.done():
            await asyncio.wait({here.task},timeout=20)
        await progress(.01,'Starting ComfyUI')
        OUTPUTS.mkdir(parents=True,exist_ok=True)
        try:
            files = await comfy_hub.make(flow,OUTPUTS,progress,check,picture)
        finally:
            await asyncio.shield(comfy().give_back())
        wanted = [f for f in files if (f.suffix.lower() in FILMS)==(kind=='video') and f.suffix.lower() in MIME]
        if not wanted:
            raise comfy().Trouble(f'The workflow made no {NAME[kind]} that the page can show. The file is in {OUTPUTS}.')
        row = dict(kind=kind,path=str(wanted[0]),prompt=prompt,when=time.time())
        took = round(time.monotonic()-me['began'])
        keep(**{kind:row,kind+'_seconds':took})
        activity.event('generate_'+kind,'finished',took*1000)
    except asyncio.CancelledError:
        activity.event('generate_'+kind,'cancelled')
        raise
    except comfy().Trouble as exc:
        said = str(exc)
    except Exception as exc:
        said = f'The {NAME[kind]} did not work out ({type(exc).__name__}).'
    finally:
        job = None
        if row is None:
            await asyncio.shield(gone(me,kind,prompt))
    if row is None:
        activity.event('generate_'+kind,'failed')
        here = session()
        if here:
            await here.emit('log','Tool failed: '+said[:300])
        return await say(said)
    if urgent() or not room():
        return await say(f"Your {NAME[kind]} is ready. Say: show the last {NAME[kind]}.")
    key = await show(row)
    if not session():
        return
    there = True
    try:
        await asyncio.wait_for(seen[key].wait(),8)          # so he never says it plays when the page did not even fetch it
    except asyncio.TimeoutError:
        there = False
    sfx.play('done')
    await say(('Your video is playing on the screen.' if kind=='video' else 'Your picture is on the screen.') if there else
              f'Your {NAME[kind]} is ready, but the page did not load it. It is in the folder outputs.')

async def give_way(task):
    """Stops the work within a quarter of a second after the timer of the health log starts, also while ComfyUI is loading."""
    while not task.done():
        if urgent():
            task.cancel()
            here = session()
            if here:
                with contextlib.suppress(ConnectionError,RuntimeError):
                    await here.emit('log','Stopped the picture or video, because the timer is running.')
            return
        await asyncio.wait({task},timeout=.25)

async def gone(me,kind,prompt):
    """Takes away the card and the small line of something that was not finished."""
    if visual.current and visual.current['id']==me['card']:
        visual.current = None
        await send(None)
    await send(card(me['card'],kind,prompt,open=False))

def about(seconds):
    return 'about '+(f'{max(10,round(seconds/10)*10)} seconds' if seconds<100 else f'{round(seconds/60)} minutes')

async def begin(kind,prompt,shape='',workflow='',picture=None):
    """Starts the work and returns what he says now. What is wrong is returned and not raised, because a tool that fails after a direct
    sentence is only shown and not said."""
    global job
    if urgent():
        return 'Not while the timer is running.'
    if job:
        return f"I am still making the last {NAME[job['kind']]}. It is at {round(job['share']*100)} percent. I will tell you when it is ready."
    if comfy().playing():
        return 'Not while '+comfy().playing()+'. This needs the whole graphics card.'
    if getattr(sys.modules.get('jarvis_plugin_video_factory'),'job',None):
        return 'I am still building a short video. Ask me again when that is done.'
    if getattr(sys.modules.get('jarvis_plugin_comfy_automations'),'painting',None):
        return 'I am still painting the background of the theme. Ask me again when that is done.'
    if getattr(sys.modules.get('jarvis_plugin_comfy_automations'),'cutting',None):
        return 'I am still taking the background away from a picture. Ask me again when that is done.'
    try:
        name = workflow or (comfy_hub.VIDEO if kind=='video' else comfy_hub.IMAGE)
        flow = comfy_hub.prepare(name,prompt,shape,None if kind=='image' else comfy_hub.PICTURE if picture else '')
        lost = await asyncio.to_thread(comfy_hub.missing,flow)
    except (comfy().Trouble,ValueError) as exc:
        return str(exc)
    if lost:
        return ('The video model is not installed yet, so I cannot make videos.' if kind=='video' else 'The picture model is not complete.')+' ComfyUI misses '+' and '.join(lost[:4])+'.'
    if full := await asyncio.to_thread(tight,kind):
        return full
    hush()
    now = time.monotonic()
    visual._number += 1
    job = dict(kind=kind,prompt=prompt,began=now,told=now,share=0,text='Waiting for the graphics card',card=visual._number,task=None)
    if room():
        visual.current = card(job['card'],kind,prompt,loading=True,share=0,text=job['text'])
        await send(visual.current)
    job['task'] = asyncio.create_task(work(flow,picture))
    job['guard'] = asyncio.create_task(give_way(job['task']))
    before = kept().get(kind+'_seconds')
    long = f' The last one took {about(before)}.' if isinstance(before,(int,float)) and before>0 else ' That takes several minutes.' if kind=='video' else ''
    return f"I'm making the {NAME[kind]}.{long} I will tell you when it is on the screen."

def shape_of(path):
    from PIL import Image
    with Image.open(path) as im:
        w,h = im.size
    return 'square' if abs(w-h)<.12*max(w,h) else 'wide' if w>h else 'tall'

PROMPT = lambda text:dict(type='string',minLength=2,maxLength=2000,description=text)

@jarvis_tool('generate_image','Draw or generate a new picture with AI on this PC and show it on the page. Returns at once, the picture follows later by itself. '
             'Not for finding existing photos: that is show_picture.',
             schema(['prompt'],prompt=PROMPT('What must be seen, in English, with style and light'),shape=choice(*comfy_hub.SHAPES),
                    workflow_name=dict(type='string',minLength=1,maxLength=120,description='A file in the folder workflows, only when the user names one')),'low')
async def generate_image(prompt,shape='',workflow_name=''):
    return await begin('image',prompt.strip(),shape,workflow_name)

@jarvis_tool('generate_video','Generate one AI video clip of a few seconds on this PC, without sound, and play it on the page. For "create a video of a wolf running" or "animate the last image". '
             'Returns at once, the video follows minutes later. Not for a video about a topic, with a voice, a script or captions, or for TikTok: that is generate_video_script and build_short_video.',
             schema(['prompt'],prompt=PROMPT('What is seen and how it moves, in English'),use_last_image=dict(type='boolean',description='true to bring the last picture to life'),
                    shape=choice(*comfy_hub.SHAPES)),'low')
async def generate_video(prompt,use_last_image=False,shape=''):
    picture = None
    if use_last_image:
        row = last('image')
        if not row:
            return 'I have no picture to start from yet. Ask me to draw something first.'
        picture = Path(row['path'])
        try:
            shape = shape or await asyncio.to_thread(shape_of,picture)
        except (OSError,ValueError):
            return f'I cannot open {picture.name}.'
        if prompt.strip().lower()==MOVE:
            prompt = row['prompt']+'. '+MOVE
    return await begin('video',prompt.strip()[:2000],shape,'',picture)

@jarvis_tool('stop_generating','Stop the picture or video that is being made.',schema(),'low')
async def stop_generating():
    if not job:
        return 'I am not making a picture or video now.'
    kind,task = job['kind'],job['task']
    task.cancel()
    await asyncio.wait({task},timeout=15)
    return f'I stopped making the {NAME[kind]}.'

@jarvis_tool('show_generated','Show the newest picture or video that Maya made.',schema(kind=choice('image','video')),'low')
async def show_generated(kind=''):
    row = last(kind)
    if not row:
        return f'I have not made a {NAME.get(kind,"picture")} yet.'
    await show(row)
    return f"Here is the last {NAME[row['kind']]}."

# ---- sentences ----

MOVE = 'gentle natural movement, the camera slowly moves in'
MAKE = r'(?:make|create|generate|draw|paint|sketch|render|design|illustrate|produce|imagine)(?: me| us)?'
ONE = r'(?:an?|another|one|some|a new|the)'
STILL = r'(?P<noun>images?|pictures?|pics?|photos?|photographs?|drawings?|paintings?|illustrations?|sketch(?:es)?|artworks?|wallpapers?|portraits?|posters?)'
FILM = r'(?P<noun>videos?|clips?|video clips?|animations?|movies?)'
OF = r'(?:of|showing|with|where|that shows|in which)'
IMAGES = [re.compile(p,re.I) for p in (
    rf'{MAKE} {ONE}(?: (?P<kind>(?:[\w-]+ ){{0,6}}?[\w-]+))? {STILL} {OF} (?P<what>.+)',
    rf'{MAKE} {ONE} (?P<kind>(?:[\w-]+ ){{0,12}}?[\w-]+) {STILL}',
    r'(?:draw|paint|sketch|illustrate)(?: me| us)? (?P<what>(?:an?|the|some|two|three|my) .+)')]
VIDEOS = [re.compile(p,re.I) for p in (
    rf'(?:{MAKE}|film|animate) {ONE}(?: (?P<kind>(?:[\w-]+ ){{0,6}}?[\w-]+))? {FILM} {OF} (?P<what>.+)',)]
THIS = r'(?:the|that|this|my|your)(?: (?:last|latest|newest|new|previous|same))? (?:image|picture|pic|photo|drawing|painting|illustration|sketch|artwork|one)'
HOW = r'(?:,? (?:so that|so|with|where|and make|and let|to make|making) (?P<how>.+))?'
ANIMATE = [re.compile(p,re.I) for p in (
    rf'(?:animate|bring to life) (?P<it>{THIS}|it|that|this){HOW}',
    rf'bring (?P<it>{THIS}|it|that|this) to life{HOW}',
    rf'(?:turn|make|convert|change) (?P<it>{THIS}|it|that|this) (?:in)?to an? (?:short )?{FILM}{HOW}',
    rf'{MAKE} an? (?:short )?{FILM} (?:from|of|out of|with|using) (?P<it>{THIS}|it|that|this){HOW}')]
STOP = re.compile(rf'(?:(?:cancel|abort) (?:the|that|this|my) (?:image|picture|drawing|painting|video|clip|animation|render(?:ing)?|generation)(?: generation)?'
                  rf'|stop (?:making|generating|drawing|painting|rendering|creating)(?: (?:the|that|this|my|it))?(?: (?:image|picture|drawing|painting|video|clip|animation))?'
                  rf'|stop (?:the|that|this) (?:image|picture|drawing|painting|render(?:ing)?|(?:image|picture|video) generation))',re.I)
SHOW = re.compile(r"(?:show|open|play|bring up|pull up)(?: me)? (?:the|that|your|my) (?:(?:last|latest|newest|finished|generated|new) (?P<a>image|picture|drawing|painting|video|clip|animation)|(?P<b>image|picture|drawing|painting|video|clip|animation) (?:you (?:just )?(?:made|drew|painted|created|generated)|again))(?: again)?(?: (?:in|on) (?:the |your )?(?:visuali[sz]er|hud|screen))?",re.I)
SHUT = re.compile(r'(?:close|hide|dismiss|remove) (?:the |that |this )?(?:image|picture|drawing|painting|video|clip|animation|player)(?: (?:card|window|player))?',re.I)
AGAIN = re.compile(r'(?:make|draw|create|generate|give me|do|paint)(?: me)? (?:another|a new|a different) (?:one|version|picture|image|video)|(?:one more|another one)(?: version)?',re.I)
# These words mean another part of Jarvis: 3D, memes, the video factory, the page builder, files
ELSEWHERE = re.compile(r'\bwith (?:me|us|my|our)\b|\b(?:blender|3d|3-d|three d|simulation|meme|memes|chart|graph|diagram|flow ?chart|qr|spreadsheet|slides?|tik ?tok|youtube|you tube|shorts|reels?|script|voice ?over|narration|captions?|subtitles|stock|pixabay|pexels|davinci|resolve|timeline|my screen|the screen|workflow|comfy ?ui|webcam|camera roll|conclusions?|attention|line under|folder|file|(?:my|our)(?: own)? (?:clips?|videos?|footage|photos?|pictures?))\b',re.I)
# The look of the page itself. "A wolf with a red background" is still a picture
THEME = re.compile(r'\b(?:hud|theme|skin)\b|\b(?:new|another|different|other) (?:background|wallpaper)(?: (?:picture|image))?(?: for (?:the|this|my) \w+)?$',re.I)
TALL,WIDE,EVEN = (re.compile(p,re.I) for p in (r'\b(?:tall|vertical|standing|upright|phone wallpaper|portrait (?:format|mode|image|picture|photo|video)|for my phone)\b',r'\b(?:wide|widescreen|horizontal|landscape (?:format|mode|image|picture|photo|video)|desktop|wallpaper)\b',r'\b(?:square)\b'))

def shape(text):
    return 'tall' if TALL.search(text) else 'wide' if WIDE.search(text) else 'square' if EVEN.search(text) else ''

def described(m,plain):
    """What must be seen, with the style that was said before the noun: "an oil painting of a wolf"."""
    d = m.groupdict()
    kind,noun,what = d.get('kind') or '',d.get('noun') or '',(d.get('what') or '').strip()
    kind = ' '.join(re.sub(r'^(?:new|nice|good|short|quick|little|ai|random)\b|\b(?:new|nice|short|quick|ai)$','',kind,flags=re.I).split())
    if noun and (kind or not plain.fullmatch(noun)):
        what = ' '.join(p for p in (kind,noun,'of '+what if what else '') if p)
    return what

PLAIN = re.compile(r'images?|pictures?|pics?|videos?|clips?|video clips?|movies?',re.I)
def parse(text):
    """(tool, arguments), else None."""
    s = phrases.tidy(text)
    here = visual.current if visual.current and visual.current['mode']=='render' else None
    if job and STOP.fullmatch(s):
        return 'stop_generating',{}
    if here and SHUT.fullmatch(s):
        return 'close_visualizer',{}
    if here and not here['loading'] and AGAIN.fullmatch(s) and (row := last(here['kind'])):
        return 'generate_'+row['kind'],dict(prompt=row['prompt'])
    if m := SHOW.fullmatch(s):
        kind = 'video' if re.search('video|clip|animation',m['a'] or m['b'],re.I) else 'image'
        return ('show_generated',dict(kind=kind)) if last(kind) else None
    if ELSEWHERE.search(s) or THEME.search(s):
        return None
    for p in ANIMATE:
        if m := p.fullmatch(s):
            # A bare "it" is the picture that is on the page now, and nothing else
            if not re.fullmatch('it|that|this',m['it'],re.I) or here and here['kind']=='image' and not here['loading']:
                return 'generate_video',dict(prompt=(m['how'] or MOVE).strip(),use_last_image=True)
            return None
    for tool,patterns in (('generate_video',VIDEOS),('generate_image',IMAGES)):
        for p in patterns:
            if m := p.fullmatch(s):
                what = described(m,PLAIN)
                if len(what)<2 or re.fullmatch(r'(?:it|that|this|them|me|you|something|a picture|an image)',what,re.I):
                    return None
                return tool,dict(prompt=what,**({'shape':f} if (f := shape(s)) else {}))
    return None

_direct = agent.direct
def direct(text):
    return (parse(text) if len(text)<1500 and not registry.away() else None) or _direct(text)
agent.direct = direct

registry.PC_ONLY |= {'generate_image','generate_video','show_generated'}       # there is nothing to see on the phone
team.HIDDEN += ('stop_generating','show_generated')
armory.INSIDE |= {'stop_generating','show_generated'}
mind.DONE.update(generate_image='made a picture',generate_video='made a video')
_card = dataclasses.replace(armory.BY['comfyui'],tools=(*armory.BY['comfyui'].tools,'generate_image','generate_video'),text='Draws pictures and makes video clips.')
armory.CARDS = tuple(_card if c.id=='comfyui' else c for c in armory.CARDS)
armory.BY['comfyui'] = _card

# Rendering fills the graphics card on purpose, so no warning about that in the meantime
def hush():
    stats = sys.modules.get('jarvis_plugin_system_stats')           # loaded later than this file
    if not stats or hasattr(stats.warnings,'studio'):
        return
    old = stats.warnings
    def warnings(info):
        found = old(info)
        if job:
            found.pop('vram',None)
        return found
    warnings.studio = True
    stats.warnings = warnings
