import asyncio
import music
import registry
from registry import jarvis_tool,schema,choice,STRING

@jarvis_tool('volume','Set the exact sound volume of the PC in percent, mute or unmute it, or say how loud it is.',
             schema(level=dict(type='integer',minimum=0,maximum=100),mute=dict(type='boolean')),'low')
async def volume(level=None,mute=None):
    now = await music.volume('volume' if mute is None else 'mute' if mute else 'unmute',level)
    if now['muted']:
        return 'The sound is off.'
    return f"Volume at {now['level']} percent."

@jarvis_tool('music','Control what is playing now in Spotify, the browser or another player.',schema(['action'],action=choice('play','pause','next','previous')),'low')
async def control(action):
    try:
        now = await music.session(action)
    except music.Problem:
        # The media keys of the keyboard always work, but tell nothing back.
        await asyncio.to_thread(registry.tools['media'][2],dict(play='playpause',pause='playpause',next='nexttrack',previous='prevtrack')[action])
        return 'Done.'
    if not now['session']:
        return 'Nothing is open that can play. Say what you want to hear.' if action=='play' else 'Nothing is playing that I can see.'
    if not now['done']:
        return f"{music.app(now['app']) or 'The player'} does not allow that now."
    return dict(play='Playing.',pause='Paused.',next='Next one.',previous='Back one.')[action]

@jarvis_tool('now_playing','Title, artist and program of the music that is playing.',schema(),'low')
async def now_playing():
    return music.words(await music.session())

@jarvis_tool('play_music','Play or queue a song, artist, album or a playlist for a mood on Spotify. Give only the name or mood as query.',
             schema(['query'],query=STRING,kind=choice('any','song','artist','album','playlist'),queue=dict(type='boolean')),'low')
async def play_music(query,kind='any',queue=False):
    if music.connected():
        try:
            return await asyncio.to_thread(music.start,query,kind,queue)
        except ImportError:
            pass                 # spotipy is not installed
    if registry.away():
        raise registry.AtThePC('Without a connected Spotify account that only works at the PC.')
    return await asyncio.to_thread(music.show,query)

def parse(text: str):
    return None

