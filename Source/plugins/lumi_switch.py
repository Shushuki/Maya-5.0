"""Her second voice by name: "switch to Lumi Spark", "switch to your normal voice", "which voice are you using?".

The voice itself is in python/lumi_voice.py, and kokoro_voice.py asks there for every line. Since 1 January 2027 she remembers the choice: after a start Lumi Spark
comes back by itself, but only after her brain is on the graphics card, or the brain would have to move to the slow memory. Until then, and when there is no room, her normal voice speaks.
"""
import asyncio
import contextlib
import json
import re
import sys
import aiohttp
import agent
import armory
import lumi_voice
import phone
import phrases
import places
import stage
import team
from config import URL
from registry import choice,jarvis_tool,schema

_loop = None
def aloud(text):
    """She says something by herself. From any thread, and nobody waits for it."""
    here = next((s for n in ('__main__','main') if (s := getattr(sys.modules.get(n),'present',None))),None)
    if here and _loop and not _loop.is_closed():
        asyncio.run_coroutine_threadsafe(here.announce(text,private=False),_loop)
lumi_voice.tell = aloud

CHOICE = places.STATE/'voice_choice.json'
def remember(which):
    with contextlib.suppress(OSError):
        places.STATE.mkdir(parents=True,exist_ok=True)
        CHOICE.write_text(json.dumps(dict(voice=which)),'utf-8')
def chosen():
    try:
        return json.loads(CHOICE.read_text('utf-8')).get('voice')
    except (OSError,ValueError,AttributeError):
        return ''

_back = None
def opened():
    """Her window is there. The first time after a start, the voice that Robin chose comes back."""
    global _loop,_back
    _loop = asyncio.get_running_loop()
    if _back is None and chosen()=='lumi' and lumi_voice.state=='off':
        _back = asyncio.create_task(_bring())
async def _bring():
    try:
        name,extra = stage.model()
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=120)) as client:
            async with client.post(URL.rstrip('/')+'/api/generate',json=dict(model=name,keep_alive='30m',options=dict(num_ctx=stage.CONTEXT,**extra))) as r:
                await r.read()
    except Exception as exc:
        stage.problem('voice waits for the brain',exc)
    if team.gaming or chosen()!='lumi' or lumi_voice.state!='off':
        return
    lumi_voice.hello = False
    if why := await asyncio.to_thread(lumi_voice.begin):
        if why!='on':
            aloud(why)

@jarvis_tool('switch_voice','Switch between her normal voice and Lumi Spark, or tell which one is on.',schema(which=choice('lumi','normal','ask')),'low')
async def switch_voice(which='ask'):
    global _loop
    _loop = asyncio.get_running_loop()
    if which=='normal':
        remember('normal')
        return 'I am back on my normal voice.' if await asyncio.to_thread(lumi_voice.end) else 'This is my normal voice already.'
    if which=='lumi':
        remember('lumi')
        lumi_voice.hello = True
        why = await asyncio.to_thread(lumi_voice.begin)
        if why=='on':
            return 'I am Lumi Spark already.' if lumi_voice.state=='ready' else 'I am still loading Lumi Spark.'
        return why or 'I am loading Lumi Spark. You will hear when it is ready.'
    return {'ready':'I am using Lumi Spark.','loading':'My normal voice. Lumi Spark is still loading.'}.get(lumi_voice.state,'I am using my normal voice.')

# ---- how it is asked for ----

_NAME = r"(?:(?:your |the |my )?(?:new|other|second) voice|(?:the )?(?:lumi|lumie|lumy|loomy|loomi|loomie|lou me|lu me)(?:'?s)?(?:[ -]?(?:sparks?|sparkle|park))?(?: voice)?)"
_NORMAL = r"(?:your|the|my) (?:(?:normal|usual|regular|ordinary|standard|default|old|own|first|original) )+voice"
_ASK_FOR = r"(?:(?:please|now|and|ok(?:ay)?|hey|can you|could you|will you)[, ]+)*"
_GO = _ASK_FOR+r"(?:(?:switch|change|go|turn)(?: (?:it|yourself|(?:your|the) voice))?(?: back| over)? to|(?:use|speak with|talk with|speak in|talk in|activate|turn on|switch on|load))"
_AFTER = r"(?: (?:please|now|again))*"
ON = re.compile(rf"{_GO} {_NAME}{_AFTER}",re.I)
OFF = re.compile(rf"{_GO} {_NORMAL}{_AFTER}|{_ASK_FOR}(?:reset|restore) (?:your|the) voice{_AFTER}|{_ASK_FOR}(?:turn off|switch off|stop using|stop|unload) {_NAME}{_AFTER}|{_ASK_FOR}(?:turn|switch) {_NAME} off{_AFTER}",re.I)
ASK = re.compile(r"(?:which|what) voice (?:are you using|are you (?:speaking|talking) (?:with|in)|do you (?:use|have)|is (?:this|that|on|active)|are you)(?: (?:right )?now)?|are you (?:using )?"+_NAME+r"(?: (?:right )?now)?",re.I)
def parse(text):
    """(tool, arguments), else None."""
    said = re.sub(r'^(?:(?:hey |ok(?:ay)? )?maya[,.!]? )','',str(text).strip(),flags=re.I)
    for s in (said,phrases.tidy(text)):
        s = ' '.join(s.replace('\u2019',"'").split()).strip(' .!?,')
        for which,words in (('lumi',ON),('normal',OFF),('ask',ASK)):
            if words.fullmatch(s):
                return 'switch_voice',dict(which=which)
    return None

armory.INSIDE |= {'switch_voice'}        # a part of Maya herself, so no card in the Tool armory
team.HIDDEN += ('switch_voice',)         # only the user's own sentence, never a model or a viewer
_direct = agent.direct
def direct(text):
    return (parse(text) if len(text)<200 else None) or _direct(text)
agent.direct = direct

# ---- the phone ----

# It keeps her normal voice. The health log speaks there too, and that must never wait for the graphics card.
_sound = phone.Mouth.sound
def sound(self,*args,**kw):
    with lumi_voice.plain():
        return _sound(self,*args,**kw)
phone.Mouth.sound = sound
