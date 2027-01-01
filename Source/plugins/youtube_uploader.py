"""Uploads a finished short video to the user's own YouTube channel, through the YouTube Data API v3 with his own Google Cloud project.

Set up once: put the key file of the Google project in setup/client_secrets.json, then run
    .venv\\Scripts\\python.exe plugins\\youtube_uploader.py --login
Google's own page opens and the user signs in there. The login is kept in setup/youtube_token.json, encrypted for this Windows user, and
can only upload: it cannot read, change or delete anything on the channel. Both files are in .gitignore, so they never reach GitHub.

Every upload says to YouTube that the video is made with AI (status.containsSyntheticMedia). There is no way to switch that off here.
Checked in Google's documentation on 25 December 2026: since 2 November 2026, uploads from an unreviewed project are no longer forced to
private, and a project may upload 100 videos a day. A project in "Testing" loses its login after 7 days; "In production" keeps it.
.env: YOUTUBE_PRIVACY = public (normal), unlisted or private."""
import asyncio
import base64
import hashlib
import json
import os
import re
import secrets
import sys
import time
from http.server import BaseHTTPRequestHandler,HTTPServer
from pathlib import Path
from urllib.parse import parse_qs,urlencode,urlsplit
if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'python'))
import aiohttp
import places
import activity
import armory
from config import BASE,SETUP,env
from fish_key import protect
from registry import choice,jarvis_tool,schema

CLIENT = places.SECRETS/'client_secrets.json'
LOGIN = places.SECRETS/'youtube_token.json'
AUTH = 'https://accounts.google.com/o/oauth2/v2/auth'
TOKEN = 'https://oauth2.googleapis.com/token'
UPLOAD = 'https://www.googleapis.com/upload/youtube/v3/videos'
SCOPE = 'https://www.googleapis.com/auth/youtube.upload'
PIECE = 8*2**20             # bytes sent at once. Google wants a multiple of 256 KB
TRIES = 6                   # for a connection that breaks
PATIENCE = 1                # makes the waits between them longer or shorter
LOST = 'The answer of YouTube got lost after the whole video was sent, so I do not know if it is online. Look in YouTube Studio before you try again.'
CATEGORY = '28'             # Science & Technology
PRIVACY = ('public','unlisted','private')
FIRST = 'YouTube is not connected yet. Put the key file from Google in Config\\secrets\\client_secrets.json, and run: .venv\\Scripts\\python.exe plugins\\youtube_uploader.py --login'
AGAIN = 'Google wants you to sign in again. Run: .venv\\Scripts\\python.exe plugins\\youtube_uploader.py --login'

class Problem(RuntimeError):
    """A sentence for the user. Nothing was uploaded."""
class Unsure(Problem):
    """All of the video was sent, but the answer of YouTube got lost. It may be online, so nothing tries again by itself."""

_access = ('',0)            # the short key, and until when it works. Only in memory

# ---- the login ----

def client():
    """Id and secret of the Google project."""
    try:
        data = json.loads(CLIENT.read_text(encoding='utf-8-sig'))
        if not data.get('installed') and data.get('web'):
            raise Problem('setup\\client_secrets.json is a key for a website. Create one of the type Desktop app.')
        app = data['installed']
        if not re.fullmatch(r'[\w.-]+\.apps\.googleusercontent\.com',app['client_id']):
            raise ValueError
        return app['client_id'],app['client_secret']
    except FileNotFoundError:
        raise Problem(FIRST) from None
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        raise Problem('setup\\client_secrets.json is not the key file from Google. Download it again from Google Cloud, Clients.') from None

def kept():
    """The long key, or ''."""
    try:
        data = json.loads(LOGIN.read_text(encoding='utf-8'))
        return json.loads(protect(base64.b64decode(data['encrypted']),False))['refresh_token']
    except (OSError,ValueError,KeyError,TypeError):
        return ''

