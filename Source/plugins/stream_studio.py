"""The scenes and the picture of Maya 5.0 on a stream, by voice: "put up the be right back screen", "turn the subtitles off", "hide yourself on stream".

It only switches between scenes that are there and changes what the read-only picture shows. It never starts or ends a stream, and only Robin's own sentence comes here.
"""
import re
import sys
import agent
import armory
import phrases
import stage
import team
import window
from registry import choice,jarvis_tool,schema

SCENES = dict(starting=('Starting Soon',r'start|soon|countdown|intro'),chatting=('Just Chatting',r'chat|talk'),gameplay=('Gameplay',r'game(?!s\b)'),brb=('Be Right Back',r'be right back|\bbrb\b|break|pause'),
    technical=('Technical Difficulties',r'technical|difficult|repair'),ending=('Ending Soon',r'\bend|outro|bye'),
    solo=('Maya Solo',r'\bsolo\b'),together=('Robin and Maya',r'robin and maya|maya and robin'),watching=('Watching Content',r'watching|react'),community=('Community Games',r'community'),intermission=('Intermission',r'intermission'))
def pick(kind,names):
    """The scene of Robin's that is meant: ours first, else one of their own with such a name."""
    ours,words = SCENES[kind]
    return next((n for n in names if n.casefold()==ours.casefold()),None) or next((n for n in names if re.search(words,n,re.I)),None)

@jarvis_tool('stream_scene','Show one of the stream scenes in OBS: starting soon, just chatting, gameplay, be right back, technical difficulties, ending soon, Maya solo, Robin and Maya together, watching content, community games or intermission.',schema(['scene'],scene=choice(*SCENES)),'low')
async def stream_scene(scene):
    obs = sys.modules['jarvis_plugin_obs_tools']
    def work():
        now = obs.look()
        name = pick(scene,obs.scenes)
        if not name:
            return f'OBS has no scene "{SCENES[scene][0]}". Import the file "Maya 5.0" from my OBS folder once: in OBS under Scene Collection, Import.'
        if name==now['scene']:
            return f'{name} is already on.'
        obs.ask('SetCurrentProgramScene',sceneName=name)
        return f'OBS shows {name}.'
    return await obs.do(work)

@jarvis_tool('stream_picture','What viewers see of Maya in the OBS picture: her subtitles or her lines of light, on or off.',schema(['what','on'],what=choice('subtitles','lines'),on=dict(type='boolean')),'low')
async def stream_picture(what,on):
    await window.show_overlay(**{'subs' if what=='subtitles' else 'lines':bool(on)})
    said = 'My subtitles are' if what=='subtitles' else 'My lines of light are'
    return f'{said} {"on" if on else "off"} in the stream picture.'+('' if window.watchers else ' OBS does not show that picture right now.')

@jarvis_tool('prepare_for_stream','Check everything a stream needs: brain, microphone, voice, OBS, scenes, sound, Twitch chat, privacy, graphics card. It never starts a stream.',schema(),'low')
async def prepare_for_stream():
    import prepare_stream
    result = await prepare_stream.run()
    if window.page:
        await window.page.send('streamCheck',result)
    return prepare_stream.say(result)

@jarvis_tool('show_report','How the last show was, in counted numbers: length, people, messages, subs, lines.',schema(),'low')
def last_show():
    from Brain import show_report
    return show_report.tell()
REPORT = re.compile(r"(?:show me |give me |what (?:is|was) )?the (?:stream|show) (?:report|numbers|stats)|how (?:did|was) (?:the|our|my|your) (?:last )?(?:stream|show)(?: go)?(?: (?:in numbers|today|yesterday))?|how many (?:people|viewers) (?:wrote|chatted)(?: in the last (?:show|stream))?|(?:stream|show) report",re.I)

READY = re.compile(r"(?:let'?s )?(?:prepare|get ready|get everything ready|set up)(?: everything| yourself| maya)? for (?:the |my |our |a |tonight'?s )?(?:live ?)?stream(?:ing)?(?: tonight| today)?|(?:check|test)(?: everything| if everything is ready)? (?:for|before) (?:the |my |a )?stream|(?:are we|am i|is everything|are you) ready (?:for (?:the |a |my )?(?:stream|twitch)|to (?:stream|go live))|(?:do|run) (?:a |the )?stream check|stream check",re.I)
NAMES = r"(?P<starting>start(?:ing)?(?: soon)?|intro)|(?P<chatting>just chatting|chatting)|(?P<gameplay>game ?play|game|gaming)|(?P<brb>be right back|b\.?r\.?b\.?|break|pause)|(?P<technical>technical(?: difficult(?:y|ies))?)|(?P<ending>ending(?: soon)?|end|outro)|(?P<solo>maya solo|solo)|(?P<together>robin and maya|maya and robin)|(?P<watching>watching(?: content)?|react(?:ion)?)|(?P<community>community(?: games?)?)|(?P<intermission>intermission)"
SCENE = re.compile(rf"(?:(?:(?:put|bring|pull) up|show|switch (?:over )?to|change to|go to|put on|open)(?: me)?(?: the| my| our)? |the )?(?:{NAMES})(?P<word>(?: stream(?:ing)?)? (?:screen|scene))(?: on (?:the )?stream| in obs)?",re.I)
BARE = re.compile(r"(?:switch to|change to|go to|show) (?:the )?(?:(?P<gameplay>game ?play)|(?P<chatting>just chatting)|(?P<starting>starting soon)|(?P<ending>ending soon)|(?P<brb>be right back|brb))(?: (?:please|now))?|show the (?P<starting2>countdown)(?: (?:please|now|on (?:the )?stream))?",re.I)
SUBS = re.compile(r"(?:(?:turn|switch) (?P<a>on|off) (?:the |your )?(?:subtitles|captions)|(?:turn|switch) (?:the |your )?(?:subtitles|captions) (?P<b>on|off)|(?P<c>show|hide) (?:the |your )?(?:subtitles|captions)|(?:subtitles|captions) (?P<d>on|off))(?: (?:on|in|for) (?:the )?(?:stream|obs|viewers))?",re.I)
SELF = re.compile(r"(?P<c>show|hide) (?:yourself|your (?:lines|light|lines of light|picture)|maya) (?:on|in|from) (?:the )?(?:stream|obs|screen in obs|overlay)",re.I)
def parse(text):
    said = re.sub(r'^(?:(?:hey |ok(?:ay)? )?maya[,.!]? )','',str(text).strip(),flags=re.I)
    s = re.sub(r'^(?:please |can you |could you )|(?: please| now)$','',said.strip(' .!?'),flags=re.I)
    if REPORT.fullmatch(s) and not stage.showing():
        return 'show_report',{}
    if READY.fullmatch(s):
        return 'prepare_for_stream',{}
    if m := SCENE.fullmatch(s) or BARE.fullmatch(s):
        return 'stream_scene',dict(scene=next(k for k,v in m.groupdict().items() if v and k!='word').rstrip('2'))
    if m := SUBS.fullmatch(s):
        return 'stream_picture',dict(what='subtitles',on=next(v for v in m.groupdict().values() if v).lower() in ('on','show'))
    if m := SELF.fullmatch(s):
        return 'stream_picture',dict(what='lines',on=m['c'].lower()=='show')
    return None

armory.INSIDE |= {'stream_scene','stream_picture','prepare_for_stream','show_report'}
team.HIDDEN += ('stream_scene','stream_picture','prepare_for_stream','show_report')
_direct = agent.direct
def direct(text):
    return (parse(text) if isinstance(text,str) and len(text)<120 else None) or _direct(text)
agent.direct = direct
