"""Things that Jarvis does around the desk by himself: a look whether somebody is there, and other looks for the page.

presence.py watches the desk, hud_theme.py makes the themes. This file has the tools, the sentences and the one job for ComfyUI at a
time. comfy_tools.py starts ComfyUI and frees the graphics card, comfy_hub.py follows a job when it is installed."""
import asyncio
import contextlib
import re
import sys
import tempfile
import time
from pathlib import Path
import activity
import agent
import armory
import cutout
import doc_reader
import eyes
import hud_theme
import learned
import phrases
import presence
import registry
import sfx
import team
import visual
import webcam_vision
from registry import jarvis_tool,schema

ROOM = 22                # GB that Windows must be able to give before ComfyUI paints, paging file included
SMALL_ROOM = 9           # the same for cutting out, which needs two small models
FLOOR = 2.5              # with less than this the work stops

def comfy():
    return sys.modules['jarvis_plugin_comfy_tools']
def hub():
    try:
        import comfy_hub
        return comfy_hub
    except ImportError:
        return None
def session():
    for name in ('__main__','main'):
        found = getattr(sys.modules.get(name),'present',None)
        if found:
            return found

def left():
    """GB of memory that Windows can still give, or None."""
    import ctypes
    if sys.platform!='win32':
        return None
    class Status(ctypes.Structure):
        _fields_ = [('size',ctypes.c_ulong),('load',ctypes.c_ulong),*((n,ctypes.c_ulonglong) for n in ('ram','ram_left','all','all_left','own','own_left','more'))]
    now = Status(size=ctypes.sizeof(Status))
    return now.all_left/2**30 if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(now)) else None

# ---- the desk ----

@jarvis_tool('webcam_watch','on: look through the webcam every few seconds whether the user is at the desk, pause the music when he leaves and go on when he is back. off: stop.',
             schema(['on'],on=dict(type='boolean')),'low')
async def webcam_watch(on):
    if not on:
        return 'I stopped watching your desk.'+('' if webcam_vision.on() else ' The camera is off.') if await presence.stop() else 'I was not watching your desk.'
    try:
        return await presence.start()
    except webcam_vision.Problem as exc:
        return str(exc)

@jarvis_tool('webcam_watch_state','Say whether the desk is being watched.',schema(),'low')
async def webcam_watch_state():
    return 'Yes, I am watching your desk.' if presence.on() else 'No, I am not watching your desk.'

# ---- themes ----

painting = None          # the picture that is being made: name, task, share

async def tell(**data):
    """Straight to the page of this PC. A picture is far too much for the phone, which gets a copy of everything that goes through emit."""
    here = session()
    if here and not here.ws.closed:
        with contextlib.suppress(ConnectionError,RuntimeError):
            await here.ws.send_json(dict(kind='theme',data=data))

async def dress(name):
    """Puts a theme on and remembers it. '' is the standard."""
    row = hud_theme.load(name) if name else None
    if row:
        hud_theme.save(row)
    hud_theme.choose(row['name'] if row else '')
    hud_theme.dress_sounds(row['name'] if row else '')
    await tell(**hud_theme.for_page(row))
    return row

def busy(room=ROOM):
    """Why ComfyUI cannot work for me now, or ''."""
    if cutting or painting and room!=ROOM:
        return 'because I am still working on another picture'
    if reading:
        return 'because I am still reading a document'
    if comfy().playing():
        return 'because '+comfy().playing()
    if getattr(sys.modules.get('jarvis_plugin_image_studio'),'job',None) or getattr(sys.modules.get('jarvis_plugin_video_factory'),'job',None):
        return 'because the graphics card is making something else'
    if presence.timing():
        return 'because the timer is running'
    free = left()
    if free is not None and free<room:
        return f'because only {round(free)} gigabytes of memory are free, and it needs about {room}'
    return ''

def check():
    if comfy().playing() or presence.timing() or (left() or 99)<FLOOR:
        why = 'because '+comfy().playing() if comfy().playing() else 'because the timer is running' if presence.timing() else 'because this PC is almost out of memory'
        raise comfy().Trouble(f'I stopped with the picture, {why}.')

