"""Meme edits, in two ways: a timeline that DaVinci Resolve opens, or a finished MP4 from ffmpeg.

Both put a meme and a sound effect over a video at one moment. The originals are only read, and nothing is overwritten.
The timeline is FCPXML 1.9, which the free Resolve also imports: File, Import, Timeline. Everything happens on this PC.
.env: RESOLVE_MEMES_DIR, the folder with memes. It is the same one that resolve_tools uses."""
import re
import sys
import shutil
from fractions import Fraction
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape
import json
import armory
import places
from registry import jarvis_tool,schema
from resolve_side import frames

XML,OUTPUT = str(places.OUTPUT/'Resolve_Timelines'/'jarvis_meme_edit.fcpxml'),str(places.OUTPUT/'Video_Output')
SFX = places.MEDIA/'Assets'/'SFX'
STILL = 2                   # seconds that a picture stays
LONGEST = 3600              # seconds of video
RATES = [Fraction(n) for n in (24,25,30,48,50,60,100,120)]+[Fraction(n*1000,1001) for n in (24,30,60,120)]

def comfy():
    return sys.modules['jarvis_plugin_comfy_tools']
def subs():
    return sys.modules['jarvis_plugin_subtitle_tools']
def resolve():
    return sys.modules['jarvis_plugin_resolve_tools']

# ---- the files ----

def find(text,kinds,what):
    """A file by its whole path, or by its name in the folders with memes, sound effects, own clips and finished videos."""
    text = str(text).strip().strip('"')
    if text.startswith(('\\\\','//')):
        raise ValueError('Only files on this PC.')
    path = Path(text).expanduser()
    if path.is_absolute():
        path = path.resolve()
        if not path.is_file():
            raise ValueError(f'I cannot find the {what} {path}.')
        if path.suffix.lower() not in kinds:
            raise ValueError(f'The {what} must be one of these: '+', '.join(k[1:] for k in kinds)+'.')
        return path
    folders = [f for f in (resolve().memes(),SFX,places.MEDIA/'My_Clips',Path(OUTPUT)) if f.is_dir()]
    found = resolve().pick(path.stem if path.suffix.lower() in kinds else text,[p for f in folders for p in f.rglob('*') if p.suffix.lower() in kinds])
    if not found:
        raise ValueError(f'I cannot find the {what} "{text}". Give its whole path, or put it in {resolve().memes()}.')
    if len(found)>1:
        raise ValueError(f'Which {what}: '+', '.join(p.stem for p in found[:5])+'?')
    return found[0]

def files(base,meme,sfx):
    r = resolve()
    return (find(base,r.MOVES,'video'),find(meme,r.MOVES+r.STILLS+('.gif',),'meme') if (meme or '').strip() else None,
            find(sfx,r.SOUNDS+r.MOVES,'sound effect') if (sfx or '').strip() else None)

async def look(path):
    """What ffprobe sees: size as it is shown, frames a second, seconds, sound and the timecode it starts at."""
    data = json.loads(await subs().run('-show_streams','-show_format','-of','json',path,name='ffprobe',limit=60))
    rows = data.get('streams') or []
    picture = next((s for s in rows if s.get('codec_type')=='video' and not (s.get('disposition') or {}).get('attached_pic')),None)
    sound = next((s for s in rows if s.get('codec_type')=='audio'),None)
    seconds = lambda *v:next((float(x) for x in v if re.fullmatch(r'\d+(?:\.\d+)?',str(x)) and float(x)>0),0.)
    whole = (data.get('format') or {}).get('duration')
    out = dict(path=path,name=path.stem,picture=bool(picture),sound=bool(sound),seconds=seconds((picture or sound or {}).get('duration'),whole),
               rate=int((sound or {}).get('sample_rate') or 48000),channels=int((sound or {}).get('channels') or 2),fps=Fraction(30),size=(0,0),start=0)
    if picture:
        size = int(picture.get('width') or 0),int(picture.get('height') or 0)
        # A phone films lying down and only writes down how it was held
        turned = next((abs(int(float(d['rotation']))) for d in picture.get('side_data_list') or [] if 'rotation' in d),0)
        out['size'] = size[::-1] if turned%180==90 else size
        speed = [Fraction(v) for v in (picture.get('avg_frame_rate'),picture.get('r_frame_rate')) if re.fullmatch(r'\d+/[1-9]\d*',str(v)) and not str(v).startswith('0/')]
        if speed:
            near = min(RATES,key=lambda r:abs(r-speed[0]))
            out['fps'] = near if abs(near-speed[0])<near/50 else speed[0].limit_denominator(1001)
        code = next((t for s in [data.get('format') or {},*rows] if (t := (s.get('tags') or {}).get('timecode'))),'')
        if re.fullmatch(r'\d\d:\d\d:\d\d[:;.]\d\d',code):
            out['start'] = frames(code.replace('.',';'),float(out['fps']),';' in code or '.' in code)
    return out

