"""Music and sound: what Windows is playing, the exact volume, and Spotify when the user has connected it.

The controls need no key. They use pycaw and winrt when Music-Setup.cmd installed them, otherwise media.ps1.
"""
import asyncio
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote,urlsplit
import clock
from config import env,CODE,DATA
from fish_key import protect

KEY = DATA/'.spotify.dpapi'

class Problem(RuntimeError):
    """A sentence for the user."""

# ---- Windows ----

async def script(action,level=None):
    if os.name!='nt':
        raise Problem('That only works on Windows.')
    exe = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    proc = await asyncio.create_subprocess_exec(str(exe),'-NoProfile','-NonInteractive','-Command',(CODE/'media.ps1').read_text(encoding='utf-8-sig'),
        env=dict(os.environ,JARVIS_MEDIA=action,JARVIS_LEVEL='' if level is None else str(level)),
        creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    try:
        out,_ = await asyncio.wait_for(proc.communicate(),12)
        return json.loads(out.decode('utf-8-sig',errors='replace').strip().splitlines()[-1])
    except (asyncio.TimeoutError,ValueError,IndexError):
        if proc.returncode is None:
            proc.kill()
        raise Problem('Windows did not answer about the sound.') from None

def endpoint(action,level=None):
    """The same with pycaw, which is much faster."""
    import comtypes
    comtypes.CoInitialize()
    try:
        from pycaw.pycaw import AudioUtilities,IAudioEndpointVolume
        device = AudioUtilities.GetSpeakers()
        volume = getattr(device,'EndpointVolume',None)
        if volume is None:         # older versions of pycaw
            volume = device.Activate(IAudioEndpointVolume._iid_,comtypes.CLSCTX_ALL,None).QueryInterface(IAudioEndpointVolume)
        if action in ('mute','unmute'):
            volume.SetMute(action=='mute',None)
        elif level is not None:
            volume.SetMasterVolumeLevelScalar(level/100,None)
            if level:
                volume.SetMute(False,None)
        return dict(level=round(volume.GetMasterVolumeLevelScalar()*100),muted=bool(volume.GetMute()))
    finally:
        comtypes.CoUninitialize()

async def volume(action='volume',level=None):
    try:
        return await asyncio.to_thread(endpoint,action,level)
    except Exception:              # not installed, or no answer from this version
        return await script(action,level)

async def session(action='now'):
    """The player that Windows shows in its own media controls: Spotify, Firefox, a game launcher and so on."""
    try:
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager
    except ImportError:
        return await script(action)
    async def ask():
        now = (await Manager.request_async()).get_current_session()
        if now is None:
            return dict(session=False)
        do = dict(play='try_play_async',pause='try_pause_async',next='try_skip_next_async',previous='try_skip_previous_async').get(action)
        done = await getattr(now,do)() if do else True
        track = await now.try_get_media_properties_async()
        return dict(session=True,done=bool(done),title=track.title,artist=track.artist,app=now.source_app_user_model_id,playing=int(now.get_playback_info().playback_status)==4)
    try:
        return await asyncio.wait_for(ask(),5)
    except (OSError,asyncio.TimeoutError,AttributeError):
        return await script(action)

APPS = {'spotify':'Spotify','firefox':'Firefox','308046b0af4a39cb':'Firefox','chrome':'Chrome','msedge':'Edge','zunemusic':'Media Player','vlc':'VLC','applemusic':'Apple Music'}
def app(name):
    low = (name or '').lower()
    return next((v for k,v in APPS.items() if k in low),'')

def words(now):
    title = re.sub(r'\s+',' ',now.get('title') or '').strip()[:120]
    artist = re.sub(r'\s+',' ',now.get('artist') or '').strip()[:80]
    if not now.get('session') or not title:
        return 'Nothing is playing that I can see.'
    where = app(now.get('app'))
    return ('This is ' if now.get('playing') else 'Paused: ')+title+(' by '+artist if artist else '')+(', in '+where if where else '')+'.'

# ---- Spotify ----

SCOPE = 'user-read-playback-state user-modify-playback-state'

def configured():
    return bool(env('SPOTIFY_CLIENT_ID','').strip())

def connected():
    return configured() and KEY.is_file()

def account(browser=False):
    """The spotipy client. Its login is kept encrypted for this Windows user, not in the plain file that spotipy would write."""
    import spotipy
    from spotipy.cache_handler import CacheHandler
    from spotipy.oauth2 import SpotifyOAuth,SpotifyPKCE
    class Safe(CacheHandler):
        def get_cached_token(self):
            try:
                return json.loads(protect(KEY.read_bytes(),False))
            except (OSError,ValueError):
                return None
        def save_token_to_cache(self,token):
            KEY.write_bytes(protect(json.dumps(token).encode(),True))
    back = env('SPOTIFY_REDIRECT_URI','').strip() or 'http://127.0.0.1:8888/callback'
    u = urlsplit(back)
    if u.scheme!='http' or u.hostname!='127.0.0.1' or not u.port:
        raise Problem('SPOTIFY_REDIRECT_URI must look like http://127.0.0.1:8888/callback. Spotify does not accept localhost.')
    common = dict(client_id=env('SPOTIFY_CLIENT_ID').strip(),redirect_uri=back,scope=SCOPE,cache_handler=Safe(),open_browser=browser)
    secret = env('SPOTIFY_CLIENT_SECRET','').strip()
    login = SpotifyOAuth(client_secret=secret,**common) if secret else SpotifyPKCE(**common)
    return spotipy.Spotify(auth_manager=login,requests_timeout=8,retries=1),login

def explain(exc):
    status = getattr(exc,'http_status',None)
    if status==403:
        return 'Spotify refused. Choosing songs needs Spotify Premium.'
    if status==401:
        return 'Spotify wants you to sign in again. Run Music-Setup.cmd once.'
    return 'Spotify asks me to wait a little.' if status==429 else 'Spotify did not answer.'

def device(sp):
    """This PC when Spotify is open here, otherwise the player in use. Opens Spotify when there is none."""
    def pick():
        rows = [d for d in sp.devices().get('devices',[]) if d.get('id') and not d.get('is_restricted')]
        rows.sort(key=lambda d:(not d.get('is_active'),d.get('type')!='Computer'))
        return rows[0]['id'] if rows else None
    found = pick()
    if not found and installed():
        os.startfile('spotify:')
        for _ in range(8):
            time.sleep(1)
            found = pick()
            if found:
                break
    if not found:
        raise Problem('Open Spotify on one of your devices first, then ask me again.')
    return found

def choose(sp,query,kind):
    """(uri, what to say) of the best match."""
    kinds = dict(song='track').get(kind,kind) if kind!='any' else 'track,artist'
    found = sp.search(q=query,type=kinds,limit=5)
    rows = lambda k:[r for r in (found.get(k+'s') or {}).get('items') or [] if r]
    same = lambda r:r['name'].casefold()==query.casefold()
    if kind=='any':
        artist = next((r for r in rows('artist') if same(r)),None)
        kind = 'artist' if artist and not any(same(r) for r in rows('track')[:1]) else 'track'
    else:
        kind = kinds
    best = next((r for r in rows(kind) if same(r)),None) or next(iter(rows(kind)),None)
    if not best:
        raise Problem(f'I found nothing on Spotify for {query}.')
    by = ', '.join(a['name'] for a in best.get('artists') or [])
    return kind,best['uri'],(('the playlist ' if kind=='playlist' else '')+best['name']+(' by '+by if by else ''))[:160]

def start(query,kind='any',queue=False):
    from spotipy.exceptions import SpotifyException
    from spotipy.oauth2 import SpotifyOauthError
    import requests
    try:
        sp,_ = account()
        kind,uri,name = choose(sp,query,'song' if queue and kind=='any' else kind)
        if queue and kind!='track':
            raise Problem('I can only put single songs in the queue.')
        where = device(sp)
        if queue:
            sp.add_to_queue(uri,device_id=where)
            return f'Next in the queue: {name}.'
        sp.start_playback(device_id=where,**(dict(uris=[uri]) if kind=='track' else dict(context_uri=uri)))
        return f'Playing {name}.'
    except (SpotifyException,SpotifyOauthError,requests.RequestException) as exc:
        raise Problem(explain(exc)) from None

def installed():
    try:
        import winreg
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT,'spotify'))
        return True
    except (ImportError,OSError):
        return False