async def paint(row):
    global painting
    said = ''
    try:
        here = session()
        if here and here.task and not here.task.done():
            await asyncio.wait({here.task},timeout=20)          # that answer may still need the model that leaves the card now
        with tempfile.TemporaryDirectory(prefix='jarvis-theme-') as folder:
            async def step(share,text):
                if painting and (share-painting['share']>=.02 or not painting['share']):
                    painting['share'] = share
                    await tell(share=round(share,2))
            try:
                await tell(share=0)
                if hub():
                    files = await hub().make(comfy().fill(comfy().load('hud_theme_api.json'),hud_theme.prompt(row['name'])),Path(folder),step,check)
                else:
                    files = await comfy().render(hud_theme.prompt(row['name']),'hud_theme_api.json',Path(folder))
            finally:
                await asyncio.shield(comfy().give_back())
            await asyncio.to_thread(hud_theme.wallpaper,files[0],row)
        activity.event('set_hud_theme','picture ready')
    except asyncio.CancelledError:
        raise
    except comfy().Trouble as exc:
        said = str(exc)
    except Exception as exc:
        activity.event('set_hud_theme','picture failed / '+type(exc).__name__)
        said = f'The background did not work out ({type(exc).__name__}).'
    finally:
        painting = None
        await asyncio.shield(tell(share=None))
    here = session()
    if said:
        if here:
            await here.emit('log','Tool failed: '+said[:300])
            await here.announce(said+' The colours and sounds of the theme stay.',private=False)
    elif hud_theme.chosen()['now'].lower()==row['name'].lower():
        await tell(**hud_theme.for_page(row))
        sfx.play('done')

WHICH_ONE = 'I did not hear which theme. Say it in one go, for example: set the theme to cyberpunk rain.'

async def halt():
    if painting:
        task = painting['task']
        task.cancel()
        await asyncio.wait({task},timeout=15)

@jarvis_tool('set_hud_theme','Change the look of the page of Maya: colours, sounds and a background picture. theme: a few words such as cyberpunk rain, or standard for the normal look.',
             schema(['theme'],theme=dict(type='string',maxLength=60),new_picture=dict(type='boolean',description='true to paint the background again')),'low')
async def set_hud_theme(theme,new_picture=False):
    global painting
    theme = ' '.join(theme.split())
    if not theme:
        return WHICH_ONE
    if theme.lower()=='previous':
        theme = hud_theme.chosen()['before'] or 'standard'
    if theme.lower()=='this':
        theme = hud_theme.chosen()['now']
        if not theme:
            return 'This is the standard look, and it has no picture. Ask me for a theme first, such as cyberpunk rain.'
    if not STANDARD.fullmatch(theme) and not hud_theme.real(theme):
        return WHICH_ONE                  # and nothing changes
    await halt()
    if STANDARD.fullmatch(theme):
        await dress('')
        sfx.play('done')
        return 'Back to Noctilux.'
    row = await dress(theme)
    sfx.play('done')
    if hud_theme.picture(row).is_file() and not new_picture:
        return f"{row['name'][:1].upper()+row['name'][1:]}. I still had the picture."
    why = busy()
    if why:
        return f"{row['name'][:1].upper()+row['name'][1:]}, with new colours and sounds. I cannot paint the background now, {why}. Ask me later for a new background."
    painting = dict(name=row['name'],share=0,task=None)
    painting['task'] = asyncio.create_task(paint(row))
    return f"{row['name'][:1].upper()+row['name'][1:]}. The colours and sounds are there, and I am painting the background. That takes a minute or two."

@jarvis_tool('which_theme','Say which theme the page has now.',schema(),'low')
async def which_theme():
    return f"This is {hud_theme.chosen()['now'] or 'Noctilux, the standard look'}."

# ---- the clipboard and the dropzone ----

cutting = None           # the task that takes backgrounds away

async def share(part,text='Cutting out the picture'):
    await tell(share=None if part is None else round(part,2),what=text)