async def check(base,at):
    if comfy().playing():
        raise RuntimeError('Not while '+comfy().playing()+'. This needs the processor.')
    v = await look(base)
    if not v['picture'] or not v['seconds'] or not all(v['size']):
        raise ValueError(f'There is no picture in {base.name}.')
    if v['seconds']>LONGEST:
        raise ValueError('That video is longer than an hour. Cut it first.')
    if at>=v['seconds']:
        raise ValueError(f"The video is only {v['seconds']:.1f} seconds long, so nothing can start at {at:g}.")
    return v

# ---- the timeline ----

async def movie(path):
    """Resolve makes every picture five seconds long and does not open a GIF. As a short clip with its transparency both are fine."""
    if path.suffix.lower() not in resolve().STILLS+('.gif',):
        return path
    made = resolve().HOME/'Resolve'/f'{path.stem} {int(path.stat().st_mtime)}.mov'
    if not made.is_file():
        made.parent.mkdir(parents=True,exist_ok=True)
        still = () if path.suffix.lower()=='.gif' else ('-loop','1','-framerate','30','-t',STILL)
        part = made.with_suffix('.part.mov')
        try:
            await subs().run(*still,'-i',path,'-vf','fps=30,scale=trunc(iw/2)*2:trunc(ih/2)*2','-c:v','prores_ks','-profile:v','4444','-pix_fmt','yuva444p10le','-qscale:v','14','-y',part)
            part.replace(made)
        finally:
            part.unlink(missing_ok=True)
    return made

def time(value):
    """Seconds as FCPXML writes them: 3s or 1001/24000s"""
    value = Fraction(value)
    return f'{value.numerator}s' if value.denominator==1 else f'{value.numerator}/{value.denominator}s'

def q(text):
    return escape(str(text),{'"':'&quot;'})

def fcpxml(base,at,meme=None,sfx=None,name='Jarvis meme edit'):
    """The timeline as FCPXML 1.9. All times are whole frames of the base video."""
    fps = base['fps']
    whole = lambda s:max(1,int(Fraction(s).limit_denominator(100000)*fps+Fraction(1,100)))
    begin = Fraction(base['start'])/fps
    resources,clips = '',{}
    for key,v in (('base',base),('meme',meme),('sfx',sfx)):
        if not v:
            continue
        shape = ''
        if v['picture'] and key!='sfx':
            resources += f'<format id="{key}_f" frameDuration="{time(1/v["fps"])}" width="{v["size"][0]}" height="{v["size"][1]}"/>'
            shape = f' hasVideo="1" format="{key}_f"'
        if v['sound']:
            shape += f' hasAudio="1" audioSources="1" audioChannels="{v["channels"]}" audioRate="{v["rate"]}"'
        start = time(Fraction(v['start'])/v['fps'])
        length = time(Fraction(int(Fraction(v['seconds']).limit_denominator(100000)*v['fps']+Fraction(1,100)),1)/v['fps']) if v['picture'] else time(Fraction(round(v['seconds']*v['rate']),v['rate']))
        address = 'file:///'+quote(str(v['path']).replace('\\','/').lstrip('/'),safe='/:')
        resources += f'<asset id="{key}" name="{q(v["path"].name)}" start="{start}" duration="{length}"{shape}><media-rep kind="original-media" src="{q(address)}"/></asset>'
        clips[key] = f'ref="{key}" name="{q(v["path"].name)}" start="{start}" duration="{time(Fraction(whole(v["seconds"]))/fps)}"'
    there = time(begin+Fraction(round(Fraction(at).limit_denominator(100000)*fps))/fps)
    more = ''
    if sfx:
        more += f'<asset-clip {clips["sfx"]} lane="-1" offset="{there}" audioRole="effects"/>'
    if meme:
        more += f'<asset-clip {clips["meme"]} lane="1" offset="{there}" format="meme_f"'+(' audioRole="dialogue"' if meme['sound'] else '')+'/>'
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE fcpxml>\n<fcpxml version="1.9">'
            f'<resources>{resources}</resources><library><event name="Jarvis"><project name="{q(name)}">'
            f'<sequence format="base_f" duration="{time(Fraction(whole(base["seconds"]))/fps)}" tcStart="0s" tcFormat="NDF" audioLayout="stereo" audioRate="48k"><spine>'
            f'<asset-clip {clips["base"]} offset="0s" format="base_f"'+(' audioRole="dialogue"' if base['sound'] else '')+f'>{more}</asset-clip>'
            '</spine></sequence></project></event></library></fcpxml>\n')

