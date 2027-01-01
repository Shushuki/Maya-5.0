"""Sound effects, music and stock videos from the internet, saved in folders on this PC.

Sounds and music come from Freesound, videos from Pexels, or from Pixabay when there is no Pexels key. Only the search words leave the PC.
Every sound on Freesound has a licence of its own. Only the ones that may be used in any video are taken: Creative Commons 0, and Attribution,
where the maker must be named. credits.txt in each folder has the line for every file.
Nothing is fetched twice: what is in a credits.txt anywhere counts as downloaded, also when the file was moved or thrown away. To get it again, delete its line.
.env: FREESOUND_API_KEY. PEXELS_API_KEY and PIXABAY_API_KEY are read by video_factory, so both plugins use the same ones."""
import asyncio
import filecmp
import re
import sys
import threading
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
import os
import aiohttp
import requests
import agent
import armory
import phrases
import places
import registry
from registry import choice,jarvis_tool,schema

FREESOUND = 'https://freesound.org/apiv2/search/text/'
KEY = os.environ.pop('FREESOUND_API_KEY','').strip()        # taken out, so no program that Jarvis starts can read it
PEXELS = 'https://api.pexels.com/v1/videos/search'
SFX,MUSIC,VIDEOS = (str(places.MEDIA/n) for n in ('Assets/SFX','Music','Assets/Videos'))
CREDITS = 'credits.txt'
FREE = re.compile(r'creativecommons\.org/(?:publicdomain/zero|licenses/by)/',re.I)      # not by-nc, and not sampling+
LARGEST = 400_000_000       # bytes of one file
WAIT = (10,60)

def comfy():
    return sys.modules['jarvis_plugin_comfy_tools']
def factory():
    return sys.modules['jarvis_plugin_video_factory']

def slug(text,most=60):
    """Deep Explosion!.wav -> deep_explosion_wav"""
    plain = unicodedata.normalize('NFKD',text.lower().replace('ø','o').replace('æ','ae')).encode('ascii','ignore').decode()
    plain = re.sub(r'[^a-z0-9]+','_',plain).strip('_')[:most].strip('_')
    return plain+'_' if re.fullmatch(r'con|prn|aux|nul|(?:com|lpt)\d',plain) else plain

def place(root,words):
    """The folder for these words, made when it is not there."""
    path = comfy().folder(root)/(slug(words) or 'other')
    path.mkdir(exist_ok=True)
    return path

def shelves(root):
    """The folders where downloads and the user's own files are."""
    home = comfy().HOME
    return [f for f in (home/'Assets',home/'Music',home/'My_Clips') if f.is_dir()]+[f for f in comfy().folder(root).iterdir() if f.is_dir()]

def had(root):
    """What was downloaded before, for any words: {address of its page: folder}"""
    out = {}
    for shelf in shelves(root):
        for path in shelf.rglob(CREDITS):
            try:
                for line in path.read_text(encoding='utf-8').splitlines():
                    out.setdefault(line.rsplit(' ',1)[-1],path.parent)
            except (OSError,ValueError):
                continue
    return out

def places(folders):
    return ' and '.join(map(str,list(dict.fromkeys(folders))[:3]))

def leave(folder):
    """An empty folder that was made for nothing goes away again."""
    if not any(folder.iterdir()):
        folder.rmdir()

# ---- fetching ----

def one(stop,address,path,sites):
    """One file. First under another name, so a broken download never looks like a finished one."""
    part = path.with_suffix('.part')
    try:
        for attempt in range(2):
            try:
                if stop.is_set() or urlsplit(address).scheme!='https' or not re.search(rf'(?:^|\.)(?:{sites})$',urlsplit(address).hostname or ''):
                    return False
                size = 0
                with requests.get(address,stream=True,timeout=WAIT) as r:
                    r.raise_for_status()
                    if re.match(r'text/|application/json',r.headers.get('Content-Type','')):
                        return False
                    with part.open('wb') as f:
                        for block in r.iter_content(1<<18):
                            size += len(block)
                            if stop.is_set() or size>LARGEST:
                                return False
                            f.write(block)
                    whole = int(r.headers.get('Content-Length') or 0)
                if size and (size>=whole or r.headers.get('Content-Encoding')):
                    part.replace(path)
                    return True
            except requests.RequestException:
                continue
        return False
    finally:
        part.unlink(missing_ok=True)