async def work(job,room=SMALL_ROOM):
    """Runs a job for ComfyUI in the background and says how it ended. job() gives the sentence."""
    global cutting
    here = session()
    try:
        if here and here.task and not here.task.done():
            await asyncio.wait({here.task},timeout=20)
        await share(0)
        try:
            said = await job()
        finally:
            await asyncio.shield(comfy().give_back())
    except asyncio.CancelledError:
        raise
    except (comfy().Trouble,ValueError) as exc:
        said = str(exc)
    except Exception as exc:
        activity.event('cutout','failed / '+type(exc).__name__)
        said = f'That did not work out ({type(exc).__name__}).'
    finally:
        cutting = None
        await asyncio.shield(share(None))
    if session():
        await session().announce(said,private=False)

NOTHING = .004,.985      # with less or more than this left, there was nothing to cut out

def start(job):
    global cutting
    cutting = asyncio.create_task(work(job))

def cannot():
    if not hub():
        return 'That part of Maya is not installed yet: python\\comfy_hub.py is missing.'
    lost = hub().missing(cutout.flow(True))
    if lost:
        return 'ComfyUI does not have '+' and '.join(lost)+' yet.'
    why = busy(SMALL_ROOM)
    return f'I cannot do that now, {why}.' if why else ''

@jarvis_tool('process_clipboard','Take the background away from the picture that the user copied, make a small one four times larger, and put it back on the clipboard as a transparent PNG.',schema(),'low')
async def process_clipboard():
    why = cannot()
    if why:
        return why
    found,number = await asyncio.to_thread(cutout.look)
    if found is None:
        return 'There is no picture on your clipboard. Copy one first, for example with Windows, Shift and S.'
    image = await asyncio.to_thread(cutout.ready,found)
    async def job():
        made = []
        async def save(n,picture,kept):
            made.append((picture,kept))
        await cutout.cut([image],share,check,save)
        picture,kept = made[0]
        if not NOTHING[0]<kept<NOTHING[1]:
            return 'I could not see what to cut out in that picture, so your clipboard is as it was.'
        if await asyncio.to_thread(cutout.give,picture,number):
            sfx.play('done')
            return 'The picture without its background is on your clipboard'+(', four times larger.' if picture.width>image.width else '. It was large already, so I kept its size.')
        path = await asyncio.to_thread(cutout.keep,picture,comfy().free_name(cutout.DONE/'clipboard.png'))
        return f'You copied something else in the meantime, so I left that alone. The picture is {path.name} in the folder done of the dropzone.'
    start(job)
    return 'I am cutting out the picture on your clipboard. I will tell you when you can paste it.'

@jarvis_tool('clean_dropzone','Take the background away from every picture in the folder dropzone and make small ones four times larger. The results go to dropzone\\done and the originals stay.',schema(),'low')
async def clean_dropzone():
    why = cannot()
    if why:
        return why
    files = await asyncio.to_thread(cutout.waiting)
    if not files:
        await open_dropzone()
        return 'There is nothing new in the dropzone. I opened the folder, so you can put pictures in it.'
    async def job():
        good,odd,none = 0,[],[]
        async def save(n,picture,kept):
            nonlocal good
            if not NOTHING[0]<kept<NOTHING[1]:
                none.append(p.name)
                return
            await asyncio.to_thread(cutout.keep,picture,cutout.result(p))
            good += 1
        for i,p in enumerate(files):
            try:
                image = await asyncio.to_thread(cutout.opened,p)
            except (OSError,ValueError):
                odd.append(p.name)
                continue
            async def part(s,text,i=i):
                await share((i+s)/len(files),f'Cutting out picture {i+1} of {len(files)}')
            await cutout.cut([image],part,check,save)
        rows = [f"{good} picture{'s'*(good!=1)} {'are' if good!=1 else 'is'} ready in the folder done of the dropzone." if good else 'I made no pictures.']
        if none:
            rows.append(f"I saw nothing to cut out in {', '.join(none[:3])}{' and more' if len(none)>3 else ''}.")
        if odd:
            rows.append(f"I could not open {', '.join(odd[:3])}{' and more' if len(odd)>3 else ''}.")
        sfx.play('done')
        return ' '.join(rows)
    start(job)
    return f"I am cutting out {len(files)} picture{'s'*(len(files)!=1)} from the dropzone. You can go on, and I will tell you when it is done."