PATH = lambda text:dict(type='string',maxLength=500,description=text+' Whole path, or its name when it is in the folder with memes or sound effects')
MOMENT = dict(type='number',minimum=0,maximum=LONGEST,description='Second of the video at which they start')

@jarvis_tool('create_davinci_meme_timeline','Make a timeline file (.fcpxml) for DaVinci Resolve, also the free version: the video on V1, a meme on V2 and a sound effect on A2 at the same moment. '
             'The user opens it himself with File, Import, Timeline. For an edit in the timeline that is open in Resolve Studio use resolve_add_meme.',
             schema(['base_video_path'],base_video_path=PATH('The video.'),meme_clip_path=PATH('The meme.'),sfx_path=PATH('The sound effect.'),insert_at_seconds=MOMENT,
                    output_xml_path=dict(type='string',maxLength=300,description=f'Leave out for {XML}')),'low')
async def create_davinci_meme_timeline(base_video_path: str,meme_clip_path: str = None,sfx_path: str = None,insert_at_seconds: float = 3.0,output_xml_path: str = XML):
    """Writes the .fcpxml and returns its path."""
    base,meme,sfx = files(base_video_path,meme_clip_path,sfx_path)
    video = await check(base,insert_at_seconds)
    path = Path((output_xml_path or XML).strip().strip('"'))
    if path.suffix.lower()!='.fcpxml':
        raise ValueError('The timeline file must end in .fcpxml.')
    folder = comfy().folder(path.parent)
    meme = await look(await movie(meme)) if meme else None
    sfx = await look(sfx) if sfx else None
    if meme and not meme['picture']:
        raise ValueError(f"There is no picture in {meme['path'].name}.")
    if sfx and not sfx['sound']:
        raise ValueError(f"There is no sound in {sfx['path'].name}.")
    path = comfy().free_name(folder/path.name)
    path.write_text(fcpxml(video,insert_at_seconds,meme,sfx,path.stem.replace('_',' ')),encoding='utf-8')
    return f'The timeline is in {path}. In DaVinci Resolve choose File, Import, Timeline, or Ctrl+Shift+I, and pick that file.'

# ---- the finished video ----

