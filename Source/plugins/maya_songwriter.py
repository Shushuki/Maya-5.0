"""Maya writes her own songs: "Maya, write a song about cats", "make a sad song about Mondays", "write a song".

She makes the words with the local brain and the melody and the music with python/songwriter.py. Then singer/sing.py sings them, in a program of
its own that gives way to everything else. That takes minutes, so she says when the song is ready, and sings it. While she is live she only tells.
Nothing of this runs during a game: it stops when one starts, and goes on after it.
Also: "is your song ready", "stop writing the song", "sing your new song", "sing the song about cats", "forget the song Cat King".
Every line passes the same two checks as what she says on a stream, so her songs have the rights "own" and may be sung there.
engine.json in the folder Singer says how the singer starts: {"card": ["python.exe", "-B", "gpu.py"], "cpu": ["python.exe"]}. The graphics card takes about
a minute and the processor about five. While she is live, or when the card has no room, it is the processor.
"""
import asyncio
import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path
import songwriter
import stage
import team
import places
from registry import jarvis_tool,schema

HOME,SINGER = places.MEDIA/'Singer',Path(__file__).resolve().parent.parent/'singer'
OWN = 'something from your own life inside the computer that nobody has made a song about yet'
WAYS = dict(card=(['--device','cuda','--steps','24','--takes','3'],1200),cpu=(['--device','cpu','--steps','12'],3600))   # arguments, longest time in seconds
WAIT = 5                         # seconds between two looks at whether a game is over, or whether she can speak
now = None                       # the song she works on: dict(about, step, since, job, stop)

def karaoke():
    return stage.find('maya_karaoke')

def engine():
    """How the singer is started, or None when it is not installed."""
    try:
        own = places.STATE/'engine.json'
        row = json.loads((own if own.is_file() else HOME/'engine.json').read_text('utf-8'))
        for way in ('card','cpu'):           # gpu.py is a part of this program, also when the file names another folder
            if isinstance(row.get(way),list):
                row[way] = [str(SINGER/'gpu.py') if str(a).replace('\\','/').endswith('/gpu.py') else a for a in row[way]]
        row = {k:v for k,v in row.items() if k not in WAYS or Path(v[0]).is_file()}
        return row if any(k in row for k in WAYS) and (HOME/'model.pt').is_file() and (SINGER/'sing.py').is_file() else None
    except (OSError,ValueError,KeyError,TypeError):
        return None

def playing():
    return bool(team.game or team.gaming)

async def log(text):
    sess = stage.session()
    if sess:
        try:
            await sess.emit('log','New song · '+text)
        except Exception:
            pass                 # the page may be closed

# ---- making it ----

async def quiet():
    """Wait until no game runs and the user needs nothing from her."""
    while playing() or stage.called():
        await asyncio.sleep(WAIT if playing() else .3)

async def patient(call):
    """One question to the brain. A command of the user comes first, then it is asked again. A fault of the brain gets two more tries."""
    faults = 0
    for _ in range(60):
        await quiet()
        try:
            return await call()
        except stage.Interrupted:
            continue
        except Exception:
            faults += 1
            if faults>2:
                raise
            await asyncio.sleep(WAIT)
    raise TimeoutError('The brain was busy all the time.')

async def words(about,mood):
    async def ask(messages,form,temperature,tokens):
        return await patient(lambda:stage.ask(messages,form,temperature,tokens,seconds=90))
    async def check(text):
        return await patient(lambda:stage.allowed(text))
    home = karaoke()
    taken = set(await asyncio.to_thread(home.songs)) if home else set()
    return await songwriter.write(about,ask,check,mood,taken=taken)

def slug(title,folder):
    name = '-'.join(re.findall('[a-z0-9]+',title.lower()))[:40] or 'song'
    return next(folder/n for n in (name,*(f'{name}-{k}' for k in range(2,999))) if not (folder/n).exists())

class Failed(RuntimeError):
    pass