def keep(token):
    raw = protect(json.dumps(dict(refresh_token=token)).encode(),True)
    part = LOGIN.with_suffix('.part')
    part.write_text(json.dumps(dict(about='The YouTube login of Maya, encrypted for this Windows user. Delete this file to disconnect.',encrypted=base64.b64encode(raw).decode())),encoding='utf-8')
    os.replace(part,LOGIN)

def connected():
    return CLIENT.is_file() and bool(kept())

async def post(c,url,**form):
    async with c.post(url,data=form,allow_redirects=False) as r:
        data = await r.json(content_type=None)
        return r.status,data if isinstance(data,dict) else {}

async def key(c,fresh=False):
    """A key that works for an hour."""
    global _access
    if not fresh and _access[1]>time.time():
        return _access[0]
    name,secret = client()
    long = kept()
    if not long:
        raise Problem(FIRST)
    try:
        status,data = await post(c,TOKEN,client_id=name,client_secret=secret,refresh_token=long,grant_type='refresh_token')
    except (aiohttp.ClientError,asyncio.TimeoutError,ValueError):
        raise Problem('I could not reach Google. Nothing was uploaded.') from None
    if status!=200 or not data.get('access_token'):
        raise Problem(AGAIN if data.get('error')=='invalid_grant' else f'Google refused the login (status {status}). Nothing was uploaded.')
    _access = data['access_token'],time.time()+int(data.get('expires_in') or 3600)-120
    return _access[0]

