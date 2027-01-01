"""Posts for Instagram, Facebook Pages, X, TikTok, LinkedIn and YouTube through your own Postiz.

Nothing goes out at once: without a time a post stays a draft in Postiz, with a time Postiz publishes it then. Both ask first on the page, every time.
.env: POSTIZ_URL (http://localhost:5000) and POSTIZ_API_KEY, from the settings of Postiz."""
import asyncio
import ipaddress
import json
import os
import re
import socket
import sys
from datetime import datetime,timedelta,timezone
from pathlib import Path
from urllib.parse import urlsplit
import agent
import aiohttp
import armory
import phrases
from config import ROOTS
from registry import jarvis_tool,schema

URL = (os.getenv('POSTIZ_URL','').strip() or 'http://localhost:5000').rstrip('/')
KEY = os.environ.pop('POSTIZ_API_KEY','').strip()       # taken out, so no program that Jarvis starts can read it
# What the user says -> the names Postiz has for it
PLATFORMS = dict(instagram=('instagram','instagram-standalone'),facebook=('facebook',),x=('x',),tiktok=('tiktok',),linkedin=('linkedin','linkedin-page'),youtube=('youtube',))
ALSO = {'twitter':'x','x (twitter)':'x','facebook page':'facebook','facebook pages':'facebook','ig':'instagram','insta':'instagram','tik tok':'tiktok','linked in':'linkedin','you tube':'youtube'}
KINDS = {'.jpg':'image/jpeg','.jpeg':'image/jpeg','.png':'image/png','.gif':'image/gif','.webp':'image/webp','.mp4':'video/mp4'}     # what Postiz takes

def api():
    """The address of the public API. Without https only on this PC or the home network, because the key goes along."""
    p = urlsplit(URL)
    host = p.hostname or ''
    try:
        near = not ipaddress.ip_address(host).is_global
    except ValueError:
        near = '.' not in host or host.endswith(('.local','.lan','.localhost','.home.arpa'))
    if p.scheme not in ('http','https') or not host or p.username or p.query or p.fragment or (p.scheme=='http' and not near):
        raise RuntimeError('POSTIZ_URL in .env is not usable. Use an address such as http://localhost:5000, or https outside your own network.')
    return URL if URL.endswith('/public/v1') else URL+('/public/v1' if URL.endswith('/api') else '/api/public/v1')

async def call(method,path,wait=30,**more):
    """One request to Postiz. Never repeated by itself, so nothing is posted twice."""
    address = api()
    if not KEY:
        raise RuntimeError('POSTIZ_API_KEY is empty in .env. Copy the key from the settings of Postiz and start Maya again.')
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=wait,sock_connect=5)) as c:
            async with c.request(method,address+path,headers={'Authorization':KEY},allow_redirects=False,**more) as r:
                status,text = r.status,await r.text(errors='replace')
    except aiohttp.ClientConnectorError:
        raise RuntimeError(f'Postiz does not answer at {URL}. Is it running?') from None
    except (asyncio.TimeoutError,aiohttp.ClientError):
        raise RuntimeError('Postiz gave no complete answer.'+(' The post may be there already, so look in its calendar before trying again.' if path=='/posts' else '')) from None
    if status in (401,403):
        raise RuntimeError('Postiz refused the key. Check POSTIZ_API_KEY in .env.')
    if status==429:
        raise RuntimeError('Postiz had too many requests this hour. Try again later.')
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if not 200<=status<300:
        why = data.get('message') if isinstance(data,dict) else None
        raise RuntimeError(f'Postiz answered with status {status}'+(': '+str(why)[:300] if why else '. Check POSTIZ_URL in .env.' if status in (301,302,307,308,404) else '.'))
    if data is None:
        raise RuntimeError('That address gives a web page, not the API of Postiz. Check POSTIZ_URL in .env.')
    return data

async def channels():
    rows = await call('GET','/integrations')
    if not isinstance(rows,list):
        raise RuntimeError('Postiz sent something else than a list of channels.')
    return [r for r in rows if isinstance(r,dict) and r.get('id') and r.get('identifier')]

def pick(rows,wanted):
    """The one channel that is meant by "x", "instagram:my_page" or an ID. Never a guess between two."""
    wanted = wanted.strip()
    found = [r for r in rows if r['id']==wanted]
    if not found:
        name,_,who = (s.strip() for s in wanted.partition(':'))
        kinds = PLATFORMS.get(ALSO.get(name.lower(),name.lower()))
        if not kinds:
            raise ValueError('Choose Instagram, Facebook, X, TikTok, LinkedIn or YouTube, or a channel ID from list_social_integrations.')
        found = [r for r in rows if r['identifier'] in kinds and (not who or who.lstrip('@').lower() in (str(r.get('profile') or '').lstrip('@').lower(),str(r.get('name') or '').lower()))]
    if not found:
        raise ValueError(f'Postiz has no connected channel for {wanted}. Connect it in Postiz first.')
    if len(found)>1:
        raise ValueError('There is more than one. Ask the user which: '+', '.join(f"{r['identifier'].split('-')[0]}:{r.get('profile') or r.get('name')}" for r in found))
    row = found[0]
    if not any(row['identifier'] in kinds for kinds in PLATFORMS.values()):
        raise ValueError(f"This tool does not post to {row['identifier']}.")
    if row.get('disabled'):
        raise ValueError(f"{row.get('name') or wanted} is switched off in Postiz, or needs a new login there.")
    return row

