"""Editing in DaVinci Resolve Studio: cutting pauses, captions, cut-outs, zooms, blinks and shakes, beats, montages, memes.

python/resolve_side.py does the work in Resolve, as a separate program. This part listens, looks and hears:
faster-whisper writes down the words, and the local picture model finds things and moments. Nothing leaves this PC.
Before a cut the whole timeline is copied to the media pool folder "Jarvis backups".
.env: RESOLVE_MEMES_DIR, the folder with memes and sound effects (Memes in the media folder)."""
import asyncio
import json
import re
import subprocess
import sys
import tempfile
import time
from difflib import SequenceMatcher
from pathlib import Path
import places
import activity
import agent
import armory
import eyes
import phrases
import registry
import team
import visual
from config import CODE,MODELS,env
from registry import choice,jarvis_tool,schema

SIDE = CODE/'resolve_side.py'
FACE = MODELS/'face_landmarker.task'
HOME = places.MEDIA
SOUNDS = ('.wav','.mp3','.m4a','.aac','.flac','.ogg')
MOVES = ('.mp4','.mov','.mkv','.webm','.m4v','.avi')
STILLS = ('.png','.jpg','.jpeg','.webp')
LOOKS = 60                   # pictures the model looks at when it searches for a moment
QUIET = getattr(subprocess,'CREATE_NO_WINDOW',0)

class Trouble(RuntimeError):
    """A sentence for the user."""

# ---- the line to Resolve ----

_lock = None
_going = set()

def running():
    import psutil
    return any((p.info['name'] or '').lower() in ('resolve.exe','resolve') for p in psutil.process_iter(['name']))

async def _work(op,limit,job):
    global _lock
    _lock = _lock or asyncio.Lock()
    async with _lock:
        proc = await asyncio.create_subprocess_exec(sys.executable,'-B',str(SIDE),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=QUIET)
        try:
            out,_ = await asyncio.wait_for(proc.communicate(json.dumps(dict(job,op=op)).encode()),limit)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            raise Trouble(f'Resolve did not answer within {limit//60} minutes. Look whether it shows a question.') from None
    try:
        answer = json.loads(out)
    except ValueError:
        activity.event('resolve',f'{op} / no answer / code {proc.returncode}')
        raise Trouble("Resolve's scripting broke off. Look at the timeline before you go on, and start Resolve again if it keeps happening.") from None
    if 'ok' in answer:
        return answer['ok']
    if 'error' in answer:
        activity.event('resolve',f"{op} / {answer['error']}")
    raise Trouble(answer.get('trouble') or 'That went wrong in Resolve: '+answer['error'])

async def side(op,limit=300,**job):
    """One job in Resolve. When the request is stopped, the job still ends properly, so no half timeline is left behind."""
    task = asyncio.ensure_future(_work(op,limit,job))
    _going.add(task)
    task.add_done_callback(lambda t:(_going.discard(t),t.cancelled() or t.exception()))
    return await asyncio.shield(task)

async def ready():
    if team.game or team.gaming:
        raise Trouble('Not while you are gaming. Resolve needs the graphics card.')
    if not await asyncio.to_thread(running):
        raise Trouble('DaVinci Resolve is not open. Open it with your project, then ask me again.')

async def tell(text):
    emit = visual.out.get()
    if emit:
        try:
            await emit('log',text)
        except Exception:
            pass

def subs():
    return sys.modules['jarvis_plugin_subtitle_tools']

def many(n,word):
    return f'{n} {word}'+('' if n==1 else 's')

def also(skipped):
    """What was left out, in one sentence."""
    return ' I left out '+'; '.join(dict.fromkeys(skipped[:3]))+(f'; and {len(skipped)-3} more' if len(skipped)>3 else '')+'.' if skipped else ''

def seen(out):
    if out.get('black'):
        return ' The viewer is black there, so please have a look.'
    return ' I could not check it in the viewer.' if out.get('still')=='' else ''

def drop(out):
    if out.get('still'):
        Path(out['still']).unlink(missing_ok=True)

# ---- 1. pauses ----

NUMBER = lambda low,high,text:dict(type='number',minimum=low,maximum=high,description=text)

@jarvis_tool('resolve_cut_silence','DaVinci Resolve: cut the silent parts, dead air and pauses out of the open timeline and close the gaps. Makes a copy of the timeline first. '
             'Only pass numbers when the user names them.',
             schema(threshold_db=NUMBER(-80,-10,'Quieter than this is silence. Normally found by itself.'),minimum_seconds=NUMBER(.15,10,'Shorter pauses stay. Normally 0.5.'),
                    padding_seconds=NUMBER(0,1,'Room that stays before and after the words. Normally 0.12 and 0.18.')),'low')
async def resolve_cut_silence(threshold_db=None,minimum_seconds=None,padding_seconds=None):
    await ready()
    subs().program('ffmpeg')
    job = {}
    if threshold_db is not None:
        job['threshold'] = threshold_db
    if minimum_seconds is not None:
        job['least'] = minimum_seconds
    if padding_seconds is not None:
        job.update(before=padding_seconds,after=padding_seconds)
    await tell('Resolve · listening for pauses')
    out = await side('silence',1800,**job)
    drop(out)
    if not out['cuts']:
        return 'I found no pauses to cut.'+(' The background is about as loud as the voice, so tell me a threshold, such as minus 35 dB.' if out['quiet'] else '')+also(out['skipped'])
    text = f"I cut {many(out['cuts'],'pause')}, {out['seconds']:g} seconds in all. The old timeline is {out['backup']}."
    if out.get('held'):
        text += f" The music on {' and '.join(out['held'])} stays in one piece."
    if out.get('subtitles'):
        text += ' The captions no longer fit, so make them again.'
    return text+seen(out)+also(out['skipped'])