def show(query):
    """Without a connected account: the search in the Spotify program, or on the website."""
    if installed():
        os.startfile('spotify:search:'+quote(query,safe=''))
        return f'I opened Spotify with {query}. Press play on the one you want.'
    import firefox
    firefox.open_tab('https://open.spotify.com/search/'+quote(query,safe=''))
    return f'Spotify is not installed here, so I opened its website with {query}.'

# ---- what the user can say ----

SONG = r'(?:music|songs?|tracks?|playback|spotify|tunes?|radio|podcast)'
NOT = re.compile(r"\b(?:videos?|trailer|movie|film|episode|game|games|youtube|netflix|twitch|first|second|third|last|this|that|these|it|one|clip|results?|button|with|dead|chess|truck|quiz)\b",re.I)
MOOD = r'(?:something|anything|some(?:thing)?|a bit of|a little)'

def parse(s,playing=False):
    """(tool, arguments) for music and exact volume, else None. s is a tidied sentence."""
    low = s.lower()
    counted = clock.digits(low)
    m = re.fullmatch(r"(?:(?:set|turn|put|change|make|bring)(?: up| down)? )?(?:the |my |your )?(?:sound |master |system |pc )?(?:volume|sound)(?: level)?(?: (?:up|down))? (?:to |at )?(\d{1,3}|half|full|max|maximum|minimum|zero)(?: ?%| percent)?|(\d{1,3})(?: ?%| percent) (?:volume|sound)",counted)
    if m and not re.search(r'\b(?:up|down) (?:by )?\d',counted):
        level = dict(half=50,full=100,max=100,maximum=100,minimum=0,zero=0).get(m[1])
        level = int(m[1] or m[2]) if level is None else level
        return ('volume',dict(level=level)) if level<=100 else None
    if re.fullmatch(r"(?:what(?:'s| is) (?:the |my )?volume(?: at| level)?(?: now)?|how loud is it|volume level)",low):
        return 'volume',{}
    if re.fullmatch(rf"mute(?: (?:the |my )?(?:sound|volume|pc|computer|{SONG}|everything))?|(?:turn|switch) (?:the )?(?:sound|volume) off|turn off (?:the )?(?:sound|volume)",low):
        return 'volume',dict(mute=True)
    if re.fullmatch(rf"unmute(?: (?:the |my )?(?:sound|volume|pc|computer|{SONG}|everything))?|(?:turn|switch) (?:the )?(?:sound|volume) (?:back )?on|turn (?:the )?(?:sound|volume) back on",low):
        return 'volume',dict(mute=False)
    if re.fullmatch(rf"pause|(?:pause|stop|hold) (?:the |my |this )?{SONG}|(?:stop|pause) playing(?: {SONG})?",low):
        return 'music',dict(action='pause')
    if re.fullmatch(rf"(?:resume|unpause|continue|start|play)(?: (?:the |my )?{SONG})?(?: again)?|(?:continue|resume|keep) playing(?: {SONG})?",low) and low not in ('continue','start','start again'):
        return 'music',dict(action='play')
    if re.fullmatch(rf"(?:play |skip to |go to )?(?:the )?next {SONG}|skip(?: (?:this|the|that)(?: {SONG}| one)?)?|(?:i )?(?:don't|do not) like this {SONG}",low):
        return 'music',dict(action='next')
    if re.fullmatch(rf"(?:play |go (?:back )?to )?(?:the )?(?:previous|last) {SONG}(?: again)?|(?:go )?back (?:a|one) {SONG}",low):
        return 'music',dict(action='previous')
    if re.fullmatch(rf"what(?:'s| is)(?: this)? playing(?: right now| now)?|(?:what|which) {SONG} (?:is|was) (?:this|that|playing|on)(?: (?:right )?now)?|what(?:'s| is) (?:this|the(?: name of (?:this|the))?|that) {SONG}(?: called)?|what am i listening to|who (?:sings|sang|made|plays) this(?: {SONG})?|who is this(?: {SONG})? by|name (?:of )?this {SONG}",low):
        return 'now_playing',{}
    if re.fullmatch(rf"(?:play|put on)(?: me)? (?:some|any|something|the|my) ?{SONG}?",low):
        return 'music',dict(action='play')
    m = re.fullmatch(r"(?:queue(?: up)?|add) (.+?)(?: (?:to|in) (?:the |my )?(?:queue|spotify queue))?(?: on spotify)?",s,re.I)
    if m and (low.startswith('queue') or low.rstrip().endswith('queue') or low.endswith('queue on spotify')):
        return 'play_music',dict(query=trim(m[1]),kind='song',queue=True)
    m = re.fullmatch(r"(?:play|put on|start playing|i want to (?:hear|listen to)|let me hear) (?:me )?(.+?)(?P<on> (?:on|in|from|with) spotify)?(?: please)?",s,re.I)
    if not m:
        return None
    what,on = m[1].strip(),bool(m['on'])
    hint = None
    for kind,pattern in (('playlist',rf"(?:the |my |a |an )?(.+?) playlist|(?:the |my |a )?playlist (?:called |named )?(.+)"),('album',r"(?:the )?album (?:called |named )?(.+)|(?:the )?(.+) album"),
                         ('artist',rf"(?:some |the )?{SONG} (?:by|from|of) (.+)|(?:some|something|anything) (?:by|from|of) (.+)"),
                         ('song',rf"(?:the |a )?(?:song|track) (?:called |named )?(.+)|(.+ by .+)"),
                         ('playlist',rf"{MOOD} (.+?)(?: {SONG})?|(.+) {SONG}")):
        hint = re.fullmatch(pattern,what,re.I)
        if hint:
            query = trim(hint[1] or hint[2])
            break
    if hint and query and (on or not NOT.search(query)):
        return 'play_music',dict(query=query,kind=kind)
    if on or playing and len(what.split())<=8 and not NOT.search(what):
        return 'play_music',dict(query=trim(what))
    return None

def trim(text):
    return re.sub(r'^(?:the|some|a) (?=\S)','',text.strip(' "“”\''),flags=re.I)[:120] if len(text.split())>1 else text.strip(' "“”\'')[:120]

def setup():
    """Second half of Music-Setup.cmd: sign in at Spotify, once."""
    if not configured():
        print('Music and volume are ready. Spotify is not connected, because SPOTIFY_CLIENT_ID in .env is empty.\nThat is fine: "play some jazz" then opens the Spotify search. See Music-Setup.txt if you want Maya to choose songs herself.')
        return
    print('Your browser opens now. Sign in at Spotify and press Agree.')
    sp,_ = account(browser=True)
    names = [d['name'] for d in sp.devices().get('devices',[])]
    print('Spotify is connected. Players I can see: '+(', '.join(names) or 'none yet, open Spotify first')+'.')

if __name__=='__main__':
    try:
        setup()
    except Exception as exc:
        print('Not connected:',exc if isinstance(exc,Problem) else explain(exc) if hasattr(exc,'http_status') else str(exc)[:300])
        sys.exit(1)