def fetch(stop,rows,count,root,folder,ending,sites,workers):
    """Saves up to count rows of (address, name, credit) in parallel, under numbers that go on from what is there. A file that is already
    on a shelf under another name is not kept, and the next row takes its place. Returns (credits of the saved ones, failed, copies)."""
    sizes = {}
    for shelf in shelves(root):
        for p in shelf.rglob('*'+ending):
            sizes.setdefault(p.stat().st_size,set()).add(p)
    try:
        lines = (folder/CREDITS).read_text(encoding='utf-8').splitlines()
    except OSError:
        lines = []
    number = max((int(m[1]) for n in (*(p.name for p in folder.iterdir()),*lines) if (m := re.match(r'(\d+)_',n))),default=0)+1
    saved,failed,copies,left = [],0,0,list(rows)
    while left and not stop.is_set() and (want := count-len(saved)-failed)>0:
        batch,left = left[:want],left[want:]
        jobs = [(address,folder/f'{n:02d}_{slug(name,50) or "file"}{ending}',credit) for n,(address,name,credit) in enumerate(batch,number)]
        number += len(batch)
        with ThreadPoolExecutor(workers) as pool:
            good = list(pool.map(lambda j:one(stop,j[0],j[1],sites),jobs))
        with (folder/CREDITS).open('a',encoding='utf-8') as f:
            for (_,path,credit),ok in zip(jobs,good):
                if not ok:
                    failed += 1
                    continue
                same = sizes.setdefault(path.stat().st_size,set())
                twin = next((p for p in same if p!=path and p.is_file() and filecmp.cmp(p,path,shallow=False)),None)
                if twin:
                    path.unlink()
                    copies += 1
                    f.write(f'(the same as {twin.name}, not kept) | {credit}\n')
                else:
                    same.add(path)
                    saved.append(credit)
                    f.write(f'{path.name} | {credit}\n')
    if not (folder/CREDITS).stat().st_size:
        (folder/CREDITS).unlink()
    return saved,failed,copies

async def along(work,*args):
    """The work in a thread. It ends early when the request is stopped."""
    stop = threading.Event()
    try:
        return await asyncio.to_thread(work,stop,*args)
    finally:
        stop.set()

PATIENCE = 6            # seconds that a slow download may keep him busy. After that it goes on by itself
slow = None             # the download that goes on by itself

def session():
    for name in ('__main__','main'):
        found = getattr(sys.modules.get(name),'present',None)
        if found:
            return found

async def aside(work,what):
    """The result of the work, or a sentence when it takes long. Then it goes on, and he tells when it is done."""
    global slow
    if slow and not slow.done():
        work.close()
        return 'I am still fetching the last music. Ask me again when that is done, or say: stop the download.'
    slow = task = asyncio.create_task(work)
    try:
        done,_ = await asyncio.wait({task},timeout=PATIENCE)
    except asyncio.CancelledError:              # Stop, while he is still waiting for it
        task.cancel()
        raise
    if done:
        return task.result()
    async def later():
        try:
            said = await task
        except asyncio.CancelledError:
            return
        except Exception as exc:
            said = str(exc)[:300] or 'The download did not work.'
        here = session()
        if here:
            await here.announce(said,private=False)
    task.follow = asyncio.create_task(later())  # kept, so it is not thrown away halfway
    return f'I am fetching {what}. Freesound is slow with long tracks, so this takes a minute or so. I will tell you when it is done.'