@jarvis_tool('open_dropzone','Open the folder dropzone, where pictures wait for their background to be taken away.',schema(),'low')
async def open_dropzone():
    cutout.DONE.mkdir(parents=True,exist_ok=True)
    await asyncio.to_thread(learned.show,cutout.FOLDER)
    return 'This is the dropzone. Put pictures in it and say: clean the dropzone.'

@jarvis_tool('stop_cutout','Stop taking backgrounds away.',schema(),'low')
async def stop_cutout():
    task = cutting
    if not task:
        return 'I am not cutting anything out.'
    task.cancel()
    await asyncio.wait({task},timeout=15)
    return 'I stopped. What was ready stays.'

# ---- documents ----

reading = None           # the task that reads or answers

async def aloud(text):
    """Something out of a document: always with the voice on this PC, and not kept in the diary of conversations."""
    here = session()
    if here:
        await here.announce(text,private=True)

def cannot_read():
    if comfy().playing():
        return f'I cannot do that now, because {comfy().playing()}.'
    if presence.timing():
        return 'I cannot do that now, because the timer is running.'
    if cutting or painting or getattr(sys.modules.get('jarvis_plugin_image_studio'),'job',None):
        return 'I am still making a picture. Ask me again when that is done.'
    return ''

def check_reading():
    if comfy().playing() or presence.timing():
        raise doc_reader.Problem('I stopped reading, because '+(comfy().playing() or 'the timer is running')+'.')

def begin(job):
    """Only one at a time: a new question takes the place of the old one."""
    global reading
    if reading:
        reading.cancel()
    async def run():
        global reading
        mine = asyncio.current_task()
        try:
            here = session()
            if here and here.task and not here.task.done():
                await asyncio.wait({here.task},timeout=20)
            said = await job()
        except asyncio.CancelledError:
            raise
        except (doc_reader.Problem,eyes.Problem) as exc:
            said = str(exc)
        except Exception as exc:
            activity.event('read_document','failed / '+type(exc).__name__)
            said = f'I could not read that ({type(exc).__name__}).'
        finally:
            if reading is mine:
                reading = None
                await asyncio.shield(share(None))
        if said:
            await aloud(said)
    reading = asyncio.create_task(run())

async def go_through(path):
    async def step(part,text):
        await share(part,text)
    doc_reader.forget()
    doc = await doc_reader.read(path,step,check_reading)
    found = await doc_reader.summary(doc,step,check_reading)
    doc_reader.open_doc = doc
    doc.when = time.monotonic()
    body = '\n'.join(['# '+found['title'],'',found['summary'],'',*('- '+p for p in found['points']),'',found['note'],'','From '+doc.name]).strip()
    await visual.show('card',found['title'],[visual.item(found['title'],picture=doc.cover)],points=found['points'],text=found['summary']+(' '+found['note'] if found['note'] else ''),document=body)
    return f"{found['summary']} {found['note']}".strip()+' You can ask me about it.'

def offer(path):
    """Names the file and waits for a yes. Nothing is opened before that."""
    async def yes(emit):
        begin(lambda:go_through(path))
        return 'I am reading it.'
    folder = path.parent.name
    return eyes.propose(f'Shall I read {path.name} in {folder}?',yes,'jarvis')

@jarvis_tool('read_document','Read a PDF, Word file, text file or picture of a page on this PC and give a summary, after the user said yes to the file name. '
             'path: a whole path or a file name. Leave it out for the newest one in Downloads or on the desktop.',
             schema(path=dict(type='string',minLength=1,maxLength=400)),'low')
async def read_document(path=''):
    why = cannot_read()
    if why:
        return why
    async def job():
        if path:
            found = await asyncio.to_thread(doc_reader.named,path)
            if not found:
                return 'I did not find a document with that name.'
            file = found[0]
        else:
            file = await asyncio.to_thread(doc_reader.newest)
            if not file:
                return 'I found no document in Downloads or on your desktop.'
        await asyncio.to_thread(doc_reader.allowed,file)
        return offer(file)
    begin(job)
    return 'Let me see which file that is.'