def login(open_page=None,wait=300):
    """The user signs in on Google's own page. Only an answer with our own secret word, on this PC, is taken."""
    name,secret = client()
    word,proof,got = secrets.token_urlsafe(24),secrets.token_urlsafe(64),{}
    class Door(BaseHTTPRequestHandler):
        def do_GET(self):
            asked = {k:v[0] for k,v in parse_qs(urlsplit(self.path).query).items()}
            mine = secrets.compare_digest(asked.get('state',''),word) and ('code' in asked or 'error' in asked)
            if mine:
                got.update(asked)
            self.send_response(200 if mine else 404)
            self.send_header('Content-Type','text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(('<p>Done. You can close this page.</p>' if mine and 'code' in asked else '<p>That did not work. Look in the window of Maya.</p>').encode())
        def log_message(self,*args):
            pass                    # the address has the code in it
    with HTTPServer(('127.0.0.1',0),Door) as server:
        server.timeout = 1
        back = f'http://127.0.0.1:{server.server_port}'
        page = AUTH+'?'+urlencode(dict(client_id=name,redirect_uri=back,response_type='code',scope=SCOPE,state=word,access_type='offline',prompt='consent',code_challenge_method='S256',
                                       code_challenge=base64.urlsafe_b64encode(hashlib.sha256(proof.encode()).digest()).rstrip(b'=').decode()))
        if open_page is None:
            import webbrowser
            open_page = webbrowser.open
        open_page(page)
        until = time.time()+wait
        while not got and time.time()<until:
            server.handle_request()
    if 'code' not in got:
        raise Problem('You did not allow it at Google, so nothing is connected.' if got else 'Nobody signed in within five minutes. Run this again.')
    async def change():
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as c:
            return await post(c,TOKEN,client_id=name,client_secret=secret,code=got['code'],code_verifier=proof,redirect_uri=back,grant_type='authorization_code')
    status,data = asyncio.run(change())
    if status!=200 or not data.get('refresh_token'):
        raise Problem(f'Google did not finish the login (status {status}). Run this again.')
    if SCOPE not in str(data.get('scope','')).split():
        raise Problem('Uploading was not allowed on that page. Run this again and tick the box for uploading videos.')
    keep(data['refresh_token'])

# ---- the video ----

def privacy(wanted=''):
    said = (wanted or env('YOUTUBE_PRIVACY','') or 'public').strip().lower()
    if said not in PRIVACY:
        raise Problem('YOUTUBE_PRIVACY in .env must be public, unlisted or private.')
    return said

def clip(text,most):
    """Never through the middle of a word."""
    return text if len(text)<=most else text[:most+1].rsplit(' ',1)[0][:most]

def about(title,description,tags,wanted=''):
    """What YouTube is told about the video."""
    plain = lambda t:re.sub(r'[<>]','',str(t)).strip()          # YouTube refuses these two
    title = ' '.join(plain(title).replace('#Shorts','').split())
    if not title:
        raise Problem('The video has no title.')
    text = plain(description)
    if '#shorts' not in text.lower():
        text = (text+'\n\n#Shorts').strip()
    words,size = [],0
    for t in tags or []:
        t = ' '.join(plain(t).lstrip('#').replace(',',' ').split())
        size += len(t)+3            # YouTube counts 500 letters for all together, with quotes and commas
        if t and t.lower() not in (w.lower() for w in words) and size<=480:
            words.append(t)
    return dict(snippet=dict(title=clip(title,91)+' #Shorts',description=text[:4900],tags=words,categoryId=CATEGORY,defaultLanguage='en',defaultAudioLanguage='en'),
                status=dict(privacyStatus=privacy(wanted),selfDeclaredMadeForKids=False,containsSyntheticMedia=True))

WHY = dict(quotaExceeded='YouTube takes no more uploads from your Google project today. It starts again at midnight in California.',uploadLimitExceeded='Your channel reached its own upload limit. Try again tomorrow.',
           youtubeSignupRequired='This Google account has no YouTube channel yet. Create one on youtube.com and sign in again.',accessNotConfigured='The YouTube Data API v3 is still switched off in your Google project. Switch it on and wait a few minutes.',
           forbidden='Google does not allow uploads with this login. Sign in again with --login.')
async def reason(r):
    try:
        found = (await r.json(content_type=None))['error']
        kind = (found.get('errors') or [{}])[0].get('reason') or ''
    except (ValueError,KeyError,TypeError,AttributeError,IndexError,aiohttp.ClientError):
        kind = ''
    return WHY.get(kind) or f"YouTube did not take the video ({kind or 'status '+str(r.status)})."

async def send(c,address,path,tell):
    """All of the file, in pieces. After a break YouTube is asked how much arrived, and it goes on from there."""
    size,at,failed,all_sent = path.stat().st_size,0,0,False
    with path.open('rb') as f:
        while True:
            if at is None:
                piece,span = b'',f'bytes */{size}'                  # only the question
            else:
                f.seek(at)
                piece = f.read(PIECE)
                span = f'bytes {at}-{at+len(piece)-1}/{size}'
                all_sent |= at+len(piece)>=size
            try:
                async with c.put(address,data=piece,headers={'Content-Range':span},allow_redirects=False) as r:
                    if r.status in (200,201):
                        return await r.json(content_type=None)
                    if r.status==308:                               # it wants more
                        found = re.fullmatch(r'bytes=0-(\d+)',r.headers.get('Range',''))
                        new = int(found[1])+1 if found else 0
                        if at is None or new>at:
                            failed = failed if at is None else 0
                            at = new
                            await tell(f'YouTube · {round(100*at/size)}% uploaded')
                            if at<size:
                                continue
                    elif r.status<500 and r.status!=429:
                        said = await reason(r)
                        raise Unsure(LOST) if all_sent and r.status in (404,410) else Problem(said+' Nothing was published.')
            except (aiohttp.ClientError,asyncio.TimeoutError,ValueError):
                pass
            failed,at = failed+1,None
            if failed>TRIES:
                raise Unsure(LOST) if all_sent else Problem('The connection to YouTube kept breaking, so I stopped. Nothing was published.')
            await asyncio.sleep(PATIENCE*min(2**failed,30))

async def nothing(text):
    pass

async def upload(path,title,description,tags=(),wanted='',tell=nothing):
    """Puts a video on the channel. dict(id, url, privacy). The caller asked the user before."""
    path = Path(path)
    if not path.is_file() or path.suffix.lower()!='.mp4' or not path.stat().st_size:
        raise Problem('I cannot find that video.')
    body = json.dumps(about(title,description,tags,wanted)).encode()
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None,sock_connect=20,sock_read=300)) as c:
        address = None
        for attempt in range(2):
            headers = {'Authorization':'Bearer '+await key(c,bool(attempt)),'Content-Type':'application/json; charset=UTF-8','X-Upload-Content-Type':'video/mp4','X-Upload-Content-Length':str(path.stat().st_size)}
            try:
                async with c.post(UPLOAD,params=dict(uploadType='resumable',part='snippet,status'),data=body,headers=headers,allow_redirects=False) as r:
                    if r.status==401 and not attempt:
                        continue
                    if r.status!=200:
                        raise Problem(AGAIN if r.status==401 else await reason(r))
                    address = r.headers.get('Location','')
            except (aiohttp.ClientError,asyncio.TimeoutError):
                raise Problem('I could not reach YouTube. Nothing was uploaded.') from None
            break
        where = urlsplit(address or '')
        if where.scheme!='https' or not re.search(r'(?:^|\.)googleapis\.com$',where.hostname or ''):
            raise Problem('YouTube gave no address for the upload. Nothing was uploaded.')
        made = await send(c,address,path,tell)
    number = made.get('id') if isinstance(made,dict) else None
    if not number:
        raise Unsure('YouTube took the video but gave no number for it. Look in YouTube Studio before you try again.')
    activity.event('youtube','uploaded')
    return dict(id=number,url='https://www.youtube.com/shorts/'+number,privacy=(made.get('status') or {}).get('privacyStatus') or '')