@jarvis_tool('stop_download','Stop the music download that is going on.',schema(),'low')
async def stop_download():
    if slow and not slow.done():
        slow.cancel()
        return 'I stopped the download. The tracks that were finished are still there.'
    return 'Nothing is being downloaded.'

def report(saved,failed,copies,wanted,what,folder):
    """copies: how many were left out because they are here already."""
    if not saved:
        leave(folder)
        if copies and not failed:
            return f'You already have all the {what} that I found.'
        raise RuntimeError('None of the files could be downloaded. Try again in a minute.')
    text = f'Saved {len(saved)} {what} in {folder}.'
    if copies:
        text += f' I skipped {copies} that you already have.'
    if failed:
        text += f' {failed} could not be downloaded.'
    elif len(saved)<wanted:
        text += ' There were no more that fit.'
    return text

# ---- Freesound ----

def ask(words,rule):
    try:
        r = requests.get(FREESOUND,params=dict(query=words,filter=rule,fields='id,name,username,license,duration,previews',page_size=150),
                         headers={'Authorization':'Token '+KEY},timeout=WAIT,allow_redirects=False)
        if r.status_code==404:          # the newer address of the same search
            r = requests.get(FREESOUND.removesuffix('text/'),params=r.request.url.partition('?')[2],headers={'Authorization':'Token '+KEY},timeout=WAIT,allow_redirects=False)
    except requests.RequestException as exc:
        raise RuntimeError(f'I cannot reach Freesound ({type(exc).__name__}).') from None
    if r.status_code in (401,403):
        raise RuntimeError('Freesound refused the key. Check FREESOUND_API_KEY in .env.')
    if r.status_code==429:
        raise RuntimeError('Freesound had too many requests. Try again in a minute.')
    if r.status_code==400:
        return None                     # a filter that it does not know
    if r.status_code!=200:
        raise RuntimeError(f'Freesound answered with status {r.status_code}.')
    try:
        return r.json().get('results') or []
    except ValueError:
        raise RuntimeError('Freesound gave an answer that I cannot read.') from None

def sounds(stop,words,count,low,high,root,what,rules):
    if not KEY:
        raise RuntimeError('FREESOUND_API_KEY is empty in .env. Get a free key at https://freesound.org/apiv2/apply/ and start Maya again.')
    length = f'duration:[{low:g} TO {high:g}]'
    seen,rows,old = set(),[],[]
    folder = place(root,words)
    known = had(root)
    for rule in (*rules,''):            # the narrowest first
        for s in ask(words,(length+' '+rule).strip()) or []:
            address = (s.get('previews') or {}).get('preview-hq-mp3')
            if not address or s['id'] in seen or not FREE.search(s.get('license') or '') or not low<=(s.get('duration') or 0)<=high:
                continue
            seen.add(s['id'])
            page = f"https://freesound.org/s/{s['id']}/"
            if page in known:
                old.append(known[page])
                continue
            zero = 'publicdomain' in s['license']
            name = ' '.join(str(s.get('name') or 'sound').split())
            rows.append((address,re.sub(r'\.(?:wav|mp3|aiff?|flac|ogg|m4a)$','',name,flags=re.I),
                         f"\"{name}\" by {s.get('username') or 'unknown'} on Freesound | {'CC0, no credit needed' if zero else 'CREDIT NEEDED, '+s['license']} | {page}"))
        if seen or stop.is_set():
            break
    if not rows:
        leave(folder)
        if old:
            return f'You already have all {len(old)} {what} that Freesound has for {words}, in {places(old)}.'
        raise RuntimeError(f'Freesound has no {what} for "{words}" that are free to use in videos. Try other or fewer words, in English.')
    saved,failed,copies = fetch(stop,rows,count,root,folder,'.mp3',r'freesound\.org',8)
    text = report(saved,failed,copies+len(old),count,what,folder)
    if any('CREDIT NEEDED' in c for c in saved):
        text += f' Some need the name of the maker in your post. {CREDITS} in that folder says which.'
    return text

