"""Subtitles for short videos: an .srt for DaVinci Resolve, and large captions where the spoken word lights up.

Everything happens on this PC and on the processor, so the graphics card stays free: faster-whisper hears the words, ffmpeg makes the picture."""
import asyncio
import contextlib
import difflib
import json
import re
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
import armory
import hearing
import team
import visual
from registry import jarvis_tool,schema

WIDTH,HEIGHT = 1080,1920
VIDEOS = ('.mp4','.mov','.mkv','.webm','.m4v','.avi')
LONGEST = 3600          # seconds of video
GROUP = 3               # words on the screen at a time
QUIET = getattr(subprocess,'CREATE_NO_WINDOW',0)|getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS',0)

# ---- ffmpeg ----

def program(name='ffmpeg'):
    found = shutil.which(name)
    if not found:
        raise RuntimeError(f'I need {name} for that. Install it once with: winget install Gyan.FFmpeg. Then start Maya again.')
    return found

async def run(*args,cwd=None,name='ffmpeg',limit=3600):
    """ffmpeg or ffprobe, stopped at once when the request is stopped. Returns what it printed."""
    start = ('-hide_banner','-nostdin','-loglevel','error') if name=='ffmpeg' else ('-v','error')
    proc = await asyncio.create_subprocess_exec(program(name),*start,*map(str,args),cwd=cwd,creationflags=QUIET,
                                                stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        out,problem = await asyncio.wait_for(proc.communicate(),limit)
    except asyncio.TimeoutError:
        raise RuntimeError(f'{name} took longer than {limit//60} minutes, so I stopped it.') from None
    finally:
        if proc.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                proc.kill()
            await asyncio.shield(proc.wait())
    if proc.returncode:
        raise RuntimeError(f'{name} could not do it: '+(problem.decode('utf-8','replace').strip()[-400:] or f'code {proc.returncode}'))
    return out.decode('utf-8','replace')

async def probe(path):
    """(seconds, has a picture, has sound)"""
    data = json.loads(await run('-show_entries','format=duration:stream=codec_type:stream_disposition=attached_pic','-of','json',path,name='ffprobe',limit=60))
    rows = data.get('streams') or []
    picture = any(r.get('codec_type')=='video' and not (r.get('disposition') or {}).get('attached_pic') for r in rows)
    try:
        length = float((data.get('format') or {}).get('duration') or 0)
    except ValueError:
        length = 0
    return length,picture,any(r.get('codec_type')=='audio' for r in rows)

# A picture of any shape on a standing 9:16 screen: whole in front, and filled up behind with a blurred copy.
UPRIGHT = (f'split[a][b];[a]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,gblur=sigma=8,scale={WIDTH}:{HEIGHT},setsar=1[back];'
           f'[b]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1[front];[back][front]overlay=(W-w)/2:(H-h)/2')
H264 = ('-c:v','libx264','-preset','veryfast','-crf','19','-pix_fmt','yuv420p')
AAC = ('-c:a','aac','-b:a','192k','-ar','48000')

# ---- the words ----

def _hear(sound,hint,stop):
    model,_ = hearing.long_model()          # on the processor with int8, and half of its cores
    found,_ = model.transcribe(str(sound),word_timestamps=True,vad_filter=True,beam_size=5,condition_on_previous_text=False,initial_prompt=hint[:600] or None)
    rows = []
    for part in found:
        if stop.is_set():
            return []
        for w in part.words or []:
            text = w.word.strip()
            if not text:
                continue
            if rows and not w.word[:1].isspace() and re.match(r"[-'’%.,]",text):
                rows[-1] = rows[-1][0],float(w.end),rows[-1][2]+text        # "twenty" "-five" is one word on the screen
            else:
                rows.append((float(w.start),float(w.end),text))
    return rows

async def hear(path,hint=''):
    """[(start, end, word)] of what is said in a file."""
    stop = threading.Event()
    with tempfile.TemporaryDirectory(prefix='jarvis_sub_',ignore_cleanup_errors=True) as temp:
        sound = Path(temp)/'sound.wav'
        await run('-i',path,'-map','0:a:0','-vn','-ac','1','-ar','16000','-y',sound)
        try:
            return tidy(await asyncio.to_thread(_hear,sound,hint,stop))
        finally:
            stop.set()

def tidy(rows):
    """In order, never on top of each other, and each word long enough to see."""
    out = []
    for start,end,text in rows:
        start = max(start,out[-1][1] if out else 0)
        out.append((start,max(end,start+.06),text))
    return out

def plain(word):
    return re.sub(r'[^\w]','',word.lower())

def fit(heard,text):
    """The words of a text that is known, at the times where they were heard. So names are spelled as in the script."""
    words = [w for w in text.split() if plain(w)]
    if not heard or not words:
        return heard
    out = []
    for kind,a,b,c,d in difflib.SequenceMatcher(None,[plain(h[2]) for h in heard],[plain(w) for w in words],autojunk=False).get_opcodes():
        if kind=='equal':
            out += [(heard[a+n][0],heard[a+n][1],words[c+n]) for n in range(b-a)]
        elif c<d:
            # Heard differently, or not at all: share the time between the words around it, by length
            start = heard[a][0] if a<b else heard[a-1][1] if a else 0
            end = heard[b-1][1] if a<b else heard[a][0] if a<len(heard) else start+.3*(d-c)
            total,at = sum(len(w) for w in words[c:d]),start
            for w in words[c:d]:
                step = max(0,end-start)*len(w)/total
                out.append((at,at+step,w))
                at += step
    return tidy(out)

# ---- .srt ----

def stamp(seconds,dot=','):
    ms = max(0,round(seconds*1000))
    return f'{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d}{dot}{ms%1000:03d}'

def lines(rows,letters=42,longest=4.0):
    """Words -> [(start, end, text)] for reading: a new line after a sentence, a pause, or when it is full."""
    out,now = [],[]
    def close():
        if now:
            out.append((now[0][0],now[-1][1],' '.join(w[2] for w in now)))
            now.clear()
    for row in rows:
        if now and (row[0]-now[-1][1]>.6 or row[1]-now[0][0]>longest or len(' '.join(w[2] for w in now))+1+len(row[2])>letters):
            close()
        now.append(row)
        if re.search(r'[.!?…]["”’)]*$',row[2]):
            close()
    close()
    return out

def srt(rows):
    return '\n'.join(f'{n}\n{stamp(a)} --> {stamp(b)}\n{text}\n' for n,(a,b,text) in enumerate(lines(rows),1))

# ---- .ass ----

HEAD = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {WIDTH}
PlayResY: {HEIGHT}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Viral,Arial Black,92,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,8,2,5,70,70,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
YELLOW,WHITE = r'{\1c&H00FFFF&}',r'{\1c&HFFFFFF&}'         # ASS writes blue, green, red
PLACE = r'\an5\pos(540,1240)'       # in the middle, a little under the centre, and above the buttons and text of TikTok

def moment(seconds):
    cs = max(0,round(seconds*100))
    return f'{cs//360000}:{cs//6000%60:02d}:{cs//100%60:02d}.{cs%100:02d}'

def groups(rows,most=GROUP,letters=20):
    """Up to three words at a time. A sentence or a pause always starts a new group."""
    out = []
    for row in rows:
        last = out[-1] if out else None
        if last and len(last)<most and row[0]-last[-1][1]<.5 and not re.search(r'[.!?…:]["”’)]*$',last[-1][2]) and sum(len(w[2])+1 for w in last)+len(row[2])<=letters:
            last.append(row)
        else:
            out.append([row])
    return out

def ass(rows):
    """One line for every word: the whole group in capitals, with this word in yellow."""
    out,every = [],groups(rows)
    for g,group in enumerate(every):
        # A brace or backslash would be a command for the subtitle program
        shown = [re.sub(r'[{}\\]','',w[2]).strip(' ,;"“”').upper() for w in group]
        size = min(92,int(92*13/max(13,*map(len,shown))))
        after = every[g+1][0][0] if g+1<len(every) else group[-1][1]+.4
        for n,word in enumerate(group):
            # Until the next word begins, so nothing flickers in between
            end = group[n+1][0] if n+1<len(group) else min(after,word[1]+.4)
            if moment(end)<=moment(word[0]):
                continue
            text = ' '.join((YELLOW+s+WHITE) if k==n else s for k,s in enumerate(shown))
            out.append(f'Dialogue: 0,{moment(word[0])},{moment(end)},Viral,,0,0,0,,{{{PLACE}\\fs{size}}}{text}')
    return HEAD+'\n'.join(out)+'\n'

# ---- the tool ----

def names(video,*endings):
    """Paths next to the video that do not exist yet, all with the same number: clip.srt, or clip (2).srt. Never over an .srt that was edited."""
    n = 1
    while True:
        more = f' ({n})' if n>1 else ''
        paths = [video.with_name(video.stem+more+e) for e in endings]
        if not any(p.exists() for p in paths):
            return paths
        n += 1

def source(text):
    text = text.strip().strip('"')
    path = Path(text).expanduser()
    if text.startswith(('\\\\','//')) or not path.is_absolute():
        raise ValueError('Give the whole path of a video on this PC, such as D:\\Videos\\clip.mp4.')
    path = path.resolve()
    if path.suffix.lower() not in VIDEOS:
        raise ValueError('I can do '+', '.join(v[1:] for v in VIDEOS)+' files.')
    if not path.is_file():
        raise ValueError('I cannot find that video.')
    return path

@jarvis_tool('add_viral_subtitles',"Write down what is said in a video on this PC and make subtitles: an .srt file next to it for DaVinci Resolve, and large captions with the spoken word in yellow. "
             'burn_in true also makes a new 1080x1920 MP4 with the captions in the picture; false makes only the subtitle files. The video itself is not changed.',
             schema(['video_path'],video_path=dict(type='string',minLength=1,maxLength=500,description='Whole path of the video'),burn_in=dict(type='boolean')),'low')
async def add_viral_subtitles(video_path: str,burn_in: bool = True):
    if team.game or team.gaming:
        raise RuntimeError('Not while you are gaming. This needs most of the processor.')
    video = source(video_path)
    emit = visual.out.get()
    async def tell(text):
        if emit:
            with contextlib.suppress(Exception):
                await emit('log',text)
    length,picture,sound = await probe(video)
    if not sound:
        raise ValueError('That video has no sound, so there is nothing to write down.')
    if burn_in and not picture:
        raise ValueError('There is no picture in that file.')
    if length>LONGEST:
        raise ValueError('That video is longer than an hour. Cut it first.')
    await tell('Subtitles · listening')
    rows = await hear(video)
    if not rows:
        raise RuntimeError('I heard no speech in that video, so I made no subtitles.')
    captions = ass(rows)
    paths = names(video,'.srt','.ass',*(['_captioned.mp4'] if burn_in else []))
    paths[0].write_text(srt(rows),encoding='utf-8')
    paths[1].write_text(captions,encoding='utf-8')
    made = dict(srt=str(paths[0]),ass=str(paths[1]),words=len(rows))
    if burn_in:
        await tell('Subtitles · putting them in the picture')
        with tempfile.TemporaryDirectory(prefix='jarvis_sub_',ignore_cleanup_errors=True) as temp:
            # ffmpeg reads the captions from its own folder, because a Windows path does not fit in a filter
            (Path(temp)/'c.ass').write_text(captions,encoding='utf-8')
            part = paths[2].with_suffix('.part.mp4')
            try:
                await run('-i',video,'-filter_complex',f'[0:v:0]{UPRIGHT},ass=c.ass[v]','-map','[v]','-map','0:a:0',*H264,*AAC,'-movflags','+faststart','-y',part,cwd=temp)
                part.replace(paths[2])
            finally:
                part.unlink(missing_ok=True)
        made['video'] = str(paths[2])
    return json.dumps(made,ensure_ascii=False)

def state():
    return 'on' if armory.has('faster_whisper')()=='on' and shutil.which('ffmpeg') else 'off'

if 'subtitles' not in armory.BY:
    armory.CARDS += (armory.Card('subtitles','Subtitles','Captions in a video, and .srt for DaVinci.',('add_viral_subtitles',),state,
                                 'Install ffmpeg once with: winget install Gyan.FFmpeg. Then start Maya again.','captions srt resolve video tiktok'),)
    armory.BY['subtitles'] = armory.CARDS[-1]

def parse(text: str):
    return None