# ---- 2. captions ----

def style(rows,size):
    """The highlighted words as .ass, for a timeline of any shape: standing in the middle, lying at the bottom."""
    s = subs()
    w,h = size
    tall = h>w
    big = 92*min(w,h)/1080
    head = s.HEAD.replace(f'PlayResX: {s.WIDTH}',f'PlayResX: {w}').replace(f'PlayResY: {s.HEIGHT}',f'PlayResY: {h}')
    # Bold without serifs, a thin black edge, and a soft shadow behind it
    head = re.sub(r'Style: Viral,.*',f'Style: Viral,Arial Black,{big:.0f},&H00FFFFFF,&H00FFFFFF,&H00000000,&H60000000,-1,0,0,0,100,100,0,0,1,{big*.055:.1f},{big*.06:.1f},5,70,70,0,1',head)
    place = rf'\an5\pos({w//2},{round(h*(.646 if tall else .84))})'
    out,every = [],s.groups(rows,3 if tall else 5,20 if tall else 30)
    for g,group in enumerate(every):
        shown = [re.sub(r'[{}\\]','',x[2]).strip(' ,;"“”').upper() for x in group]
        fits = 13 if tall else 30
        full = min(big,big*fits/max(1,max(map(len,shown)) if tall else len(' '.join(shown))))
        after = every[g+1][0][0] if g+1<len(every) else group[-1][1]+.4
        for n,word in enumerate(group):
            end = group[n+1][0] if n+1<len(group) else min(after,word[1]+.4)
            if s.moment(end)<=s.moment(word[0]):
                continue
            text = ' '.join((s.YELLOW+t+s.WHITE) if k==n else t for k,t in enumerate(shown))
            out.append(f'Dialogue: 0,{s.moment(word[0])},{s.moment(end)},Viral,,0,0,0,,{{{place}\\fs{full:.0f}}}{text}')
    return head+'\n'.join(out)+'\n'

def exact(fps):
    whole = round(fps)
    return f'{whole*1000}/1001' if abs(fps-whole)>.001 else str(whole)

async def highlighted(wav,found):
    """(file with the words on glass, moment to look at, number of words)"""
    s = subs()
    rows = await s.hear(wav)
    if not rows:
        raise Trouble('I heard no speech on that track.')
    await tell('Resolve · drawing the captions')
    place = places.OUTPUT/'Resolve'
    place.mkdir(parents=True,exist_ok=True)
    path,n = place/f'Jarvis captions {time.strftime("%Y-%m-%d %H.%M.%S")}.mov',1
    w,h = found['size']
    with tempfile.TemporaryDirectory(prefix='jarvis_cap_',ignore_cleanup_errors=True) as temp:
        (Path(temp)/'c.ass').write_text(style(rows,found['size']),encoding='utf-8')
        part = path.with_suffix('.part.mov')
        try:
            await s.run('-f','lavfi','-i',f"color=c=black@0:s={w}x{h}:r={exact(found['fps'])}:d={min(found['seconds'],rows[-1][1]+.5):.3f},format=yuva444p10le",'-vf','ass=c.ass:alpha=1',
                        '-c:v','prores_ks','-profile:v','4444','-pix_fmt','yuva444p10le','-alpha_bits','8','-qscale:v','14','-y',part,cwd=temp)
            part.replace(path)
        finally:
            part.unlink(missing_ok=True)
    return path,(rows[0][0]+rows[0][1])/2,len(rows)

@jarvis_tool('resolve_captions',"DaVinci Resolve: write down what is said on the open timeline. highlight: Resolve's own subtitles on ST1, plus large bold captions with a shadow on top, where the spoken word lights up. "
             "plain: only Resolve's own subtitles on ST1.",schema(style=choice('highlight','plain')),'low')
async def resolve_captions(style='highlight'):
    await ready()
    subs().program('ffmpeg')
    with tempfile.TemporaryDirectory(prefix='jarvis_res_',ignore_cleanup_errors=True) as temp:
        wav = str(Path(temp)/'timeline.wav')
        await tell('Resolve · listening to the timeline')
        found = await side('spoken',900,wav=wav)
        tall = found['size'][1]>found['size'][0]
        async def own():
            if found['native']:
                return dict(lines=-1)
            return await side('native',1200,timeline=found['timeline'],letters=18 if tall else 36)
        if style=='plain':
            out = await own()
            return 'There are subtitles on ST1 already. Delete them first.' if out['lines']<0 else f"{many(out['lines'],'subtitle')} on ST1."+also([n+' plays at another speed' for n in found['skipped']])
        mine,theirs = await asyncio.gather(highlighted(wav,found),own(),return_exceptions=True)
        if isinstance(mine,BaseException):
            raise mine
    path,show,words = mine
    out = await side('captions',300,file=str(path),show=show,timeline=found['timeline'])
    drop(out)
    text = f"Captions with {many(words,'word')} are on {out['track']}, and the spoken word lights up."
    if isinstance(theirs,BaseException):
        text += " Resolve did not make its own subtitles on ST1."
    elif out['subtitles']:
        text += " Resolve's own subtitles are on ST1, switched off so the words are not there twice."
    return text+seen(out)+also([n+' plays at another speed' for n in found['skipped']])

# ---- looking at the picture ----

def picture(file,seconds):
    """One picture out of a video."""
    import cv2
    from PIL import Image
    cap = cv2.VideoCapture(file)
    try:
        cap.set(cv2.CAP_PROP_POS_MSEC,max(0,seconds)*1000)
        ok,frame = cap.read()
        return Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)) if ok else None
    finally:
        cap.release()