async def sing(folder,how,mine):
    """Run the singer until the song is there. A game stops it, and afterwards it goes on with the part it was at."""
    ways = [w for w in WAYS if w in how]
    while True:
        while playing():
            mine['step'] = 'waiting until your game is over'
            await asyncio.sleep(WAIT)
        mine['step'] = 'singing it'
        way = next((w for w in ways if w!='card' or not stage.live()),ways[0])
        rows = []
        with open(folder/'singer.log','ab') as errors:
            run = subprocess.Popen([*how[way],str(SINGER/'sing.py'),str(folder),'--home',str(HOME),*WAYS[way][0]],
                stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=errors,env={**os.environ,'PYTHONUTF8':'1'},creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        def read():
            for line in run.stdout:
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    pass
        reader = threading.Thread(target=read,daemon=True)
        reader.start()
        seen,since = 0,time.monotonic()
        try:
            while run.poll() is None and not playing():
                await asyncio.sleep(.5)
                for row in rows[seen:]:
                    seen += 1
                    if row.get('step')=='part':
                        mine['step'] = f'singing it, {row["done"]} of {row["of"]} parts are done'
                        await log(f'{row["done"]} of {row["of"]} parts sung')
                if time.monotonic()-since>WAYS[way][1]:
                    break
        finally:
            if run.poll() is None:
                run.kill()
            await asyncio.to_thread(run.wait,10)
        await asyncio.to_thread(reader.join,5)
        run.stdout.close()
        if any(r.get('step')=='ready' for r in rows):
            return
        if playing():
            continue
        what = next((r['what'] for r in rows if r.get('step')=='error'),f'The singer took too long, or stopped with {run.returncode}.')
        ways.remove(way)
        if ways:                 # the graphics card had no room, so slowly then
            await log('the graphics card can\'t do it now, the processor goes on')
            continue
        raise Failed(what)

async def make(about,mood,mine):
    """From a subject to a finished song. Returns the row that maya_karaoke sings."""
    how,since = engine(),time.time()
    mine['step'] = 'writing the words and checking them'
    song = await words(about or OWN,mood)
    sheet = await asyncio.to_thread(songwriter.compose,song)
    folder = slug(song['title'],karaoke().FOLDERS[-1])
    folder.mkdir(parents=True)
    (folder/'sheet.json').write_text(json.dumps(sheet),'utf-8')
    mine['title'] = song['title']
    await log(song['title'])
    await sing(folder,how,mine)
    row = dict(title=song['title'],rights='own',bpm=sheet['bpm'],made=time.strftime('%Y-%m-%d %H:%M:%S'),by='maya',about=about,mood=song['mood'],lyrics=sheet['lyrics'])
    half = folder/'song.tmp'
    half.write_text(json.dumps(row,indent=1),'utf-8')
    half.replace(folder/'song.json')     # last, because this is what makes it a song that she knows
    for old in (*folder.glob('part-*.wav'),folder/'singer.log'):
        old.unlink(missing_ok=True)
    how['took'] = round(time.time()-since)
    try:
        (places.STATE/'engine.json').write_text(json.dumps(how,indent=1),'utf-8')
    except OSError:
        pass
    return dict(row,home=folder)

async def tell(line,mood='happy',tries=240):
    """Say it as soon as there is a pause. After "stop" she keeps it to herself."""
    for _ in range(tries):
        await quiet()
        end = await stage.say(line,mood,'bounce',own=True,label='')
        if end!='late':
            return end
        await asyncio.sleep(WAIT)
    return 'late'

async def work(about,mood,mine):
    global now
    topic = f'about {about}' if about else 'of my own'
    try:
        try:
            song = await make(about,mood,mine)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            stage.problem('new song',exc)
            await log('it did not work: '+str(exc)[:200])
            now = None
            await tell(f'My song {topic} fell apart, sorry. Ask me again and I start over.','sad')
            return
        now = None
        await log(f'{song["title"]} is ready')
        if stage.live():
            await tell(f'My new song {topic} is ready. Say, sing your new song, when you want to hear it.')
        elif await tell(f'My new song {topic} is ready, and I wrote all of it myself!')=='said':
            await karaoke().perform(song)
    finally:
        if now is mine:
            now = None

# ---- what the user can say ----

LEAD = r"(?:(?:hey |ok(?:ay)? )?maya\b[,.!]? ?|please |now |can you |could you |will you |would you |i want you to |i'd like you to |go |and |try to )*"
WRITE = re.compile(LEAD+r"(?:write|make|create|compose|make up|come up with|invent)(?: (?:me|us|chat|yourself))? (?:a|an|another|one more|your own|your very own)(?P<m>(?: (?!(?:about|of|on|for|with|to|in|from|the|a|an|my|video|note|mail|email|story|list|clip|playlist|poll)\b)[\w'-]+){0,3}?) song"
    r"(?: yourself)?(?: (?:about|on|of|called|named)(?P<s> .{1,120}?))?(?: yourself)?(?:,? (?:please|now|for (?:me|us|chat|the chat|the stream|the viewers)|and (?:then )?sing it(?: .{1,30})?))*",re.I)
MINE = r"(?:the|your|that|my|a) (?:new |latest |newest |own )*song"
SING = re.compile(LEAD+r"sing (?:(?:me|us|chat|for me|for us|for chat) )?(?:(?:a|an|another)(?P<m>(?: [\w'-]+){0,3}?) song|something(?P<n>(?: [\w'-]+)?))?(?: ?about (?P<s>.{1,120}?))(?:,? (?:please|now|for (?:me|us|chat|the chat|the stream|the viewers)))*",re.I)
STATUS = re.compile(LEAD+rf"(?:is {MINE}(?: .{{1,60}})? (?:ready|done|finished)(?: yet)?|how(?: is|'s) {MINE}(?: .{{1,60}})?(?: going| coming(?: along)?)?|(?:are you )?(?:still )?(?:writing|working on|done with) {MINE})",re.I)
CANCEL = re.compile(LEAD+rf"(?:stop|cancel|quit|forget about|never ?mind)(?: (?:writing|making|working on|singing))? (?:the|your|that) (?:new )?song(?: you(?:'re| are) (?:writing|making|working on))?|"+LEAD+r"stop (?:writing|making|composing)(?: (?:it|songs|that|the song.*))",re.I)
NEW = re.compile(LEAD+r"sing (?:us |me )?(?:the|your|that|my) (?:(?:new(?:est)?|latest|last) (?:song|one)|(?:new )?(?:song|one) (?:about|on)(?P<s> .{1,80}?))(?: (?:now|please|again|for (?:me|us|chat|the stream)))*",re.I)
FORGET = re.compile(LEAD+r"(?:forget|delete|remove|throw away|never sing)(?: again)? (?:the|your|that) song (?P<t>.{1,60}?)(?: (?:again|please|any ?more))*",re.I)
FEEL = dict(happy='happy cute sweet cheerful fun upbeat pop joyful summer christmas birthday',silly='silly funny goofy stupid weird crazy dumb ridiculous',dreamy='dreamy chill calm relaxed soft lofi lo-fi sleepy cozy quiet',
    sad='sad slow emotional heartbreaking lonely ballad love romantic',angry='angry rock metal punk evil mad villain loud',epic='epic dance party techno edm electronic club powerful')
FEEL = {w:mood for mood,row in FEEL.items() for w in row.split()}
EMPTY = {'new','short','little','original','whole','own','nice','good','cool','real','great','very','really','quick','super','your','brand'}

def parse(text):
    s = ' '.join(str(text).split()).strip(' .?!')
    if CANCEL.fullmatch(s) and now:
        return 'maya_stop_writing',{}
    m,asked = WRITE.fullmatch(s),SING.fullmatch(s)
    if asked and 'new' not in (asked['m'] or '').lower().split() and karaoke() and newest(asked['s']):
        return 'maya_sing_own',dict(about=asked['s'].strip())
    if m := m or asked:          # "sing a cute song about rain": when she has none, she writes one
        said = [w.lower() for w in (m['m'] or '').split() if w.lower() not in EMPTY]
        mood = next((FEEL[w] for w in said if w in FEEL),'')
        about = (m['s'] or '').strip(' ,.')
        if about.lower() in ('anything','something','whatever you want','whatever you like','anything you want','anything you like'):
            about = ''
        extra = ' '.join(w for w in said if FEEL.get(w)!=mood or w in ('love','christmas','birthday','summer','villain'))
        if extra:                # "a love song about robots": the word belongs to the subject
            about = f'{about}, as a {extra} song' if about else extra
        return 'maya_write_song',dict(about=about,mood=mood)
    if STATUS.fullmatch(s):
        return 'maya_song_status',{}
    if m := NEW.fullmatch(s):
        return 'maya_sing_own',dict(about=(m['s'] or '').strip())
    if (m := FORGET.fullmatch(s)) and karaoke() and find(m['t']):
        return 'maya_forget_song',dict(title=m['t'])
    return None

def find(title):
    return karaoke().songs().get(karaoke().plain(title))

def minutes(seconds):
    n = max(1,round(seconds/60))
    return 'a minute' if n==1 else f'{n} minutes'

@jarvis_tool('maya_write_song','Maya writes a new song herself, words and music, and sings it when it is ready after some minutes. about: the subject. mood: happy, silly, dreamy, sad, angry or epic, or empty.',
    schema((),about=dict(type='string',maxLength=160),mood=dict(type='string',maxLength=10)),'low')
async def maya_write_song(about='',mood=''):
    global now
    if now:
        return f'I am still {now["step"]}, my song {"about "+now["about"] if now["about"] else "of my own"}. One masterpiece at a time.'
    how = await asyncio.to_thread(engine)
    if not how or not karaoke():
        return 'I can\'t record songs yet, because my singing program is not installed on this computer.'
    about = ' '.join(re.sub(r'[^\w\s,\'&-]',' ',str(about)).split())[:120]
    if about and await asyncio.to_thread(stage.bad,about):
        return 'I can\'t make a song about that one. Give me another subject.'
    mine = now = dict(about=about,step='getting ready',since=time.time())
    mine['job'] = asyncio.ensure_future(work(about,mood if mood in songwriter.MOODS else '',mine))
    mine['job'].add_done_callback(lambda job:job.cancelled() or job.exception() and stage.problem('new song',job.exception()))
    when = 'I start as soon as your game is over' if playing() else f'Give me about {minutes(how["took"])}' if how.get('took') else 'Give me a few minutes'
    return f'A song {"about "+about if about else "of my own"}, yes! {when}, and I tell you when it is ready.'

@jarvis_tool('maya_song_status','How far Maya is with the song that she is writing.',schema(),'low')
async def maya_song_status():
    if now:
        return f'Not yet. I am {now["step"]}.'
    row = newest()
    return f'My newest song is {row["title"]}, and it is ready. Say, sing your new song.' if row else 'I am not writing one now. Say, write a song about something.'

@jarvis_tool('maya_stop_writing','Stop the song that Maya is writing.',schema(),'low')
async def maya_stop_writing():
    global now
    if not now:
        return 'I am not writing a song now.'
    job,now = now['job'],None
    job.cancel()
    return 'Okay, I stopped. The world will never know.'

def newest(about=''):
    rows = [s for s in karaoke().songs().values() if s.get('by')=='maya'] if karaoke() else []
    if about:
        wanted = {w.rstrip('s') for w in karaoke().plain(about).split()}
        wanted -= songwriter.WEAK|{'why','how','what','good','about'}
        rows = [s for s in rows if wanted and len(wanted&{w.rstrip('s') for w in karaoke().plain(f'{s.get("about","")} {s["title"]}').split()})>len(wanted)/2]
    return max(rows,key=lambda s:str(s.get('made','')),default=None)

@jarvis_tool('maya_sing_own','Maya sings the newest song that she wrote herself, or the one about a subject.',schema((),about=dict(type='string',maxLength=80)),'low')
async def maya_sing_own(about=''):
    row = await asyncio.to_thread(newest,about)
    if row:
        return await karaoke().maya_sing(row['title'])
    if now:
        return f'It is not ready yet. I am {now["step"]}.'
    return f'I have no song about {about} yet. Say, write a song about {about}.' if about else 'I have not written one yet. Say, write a song about something.'

@jarvis_tool('maya_forget_song','Maya never sings this song again. Its files stay on the disk.',schema(('title',),title=dict(type='string',maxLength=100)),'low')
async def maya_forget_song(title):
    row = await asyncio.to_thread(find,title)
    if not row:
        return 'I don\'t know that song.'
    (row['home']/'song.json').replace(row['home']/'song.json.off')
    return f'Okay, I never sing {row["title"]} again.'