def moment(text):
    """Local time -> UTC. Never the past, because Postiz would publish that at once."""
    try:
        when = datetime.strptime(text.strip().replace('T',' '),'%Y-%m-%d %H:%M').astimezone()
    except ValueError:
        raise ValueError('Give the time as 2027-01-31 18:30, in local time.') from None
    if when<datetime.now().astimezone()+timedelta(minutes=2):
        raise ValueError('That time has passed or is less than two minutes away. Choose a later one.')
    return when

def newest():
    """What the video factory wrote about the newest finished video: file, title and the text for a post. {} when there is none."""
    try:
        folder = sys.modules['jarvis_plugin_video_factory'].output()
        rows = sorted(folder.glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True)
    except (KeyError,OSError,RuntimeError):
        return {}
    for path in rows[:20]:
        try:
            about = json.loads(path.read_text(encoding='utf-8'))
            if Path(about['file']).is_file() and about['post']['content']:
                return about
        except (OSError,ValueError,KeyError,TypeError):
            continue
    return {}

def media(text):
    text = text.strip().strip('"')
    if text.startswith(('\\\\','//')):
        raise ValueError('Only files on this PC.')
    path = Path(text).expanduser()
    path = (path if path.is_absolute() else ROOTS[0]/path).resolve()
    if path.suffix.lower() not in KINDS:
        raise ValueError('Postiz takes JPG, PNG, GIF, WebP and MP4 files. media_path must be the whole path of one.'+hint())
    if not path.is_file():
        raise ValueError('I cannot find that picture or video.'+hint())
    return path

def hint():
    """The model makes up a path when the user says "that video". This tells it the real one. It is never filled in unasked."""
    about = newest()
    return f" The newest finished video is {about['file']}" if about else ''

def settings(kind,content):
    """What each platform must have. Everything else stays as Postiz has it."""
    more = {}
    if kind=='x':
        more = dict(who_can_reply_post='everyone')
    elif kind.startswith('instagram'):
        more = dict(post_type='post')
    elif kind=='youtube':
        title = next((line.strip() for line in content.splitlines() if line.strip()),'')[:100]
        if len(title)<2:
            raise ValueError('YouTube needs a title. It is the first line of the text.')
        more = dict(title=title,type='public')
    elif kind=='tiktok':
        more = dict(privacy_level='PUBLIC_TO_EVERYONE',duet=True,stitch=True,comment=True,autoAddMusic='no',brand_content_toggle=False,brand_organic_toggle=False,content_posting_method='DIRECT_POST')
    return {'__type':kind,**more}

@jarvis_tool('list_social_integrations','List the social media channels that are connected in Postiz: platform, name, profile and ID. Reads only.',schema(),'low')
async def list_social_integrations():
    rows = await channels()
    if not rows:
        return 'No channels are connected in Postiz yet. Connect them on its own page.'
    return json.dumps([dict(platform=r['identifier'],name=r.get('name'),profile=r.get('profile'),id=r['id'],ready=not r.get('disabled')) for r in rows],ensure_ascii=False)

@jarvis_tool('draft_or_schedule_post',"Put one post for Instagram, Facebook, X, TikTok, LinkedIn or YouTube in Postiz. Without schedule_time it stays a draft and is not published. "
             "With schedule_time Postiz publishes it publicly at that time. The user must approve every call on the page. It cannot publish at once. "
             "Use the user's own text. Give schedule_time only when the user named a day and time, and look up today with local_time first.",
             schema(['platform','content'],
                    platform=dict(type='string',minLength=1,maxLength=200,description='instagram, facebook, x, tiktok, linkedin or youtube. With two accounts: instagram:profile, or the channel ID'),
                    content=dict(type='string',minLength=1,maxLength=10000,description='The text of the post. On YouTube the first line is also the title.'),
                    schedule_time=dict(type='string',pattern=r'^$|^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}$',description='Local time, as 2027-01-31 18:30. Leave out for a draft.'),
                    media_path=dict(type='string',maxLength=500,description='One picture or MP4 video on this PC')),'high')