async def still(file,seconds):
    """Also for the files that OpenCV cannot read."""
    im = await asyncio.to_thread(picture,file,seconds)
    if im is None:
        from PIL import Image
        with tempfile.TemporaryDirectory(prefix='jarvis_res_',ignore_cleanup_errors=True) as temp:
            path = Path(temp)/'f.png'
            await subs().run('-ss',f'{max(0,seconds):.3f}','-i',file,'-frames:v','1','-y',path)
            if not path.is_file():
                raise Trouble('I cannot see that part of the video.')
            with Image.open(path) as f:
                im = f.convert('RGB')
    return im

POINT = eyes.shape(found=eyes.YES,x=eyes.INT,y=eyes.INT,x1=eyes.INT,y1=eyes.INT,x2=eyes.INT,y2=eyes.INT)
async def spot(im,what):
    """A point on the thing, 0..1 from the top left, or None."""
    data = await eyes.ask(f'Find this in the picture: {what[:200]}. Give a point x, y in the middle of its body that is certainly on it and not on the background, '
                          'and the box around it as x1, y1, x2, y2. All numbers go from 0 to 1000, relative to the picture. If it is not visible, set found to false.',[eyes.jpeg(im)],POINT)
    try:
        x,y,a,b,c,d = (int(data[k]) for k in ('x','y','x1','y1','x2','y2'))
    except (KeyError,TypeError,ValueError):
        return None
    if data.get('found') is not True or not all(0<=v<=1000 for v in (x,y,a,b,c,d)) or c-a<3 or d-b<3:
        return None
    if not (a<x<c and b<y<d):
        x,y = (a+c)/2,(b+d)/2
    return x/1000,y/1000

FACES = re.compile(r"^(?:(?:the person's|the) )?(?P<part>face|head|mouth|lips|eyes)$",re.I)

def on_face(im,part):
    """The middle of the only face, or of its mouth or eyes, 0..1. None when there is no face or more than one: then the vision model has to say which."""
    import numpy as np
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions,vision
    with vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_buffer=FACE.read_bytes()),num_faces=2)) as finder:
        faces = finder.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=np.ascontiguousarray(im.convert('RGB')))).face_landmarks
    if len(faces)!=1:
        return None
    rows = [faces[0][n] for n in {'mouth':(13,14),'lips':(13,14),'eyes':(33,263)}.get(part.lower(),(10,152,234,454))]
    return sum(p.x for p in rows)/len(rows),sum(p.y for p in rows)/len(rows)

async def find(im,what):
    if (m := FACES.match(what)) and FACE.is_file():
        try:
            if at := await asyncio.to_thread(on_face,im,m['part']):
                return at
        except Exception:
            pass                 # the vision model can do it too
    return await spot(im,what)

# ---- 3. cut-outs ----

PERSON = re.compile(r'^(?:him|her|them|me|the (?:guy|man|woman|person|girl|boy|speaker))$',re.I)

@jarvis_tool('resolve_cut_out','DaVinci Resolve: cut a person, car or other thing out of the clip at the playhead with Magic Mask, followed through the whole clip, with a transparent background.',
             schema(['thing'],thing=dict(type='string',minLength=1,maxLength=120,description='What to keep, such as: the red car')),'low')
async def resolve_cut_out(thing):
    await ready()
    what = 'the person' if PERSON.match(thing.strip()) else thing.strip()
    shot = await side('shot')
    im = await still(shot['file'],shot['seconds'])
    await tell('Resolve · looking for '+what)
    at = await spot(im,what)
    if not at:
        raise Trouble(f'I do not see {what} at the playhead. Put the playhead where it is easy to see.')
    await tell('Resolve · Magic Mask is following '+what)
    out = await side('cut_out',1800,x=at[0],y=at[1],offset=shot['offset'],id=shot['id'],frame=shot['frame'],timeline=shot['timeline'])
    text = f"I cut out {what} on {out['track']}."
    text += '' if out['under'] else ' There is nothing under it yet, so the background is black.'
    try:
        if out.get('still') and not out['black']:
            from PIL import Image
            with Image.open(out['still']) as f:
                look = await eyes.ask(f'Is {what} visible in this picture?',[eyes.jpeg(f,(960,960))],eyes.shape(visible=eyes.YES),60)
            if look.get('visible') is not True:
                text += f' But I do not recognise {what} in the result, so please have a look.'
    except eyes.Problem:
        pass
    finally:
        drop(out)
    return text+seen(out)+(f" The old grade is still there as {out['before']}." if out['before'] else '')

# ---- 4. zoom, blink and shake ----

TIMES = dict(type='array',items=dict(type='number',minimum=0,maximum=86400),minItems=1,maxItems=30,description='Seconds from the start of the timeline')

def clock(seconds):
    return f'{int(seconds//60)}:{seconds%60:04.1f}'

EFFECTS = choice('zoom','blink','shake','ramp')
WORD = dict(zoom='zoom',blink='blink',shake='shake',ramp='speed ramp')

@jarvis_tool('resolve_effect','DaVinci Resolve: a zoom, a blink (strobe), a camera shake or a speed ramp to slow motion with Fusion. where: at the playhead, on the beats of the music, on the markers of the timeline, '
             'on the whole clip at the playhead, or at times of the timeline. For a zoom on a thing or over a stretch use resolve_zoom. For something that happens use resolve_effect_when.',
             schema(['effect','where'],effect=EFFECTS,where=choice('playhead','beats','markers','clip','times'),percent=NUMBER(5,100,'How far a zoom goes in. Normally 25.'),
                    times=TIMES,seconds=NUMBER(.2,60,'How long a blink lasts. Normally 1.')),'low')
