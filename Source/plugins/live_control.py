"""The Live Control Center by voice: "Maya, check for updates", "restart your voice engine", "how long have you been running?".

Only Robin's own microphone and keyboard come here, because agent.py asks the plugins only for his words. Chat, pretend viewers, subtitles and her own lines never do.
While a show runs she says nothing about it that viewers could hear: the answer stands in the window.
"""
import asyncio
import re
import agent
import armory
import stage
import team
from registry import jarvis_tool, schema, choice

DO = ('open','check','scan','safe','pending','health','personality','activities','running','later')
HARD = ('all','voice','twitch','tiktok','ears','obs','avatar','brain','undo','working')

def _private(text,short='Done. Look at your window.'):
    """What viewers could hear is only that it is done."""
    import live_update
    if not stage.live():
        return text
    if live_update.tell:
        live_update.tell(text,'ok')
    return short

@jarvis_tool('live_control','Maya looks for updates, takes the safe ones, or tells how her parts are.',schema(('do',),do=choice(*DO)),'low')
async def live_control(do='health'):
    import live_parts
    import live_update as u
    if do=='open':
        if u.tell:
            u.tell('','go')
        return 'Here it is.'
    if do=='running':
        n = live_parts.numbers()
        return f'I have been awake for {live_parts._long(n["up"])}, and I did not blink once.'
    if do=='check':
        await asyncio.to_thread(u.scan,True)
        text = await asyncio.to_thread(u.github) if u.settings()['github'] else ''
        return _private((f'There are {len(u.waiting)} updates.' if len(u.waiting)>1 else 'There is one update.' if u.waiting else 'Nothing is new.')+(' '+text if text.startswith('There is') else ''))
    if do=='scan':
        await asyncio.to_thread(u.scan,True)
        return _private('Somebody changed files of mine.' if 'local' in u.waiting else 'My files are the ones that I run.')
    if do=='safe':
        return _private(await live_parts.every())
    if do=='pending':
        rows = [x.row() for x in u.waiting.values()]
        return _private(' '.join(f'{r["title"]}: {r["how"] or r["reason"] or "not checked yet"}' for r in rows[:4]) or 'Nothing is waiting.')
    if do=='health':
        await live_parts.look()
        bad = [(p[1],live_parts.rows[p[0]]['text']) for p in live_parts.PARTS if live_parts.rows[p[0]]['state'] in ('red','yellow')]
        return _private(' '.join(f'{n}: {t}' for n,t in bad[:3]) or 'Everything that is on works.')
    if do in ('personality','activities'):
        good,text = await live_parts.again('personality')
        return _private(text)
    if do=='later':
        if not u.can_again():
            return _private('I was not started by the new start file, so nobody could open me again.')
        u.again = 'stream'
        return _private('What needs a start of me comes when no show has run for a minute.')
    return 'I do not know that.'

@jarvis_tool('live_control_change','Maya begins one of her parts again, takes an update back, or installs all that fit.',schema(('do',),do=choice(*HARD)),'high')
async def live_control_change(do=''):
    import live_parts
    import live_update as u
    if do=='all':
        return _private(await live_parts.every(True))
    if do in ('undo','working'):
        return _private(await u.undo())
    good,text = await live_parts.again(do)
    return _private(text)

_M = r"(?:the |your |my )?"
SAYS = (
    ('open',re.compile(r"(?:open|show)(?: me)? "+_M+r"(?:live )?control cent(?:er|re)",re.I)),
    ('check',re.compile(r"(?:check|look) for (?:new )?updates?|(?:are|is) there (?:any |a )?(?:new )?updates?",re.I)),
    ('scan',re.compile(r"(?:scan|look|check) (?:for )?"+_M+r"(?:local|changed) (?:changes|files)",re.I)),
    ('safe',re.compile(r"(?:apply|install|take) "+_M+r"safe updates?",re.I)),
    ('all',re.compile(r"(?:apply|install|take) (?:all )?"+_M+r"(?:compatible |remaining )?updates?(?: now)?",re.I)),
    ('later',re.compile(r"(?:apply|install|take) "+_M+r"(?:remaining |other |all )?updates? after "+_M+r"(?:stream|show|live)",re.I)),
    ('pending',re.compile(r"what (?:still )?(?:needs|has to be) updat(?:ing|ed)|(?:which|what) updates? (?:are|is) (?:pending|waiting)",re.I)),
    ('health',re.compile(r"(?:check|how is|test) (?:your|the) system(?: health)?|(?:run|do) a (?:system )?health check",re.I)),
    ('voice',re.compile(r"(?:restart|reset|fix) "+_M+r"voice(?: engine)?",re.I)),
    ('ears',re.compile(r"(?:restart|reset|fix) "+_M+r"(?:ears|hearing|speech recognition)",re.I)),
    ('brain',re.compile(r"(?:restart|reload|reconnect) (?:your |the )?(?:brain|ollama|language model)",re.I)),
    ('twitch',re.compile(r"(?:reconnect|restart) (?:to )?(?:the )?twitch(?: chat)?",re.I)),
    ('obs',re.compile(r"reconnect (?:to )?obs",re.I)),
    ('avatar',re.compile(r"(?:reconnect|restart) (?:your |the )?(?:avatar|vtube studio)",re.I)),
    ('personality',re.compile(r"(?:reload|refresh) (?:your |the )?personality",re.I)),
    ('activities',re.compile(r"(?:reload|refresh) (?:your |the )?activities",re.I)),
    ('undo',re.compile(r"(?:undo|take back|roll back|revert) (?:the )?(?:last )?update",re.I)),
    ('working',re.compile(r"restore (?:your |the )?last working version",re.I)),
    ('running',re.compile(r"how long have you been (?:running|on|awake|up)",re.I)))
def parse(text):
    s = ' '.join(str(text or '').replace('\u2019',"'").split()).strip(' .!?')
    s = re.sub(r"^(?:(?:hey |ok(?:ay)? )?maya[,.! ]+)?(?:please |can you |could you )*",'',s,flags=re.I)
    s = re.sub(r"(?:[, ]+(?:please|maya|now))+$",'',s,flags=re.I)
    for do,rule in SAYS:
        if rule.fullmatch(s):
            return ('live_control_change' if do in HARD else 'live_control'),dict(do=do)
    return None

NAMES = ('live_control','live_control_change')
armory.INSIDE |= set(NAMES)                # a part of Maya herself
team.HIDDEN += NAMES                       # only Robin's own sentence, never a model and never a viewer
_direct = agent.direct
def direct(text):
    return isinstance(text,str) and len(text)<140 and parse(text) or _direct(text)
agent.direct = direct