def graph(video,at,meme,sfx,green):
    """(filter, inputs after the video). Times in seconds; the video keeps its length."""
    w,h = (n//2*2 for n in video['size'])
    fps = min(video['fps'],Fraction(60))
    parts,inputs = [f'[0:v:0]fps={fps},scale={w}:{h},setsar=1[base]'],[]
    sounds = ['[0:a:0]aresample=48000,aformat=channel_layouts=stereo,apad[a0]' if video['sound'] else 'anullsrc=r=48000:cl=stereo[a0]']
    late = f'adelay={round(at*1000)}:all=1'
    if meme:
        n = 1
        inputs += (['-loop','1','-framerate','30','-t',STILL] if meme['still'] else [])+['-i',meme['path']]
        key = 'colorkey=0x00FF00:0.25:0.1,' if green else ''
        # Whole in the middle, as large as fits. A meme of the same shape fills the picture
        parts += [f'[{n}:v:0]setpts=PTS-STARTPTS,fps={fps},format=rgba,{key}scale={w}:{h}:force_original_aspect_ratio=decrease,setsar=1,setpts=PTS+{at:.4f}/TB[meme]',
                  '[base][meme]overlay=(W-w)/2:(H-h)/2:eof_action=pass,format=yuv420p[v]']
        if meme['sound']:
            sounds.append(f'[{n}:a:0]aresample=48000,aformat=channel_layouts=stereo,{late}[a{len(sounds)}]')
    else:
        parts.append('[base]format=yuv420p[v]')
    if sfx:
        n = 2 if meme else 1
        inputs += ['-i',sfx['path']]
        sounds.append(f'[{n}:a:0]aresample=48000,aformat=channel_layouts=stereo,{late}[a{len(sounds)}]')
    mix = ''.join(f'[a{k}]' for k in range(len(sounds)))+f'amix=inputs={len(sounds)}:duration=first:normalize=0,alimiter=limit=0.95:level=0[a]'
    return ';'.join(parts+sounds+[mix]),inputs

@jarvis_tool('quick_meme_render','Make a finished MP4 at once with ffmpeg: put a meme over a video at one moment and mix a sound effect in. chroma_key_green takes the green background of the meme away. '
             'The original video stays as it is. Returns the path. It does not post anything.',
             schema(['base_video_path'],base_video_path=PATH('The video.'),meme_video_path=PATH('The meme.'),sfx_path=PATH('The sound effect.'),trigger_second=MOMENT,
                    chroma_key_green=dict(type='boolean',description='true when the meme has a green screen'),output_dir=dict(type='string',maxLength=300,description=f'Leave out for {OUTPUT}')),'low')
async def quick_meme_render(base_video_path: str,meme_video_path: str = None,sfx_path: str = None,trigger_second: float = 3.0,chroma_key_green: bool = False,output_dir: str = OUTPUT):
    """Renders <video>_meme.mp4 in output_dir and returns its path."""
    base,meme,sfx = files(base_video_path,meme_video_path,sfx_path)
    if not meme and not sfx:
        raise ValueError('Tell me which meme or which sound effect to put in.')
    video = await check(base,trigger_second)
    folder = comfy().folder(output_dir or OUTPUT)
    meme = dict(await look(meme),still=meme.suffix.lower() in resolve().STILLS) if meme else None
    sfx = await look(sfx) if sfx else None
    if meme and not meme['picture']:
        raise ValueError(f"There is no picture in {meme['path'].name}.")
    if sfx and not sfx['sound']:
        raise ValueError(f"There is no sound in {sfx['path'].name}.")
    await comfy().tell('Meme · rendering')
    s = subs()
    wires,inputs = graph(video,trigger_second,meme,sfx,chroma_key_green)
    path = comfy().free_name(folder/(base.stem+'_meme.mp4'))
    part = path.with_suffix('.part.mp4')
    try:
        await s.run('-i',base,*inputs,'-filter_complex',wires,'-map','[v]','-map','[a]','-t',f"{video['seconds']:.3f}",*s.H264,*s.AAC,'-movflags','+faststart','-y',part)
        length,_,_ = await s.probe(part)
        if abs(length-video['seconds'])>.5:
            raise RuntimeError('The video came out with the wrong length, so I did not keep it.')
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)
    return f'Your video is ready: {path}'

def state():
    return 'on' if shutil.which('ffmpeg') and shutil.which('ffprobe') else 'off'

if 'meme_editor' not in armory.BY:
    armory.CARDS += (armory.Card('meme_editor','Meme Editor','Memes over a video, as MP4 or for DaVinci.',('create_davinci_meme_timeline','quick_meme_render'),state,
                                 'Install ffmpeg once with: winget install Gyan.FFmpeg. Then start Maya again.','meme green screen fcpxml resolve timeline sfx'),)
    armory.BY['meme_editor'] = armory.CARDS[-1]

def parse(text: str):
    return None