async def resolve_effect(effect,where,percent=None,times=None,seconds=None):
    await ready()
    if where=='times' and not times:
        raise Trouble('At what time?')
    job = dict(amount=percent/100) if percent else {}
    if seconds:
        job['seconds'] = seconds
    out = await side('effect',600,effect=effect,where=where,times=times or [],**job)
    return said(effect,out,dict(playhead='at the playhead',beats='on the beat',markers='on the markers',clip='on the whole clip',times='at '+' and '.join(map(clock,times or [])))[where])

@jarvis_tool('resolve_zoom','DaVinci Resolve: a keyframed zoom on exactly the part that the user names. It can go to a thing in the picture and stay on it. '
             'Which part: start (and end) in seconds of the timeline, times for several short ones, marked for the part between the I and O marks, markers, or nothing for the playhead.',
             schema(target=dict(type='string',minLength=1,maxLength=120,description='What to zoom in on, such as: his face. Leave it out for the middle.'),
                    start=NUMBER(0,86400,'Seconds'),end=NUMBER(0,86400,'Seconds'),times=TIMES,where=choice('playhead','marked','markers'),length=NUMBER(.3,600,'Seconds that each zoom lasts. Normally 2.'),
                    percent=NUMBER(5,300,'How far in. Normally 30, and 60 on a thing.'),slow=dict(type='boolean',description='Creep in during the whole part'),stay=dict(type='boolean',description='Stay zoomed in until the end of the clip')),'low')
async def resolve_zoom(target='',start=None,end=None,times=None,where='playhead',length=None,percent=None,slow=False,stay=False):
    await ready()
    if start is not None and end is not None and end<=start:
        raise Trouble('That part ends before it starts.')
    spans = [[t,None] for t in times] if times else [[start,end]] if start is not None else []
    what = 'the person' if PERSON.match(target.strip()) else re.sub(r'^(?:his|her|their|my) ',"the person's ",target.strip(),flags=re.I)
    found = await side('parts',where=where,times=spans,length=length or (4 if slow else 2),stay=stay,look=bool(what))
    rows = []
    if what:
        await tell('Resolve · looking for '+what)
    for part in found['parts']:
        path = []
        for look in part['looks']:
            at = await find(await still(look['file'],look['seconds']),what)
            if at:
                path.append([look['frame'],*at])
        if what and not path:
            raise Trouble(f'I do not see {what} in that part, so I changed nothing.')
        rows.append(dict(a=part['a'],b=part['b'],path=path))
    out = await side('zoom',300,parts=rows,amount=(percent or (60 if what else 30))/100,slow=slow,stay=stay,timeline=found['timeline'])
    drop(out)
    if not out['done']:
        return 'I made no zoom.'+also(out['skipped'])
    return ('Slow zoom' if slow else 'Zoom')+(f' on {target.strip()}' if what else '')+' from '+', and '.join(out['at'][:4])+(f", and {len(out['at'])-4} more" if len(out['at'])>4 else '')+'.'+seen(out)+also(out['skipped'])

def said(effect,out,place):
    drop(out)
    if not out['done']:
        return f'I made no {WORD[effect]}.'+also(out['skipped'])
    n = out['done']
    text = (f'{WORD[effect].capitalize()} {place}' if n==1 else f"{many(n,WORD[effect])} {place}")+(f", in {many(out['clips'],'clip')}" if out['clips']>1 else '')+'.'
    if effect=='ramp':
        text += ' Only the picture slows down, the sound keeps its speed.'
    return text+seen(out)+also(out['skipped'])

LEAVES = re.compile(r"^(?P<what>.+?) (?:leaves?|left|exits?|(?:drives?|goes|walks|runs|is|moves) (?:off|out|away|gone)|disappears?|vanish(?:es)?)\b.*$",re.I)
ENTERS = re.compile(r"^(?P<what>.+?) (?:appears?|enters?|arrives?|shows up|(?:comes|drives|walks|runs) in(?:to)?)\b.*$",re.I)
MOUTH = re.compile(r'\b(?:opens?|opening) (?:his|her|the|my|their) mouth\b|\bmouth (?:is |gets )?(?:opens?|opened|opening)\b|^(?:he|she|the person) (?:screams?|yells?|shouts?)$',re.I)

def question(event):
    """(what to ask about a picture, the answer that means it happened)"""
    if MOUTH.search(event):
        return "Is the mouth of the person wide open? If there is no face, the answer is false.",True
    if m := LEAVES.match(event):
        return f"Is {m['what']} visible in this picture?",False
    if m := ENTERS.match(event):
        return f"Is {m['what']} visible in this picture?",True
    return f'Is this happening in the picture: {event[:200]}?',True

def mouths(row):
    """Seconds in the file where a mouth opens, from the points of a face."""
    import cv2
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions,vision
    finder = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_buffer=FACE.read_bytes()),running_mode=vision.RunningMode.VIDEO,num_faces=1))
    cap = cv2.VideoCapture(row['file'])
    rows = []
    try:
        begin,end = row['a']/row['fps'],row['b']/row['fps']
        cap.set(cv2.CAP_PROP_POS_MSEC,begin*1000)
        skip = max(1,round(row['fps']/15))
        n = 0
        while True:
            at = begin+n/row['fps']
            if at>=end or not cap.grab():
                break
            if n%skip==0:
                ok,frame = cap.retrieve()
                if not ok:
                    break
                k = 640/max(frame.shape[:2])
                small = cv2.resize(frame,None,fx=k,fy=k,interpolation=cv2.INTER_AREA) if k<1 else frame
                face = finder.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,data=cv2.cvtColor(small,cv2.COLOR_BGR2RGB)),round(n*1000/row['fps'])).face_landmarks
                rows.append((at,wide([(p.x*small.shape[1],p.y*small.shape[0]) for p in face[0]]) if face else None))
            n += 1
    finally:
        cap.release()
        finder.close()
    return opens(rows)