# ---- for the user's own sentence ----

def folders():
    videos = places.output((env('VIDEO_OUTPUT_DIR','') or '').strip().strip('"') or 'Video_Output')
    return [Path(videos).resolve(),places.OUTPUT.resolve()]

@jarvis_tool('upload_youtube_short',"Upload one finished vertical MP4 that Maya made to the user's own YouTube channel. It always asks the user first. Only when the user asks for YouTube by name.",
             schema(['video_path','title'],video_path=dict(type='string',minLength=1,maxLength=500,description='Whole path of the MP4'),title=dict(type='string',minLength=1,maxLength=90),
                    description=dict(type='string',maxLength=4000),tags=dict(type='array',items=dict(type='string',maxLength=40),maxItems=15),privacy=choice(*PRIVACY)),'high')
async def upload_youtube_short(video_path,title,description='',tags=(),privacy=''):
    path = Path(video_path.strip().strip('"')).resolve()
    if not any(path.is_relative_to(f) for f in folders()):
        return 'I only upload videos from my own video folders.'
    try:
        made = await upload(path,title,description,tags,privacy)
    except Problem as exc:
        return str(exc)
    return f"The video is on YouTube, {made['privacy'] or 'with the privacy that YouTube chose'}: {made['url']}"

def state():
    return 'on' if connected() else 'again' if CLIENT.is_file() else 'off'

if 'youtube_uploads' not in armory.BY:
    armory.CARDS += (armory.Card('youtube_uploads','YouTube uploads','Uploads finished shorts to your channel.',('upload_youtube_short',),state,FIRST,'youtube shorts upload publish channel'),)
    armory.BY['youtube_uploads'] = armory.CARDS[-1]

def main():
    import argparse
    ask = argparse.ArgumentParser(description='The YouTube login of Maya')
    ask.add_argument('--login',action='store_true',help='sign in on the page of Google')
    if ask.parse_args().login:
        try:
            print('The page of Google opens in your browser. Sign in there and allow uploading.')
            login()
            print('Done. Maya can upload to your channel now.')
        except Problem as exc:
            print(exc)
            return 1
    else:
        print('YouTube is connected.' if connected() else FIRST)
    return 0

if __name__=='__main__':
    sys.exit(main())

def parse(text: str):
    return None

