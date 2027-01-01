"""Maya sings: "Maya, sing", "sing Light Up Your Screen", "which songs do you know".

A song is a folder in Data/output/Songs, with three files that are made beforehand:
- song.wav: what is heard, voice and music. vocals.wav: only her voice, just as long, for the mouth of the avatar.
- song.json: {"title": "...", "rights": "own", "bpm": 100, "lyrics": [{"at": 4.2, "line": "..."}]}
rights is own, licensed or free when the song may be on a stream. Anything else she sings only while nobody is live.
Stop, any command, the microphone, the sound button and the seizure log end a song at once, like every sentence she says.
"""
import asyncio
import json
import random
import re
import time
from pathlib import Path
import stage
import places
from registry import jarvis_tool,schema

FOLDERS = [places.OUTPUT/'Songs']
PUBLIC,LONGEST = ('own','licensed','free'),420

class Aloud(str):
    """An answer that is only shown: agent.py does not read it out."""
    aloud = True

def songs():
    """{title in small letters: song} of every folder that is complete."""
    out = {}
    for folder in FOLDERS:
        for file in sorted(folder.glob('*/song.json')) if folder.is_dir() else ():
            try:
                row = json.loads(file.read_text('utf-8'))
                if all((file.parent/n).is_file() for n in ('song.wav','vocals.wav')):
                    out.setdefault(plain(row['title']),dict(row,home=file.parent))
            except (OSError,ValueError,KeyError,TypeError):
                pass
    return out

def plain(text):
    return ' '.join(re.sub(r"[^\w' ]",' ',str(text).lower()).split())

def load(song):
    """(everything, only the voice, rate), mono."""
    import numpy as np
    import soundfile as sf
    (full,rate),(voice,other) = (sf.read(str(song['home']/n),dtype='float32',always_2d=True) for n in ('song.wav','vocals.wav'))
    if other!=rate or len(full)>rate*LONGEST:
        raise ValueError('song.wav and vocals.wav need the same rate, and at most seven minutes.')
    size = max(len(full),len(voice))+int(rate*.2)      # the player needs a little silence at the end
    return *(np.pad(x.mean(axis=1),(0,size-len(x))) for x in (full,voice)),rate

async def _along(song):
    """While she sings: a move on every eighth beat, and the lyrics as subtitles when a stream is on."""
    body,since,step = stage.find('maya_vtuber'),time.monotonic(),480/max(40,song.get('bpm',110))
    rows = [(n*step,'move',('nod','tilt','bounce')[n%3]) for n in range(int(LONGEST/step))]
    rows += [(l['at'],'line',l['line']) for l in song.get('lyrics',[])] if stage.live() else []
    for at,kind,what in sorted(rows):
        await asyncio.sleep(max(0,at-(time.monotonic()-since)))
        if kind=='line':
            await asyncio.to_thread(stage.show,song['title'],what)
        elif body:
            body.set_avatar_reaction(text=song['title'],mood='happy',gesture=what,duration=step)

async def perform(song):
    """'said' when all of it was heard, else why not."""
    full,voice,rate = await asyncio.to_thread(load,song)
    end = await stage.say(f'This one is called {song["title"]}.','happy','bounce',own=True,label='')
    if end!='said':
        return end               # she was stopped, or the sound is off
    shown = stage.live()
    try:
        return await stage.sing(full,rate,voice,during=_along(song))
    finally:
        if shown:
            await asyncio.to_thread(stage.show,'','')

ASK = re.compile(r"(?:(?:hey |ok(?:ay)? )?maya\b[,.!]? ?|please |now |can you |could you |will you |would you |i want you to )*sing(?: (?:for |to )?(?:us|me|chat|the chat|everyone|the stream))?"
                 r"(?: (?:(?:the|your) song )?(?P<n>.{1,60}?))?(?: (?:for|to) (?:us|me|chat|the chat|everyone|the stream))?(?: now| please)*",re.I)
LIST = re.compile(r"(?:(?:hey )?maya\b[,.!]? ?)?(?:what|which) songs? (?:do you know|can you sing)|(?:(?:hey )?maya\b[,.!]? ?)?(?:list|show)(?: me)? your songs",re.I)
ANY = {'','a song','song','something','anything','a little song','one of your songs','your song','a song please','again','it','it again','that again','that song again','live'}
def parse(text):
    s = ' '.join(str(text).split()).strip(' .?!')
    if LIST.fullmatch(s):
        return 'maya_songs',{}
    m = ASK.fullmatch(s)
    if not m:
        return None
    wanted = plain(m['n'] or '')
    return 'maya_sing',dict(title='' if wanted in ANY else wanted)

@jarvis_tool('maya_songs','Which songs Maya can sing.',schema(),'low')
async def maya_songs():
    rows = [s['title'] for s in (await asyncio.to_thread(songs)).values()]
    return 'I can sing '+', '.join(rows)+'.' if rows else 'I have no songs yet.'

_jobs = set()
@jarvis_tool('maya_sing','Let Maya sing one of her recorded songs, by title. Empty: she picks one.',schema((),title=dict(type='string',maxLength=100)),'low')
async def maya_sing(title=''):
    rows = await asyncio.to_thread(songs)
    if not rows:
        return 'I have no songs yet.'
    song = rows.get(plain(title)) or (None if plain(title) not in ANY else random.choice([s for s in rows.values() if not stage.live() or s.get('rights') in PUBLIC] or [*rows.values()]))
    if not song:
        return 'I don\'t know that one yet. I can sing '+', '.join(s['title'] for s in rows.values())+'.'
    if stage.live() and song.get('rights') not in PUBLIC:
        return f'I can\'t sing {song["title"]} while we are live, because its rights are not marked as own, licensed or free.'
    async def later():
        await asyncio.sleep(.5)  # this command ends first, so that the next one can already come during the song
        await perform(song)
    def done(job):
        _jobs.discard(job)
        if not job.cancelled() and job.exception():
            stage.problem('song',job.exception())
    job = asyncio.ensure_future(later())
    _jobs.add(job)
    job.add_done_callback(done)
    return Aloud(f'Singing {song["title"]}.')