def wide(points):
    """How far a mouth is open: the gap between the lips against the height of the face."""
    d = lambda a,b:((points[a][0]-points[b][0])**2+(points[a][1]-points[b][1])**2)**.5
    return d(13,14)/max(1e-6,d(10,152))

def opens(rows,up=.07,down=.035,rest=.8):
    """The moments where it goes from closed to open. Talking on does not count again and again."""
    out,ready_,last = [],True,None
    for at,v in rows:
        if v is None:
            continue
        if v>up and ready_:
            if last is None or at-last>=rest:
                out.append(at)
            ready_ = False
        elif v<down:
            if not ready_:
                last = at
            ready_ = True
    return out

SAYS = re.compile(r"""^(?:he|she|i|they|we|you|someone|somebody|the \w+) (?:says?|said|mentions?|talks? about) (?:the words? )?["'“]?(?P<words>.+?)["'”]?$""",re.I)

def spoken_at(rows,words):
    """Seconds where these words are said. rows: [(start, end, word)]"""
    bare = lambda t:re.sub(r"[^\w]",'',t.lower())
    want = [w for w in map(bare,words.split()) if w]
    heard = [bare(r[2]) for r in rows]
    alike = lambda a,b:a in (b,b+'s') or len(b)>3 and SequenceMatcher(None,a,b).ratio()>=.8
    return [rows[n][0] for n in range(len(rows)-len(want)+1) if want and all(alike(heard[n+k],w) for k,w in enumerate(want))]

async def moments(rows,event,ask=None):
    """Frames of the timeline where something starts to happen. ask is there for the tests."""
    query,want = question(event)
    total = sum((r['b']-r['a'])/r['fps'] for r in rows)
    step = max(.5,total/LOOKS)
    async def yes(row,at):
        if ask:
            return ask(row,at)==want
        data = await eyes.ask(query,[eyes.jpeg(await still(row['file'],at),(768,768))],eyes.shape(answer=eyes.YES),60)
        return (data.get('answer') is True)==want
    hits,before = [],None
    for r in rows:
        begin,end = r['a']/r['fps'],r['b']/r['fps']
        at,last = begin,None
        while at<end-.05:
            now = await yes(r,at)
            if now and before is False:
                low,high = last if last is not None else begin,at
                while high-low>.12:                     # closer and closer, until about three frames
                    mid = (low+high)/2
                    low,high = (low,mid) if await yes(r,mid) else (mid,high)
                hits.append(r['start']+round((high-begin)*(r['end']-r['start'])/(end-begin)))
            before,last = now,at
            at += step
    return hits

@jarvis_tool('resolve_effect_when','DaVinci Resolve: find a moment in the clips on the open timeline, and add the effect. Also for words: he says money. For example shake when the car hits the wall, or blink when the car leaves the picture.',
             schema(['effect','event'],effect=EFFECTS,event=dict(type='string',minLength=3,maxLength=200,description='What happens, such as: the car leaves the picture'),clips=choice('all','playhead')),'low')
async def resolve_effect_when(effect,event,clips='all'):
    await ready()
    event = event.strip(' .')
    if m := SAYS.match(event):
        subs().program('ffmpeg')
        await tell('Resolve · listening for '+m['words'])
        with tempfile.TemporaryDirectory(prefix='jarvis_res_',ignore_cleanup_errors=True) as temp:
            wav = str(Path(temp)/'timeline.wav')
            found = await side('spoken',900,wav=wav)
            times = spoken_at(await subs().hear(wav,m['words']),m['words'])
        if not times:
            return f"I did not hear {m['words']}, so I changed nothing."
        out = await side('effect',600,effect=effect,where='times',times=times,timeline=found['timeline'])
        return said(effect,out,'where '+event)
    found = await side('line',where=clips)
    rows = found['rows']
    if sum((r['b']-r['a'])/r['fps'] for r in rows)>1200:
        raise Trouble('That is more than 20 minutes of video. Put the playhead on one clip, and say: only in this clip.')
    await tell('Resolve · looking for the moment that '+event)
    exact_ = MOUTH.search(event) and FACE.is_file()
    if exact_:
        hits = []
        for r in rows:
            for at in await asyncio.to_thread(mouths,r):
                hits.append(r['start']+round((at-r['a']/r['fps'])*found['fps']))
    else:
        hits = await moments(rows,event)
    if not hits:
        return f'I did not see a moment that {event}, so I changed nothing.'
    out = await side('effect',600,effect=effect,where='frames',frames=sorted(set(hits)),label=event,timeline=found['timeline'])
    text = said(effect,out,'where '+event)
    if MOUTH.search(event) and not exact_:
        text += ' I judged that from single pictures. Run Resolve-Setup.cmd once, and I follow the lips themselves.'
    return text

@jarvis_tool('resolve_clear_effects','DaVinci Resolve: take the zooms, blinks, shakes and ramps that Maya made off again.',schema(where=choice('playhead','all')),'low')
async def resolve_clear_effects(where='playhead'):
    await ready()
    n = (await side('plain',where=where))['done']
    return f"I took my effects off {many(n,'clip')}." if n else 'There are no effects of mine there.'

@jarvis_tool('resolve_smooth','DaVinci Resolve: smooth slow motion for clips that are slowed down: optical flow with Speed Warp.',schema(where=choice('playhead','all')),'low')
async def resolve_smooth(where='playhead'):
    await ready()
    out = await side('smooth',where=where)
    return f"Optical flow with Speed Warp is on for {many(out['done'],'clip')}. You only see it in clips that are slowed down."

# ---- 5. beats and montages ----