@jarvis_tool('open_document','Read a document that the user named himself.',
             schema(['what'],what=dict(type='string',enum=['newest','path','named']),name=dict(type='string',maxLength=400),kind=dict(type='string',maxLength=20),where=dict(type='string',maxLength=20)),'low')
async def open_document(what,name='',kind='',where=''):
    why = cannot_read()
    if why:
        return why
    if what=='path':                  # the user gave the whole path, so that is the yes
        begin(lambda:go_through(name))
        return 'I am reading it.'
    async def job():
        if what=='named':
            found = await asyncio.to_thread(doc_reader.named,name,doc_reader.kinds(kind))
            if not found:
                return 'I did not find a document with that name.'
            file = found[0]
        else:
            folder = learned.standard('desktop' if where=='desktop' else 'downloads') if where else None
            file = await asyncio.to_thread(doc_reader.newest,doc_reader.kinds(kind),folder)
            if not file:
                return f"I found no {kind if kind in ('pdf','picture','image','photo') else 'document'} {'on your desktop' if where=='desktop' else 'in Downloads' if where else 'in Downloads or on your desktop'}.".replace(' pdf ',' PDF ')
        await asyncio.to_thread(doc_reader.allowed,file)
        return offer(file)
    begin(job)
    return 'Let me look.'

@jarvis_tool('ask_document','Answer a question about the document that was read last.',schema(['question'],question=dict(type='string',minLength=2,maxLength=600)),'low')
async def ask_document(question):
    doc = doc_reader.now_open()
    if not doc:
        return 'I have no document open. Say for example: read the newest PDF.'
    why = cannot_read()
    if why:
        return why
    doc.when = time.monotonic()
    begin(lambda:doc_reader.answer(doc,question))
    return 'Let me look in the document.'

@jarvis_tool('close_document','Forget the document that was read last, or stop reading it.',schema(),'low')
async def close_document():
    if reading:
        task = reading
        task.cancel()
        await asyncio.wait({task},timeout=10)
        doc_reader.forget()
        return 'I stopped reading.'
    return 'I have put the document away.' if doc_reader.forget() else 'No document is open.'

# ---- sentences ----

STANDARD = re.compile(r'(?:the )?(?:standard|normal|default|original|usual|regular|noctilux)(?: (?:one|look|theme))?',re.I)
WATCH = r"(?:(?:my |the )?(?:desk|presence|webcam) (?:watch(?:ing|er)?|check(?:ing)?|monitor(?:ing)?|guard|detection|detector|sensor)(?: mode)?)"
DESK_ON = re.compile(rf"(?:start|turn on|switch on|enable|activate|begin) {WATCH}|{WATCH} on|(?:watch|monitor|guard|keep an eye on|keep watch over|look after) (?:my |the )(?:desk|chair|seat)|(?:pause|stop) (?:my |the )?(?:music|media|video)s? when(?:ever)? i(?:'m| am)? (?:leave|away|gone|walk away|go away)(?: (?:from )?(?:my |the )?(?:desk|pc|chair))?",re.I)
DESK_OFF = re.compile(rf"(?:stop|turn off|switch off|disable|deactivate|end) {WATCH}|{WATCH} off|(?:stop|quit) (?:watching|monitoring|guarding|keeping an eye on) (?:my |the )(?:desk|chair|seat)",re.I)
DESK_IS = re.compile(rf"(?:is|are) (?:the |my )?{WATCH} (?:on|active|running)|are you (?:watching|monitoring) (?:my |the )(?:desk|chair)",re.I)
IT = r"(?:the |your |my |this )?(?:hud |page |interface |screen )?"
LOOK = rf"{IT}(?:theme|look|style|skin)(?: of (?:the |your )?(?:hud|page|interface))?"
RESET = re.compile(rf"(?:remove|reset|undo|drop|clear|turn off|switch off|disable|stop) {IT}theme|(?:(?:set|change|switch|turn|put) {LOOK} |go |switch |change )?back to (?:the )?(?:standard|normal|default|original|usual|noctilux) (?:theme|look)|(?:(?:use|give me|show|set|activate|switch to|change to|go to|go back to) )?(?:the |your )?(?:standard|normal|default|original|usual|noctilux) (?:theme|look)|(?:exit|leave|end|stop|turn off|disable|deactivate) stealth(?: mode| theme)?|stealth(?: mode)? off",re.I)
BEFORE = re.compile(r"(?:(?:go |switch |change )?back to |(?:use|give me|activate|switch to) )?(?:the |my )?(?:last|previous|old) (?:theme|look)",re.I)
REPAINT = re.compile(r"(?:make|paint|draw|generate|create|give me|give it|try|i want)(?: me)? (?:a |an )?(?:new|another|different|other) (?:background|wallpaper)(?: (?:picture|image))?(?: for (?:the|this|my) (?:theme|page|hud))?|(?:repaint|redo|regenerate) (?:the |this )?(?:background|wallpaper)",re.I)
SET = re.compile(rf"(?:set|change|switch|turn|make|put) {LOOK} (?:to |into |to look like |like |look like )?(?:an? |the )?(?P<a>.+?)(?: (?:theme|look|style))?"
    rf"|(?:use|apply|activate|enable|give me|show me|switch to|change to|go to|put on|load|set|make|create|generate|i want)(?: me)? (?:an? |the |my )?(?:new )?(?P<b>.+?) (?:hud |page )?theme"
    rf"|make (?:the |your )?(?:hud|page|interface) look like (?:an? |the )?(?P<c>.+)|(?:theme|new theme):? (?P<d>.+)",re.I)