LICENCES = 'license:("Creative Commons 0" OR "Attribution")'
WORDS = lambda text:dict(type='string',minLength=2,maxLength=100,description=text)
WHERE = lambda path:dict(type='string',maxLength=300,description=f'Leave out for {path}')

@jarvis_tool('download_sound_effects','Download sound effects as MP3 files from Freesound into a folder on this PC, for example 20 explosions. Returns the folder and how many were saved.',
             schema(['query'],query=WORDS('What it sounds like, in a few English words'),count=dict(type='integer',minimum=1,maximum=100),
                    max_duration=dict(type='number',minimum=0.5,maximum=120,description='Longest length in seconds'),output_dir=WHERE(SFX)),'low')
async def download_sound_effects(query: str,count: int = 25,max_duration: float = 15.0,output_dir: str = SFX):
    """Up to count sound effects in SFX\\<query>, numbered, with their makers in credits.txt."""
    await comfy().tell('Freesound · '+query)
    return await along(sounds,query,count,.1,max_duration,output_dir or SFX,'sound effects',(LICENCES,))

@jarvis_tool('download_music','Download background music as MP3 files from Freesound into a folder on this PC, by genre or mood, for example lofi or epic. Not for known artists or songs, and not for playing music. Returns the folder.',
             schema(['genre_or_mood'],genre_or_mood=WORDS('Genre or mood in one to three English words'),count=dict(type='integer',minimum=1,maximum=50),
                    min_duration=dict(type='integer',minimum=5,maximum=290,description='Shortest length in seconds'),output_dir=WHERE(MUSIC)),'low')
async def download_music(genre_or_mood: str,count: int = 15,min_duration: int = 30,output_dir: str = MUSIC):
    """Up to count tracks of min_duration to 300 seconds in Music\\<genre>. The video factory finds them there."""
    genre_or_mood = re.sub(r'\b(?:low|lo)[ -]?fi\b','lo-fi',genre_or_mood,flags=re.I)         # heard as low-fi, and Freesound knows that one hardly
    await comfy().tell('Freesound · music · '+genre_or_mood)
    return await aside(along(sounds,genre_or_mood,count,min_duration,300,output_dir or MUSIC,'music tracks',(LICENCES+' category:Music','category:Music',LICENCES)),f'up to {count} {genre_or_mood} tracks')

# ---- stock videos ----

def shape(w,h):
    return 'square' if abs(w-h)<.05*max(w,h) else 'portrait' if h>w else 'landscape'

def hd(files):
    """(shape, address) of the smallest file that is Full HD, or else the largest: 4K is slow to edit and to fetch."""
    rows = [(min(w,h),shape(w,h),a) for w,h,a in files if w and h and a]
    return min((r for r in rows if r[0]>=1080),default=max(rows))[1:] if rows else None

def pexels(key,words,orientation,count):
    rows,seen = [],set()
    for more in (dict(size='medium'),{}):       # Full HD first
        try:
            r = requests.get(PEXELS,params=dict(query=words,orientation=orientation,per_page=80,**more),headers={'Authorization':key},timeout=WAIT,allow_redirects=False)
        except requests.RequestException as exc:
            raise RuntimeError(f'I cannot reach Pexels ({type(exc).__name__}).') from None
        if r.status_code in (401,403):
            raise RuntimeError('Pexels refused the key. Check PEXELS_API_KEY in .env.')
        if r.status_code==429:
            raise RuntimeError('Pexels had too many requests. Its free limit is 200 an hour. Try again later.')
        if r.status_code!=200:
            raise RuntimeError(f'Pexels answered with status {r.status_code}.')
        for v in r.json().get('videos') or []:
            best = hd([(f.get('width'),f.get('height'),f.get('link')) for f in v.get('video_files') or [] if f.get('file_type')=='video/mp4'])
            if best and v.get('id') not in seen:
                seen.add(v.get('id'))
                page = str(v.get('url') or '')
                rows.append((*best,urlsplit(page).path.strip('/').split('/')[-1],f"Video by {(v.get('user') or {}).get('name') or 'unknown'} on Pexels | {page}"))
        if len(rows)>=count:
            break
    return rows