@jarvis_tool('resolve_beats','DaVinci Resolve: find the beats of the music on the open timeline and put markers on them.',schema(every=choice('beat','second beat','bar')),'low')
async def resolve_beats(every='beat'):
    await ready()
    subs().program('ffmpeg')
    out = await side('beats',600,every={'beat':1,'second beat':2,'bar':4}[every])
    return f"{out['song']} has {out['bpm']:g} beats per minute. I put {many(out['markers'],'marker')} on the timeline."

@jarvis_tool('resolve_montage','DaVinci Resolve: a new timeline with a montage or car edit, cut on the beat of a song, with speed ramps. Uses the selected clips, or all videos in the open media pool folder, and the song in it.',
             schema(song=dict(type='string',minLength=1,maxLength=120,description='Part of the name of the song, only when the user names one'),seconds=NUMBER(4,300,'Length. Normally 30.'),
                    every=choice('beat','second beat','bar'),effect=choice('none','zoom','shake'),ramps=dict(type='boolean')),'low')
async def resolve_montage(song='',seconds=30,every='second beat',effect='none',ramps=True):
    await ready()
    subs().program('ffmpeg')
    await tell('Resolve · cutting on the beat')
    out = await side('montage',900,song=song,seconds=seconds,every={'beat':1,'second beat':2,'bar':4}[every],effect=effect,ramps=ramps)
    drop(out)
    text = f"{out['name']} is ready: {many(out['cuts'],'cut')} on the beat of {out['song']}, {out['bpm']:g} beats per minute."
    if out['warp']:
        text += ' The speed ramps use optical flow, and I set the motion estimation of the project to Speed Warp.'
    if out['short']:
        text += f" {many(len(out['short']),'clip')} {'was' if len(out['short'])==1 else 'were'} too short."
    return text+seen(out)+also(out['skipped'])

# ---- 6. memes and sounds ----

def memes():
    return Path((env('RESOLVE_MEMES_DIR','') or '').strip().strip('"') or HOME/'Memes')

def flat(text):
    return re.sub(r'[\W_]','',text.lower())

def pick(said_,files):
    """The file that was meant. A list when it could be more than one."""
    want = flat(said_)
    if not want:
        return []
    same = [f for f in files if flat(f.stem)==want]
    part = same or [f for f in files if want in flat(f.stem) or len(flat(f.stem))>3 and flat(f.stem) in want]
    if part:
        return part
    words = {w for w in re.findall(r'\w+',said_.lower()) if len(w)>2}
    rank = sorted(((len(words&set(re.findall(r'[^\W_]+',f.stem.lower())))+SequenceMatcher(None,want,flat(f.stem)).ratio(),str(f),f) for f in files),reverse=True)
    if rank and rank[0][0]>=.7:
        return [f for r,_,f in rank if rank[0][0]-r<.08]
    return []

@jarvis_tool('resolve_add_meme','DaVinci Resolve: put a meme or sound effect from the Memes folder at the playhead, the picture on V2 and the sound on A2, or the next free track.',
             schema(['name'],name=dict(type='string',minLength=1,maxLength=120),kind=choice('any','sound')),'low')
async def resolve_add_meme(name,kind='any'):
    await ready()
    place = memes()
    if not place.is_dir():
        place.mkdir(parents=True,exist_ok=True)
        return f'I made the folder {place}. Put your memes and sound effects in it, then ask me again.'
    files = [f for f in place.rglob('*') if f.suffix.lower() in (SOUNDS if kind=='sound' else SOUNDS+MOVES+STILLS)]
    found = pick(name,files)
    if not found:
        return f'I have no {name} in {place}.' if files else f'There is nothing in {place} yet.'
    if len(found)>1:
        return 'Which one: '+', '.join(f.stem for f in found[:5])+'?'
    path,length = found[0],0
    if path.suffix.lower() in SOUNDS:
        length = (await subs().probe(path))[0]
    elif path.suffix.lower() in STILLS:
        # Resolve makes every still five seconds long. As a short clip it is two
        made = places.OUTPUT/'Resolve'/f'{path.stem} {int(path.stat().st_mtime)}.mov'
        if not made.is_file():
            made.parent.mkdir(parents=True,exist_ok=True)
            await subs().run('-loop','1','-framerate','30','-t','2','-i',path,'-vf','scale=trunc(iw/2)*2:trunc(ih/2)*2','-c:v','prores_ks','-profile:v','4444','-pix_fmt','yuva444p10le','-qscale:v','14','-y',made)
        path = made
    out = await side('meme',file=str(path),length=length)
    drop(out)
    on = ' and '.join(out[k] for k in ('video','audio') if k in out)
    return f"{found[0].stem} is on {on} at {out['at']}."+seen(out)

@jarvis_tool('resolve_undo','DaVinci Resolve: go back to the copy of the timeline from before the last big cut. The changed timeline stays in the media pool.',schema(),'low')
async def resolve_undo():
    await ready()
    out = await side('undo')
    return f"You are back in {out['name']}. The changed one is still there as {out['changed']}."

# ---- sentences ----