COPIED = r"(?:(?:the |my |this |that )?(?:picture|image|photo|screenshot|thing|one)?(?: (?:that|which))? ?(?:i(?: have| just|'ve)? copied|(?:in|on|from|of) (?:the |my )?clip ?board)|(?:the |my )?clip ?board(?: (?:picture|image|photo|screenshot))?)"
CLIP = re.compile(rf"(?:process|clean(?: up)?|cut out|cutout|make transparent|cut|fix|upscale and cut out) {COPIED}|(?:remove|take away|erase|delete|strip|cut out|cut away|get rid of) (?:the )?back ?ground(?: (?:of|from|in|on) {COPIED})?|make {COPIED} transparent|take {COPIED} (?:and )?(?:remove|cut out) (?:the )?back ?ground",re.I)
ZONE = r"(?:the |my )?(?:pictures |images |photos |files )?(?:in |from |of )?(?:the |my )?drop ?zone(?: folder)?"
DROP = re.compile(rf"(?:process|clean(?: up)?|do|run|cut out|start) {ZONE}|(?:remove|take away|cut out|erase) (?:all )?(?:the )?back ?grounds? (?:of|from|in) (?:all )?{ZONE}",re.I)
DROP_OPEN = re.compile(r"(?:open|show)(?: me)? (?:the |my )?drop ?zone(?: folder)?",re.I)
CUT_STOP = re.compile(r"(?:stop|cancel|abort) (?:the )?(?:cut ?out|cutting(?: out)?(?: (?:the )?(?:pictures?|images?|background))?|drop ?zone|clip ?board|background removal)",re.I)
STEALTH = re.compile(r"(?:(?:activate|enter|start|enable|engage|go into|go|switch to|turn on|use) )?(?:the )?stealth(?: mode| theme)?(?: on)?",re.I)
# The start of a sentence about the theme, without the theme
HALF = re.compile(rf"(?:set|change|switch|use|apply|activate|make|create|i want|give me)(?: me)? (?:an? |the |my |your )?(?:new |another |different |hud |page )*theme(?: (?:to|into|like|to look like))?(?: (?:an?|the|my))?|(?:change|set) {LOOK}(?: (?:to|into))?(?: (?:an?|the))?|make (?:the |your )?(?:hud|page|interface) look(?: like)?(?: (?:an?|the))?",re.I)
WHICH = re.compile(rf"(?:what|which) (?:theme|look)(?: (?:is (?:this|it|on|active)|do you have|are you (?:using|wearing)))?(?: now)?|what(?:'s| is) {LOOK}(?: now)?",re.I)