async def pixabay(words,count=10):
    """With the search of the video factory, which keeps every answer for a day as Pixabay asks."""
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60,sock_connect=10)) as c:
        try:
            found = await factory().ask_pixabay(c,words)
        except (aiohttp.ClientError,asyncio.TimeoutError) as exc:
            raise RuntimeError(f'I cannot reach Pixabay ({type(exc).__name__}).') from None
    # The first tags say what a video shows, the later ones what else is in it. When enough have the words in front, only those
    asked = [w.lower().rstrip('s') for w in words.split() if w.lower() not in factory().SMALL]
    front = [v for v in found if (tags := ','.join(str(v.get('tags') or '').lower().split(',')[:8])) and all(w in tags for w in asked)]
    found = front if len(front)>=count else front+[v for v in found if v not in front]
    rows = []
    for v in found:
        best = hd([(f.get('width'),f.get('height'),f.get('url')) for f in (v.get('videos') or {}).values() if isinstance(f,dict)])
        if best:
            page = str(v.get('pageURL') or '')
            # An address without words, such as /videos/id-250395/, gives no name. Then the first tags do, or what was asked
            name = re.sub(r'-?\d+$','',urlsplit(page).path.strip('/').split('/')[-1])
            if name in ('','id'):
                name = ' '.join(t.strip() for t in str(v.get('tags') or '').split(',')[:3]) or words
            rows.append((*best,name,f"Video by {v.get('user') or 'unknown'} on Pixabay | {page}"))
    return rows

@jarvis_tool('download_stock_videos','Download free stock videos as HD MP4 files from Pexels or Pixabay into a folder on this PC. Returns the folder and how many were saved.',
             schema(['query'],query=WORDS('What is in the picture, in a few English words'),count=dict(type='integer',minimum=1,maximum=40),
                    orientation=choice('portrait','landscape','square'),output_dir=WHERE(VIDEOS)),'low')
async def download_stock_videos(query: str,count: int = 10,orientation: str = 'portrait',output_dir: str = VIDEOS):
    """Up to count clips in Assets\\Videos\\<query>. Pexels first, and Pixabay when there is no key for Pexels."""
    key,other = factory().KEY,factory().PIXABAY_KEY
    if not key and not other:
        raise RuntimeError('I need a free key for stock videos. Pexels gives no new ones at the moment, so get one at https://pixabay.com/api/docs/, put it after PIXABAY_API_KEY= in .env and start Maya again.')
    site = 'Pexels' if key else 'Pixabay'
    await comfy().tell(f'{site} · {query}')
    root = output_dir or VIDEOS
    known = await asyncio.to_thread(had,root)
    new = lambda rows:[r for r in rows if r[3].rsplit(' ',1)[-1] not in known]
    for enough in (count,1000):         # when he has some of them already, everything that the site has
        rows = await asyncio.to_thread(pexels,key,query,orientation,enough) if key else await pixabay(query,enough)
        fresh = new(rows)
        if len(fresh)>=count:
            break
    # Pixabay cannot search by shape. The right shape goes first, and the others fill up
    fresh = sorted(fresh,key=lambda r:r[0]!=orientation)
    old = [known[p] for r in rows if (p := r[3].rsplit(' ',1)[-1]) in known]
    if not fresh:
        if old:
            return f'You already have all {len(old)} videos that {site} gave for {query}, in {places(old)}.'
        raise RuntimeError(f'{site} has no videos for "{query}". Try other or fewer words, in English.')
    folder = place(root,query)
    saved,failed,copies = await along(fetch,[(a,name,credit) for _,a,name,credit in fresh],count,root,folder,'.mp4',r'pexels\.com|pixabay\.com|vimeo\.com|vimeocdn\.com',4)
    text = report(saved,failed,copies+len(old),count,'stock videos from '+site,folder)
    odd = sum(r[0]!=orientation for r in fresh if r[3] in saved)
    return text+(f' {odd} of them {"is" if odd==1 else "are"} not {orientation}, because {site} had no more of those.' if odd else '')