HERE = r'(?: (?:in|from|on|for|to|of|under) (?:this|it|the|my|that)(?: (?:whole |entire )?(?:video|clip|timeline|recording|edit|footage))?)?'
SILENCE = re.compile(rf'(?:cut|remove|delete|clip|trim|take|get rid of)(?: out)?(?: all)?(?: of)?(?: the| my| any)? (?:dead (?:air|spaces?|spots?)|silences?|silent (?:parts?|bits?|spots?)|pauses)(?: out)?{HERE}',re.I)
CAPTION = re.compile(rf'(?:make|add|create|generate|put|do)(?: me)?(?: the| some| a| word[- ]highlighted| highlighted| animated| new| viral)* (?P<kind>plain |normal )?(?:subtitles?|captions?)(?: on)?{HERE}',re.I)
MASK = re.compile(r'(?:(?:mask|cut|key|roto) out (?P<a>.+)|(?:mask|cut|key|roto) (?P<b>.+?) out|(?:isolate|rotoscope) (?P<c>.+))',re.I)
NOT_A_THING = re.compile(r"\b(?:it|that|this|intro|outro|part|parts|section|bit|scene|clip|beginning|end|ending|start|audio|music|sound|voice|noise|seconds?|minutes?|first|last|everything|background|crap)\b",re.I)
FX = r'(?P<fx>zoom(?:s|ing)?(?: in)?|blink(?:s|ing)?|strobe|flash(?:es|ing)?|(?:camera )?shak(?:e|es|ing)|speed ramps?|slow motion|slow(?: it)? down)'
WHEN = re.compile(rf'(?:(?:add|put|make|do|use) )?(?:it )?(?:an? |the |some )?{FX}(?: effect)?,? (?:every time|each time|when(?:ever)?|as soon as|the moment|once)(?: that)? (?P<event>.+)',re.I)
WHERE = re.compile(rf'(?:(?:add|put|make|do|use) )?(?:an? |the |some )?{FX}(?P<effect> effects?)?(?: (?P<where>here|now|at the playhead|(?:on|to) (?:the|every|each) beats?|on (?:the|all|my) markers|(?:on|to) (?:this|the)(?: whole)? clip))?',re.I)
CLEAR = re.compile(r'(?:remove|delete|clear|take off)(?: all)?(?: the| your| my)?(?: resolve)? (?:effects|zooms?|blink(?:s|ing)?(?: effect)?|(?:camera )?shakes?|speed ramps?)(?P<where> everywhere| from (?:all|every) clips?| from the (?:whole )?timeline)?(?: from (?:this|the) clip)?',re.I)
BEATS = re.compile(r'(?:find|detect|mark|analy[sz]e)(?: me)?(?: the| all| all the)? (?:music )?beats?(?: (?:in|of|for|on) (?:the|this|my) (?:music|song|track|timeline))?',re.I)
EDIT = re.compile(r'(?:make|build|create|cut|do)(?: me)?(?: an?| the)? (?:(?:new|quick|short|beat[- ]?synced|fast|cool|sick) )*(?:montage|car (?:edit|montage)|beat[- ]?synced edit|edit (?:to|on) the beat)(?: (?:to|on|with) the (?:beat|music|song))?(?: (?:to|with) (?:the song )?(?P<song>(?!the (?:beat|music|song)\b).+))?',re.I)
MEME = re.compile(r'(?:add|put|drop|insert|throw)(?: in)?(?: the| an?| that| my)? (?P<name>.+?) (?P<kind>meme|sfx|sound effect|sound)(?: (?:in|here|now|at the playhead|on the timeline|in here))?',re.I)
BACK = re.compile(r'(?:undo (?:the |your |that |my )?(?:last )?(?:cuts?|silence cuts?|resolve edits?)|(?:go )?back to (?:the|my) (?:backup|old timeline|timeline backup)|restore (?:the|my) (?:backup|old timeline|timeline))',re.I)
SMOOTH = re.compile(r'(?:make (?:this|it|the slow motion|this clip) (?:buttery )?smooth(?:er)?|(?:use|turn on|enable|apply|add|set) (?:optical flow|speed warp)(?: (?:on|to|for|and) .+)?)',re.I)

TIME = r'(?:\d+:\d\d(?:\.\d+)?|\d+(?:\.\d+)?(?: ?(?:minutes?|min)(?: (?:and )?\d+(?:\.\d+)?)?)?(?: ?(?:seconds?|secs?|s))?)'
def seconds_of(text):
    """0:12, 12 seconds, 1 minute and 5 seconds"""
    if m := re.fullmatch(r'(\d+):(\d\d(?:\.\d+)?)',text.strip()):
        return int(m[1])*60+float(m[2])
    m = re.match(r'(?:(\d+(?:\.\d+)?) ?min\w*(?: and)? ?)?(\d+(?:\.\d+)?)?',text.strip(),re.I)
    return float(m[1] or 0)*60+float(m[2] or 0)

SPAN = re.compile(rf',? (?:from|between)(?: second)? (?P<a>{TIME}) (?:to|until|till|and|through)(?: second)? (?P<b>{TIME})$',re.I)
AT = re.compile(rf',? at(?: second)? (?P<t>{TIME}(?:(?:, and|,| and) {TIME})*)$',re.I)
LONG = re.compile(rf',? for (?P<t>{TIME})$',re.I)
MARKED = re.compile(r',? (?:in |on |at |over |during )?(?:the )?(?:marked (?:part|section|area)|selected part|part (?:that )?i marked|(?:part )?between (?:the )?(?:marks|in and out(?: points?)?))$',re.I)
AMOUNT = re.compile(r',? (?:by |to )?(?P<n>\d+)(?: ?%| percent)$',re.I)
STAY = re.compile(r',? (?:and )?(?:stay(?: (?:there|in|zoomed(?: in)?))?|until the end(?: of the clip)?)$',re.I)
ZOOM = re.compile(r'(?P<slow>slow(?:ly)? )?(?:(?:add|put|make|do) )?(?:an? )?(?P<slow2>slow )?zoom(?: effect)?(?: in)?(?P<slow3> slowly)?(?: (?:on(?:to)?|to|into) (?P<what>.+?))?(?P<slow4> slowly)?(?P<here> here| now| at the playhead| on (?:the|all|my) markers)?',re.I)