async def draft_or_schedule_post(platform,content,schedule_time=None,media_path=None):
    if not content.strip():
        raise ValueError('The post is empty.')
    when = moment(schedule_time) if schedule_time else None
    file = media(media_path) if media_path else None
    row = pick(await channels(),platform)
    kind = row['identifier']
    video = bool(file) and file.suffix.lower()=='.mp4'
    if when and kind=='youtube' and not video:
        raise ValueError('YouTube needs an MP4 video.')
    if when and not file and kind.startswith(('instagram','tiktok')):
        raise ValueError(f"{kind.split('-')[0].capitalize()} needs a picture or a video.")
    options = settings(kind,content)
    image = []
    if file:
        with file.open('rb') as f:
            form = aiohttp.FormData()
            form.add_field('file',f,filename=file.name,content_type=KINDS[file.suffix.lower()])
            up = await call('POST','/upload',900,data=form)
        if not isinstance(up,dict) or not up.get('id') or not up.get('path'):
            raise RuntimeError('Postiz did not take the file. Nothing was posted.')
        image = [dict(id=up['id'],path=up['path'])]
    if when:
        when = moment(schedule_time)        # again, because a large video takes a while
    date = (when or datetime.now().astimezone()).astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')
    made = await call('POST','/posts',60,json=dict(type='schedule' if when else 'draft',date=date,shortLink=False,tags=[],
                      posts=[dict(integration=dict(id=row['id']),value=[dict(content=content,image=image)],settings=options)]))
    number = made[0].get('postId') if isinstance(made,list) and made and isinstance(made[0],dict) else None
    if not number:
        raise RuntimeError('Postiz did not confirm the post. Look in its calendar before trying again.')
    who = f"{kind.split('-')[0]} ({row.get('profile') or row.get('name')})"
    return (f'Scheduled for {who} on {when:%d %B %Y at %H:%M}. Postiz publishes it then, for everyone to see.' if when else
            f'Saved as a draft for {who} in Postiz. It is not published.')+f' Post ID {number}.'

# ---- sentences ----

NAMES = 'instagram|insta|facebook|x|twitter|tik ?tok|linked ?in|you ?tube'
# "in Postiz" is heard as posties or posters
DRAFT = re.compile(rf"(?:save|put|store|keep|add|upload|make|send)(?: me)? (?:that|the|this|my)(?: (?:last|latest|newest|new|finished|short))* video (?:as|to|into|in|on) (?:an? |the |my )?(?:(?P<a>{NAMES})(?: shorts?)? drafts?|drafts? (?:for|on|to) (?P<b>{NAMES})(?: shorts?)?)(?: (?:in|on|to|into|with) [\w ]{{3,20}})?",re.I)
CHANNELS = re.compile(r"(?:list|show|read|tell|name)(?: me)? (?:all )?(?:of )?(?:my |the )?(?:connected )?social(?: media)? (?:channels?|accounts?|integrations?)(?: (?:in|on|from|with) [\w ]{3,20})?|(?:what|which) social(?: media)? (?:channels?|accounts?) (?:are connected|do i have)(?: (?:in|on|to|with) [\w ]{3,20})?",re.I)
SPOKEN = dict(youtube='YouTube',tiktok='TikTok',linkedin='LinkedIn',x='X')

@jarvis_tool('social_channels','The connected channels of Postiz, for reading aloud.',schema(),'low')
async def social_channels():
    try:
        rows = await channels()
    except RuntimeError as exc:                 # said aloud, because a tool that fails after a direct sentence is only shown
        return str(exc)
    if not rows:
        return 'No channels are connected in Postiz yet. Connect them on its own page.'
    kind = lambda r:r['identifier'].split('-')[0]
    return 'Connected in Postiz: '+', '.join(f"{SPOKEN.get(kind(r),kind(r).capitalize())} ({r.get('name') or r.get('profile') or 'no name'}{', needs a new login' if r.get('disabled') else ''})" for r in rows)+'.'

@jarvis_tool('no_video_yet','Says that there is no finished video to post.',schema(),'low')
async def no_video_yet():
    return 'There is no finished video yet. Make one first: write a video script, and then say build the video.'

def parse(text):
    """(tool, arguments), else None. A draft of the newest video still asks on the page, with the file and the text in view."""
    s = phrases.tidy(text)
    if CHANNELS.fullmatch(s):
        return 'social_channels',{}
    if m := DRAFT.fullmatch(s):
        name = re.sub(r'\s','',(m['a'] or m['b']).lower())
        name = ALSO.get(name,name)
        about = newest()
        if not about:
            return 'no_video_yet',{}
        post = about['post']
        return 'draft_or_schedule_post',dict(platform=name,content=(post.get('youtube_content') if name=='youtube' else None) or post['content'],media_path=about['file'])
    return None

armory.INSIDE |= {'social_channels','no_video_yet'}      # parts of Jarvis himself, so no card in the Tool armory
agent.team.HIDDEN += ('social_channels','no_video_yet')
_direct = agent.direct
def direct(text):
    return (parse(text) if len(text)<200 else None) or _direct(text)
agent.direct = direct

def state():
    """For the card in the Tool armory: on when there is a key and something answers there."""
    if not KEY:
        return 'off'
    p = urlsplit(api())
    try:
        socket.create_connection((p.hostname,p.port or (443 if p.scheme=='https' else 80)),.3).close()
        return 'on'
    except OSError:
        return 'again'

if 'postiz' not in armory.BY:
    armory.CARDS += (armory.Card('postiz','Social Posts','Drafts and schedules posts with Postiz. Asks first.',('list_social_integrations','draft_or_schedule_post'),state,
                                 'Start Postiz, fill in POSTIZ_URL and POSTIZ_API_KEY in .env, and start Maya again.','instagram facebook x twitter tiktok linkedin youtube social media postiz'),)
    armory.BY['postiz'] = armory.CARDS[-1]