# ---- sentences ----

NUMBERS = dict(a=1,an=1,one=1,two=2,three=3,four=4,five=5,six=6,seven=7,eight=8,nine=9,ten=10,twelve=12,fifteen=15,twenty=20,thirty=30,forty=40,fifty=50)
MANY = rf'(?: (?P<n>\d+|{"|".join(NUMBERS)}))?(?: (?:some|a few|a bunch of|a couple of|free|more|new|different|good))*'
GET = r'(?:download|fetch|grab|get|find)(?: me| us)?'
EFFECTS = re.compile(rf'{GET}{MANY}(?: (?P<a>.+?))? (?:sound ?effects?|sfx)(?: (?:of|for|with|like) (?P<b>.+))?',re.I)
TRACKS = re.compile(rf'(?:download|fetch|grab)(?: me| us)?{MANY}(?: (?P<a>.+?))? (?:background music|music tracks?|music loops?|music)(?: for (?P<b>.+))?',re.I)
FOOTAGE = re.compile(rf'{GET}{MANY}(?: (?P<shape>portrait|landscape|square|vertical|horizontal))?(?: (?P<a>.+?))? stock (?:videos?|footage|clips?)(?: (?:of|for|with|about) (?P<b>.+))?',re.I)
ELSEWHERE = re.compile(r'\b(?:spotify|youtube|you tube|tiktok|soundcloud|by|from|on|and then|desktop)\b',re.I)

def parse(text):
    """(tool, arguments) or None. Only for sentences that say download, and what."""
    s = phrases.tidy(text)
    if re.fullmatch(r'(?:stop|cancel) (?:the |that |my )?(?:music )?downloads?(?:ing)?',s,re.I):
        return 'stop_download',{}
    for pattern,tool,field,most in ((FOOTAGE,'download_stock_videos','query',40),(EFFECTS,'download_sound_effects','query',100),(TRACKS,'download_music','genre_or_mood',50)):
        if m := pattern.fullmatch(s):
            # Freesound wants every word to fit, so "epic music for a car video" is only epic
            both = (m['a'],None if tool=='download_music' else m['b'])
            words = re.sub(r'^(?:an?|the|some) ','',' '.join(w for w in both if w),flags=re.I).strip()
            if not 2<=len(words)<=100 or ELSEWHERE.search(words):
                return None
            args = {field:words}
            if m['n']:
                n = NUMBERS.get(m['n'].lower()) or int(m['n'])
                args['count'] = max(1,min(most,n))
            if tool=='download_stock_videos' and m['shape']:
                args['orientation'] = dict(vertical='portrait',horizontal='landscape').get(m['shape'].lower(),m['shape'].lower())
            return tool,args
    return None

armory.INSIDE |= {'stop_download'}
agent.team.HIDDEN += ('stop_download',)
_direct = agent.direct
def direct(text):
    return (parse(text) if len(text)<200 else None) or _direct(text)
agent.direct = direct

def state():
    return 'on' if KEY or factory().KEY or factory().PIXABAY_KEY else 'off'

if 'asset_downloader' not in armory.BY:
    armory.CARDS += (armory.Card('asset_downloader','Sounds and Stock Videos','Downloads sound effects, music and videos.',('download_sound_effects','download_music','download_stock_videos'),state,
                                 'Put your free keys in .env: FREESOUND_API_KEY for sounds and music, PEXELS_API_KEY or PIXABAY_API_KEY for videos. Then start Maya again.','freesound pexels pixabay sfx mp3 footage assets'),)
    armory.BY['asset_downloader'] = armory.CARDS[-1]