def zoom_in(s):
    """Arguments for resolve_zoom, or None. The times are taken off the end first, and what is left is the thing."""
    if not re.search(r'\bzoom\b',s,re.I) or re.search(r'\b(?:when(?:ever)?|every time|beats?|out|page|screen|browser|meeting|call)\b',s,re.I):
        return None
    out,left = {},s
    for _ in range(4):
        for p in (SPAN,AT,LONG,MARKED,AMOUNT,STAY):
            if m := p.search(left):
                if p is SPAN:
                    out.update(start=seconds_of(m['a']),end=seconds_of(m['b']))
                elif p is AT:
                    rows = [seconds_of(t) for t in re.findall(TIME,m['t'],re.I)]
                    out.update(times=rows)
                elif p is LONG:
                    out['length'] = max(.3,min(600,seconds_of(m['t'])))
                elif p is MARKED:
                    out['where'] = 'marked'
                elif p is AMOUNT:
                    out['percent'] = max(5,min(300,int(m['n'])))
                else:
                    out['stay'] = True
                left = left[:m.start()]
                break
    m = ZOOM.fullmatch(left.strip(' ,'))
    if not m or not (out or m['what'] or m['here']):
        return None
    if m['what'] and re.fullmatch(r'(?:the |all |my )*markers',m['what'],re.I):
        out['where'] = 'markers'
    elif m['what']:
        if re.fullmatch(r'(?:this|the|my) (?:clip|part|video|timeline)|it|this|that|the beat',m['what'],re.I):
            if not out:
                return None
        else:
            out['target'] = m['what']
    if any(m[k] for k in ('slow','slow2','slow3','slow4')):
        out['slow'] = True
    if m['here'] and 'marker' in m['here']:
        out['where'] = 'markers'
    return out

def effect_of(word):
    w = word.lower()
    return 'zoom' if 'zoom' in w else 'shake' if 'shak' in w else 'ramp' if 'ramp' in w or 'slow' in w else 'blink'

def parse(text):
    """(tool, arguments) or None. Only asked while Resolve is open."""
    s = re.sub(r'(?:,? (?:in|with|using)(?: davinci)? resolve|^in(?: davinci)? resolve,? )','',phrases.tidy(text),flags=re.I).strip()
    if SILENCE.fullmatch(s):
        return 'resolve_cut_silence',{}
    if m := CAPTION.fullmatch(s):
        return 'resolve_captions',dict(style='plain' if m['kind'] else 'highlight')
    if BACK.fullmatch(s):
        return 'resolve_undo',{}
    if BEATS.fullmatch(s):
        return 'resolve_beats',{}
    if m := EDIT.fullmatch(s):
        return 'resolve_montage',dict(song=m['song']) if m['song'] else {}
    if m := CLEAR.fullmatch(s):
        return 'resolve_clear_effects',dict(where='all' if m['where'] else 'playhead')
    if SMOOTH.fullmatch(s):
        return 'resolve_smooth',{}
    if m := WHEN.fullmatch(s):
        event,here = re.subn(r',? only (?:in|on) this clip$','',m['event'],flags=re.I)
        return 'resolve_effect_when',dict(effect=effect_of(m['fx']),event=event,clips='playhead' if here else 'all')
    if (found := zoom_in(s)) is not None:
        return 'resolve_zoom',found
    if m := AT.search(s) or SPAN.search(s):                 # "shake at 12 seconds", "blink from 5 to 8 seconds"
        if e := WHERE.fullmatch(s[:m.start()]):
            if 'a' in m.groupdict():
                a,b = seconds_of(m['a']),seconds_of(m['b'])
                return ('resolve_effect',dict(effect=effect_of(e['fx']),where='times',times=[a],seconds=max(.2,min(60,b-a)))) if b>a and effect_of(e['fx'])=='blink' else None
            return 'resolve_effect',dict(effect=effect_of(e['fx']),where='times',times=[seconds_of(t) for t in re.findall(TIME,m['t'],re.I)])
    if (m := WHERE.fullmatch(s)) and (m['where'] or m['effect']):
        place = (m['where'] or 'clip').lower()
        return 'resolve_effect',dict(effect=effect_of(m['fx']),where='beats' if 'beat' in place else 'markers' if 'marker' in place else 'clip' if 'clip' in place else 'playhead')
    if m := MEME.fullmatch(s):
        return 'resolve_add_meme',dict(name=m['name'],kind='any' if m['kind'].lower()=='meme' else 'sound')
    if m := MASK.fullmatch(s):
        thing = m['a'] or m['b'] or m['c']
        if not NOT_A_THING.search(thing) and len(thing)<80:
            return 'resolve_cut_out',dict(thing=thing)
    return None

_direct = agent.direct
def direct(text):
    if not registry.away() and len(text)<200:
        found = parse(text)
        if found and running():
            return found
    return _direct(text)
agent.direct = direct

TOOLS = ('resolve_cut_silence','resolve_captions','resolve_cut_out','resolve_effect','resolve_zoom','resolve_effect_when','resolve_clear_effects','resolve_smooth','resolve_beats','resolve_montage','resolve_add_meme','resolve_undo')
registry.PC_ONLY |= set(TOOLS)

def state():
    try:
        return 'on' if running() else 'off'
    except Exception:
        return 'off'

if 'resolve' not in armory.BY:
    armory.CARDS += (armory.Card('resolve','DaVinci Resolve','Cuts, captions, cut-outs, zooms and montages.',TOOLS,state,
                                 'Open DaVinci Resolve Studio with your project. It needs Preferences, System, General, External scripting using: Local.','video edit davinci timeline subtitles silence mask zoom beat montage meme'),)
    armory.BY['resolve'] = armory.CARDS[-1]