def parse(text):
    """(tool, arguments), else None."""
    s = phrases.tidy(text)
    if DESK_OFF.fullmatch(s):
        return 'webcam_watch',dict(on=False)
    if DESK_ON.fullmatch(s):
        return 'webcam_watch',dict(on=True)
    if DESK_IS.fullmatch(s):
        return 'webcam_watch_state',{}
    doc = doc_reader.parse(text)
    if doc:
        what,args = doc
        if what in ('close','stop'):
            return 'close_document',{}
        return ('ask_document',args) if what=='ask' else ('open_document',dict(what=what,**({'name':args['path']} if what=='path' else {k:v for k,v in args.items() if v})))
    if CUT_STOP.fullmatch(s):
        return 'stop_cutout',{}
    if CLIP.fullmatch(s):
        return 'process_clipboard',{}
    if DROP.fullmatch(s):
        return 'clean_dropzone',{}
    if DROP_OPEN.fullmatch(s):
        return 'open_dropzone',{}
    if RESET.fullmatch(s):
        return 'set_hud_theme',dict(theme='standard')
    if BEFORE.fullmatch(s):
        return 'set_hud_theme',dict(theme='previous')
    if REPAINT.fullmatch(s):
        return 'set_hud_theme',dict(theme='this',new_picture=True)
    if WHICH.fullmatch(s):
        return 'which_theme',{}
    if STEALTH.fullmatch(s) and re.search(r'mode|theme| ',s,re.I):
        return 'set_hud_theme',dict(theme='stealth mode')
    m = SET.fullmatch(s)
    if m:
        name = ' '.join((m['a'] or m['b'] or m['c'] or m['d']).strip(' "\'.,').split())
        if STANDARD.fullmatch(name):
            return 'set_hud_theme',dict(theme='standard')
        if hud_theme.real(name) and 2<=len(name)<=60:
            return 'set_hud_theme',dict(theme=name)
        if not hud_theme.real(name):
            return 'set_hud_theme',dict(theme='')
    return ('set_hud_theme',dict(theme='')) if HALF.fullmatch(s) else None

_direct = agent.direct
def direct(text):
    return (None if registry.away() else parse(text)) or _direct(text)
agent.direct = direct

CUTS = ('process_clipboard','clean_dropzone','open_dropzone','stop_cutout')
DOCS = ('read_document','open_document','ask_document','close_document')
MINE = ('webcam_watch','webcam_watch_state','set_hud_theme','which_theme',*CUTS,*DOCS)
registry.PC_ONLY.update(MINE)
team.HIDDEN += ('webcam_watch','webcam_watch_state','which_theme','open_dropzone','stop_cutout','open_document','ask_document','close_document')       # a chatbot never opens the camera
if 'automations' not in armory.BY:
    armory.CARDS += (armory.Card('automations','Desk, Looks & Documents','Desk check, themes, cut-outs and documents.',MINE,None,'','webcam presence theme background colours sound clipboard dropzone cut out transparent upscale read pdf document'),)
    armory.BY['automations'] = armory.CARDS[-1]

# ---- the start ----

def join(main):
    """A page that opens gets the theme that was chosen."""
    Session = main.Session
    if getattr(Session,'_themed',False):
        return
    Session._themed = True
    _restore = getattr(Session, 'restore', None)
    async def restore(self,prefs_only=False):
        await _restore(self,prefs_only)
        with contextlib.suppress(Exception):
            name = '' if 'set_hud_theme' in registry.disabled else hud_theme.chosen()['now']
            hud_theme.dress_sounds(name)
            if name and not self.ws.closed:
                await self.ws.send_json(dict(kind='theme',data=hud_theme.for_page(hud_theme.load(name))))
    Session.restore = restore

for _name in ('__main__','main'):
    _found = sys.modules.get(_name)
    if getattr(_found,'Session',None) and getattr(_found,'Gate',None):
        join(_found)

# While the seizure log keeps time, its sound is always the one that the user knows.
_samples = sfx.samples
def samples(name):
    if name=='done' and presence.timing() and 'alarm' in sfx.CUES and not (sfx.FOLDER/'done.wav').is_file():
        name = 'alarm'
    return _samples(name)
sfx.samples = samples
