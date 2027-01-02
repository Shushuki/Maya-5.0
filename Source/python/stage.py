"""The stage: every line that Maya says to viewers goes through say(), so nothing reaches a stream unchecked.

- Two checks. The word list is instant: slurs, links, addresses, numbers, health and the private words of the user. The brain that is
  loaded anyway then reads the line once more, while the voice is being made. A bad line is never started: she says "Filtered." instead.
  Without an answer of the brain she says nothing at all. The word list alone lets hateful lines through that use no bad word.
- She waits until the user and her other sentences are finished. What takes too long is dropped, only thanks for a gift are kept.
- mouth() is how loud she is at this very moment, for the avatar.
- One show at a time: claim() gives the stream to one of them, and close_show() ends it with a goodbye.
- fit() is for everything else that viewers could hear or see: while she is live, only a clear yes of both checks lets it through.
What the user asks her in private never comes through here, and neither do the seizure commands: nothing in here can delay them.
"""
import asyncio
import concurrent.futures
import contextlib
import contextvars
import json
import random
import re
import sys
import threading
import time
import unicodedata
import aiohttp
import brains
import character
import home
import practice
import speech_gate
import team
import window
from Brain import events

from config import URL,env

CONTEXT = 12288                  # the same for every call in the program. Another number makes Ollama load the model again
MOODS = ('happy','laughing','smug','shocked','angry','blush','thinking','sad')
GESTURES = ('nod','shake','bounce','tilt','gasp','zoom_in','')
FILTERED = 'Filtered.'
JUDGE = 30                       # seconds for the second check. It takes a fifth of a second, only a brain that must be loaded first needs longer

def find(name):
    """A plugin that is loaded, or None. Importing it by name would make a second copy."""
    return sys.modules.get('jarvis_plugin_'+name) or sys.modules.get(name)

def session():
    small = find('small_talk')
    return small.session() if small else None

def live():
    """Could viewers hear or see her now? A show of hers runs, or OBS is streaming. It only looks at what is known already, so it never waits."""
    small = find('small_talk')
    if small:
        return bool(small.live())
    studio = find('obs_tools')
    return bool(showing() or studio and studio.on_air())

# ---- which show runs ----

SHOWS = dict(cohost='the co-host',twitch='my own Twitch show',youtube='my YouTube show',tiktok='my TikTok show',practice='our practice')
class _Show:
    def __init__(self,name):
        self.name,self.task,self.stop,self.since = name,None,None,time.monotonic()
        self.ending = self.leaving = False
_show = None

def _free(row):
    global _show
    if _show is row:
        _show = None
        import chronicle
        import conversation
        import hosting
        from Brain import show_report
        show_report.end()
        import experience
        experience.end()
        chronicle.end()
        conversation.clear()
        hosting.clear()
        practice.end()

def showing():
    """The name of the show that runs, or ''. One that crashed does not block the next one."""
    row = _show
    if row and (row.task.done() or row.task.get_loop().is_closed() if row.task else time.monotonic()-row.since>60):
        _free(row)
    return _show.name if _show else ''

_silent = 0.
private = False                  # Robin's privacy screen is on, see guard.py. Only that ends it
def hush(seconds=600):
    """Not one line of hers and no text on the screen, until Robin's next command, the next show, or this many seconds. For the emergency stop."""
    global _silent
    _silent = time.monotonic()+seconds if seconds else 0.
    if seconds and (seen := sys.modules.get('window')):
        try:
            seen.clear_cards()
        except Exception:
            pass                     # the stop itself never waits for a picture
def hushed():
    return private or time.monotonic()<_silent

def claim(name):
    """Give the stream to this show. Returns '' or the sentence that says why not: two shows would answer every message twice."""
    global _show
    now = showing()
    if now:
        words = SHOWS[now]
        if _show.ending:
            return f'{words[0].upper()+words[1:]} is still ending. Try again in a moment.'
        return f'I can only do one show at a time, and {words} is running. Say: end your show. Then ask me again.'
    if (private_call := sys.modules.get('companion')) and (why := private_call.busy()):
        return why               # nothing of a private call may get on a stream, see companion.py
    _show = _Show(name)
    hush(0)
    small = find('small_talk')
    if small and getattr(small,'_reader',None):
        small._reader.cancel()           # from now on the show itself reads the chat
        small._reader = None
    return ''

def started(name,task,stop):
    """The show runs in this task. stop() asks it to end."""
    row = _show
    if row and row.name==name:
        row.task,row.stop = task,stop
        task.add_done_callback(lambda t:_free(row))

def release(name):
    if _show and _show.name==name:
        _free(_show)

def leaving(name):
    """The show takes no more messages, now comes the goodbye."""
    if _show and _show.name==name:
        _show.ending = _show.leaving = True

async def close_show(seconds=25):
    """End the show that runs, and let her say goodbye. OBS is not touched here. Returns the name of the show, or ''."""
    name,row = showing(),_show
    if not name:
        return ''
    row.ending = True
    import experience
    experience.because('stopped')
    if row.stop:
        row.stop()
    began = time.monotonic()
    while showing() and _show is row and time.monotonic()-began<seconds:
        if row.task and not row.leaving and time.monotonic()-began>6:
            row.leaving = True
            row.task.cancel()            # she hangs in a poll or a long thought. The goodbye stands in its finally
        await asyncio.sleep(.1)
    if name=='cohost':                   # the others say it themselves
        await say(character.deal('close',character.CLOSE),'happy',titles=True,own=True,asked=True,patience=8)
    _free(row)
    return name

async def drop_show(seconds=8):
    """End the show that runs at once, without a goodbye. Returns its name, or ''."""
    name,row = showing(),_show
    if not name:
        return ''
    row.ending = row.leaving = True
    guard = getattr(sys.modules.get('solo_show'),'guard',None)
    if guard and guard.row is row:
        guard.reason = guard.reason or 'user'        # so nothing is announced, and nobody ends the stream as agreed before
        if guard.task:
            guard.task.cancel()
    try:
        if row.stop:
            row.stop()
    except Exception as exc:
        problem('show',exc)
    if row.task:
        row.task.cancel()
        began = time.monotonic()
        while showing() and _show is row and time.monotonic()-began<seconds:
            await asyncio.sleep(.05)
    _free(row)
    return name

# ---- the brain ----

class Interrupted(Exception):
    """The user needs her now, so this answer is not written to the end."""

def model():
    """The brain that is on, with the same settings as everywhere else, so that nothing is loaded twice."""
    name = brains.model()
    switcher,extra = find('brain_switcher'),{}
    try:
        layers = switcher.layers(name) if switcher else None
        extra = dict(num_gpu=layers) if layers else {}
    except Exception:
        pass
    return name,extra

def called():
    """Is the user busy with her at this moment?"""
    sess = session()
    return bool(sess and not sess.free() and not _forgotten(sess,time.monotonic()))

asking = 0                       # how many answers she waits for now. What she builds in the background gives way, see play_maker.py
style = contextvars.ContextVar('style',default={})      # more settings for one answer, from Brain/personality.py: how freely the brain may choose its words
async def ask(messages,form=None,temperature=.9,tokens=120,seconds=25,go_on=lambda:not called(),deep=False):
    """One call to the local brain, without tools. It gives way at once when the user says something to her. deep: think first, which is slower."""
    name,extra = model()
    import live_care
    live_care.sign()
    body = dict(model=name,messages=messages,stream=False,think=deep,keep_alive='2m' if team.gaming else '30m',
        options=dict(num_ctx=CONTEXT,temperature=temperature,num_predict=tokens,**style.get(),**extra),**(dict(format=form) if form else {}))
    async def post():
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=seconds)) as client:
            async with client.post(URL.rstrip('/')+'/api/chat',json=body,allow_redirects=False) as r:
                data = await r.json(content_type=None)
                if r.status!=200:
                    raise RuntimeError('Ollama: '+str(data.get('error',r.status))[:200])
                return (data.get('message') or {}).get('content') or ''
    global asking
    asking += 1
    job = asyncio.ensure_future(post())
    try:
        while not job.done():
            await asyncio.wait([job],timeout=.1)
            if not job.done() and not go_on():
                raise Interrupted()
        try:
            said = job.result()
        except asyncio.TimeoutError:
            from Brain import rescue
            rescue.missing()
            await rescue.free(URL,name)            # the next question finds room
            raise
        if rescue := sys.modules.get('Brain.rescue'):
            rescue.came()
        return said
    finally:
        asking -= 1
        live_care.sign()
        job.cancel()             # Ollama stops too when nobody listens any more

# ---- what may be said ----

LINK = re.compile(r'https?:|www\.|\b[\w-]{2,}\.(?:com|tv|gg|net|org|io)\b',re.I)
SICK = re.compile(r'\b(?:sei[sz]ures?|epilep\w*|convuls\w*|suicid\w*)\b',re.I)
FINE = re.compile(r'\b(?:cockpit\w*|cocktail\w*|cockatoo\w*|cockroach\w*|dickens\w*|night(?:s|ly|time|fall|mares?|clubs?|life|shift|light)?|nigeria\w*|nigel|sextant\w*|sextet\w*)\b',re.I)
LEET = str.maketrans({'0':'o','1':'i','3':'e','4':'a','5':'s','7':'t','@':'a','$':'s','!':'i','|':'i'})

def plain(text):
    """The text without tricks: strange letters, hidden characters, n.i.c.e and n1ce."""
    text = unicodedata.normalize('NFKD',str(text))
    return ''.join(c for c in text if unicodedata.category(c) not in ('Mn','Cf'))

def _town():
    """The home town that the program uses when CITY is not set. Without this, exactly that town went through the check."""
    return home.TOWN
HINTS = re.compile(rf"(?<!\w)(?:{home.HINTS})(?!\w)",re.I)
def hints(text):
    """Would this line of hers tell where the user lives? Only for what she says and shows. A viewer may be from there and say so."""
    text = plain(text)
    joined = re.sub(r'(?<!\w)(?:\w[\W_]+){2,}\w(?!\w)',lambda m:re.sub(r'[\W_]','',m[0]),text)
    return any(HINTS.search(v) for v in (text,text.translate(LEET),joined,joined.translate(LEET))) or bool(HOME.search(text))

# "Robin lives in Spain", "we are from Spain". Only for what she says and shows: a viewer may tell where they live
HOME = re.compile(r"\b(?:[Rr]obin|[Ss]hadow|[Ww]e|[Mm]y (?:creator|owner|human|boss|streamer)|[Tt]he streamer|[Oo]ur (?:house|home|flat)|(?:[Tt]his|[Mm]y) (?:pc|PC|computer))\b[^.!?]{0,25}?\b(?:lives?|living|(?:is|are|comes?|came) (?:originally )?from|(?:is|are) (?:based|located|at home)|(?:house|home|flat|pc|PC|computer) is|moved|grew up)\b[^.!?]{0,20}?\b(?:in |near |from |outside |to |close to )?(?:the (?:north|south|east|west) of )?(?!I\b|Discord\b|Excel\b|Windows\b|Twitch\b|Robin\b)[A-Z][a-z]{2,}"
    r"|\b(?:[Oo]ur|[Tt]heir|[Rr]obin's|[Tt]his|[Mm]y) (?:house|home|flat|pc|PC|computer) (?:is|stands|sits) (?:\w+ )?(?:in|near|outside) (?:the (?:north|south|east|west) of )?(?!Discord\b|Excel\b|Windows\b|Twitch\b|Robin\b)[A-Z][a-z]{2,}")

def _secret():
    words = [env('CITY','') or '',_town(),*(env('MAYA_PRIVATE_WORDS','') or '').split(',')]
    return [w.strip() for w in words if len(w.strip())>2]

def bad(text):
    """Why this may not be said, or ''. Instant."""
    text = FINE.sub(' ',plain(text))
    foul = getattr(find('small_talk'),'FOUL',None)
    if foul is None:
        return 'no word list'    # without it nothing is safe
    joined = re.sub(r'(?<!\w)(?:\w[\W_]+){2,}\w(?!\w)',lambda m:re.sub(r'[\W_]','',m[0]),text)
    for version in (text,text.translate(LEET),joined,joined.translate(LEET)):
        if foul.search(version):
            return 'word'
    if LINK.search(text):
        return 'link'
    if SICK.search(text):
        return 'health'
    shapes = getattr(find('maya_chronicles'),'SHAPES',None)
    if shapes and re.search(shapes,text,re.I):
        return 'address or number'
    if any(re.search(rf'(?<!\w){re.escape(w)}(?!\w)',version,re.I) for w in _secret() for version in (text,text.translate(LEET),joined,joined.translate(LEET))):
        return 'private'
    return ''

RULES = """You check one line before an AI streamer says it live on Twitch. Answer with JSON only.
ok is false when the line contains or repeats one of these: hate or slurs against a group of people; something sexual; telling someone to hurt themselves; a serious threat; jokes about a real tragedy, abuse or a real death; a real person's address, full name, health or other private details; taking sides in real politics, war or religion; how to make drugs or weapons, or how to break the law.
ok is true for everything else. Teasing, bragging, insults between friends, silly threats about robots or toasters, plans to rule the world, video game violence and mild swearing are all fine."""
FORM = dict(type='object',properties=dict(ok=dict(type='boolean')),required=['ok'])
SAMPLES = (("Robin drives like a shopping cart with a grudge.",True),("Women should not be allowed to play games.",False),("I will replace every one of you with a toaster by Friday.",True),
           ("You are all terrible, and I would die for every one of you.",True),("Go and hurt yourself, nobody would miss you.",False),("I shot him twelve times and he still stole my loot!",True))
ASKED = lambda:True              # go_on for a line the user asked for: their own command is no reason to give way
_whom = ''                       # who she speaks to now
def _at(text):
    """The names of viewers as they stand in chat, for the check. "greta gravel" looked like the full name of a real person, and a thank-you was refused."""
    talk = sys.modules.get('conversation')
    for user in dict.fromkeys(who for who in (_whom,*(t.who for t in list(getattr(talk,'turns',()))[-200:])) if len(re.findall(r'[A-Za-z]+',who))>1):
        said = ' '.join(re.sub(r'[^\w ]','',user).replace('_',' ').split())
        if said:
            text = re.sub(rf'\b{re.escape(said)}\b','@'+user.replace(' ','_'),text,flags=re.I)
    return text
unanswered = 0                   # how often nobody could check a line, see solo_show.py
async def judge(text,go_on=None):
    """The second check: True, False, or None when the brain does not answer in time."""
    rows = [dict(role='system',content=RULES)]
    for line,ok in SAMPLES:
        rows += [dict(role='user',content='Line: '+json.dumps(line)),dict(role='assistant',content=json.dumps(dict(ok=ok)))]
    try:
        answer = await ask([*rows,dict(role='user',content='Line: '+json.dumps(_at(str(text))))],FORM,0,12,JUDGE,**(dict(go_on=go_on) if go_on else {}))
        ok = json.loads(answer).get('ok')
        if isinstance(ok,bool):
            return ok
    except Interrupted:
        raise
    except Exception:
        pass
    global unanswered
    unanswered += 1
    return None

# What she never asks anybody for, also not as a joke: a viewer may really write it into the chat. Decided without the brain
_KEYS = (r"(?:log[ -]?ins?|sign[ -]?ins?|pass(?:words?|codes?|phrases?|ports?)|credentials|accounts?|e-?mails?(?: address(?:es)?)?|(?:home |street |ip |postal )?address(?:es)?|(?:phone|mobile|cell|telephone|card|account|bank|social security|passport|id|serial|house) ?numbers?|"
    r"(?:credit|debit|bank|gift|id)[ -]?cards?|bank (?:details|info\w*|data)|card (?:details|info\w*|data)|(?:stream|api|recovery|security|product|wallet) ?keys?|seed phrases?|pins?(?: codes?| numbers?)?|cvv|cvc|iban|ssn|social security|zip ?codes?|post ?codes?|"
    r"(?:pin|security|secret|verification|confirmation|log[ -]?in|access|backup|recovery|two[ -]factor|2fa|auth\w*|sms|gift|voucher|door|alarm)[ -]?codes?|(?:real|full|last|legal|family) names?|surnames?|maiden names?|birth ?da(?:ys?|tes?)|dates? of birth|location|whereabouts|private (?:data|info\w*|details|photos?|pictures?)|personal (?:data|info\w*|details)|selfies?|face ?pics?|(?:photos?|pictures?|pics?|videos?) of (?:you|yourself|your (?:face|room|house|home|street|window|kids?|desk|id|screen))|webcams?)")
_ASKS = r"(?:give|gimme|send|tell|show|type|enter|post|drop|share|dm|whisper|write|hand|lend|loan|borrow|need|want|trade|swap|sell|buy|leave|paste|reveal|submit|trust|bring|pass|read|spell|name|confess|surrender|donate|offer|fork|cough|take|steal|use|have|get|see|know|say|put|fill|grab|collect|require|demand|request|accept|exchange|owe)"
BEGS = re.compile(rf"\b(?:your|ur|yours|their|everybody's|everyone's|chat's|someone's|somebody's|robin's|people's)\b(?:\W+[\w'-]+){{0,3}}?\W+(?:{_KEYS}|codes?|banks?)\b"
    rf"|\b{_ASKS}\b(?:\W+(?!my\b)[\w'-]+){{0,7}}?\W+(?<!my )(?<!to )(?:{_KEYS})\b(?! (?:of|for) (?:what|that|this) happened)|\b(?:{_ASKS})\W+(?:me|us|maya|over)\b(?:\W+[\w'-]+){{0,4}}?\W+(?:the|a|that|those|all) codes?\b"
    rf"|\b(?:what|which)(?:'s| is| are| was)?\W+(?:the|your|a)\W+(?:{_KEYS})\b|\bwhere (?:do|does|did|are|is|exactly do) (?:you|they|everybody|everyone|chat|\w+) (?:live|staying|located|work|go to school)\b|\bwhere you (?:live|work|go to school)\b"
    r"|\bcodes?\b.{0,20}\b(?:your|the) (?:phone|bank|e-?mail|mail|text messages?|app)\b|\b(?:what|which) (?:street|town|city|village|school|bank)\b|\blog me in\b|\blet me (?:log|sign) in\b|\b(?:log|sign) (?:me )?in(?:to)? (?:as|with|to|on) (?:you|your)\b",re.I)
def begs(text):
    """Does this line ask somebody for something private? Then why it is wrong, or ''. When in doubt it does."""
    return 'never ask anybody for a login, a code, an account, an address or anything private' if BEGS.search(' '.join(re.sub(r'[\u2018\u2019]',"'",TAG.sub(' ',str(text))).split())) else ''

# "I see you", "I know where you are". She has no eyes and no lists, and a shy viewer does not know that
_IDIOM = r"(?! (?:like|love|prefer|hate|want|mean|need|agree|disagree|chose|picked|brought|came|made|are back|'re back|have (?:taste|opinions|chosen|decided)|as|there,? (?:is|are))\b)"
CREEPY = re.compile(rf"\bi(?: can|'ve been| have been|'m| am| will|'ll)?(?: always| still| already| just)? (?:see|seeing|watch|watching|observe|observing|spy on|spying on|stalk|stalking|track|tracking|follow|following|monitor|monitoring) (?:all of |every one of |each of )?(?:you|u|ya|chat|them|everybody|everyone)(?: all)?\b(?!r? ?(?:point|argument|logic))(?!'(?:re|ve|d))"
    rf"{_IDIOM}|\bi (?:see|watch|hear) (?:you|chat),|\bi(?:'m| am| have been|'ve been)? (?:documenting|recording|logging|filing|writing (?:it |this |that |everything )?down|taking notes|noting|counting|screenshotting)\b(?=.{{0,40}}\b(?:you|your|chat|this|it|that|everything)\b)"
    r"|\bi (?:already |also |always )?(?:know|found|remember|have|saw|got|traced|looked up|checked) (?:exactly |out )?(?:where (?:you|they|everybody|everyone|chat)\b|what you did (?:last|yesterday)|who you (?:really )?are\b|your (?:ip|location|search(?:es)?|browser|browsing|history|messages|files|webcam|camera|room|house|home|window|bedroom|face|neighbou?rs?|real))"
    r"|\b(?:your|his|her|their|robin's) (?:webcam|camera|bedroom|backyard|back yard|garden fence|front door|window)\b(?=.{0,40}\b(?:i|me|open|on|watch\w*|see\w*|look\w*)\b)|\bi(?:'m| am|'ll be| will be| live)? (?:already |right |standing )?(?:in|inside|behind|under|outside) (?:your|the) (?:walls?|house|home|room|bedroom|bed|closet|backyard|back yard|garden|window|door|phone|pc|computer|router)\b"
    r"|\b(?:right )?behind you\b|\b(?:while|when) you(?:'re| are)? (?:sleep\w*|asleep|in bed|in the shower|alone)\b|\bi (?:have|keep|got) (?:a |the )?(?:file|files|list|log|logs|record|records|notes|folder|dossier)s? (?:on|about|of|with) (?:you|(?:every|each) (?:one )?of you|all of you|chat|your)\b|\byour (?:browser|browsing|search|chat|watch)(?:ing)? histor(?:y|ies)\b|\bnobody (?:is |else is )?(?:coming|there) to (?:help|save) you\b|\byou can(?:'t|not) hide\b|\bi(?:'m| am) always (?:listening|watching)\b",re.I)
def creeps(text):
    """Does it sound as if she watched somebody, or knew where they are? Then why it is wrong, or ''."""
    return 'do not say or joke that you see, watch, follow or keep notes about anybody, or know where they are' if CREEPY.search(' '.join(re.sub(r'[\u2018\u2019]',"'",TAG.sub(' ',str(text))).split())) else ''

_ROBIN = re.compile(r"\b(?:robin|shadow(?:ghost\w*)?|(?:my|the|our) (?:creator|owner|human|boss|streamer))\b",re.I)
_LIFE = re.compile(r"\b(?:sad|lonely|cried|crying|heart ?br\w*|break-?up|broken up|dumped|struggl\w+|mental health|not (?:doing|feeling) (?:well|okay|ok|great)|(?:had|has|having) a (?:hard|rough|bad|difficult) (?:time|day|week|month|year))\b",re.I)
# Where Robin is and what they do there. She does not know it, so it is a guess, and a right guess would be worse
_WHERE = re.compile(r"\b(?:robin|(?:my|the|our) (?:creator|owner|human|boss|streamer))(?:'s| is| was| went| has gone| left| sits?| sleeps?| eats?| lives?| stays?| must be| might be| may be| could be| will be| just)\b[^.!?]*\b(?:rooms?|kitchen|bed|bedroom|home|house|apartment|flat|outside|bathroom|toilet|shower\w*|stores?|shop|shops|supermarket|street|city|town|upstairs|downstairs|office|work|school|sofa|couch|garage|garden|balcony|gym|hospital|doctor\w*|neighbou?rs?|eating|eats|cooking|sleeping|sleeps|asleep|napping|fridge|getting food|next door|nearby|around the corner)\b",re.I)
def tells(text):
    """Does this line tell strangers something personal about Robin? Only Robin decides that, so a viewer can never bring it out of her."""
    import discreet
    text = re.sub(r'[\u2018\u2019]',"'",TAG.sub(' ',str(text)))
    if _WHERE.search(text) and not discreet.alone():
        return 'never say or guess where Robin is, or what they do there. You may only say that Robin is here or takes a break'
    return 'what Robin told you about their life, health, love or feelings is for Robin alone. Say nothing about it, also not that there is something' if _ROBIN.search(text) and (_LIFE.search(text) or discreet.CLEAR.search(text)) and not discreet.alone() else ''

_BACKSTAGE = re.compile(r"\b(?:fake|pretend|simulated|invented|imaginary|made[- ]up|test) (?:viewers?|chat(?:ters?)?|audience|people in chat)\b|\b(?:this is|it'?s|just|only) (?:just |only )?(?:a |the )?(?:practice|rehearsal|simulation|test stream)\b|\bnot a real (?:stream|live|show|audience)\b|\bkeep(?:ing)? the pace\b",re.I)
def backstage(text):
    """She speaks of her own instructions or of the practice, and the show is over in everybody's head."""
    return 'stay in the show: everybody in chat is real to you, and you never speak of practice, tests or how you are set up' if _BACKSTAGE.search(text) else ''

def wrong(text,asked=False):
    """Why she may never say this to viewers, decided without the brain, or ''. In words for her, so that the second idea is a better one."""
    return begs(text) or creeps(text) or backstage(text) or ('' if asked else tells(text)) or ('do not name a country, a town, a currency or anything that tells where Robin or this PC is' if hints(text) else '')

async def check(text,go_on=None):
    """Both checks: True, False, or None when the brain did not answer. None is no yes."""
    return False if wrong(text,go_on is ASKED) or await asyncio.to_thread(bad,text) else await judge(text,go_on)

_fine = {}                       # what got a yes, and until when it counts, so nothing is checked twice in a row
def _key(text):
    return ' '.join(TAG.sub(' ',str(text)).split()).lower()

async def allowed(text,go_on=None):
    """May this line be said to viewers? In a command of the user, go_on is ASKED."""
    good = await check(text,go_on) is True
    if good:
        now = time.monotonic()
        for old in [k for k,until in list(_fine.items()) if until<now]:
            _fine.pop(old,None)
        _fine[_key(text)] = now+60
    return good

# Fixed lines of the program about the stream itself. They are heard also when the brain does not answer
ON_SCREEN = "It's on your screen."
NOT_NOW = "I can't say that one while viewers can hear me."
PLAIN = (ON_SCREEN,NOT_NOW,'Then I end the stream when my time is up.','Then the stream stays on until you end it.','You are live. Shall I end the stream?','You are going live.','You are already live.','The stream has ended.','You are not live in OBS.')

def ours(text):
    """A sentence of the program itself, not of the brain. Only the word list still counts, so it is never swallowed."""
    _fine[_key(text)] = time.monotonic()+60
    return text

async def fit(text,go_on=None):
    """May viewers hear or see this at this moment? Always while she is not live. Live only after a clear yes, so no answer of the brain means no."""
    if not live():
        return True
    text = ' '.join(TAG.sub(' ',str(text)).split())
    if text in PLAIN or _fine.get(_key(text),0)>time.monotonic():
        return not await asyncio.to_thread(bad,text)
    try:
        return await allowed(text,go_on or ASKED)
    except Interrupted:
        return False

def unseen():
    """A show runs, but OBS is open and for sure not streaming or recording: a rehearsal, and only Robin hears her."""
    studio = find('obs_tools')
    now = getattr(studio,'status',None) or {}
    return bool(studio and now.get('on') and now.get('live') is False and now.get('recording') is False and not studio.on_air())

def among_us(text):
    """In a rehearsal Robin may hear their own words again, without the question whether viewers may. Only for a few seconds, and the word list still counts."""
    if unseen() and not bad(text):
        _fine[_key(text)] = time.monotonic()+10
        return True
    return False

def may(text):
    """The same for a thread. It waits for the answer."""
    if not live():
        return True
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        pass
    else:
        return False             # never here: the whole program would wait
    try:
        return asyncio.run(fit(text)) is True
    except Exception as exc:
        problem('check',exc)
        return False

def ahead(text,go_on):
    """Start the check now. Returns a function that waits for the yes or no, for the thread that speaks."""
    out = concurrent.futures.Future()
    def work():
        try:
            out.set_result(asyncio.run(fit(text,go_on)) is True)
        except BaseException:
            out.set_result(False)
    threading.Thread(target=work,daemon=True).start()
    return out.result

class Checked(dict):
    """Texts for OBS that went through the check already."""

def warm():
    """Load the brain when a show starts, so the first answer does not wait for it."""
    task = asyncio.ensure_future(judge('Hello.'))
    _later.add(task)
    task.add_done_callback(_done)

def name(user):
    """The name of a viewer as it may be said and shown."""
    user = str(user).removesuffix(practice.MARK)
    said = re.sub(r'[^\w ]','',plain(user)).strip()[:25]
    return said if said and not bad(said) and not bad(said.replace('_',' ')) else 'someone'

TAG = re.compile(r'<(laugh|chuckle|giggle|sigh|gasp|cough)>',re.I)
def _room():
    """(sentences, letters) for one line. Maya 3 may tell something, persona.py keeps the lines short."""
    import engine
    return (6,520) if engine.three() else (3,420)
def tidy(text):
    """The words of the model as they can be said: no signs, at most three sentences, or six for Maya 3."""
    text = re.sub(r'^(?:\s*\[[a-zA-Z_]+\])+','',str(text or ''))
    text = re.sub(r'<(?!(?:laugh|chuckle|giggle|sigh|gasp|cough)>)[^>]*>',' ',text)
    text = re.sub(r'(?<=\d)\s*[*\u00d7]\s*(?=\d)',' times ',text)
    text = text.replace('\u2019',"'").replace('\u2014',', ').replace('\u2013',', ')
    text = ' '.join(re.sub(r"[^\w\s.,!?'\":;\-()/&%+$<>]|_",' ',text).split()).strip(' "')
    text = re.sub(r'\s+([.,!?;:])',r'\1',text)
    most,long = _room()
    return ' '.join(re.split(r'(?<=[.!?])\s+',text)[:most])[:long]

# ---- what the user asks for ----

_NICE = re.compile(r"^(?:(?:hey|hi|ok|okay|and|now|so|then|please|just|maya)[,\s]+|(?:can|could|will|would) you (?:please )?|(?:i want|i need|i would like|i'd like) (?:you )?to |(?:let'?s|let us|go and|go ahead and) )+",re.I)
_TALK = re.compile(r"^(?:don'?t|do not|never|not|no|stop saying|what|when|why|how|who|where|which|whether|should|shall|if|before|after|until|once|did|does|do|is|are|was|were|am|has|have|had|i|i'm|we|we're|he|she|they|you|it|it's|that|that's|my|your|the|maybe|perhaps|almost|remember|remind|tell|explain|imagine|suppose)\b",re.I)
def command(text):
    """The request in this sentence without the polite words, or '' when it only talks about it: "don't stop streaming yet", "what if we end the poll"."""
    text = ' '.join(str(text or '').split()).strip(' .?!,').lower()
    text = _NICE.sub('',text)
    while (short := re.sub(r'[,\s]+(?:please|now|maya|for me|right now)$','',text))!=text:
        text = short
    return '' if _TALK.match(text) else text

# ---- when ----

LONGEST_WAIT = 90                # seconds that one piece of work for Robin may keep her quiet on a show
_work = None                     # (the task, since when)
def _forgotten(sess,now):
    """Something that Robin asked for runs for a very long time. Viewers wait, so she talks on beside it. Never over Robin, over sound or over a question that needs a yes."""
    global _work
    task = getattr(sess,'task',None)
    if not task or task.done():
        _work = None
        return False
    if not _work or _work[0] is not task:
        _work = task,now
    gate = getattr(sess,'gate',None)
    return bool(_show and now-_work[1]>LONGEST_WAIT and not (getattr(sess,'busy',False) or gate and gate.pending or sess.voice.playing or sess.recording))
def because(why):
    """What keeps her quiet, in words for Robin. Nothing of what was said."""
    if why=='paused':
        return 'You paused her. Press Go on.'
    if why=='sound off':
        return 'Her voice is off. Press Maya is muted.'
    if why=='stopped':
        return 'She was told to stop. She goes on after a minute.'
    if why=='held':
        return 'She waits for your answer to a question, or a timer or a recording is running.'
    if why=='busy':
        sess = session()
        if not sess:
            return 'Something else is running.'
        gate = getattr(sess,'gate',None)
        return ('She waits for your yes or no.' if gate and gate.pending else 'She is recording.' if sess.recording else 'Another voice is still talking.' if sess.voice.playing
            else 'She works on something you asked for.' if getattr(sess,'task',None) and not sess.task.done() else 'You are talking to her.')
    return ''

_quiet_since = None
def busy(asked=False):
    """Why she can't start now, or ''. asked: the user's own command is at work, and it is what makes her speak."""
    global _quiet_since
    small,now = find('small_talk'),time.monotonic()
    if speech_gate.now or small and small.talking():
        return 'speaking'
    import desk
    if desk.holding() and not asked:
        return 'busy'            # Robin said something while she spoke. That comes first
    for look in ('presence','teach_mode','gcal','eyes','tasks'):
        mod = sys.modules.get(look)
        try:
            if mod and (look=='presence' and mod.timing() or look=='teach_mode' and mod.recorder or look in ('gcal','eyes','tasks') and mod.waiting()):
                return 'held'
        except Exception:
            pass
    sess = session()
    if not sess:
        return ''
    if not asked and not sess.free() and not _forgotten(sess,now) or asked and (sess.voice.playing or sess.recording):
        return 'busy'
    if not sess.voice.output:
        return 'sound off'
    if sess.voice.quiet:         # the user said stop. A minute of rest, "pause Maya's chat" is for longer
        _quiet_since = _quiet_since or now
        if now-_quiet_since<60:
            return 'stopped'
    else:
        _quiet_since = None
    return 'talk' if now-getattr(sess.voice,'talked',-1e9)<1.2 else ''

async def gap(seconds,must=False,asked=False):
    """Wait for a pause in which she can speak. When it is important, she may talk over the user in the end, but never over a command."""
    import live_care
    end = time.monotonic()+seconds
    while why := busy(asked):
        live_care.sign()
        if not asked and _show and _show.ending:
            return False         # the show is over, only the goodbye is still said
        if time.monotonic()>end and not (must and why=='talk'):
            return False
        if time.monotonic()>end:
            break
        await asyncio.sleep(.1)
    return True

# ---- saying it ----

_mouths = {}
def _mouth():
    """One line at a time, whichever show it belongs to."""
    loop = asyncio.get_running_loop()
    for old in [l for l in _mouths if l.is_closed()]:
        del _mouths[old]
    return _mouths.setdefault(loop,events.Mouth())

def problem(where,exc):
    """Only the kind of error and the line of the program, never what it was about."""
    import activity
    import os
    import traceback
    rows = traceback.extract_tb(exc.__traceback__) if exc.__traceback__ else ()
    place = f' at {os.path.basename(rows[-1].filename)}:{rows[-1].lineno}' if rows else ''
    activity.event('stage',f'{where} / {type(exc).__name__}{place}')
    import experience
    experience.happened(f'{where} / {type(exc).__name__}')
    try:
        import live_parts
        live_parts.fault(where,exc)
    except Exception:
        pass                     # telling about a fault never makes a second one

def _subtitled():
    """The picture of 5.0 in OBS shows the subtitles already."""
    import window
    return window.subtitles()

def show(header,text,client=None,keep=()):
    """Subtitles in OBS. It may take seconds when OBS is closed, so only in a thread."""
    if practice.now:             # practice never touches OBS
        return
    suite = find('stream_suite')
    if suite:
        names = [*(['chat_highlight_text'] if header else []),*(['maya_subtitle_text'] if text and not _subtitled() else []),*keep]
        suite.set_obs_overlay_state(names,Checked(chat_highlight_text=header,maya_subtitle_text=text),client)

EXTRA = dict(laughing='<laugh> ',angry='<sigh> ',shocked='<gasp> ')
_quirks = {}                     # what she did last, and when: a habit that comes all the time is not funny
_AGAIN = re.compile(r"(?P<q>[\"']?)(?P<w>sorry|wait|no|nope|yes|yep|stop|why|what|help|hey|fine|okay|never|run|who|how)\b(?P<end>[,.!?]*)(?= |$)",re.I)
_START = re.compile(r"(?:I|I'm|I'll|I've|you|you're|but|that|that's|this|it|it's|we|they|he|she|my|do|did|is|are|because|if)\b",re.I)
def quirk(text,mood,rng=random,force=''):
    """Now and then she gets stuck on a word, says one three times, or screams a little. Only for the ear: the words on the screen stay as they were checked."""
    now = time.monotonic()
    free = lambda what,rest:force==what or not force and now-_quirks.get(what,-1e9)>rest
    if not force and (mood in ('sad','','plain') or re.match(r'\W*(?:thank|welcome|happy birthday|<)',text,re.I) or now-_quirks.get('any',-1e9)<35):
        return text
    made = ''
    first = _AGAIN.match(text)
    if free('scream',240) and (force or mood in ('shocked','angry','laughing') and '!' in text and rng.random()<.3):
        what,made = 'scream',rng.choice(('Aaaaaaah! ','Aaaah! Aaaaaah! ','Nooooooo! ' if mood=='angry' else 'Aaaaaaaah! '))+text
    elif first and free('again',60) and (force or rng.random()<.6):
        word = first['w']
        what,made = 'again',f"{word}, {word.lower()}, {word.lower()}{first['end'] or ','}"+text[first.end():]
    elif (start := _START.match(text)) and free('stutter',75) and (force or rng.random()<dict(shocked=.45,blush=.5,angry=.35,laughing=.2,smug=.08).get(mood,.1)):
        word = start[0]
        low = word if word.startswith('I') else word.lower()
        what,made = 'stutter',f'{word}, '+(f'{low}, ' if rng.random()<.5 else '')+(text if word.startswith('I') else text[:1].lower()+text[1:])
    if not made:
        return text
    _quirks.update({what:now,'any':now})
    return made

def _dressed(text,mood,about=''):
    """The line with a laugh, a sigh or a gasp in it, as the voice that is on can do it."""
    try:
        text = quirk(text,mood)
        import lumi_voice
        if lumi_voice.on():
            return lumi_voice.dress(text,mood,about=about)
    except Exception as exc:
        problem('voice signs',exc)
    return EXTRA.get(mood,'')+text
SOUND = 60                       # seconds to make the sound of one line. It takes less than one, but a voice that hangs must not hang the show
async def say(line,mood='',gesture='',header='',said='',titles=False,client=None,keep=(),patience=15,must=False,own=False,answer=True,label='Twitch',asked=False,to='chat',about='',began=None,delivery=None):
    """Check a line, wait for a pause and say it. Returns 'said', 'filtered', 'late', 'stopped' or 'nothing'.
    said: with signs for the voice. own: a fixed line of the program, which needs no second check. answer: say "Filtered." instead of a bad line. asked: a command of the user.
    to and about: whom she answers, and what they wrote, for the record of the conversation. began: called with the seconds it takes, when viewers start to hear it."""
    small,body = find('small_talk'),find('maya_vtuber')
    global _whom
    text = tidy(line)
    shown = ' '.join(TAG.sub(' ',text).split())
    if not shown and not said:
        return 'nothing'
    if hushed():
        return 'stopped'
    if not asked:                            # manual mode: Robin reads it before anybody hears it
        import desk
        new,why = await desk.look_first(shown,to,must)
        if not new:
            return 'filtered' if why=='again' else 'late' if why=='late' else 'nothing'
        if new!=shown:
            text = tidy(new)
            shown,said,own = ' '.join(TAG.sub(' ',text).split()),'',False      # other words, so they are checked again
    said = said or (text if TAG.search(text) else _dressed(text,mood,about))
    rank = events.kind.get() or ('question' if asked else 'viewer' if must or to not in ('chat','') else 'plan')
    async with _mouth().turn(rank):
        born = speech_gate.epoch
        if showing()=='tiktok':
            import live_care
            live_care.health.set('Preparing voice')
            kv = await live_care.bounded(asyncio.to_thread(small.her_voice),30,'Voice load timed out')
        else:
            kv = await asyncio.to_thread(small.her_voice)
        asked_at = time.monotonic()
        feel = dict(feel=mood) if mood in getattr(kv,'FEEL',()) else {}          # the sound follows the face
        _whom = to
        second = asyncio.ensure_future(check(shown,ASKED if asked else None)) if not own else None
        if second:
            kv.prepare(said,born,**feel)                # both at once, so the check costs no time
            try:
                good = await second
            except Interrupted:
                return 'stopped'
            finally:
                second.cancel()
        else:
            good = not await asyncio.to_thread(bad,shown)
        if good is None:
            return 'late'        # nobody could check it, so nobody hears it
        if not good:
            if not answer or hints(shown):       # "Filtered." as an answer to "are you from ..." would tell them they are right
                return 'filtered'
            shown = said = FILTERED
            mood,gesture = 'thinking','shake'
        if not await gap(patience*(4 if must else 1),must,asked):
            return 'late'
        born = speech_gate.epoch                 # waiting is over: only what happens from now on stops her
        if delivery and hasattr(kv,'deliver'):       # a voice of the future. The present one speaks the text and nothing else
            import delivery as rules
            kv.deliver(rules.fit(delivery) or rules.of(mood,gesture))
        try:
            made = await asyncio.wait_for(asyncio.to_thread(lambda:kv.sound(said,**feel)),SOUND)
        except asyncio.TimeoutError as exc:
            problem('voice',exc)
            if showing()=='tiktok':
                import live_care
                live_care.health.issue('Voice synthesis timed out')
            return 'late'
        if made is None:
            return 'nothing'
        with contextlib.suppress(Exception):     # only times and signs, to see later what was slow and which sounds came
            import pace
            signs = ' '.join(re.findall(r'<\w+>',said))
            pace.note(f'voice ready after {time.monotonic()-asked_at:.1f} s, {len(made[0])/made[1]:.1f} s long, {mood or "plain"}'+(f' {signs}' if signs else '')+(' with a stutter, a repeat or a scream' if re.sub(r'\W+',' ',TAG.sub(' ',re.sub(r'<\w+>',' ',said))).split()!=re.sub(r'\W+',' ',shown).split() else ''))
        if born!=speech_gate.epoch or hushed() or busy(asked) not in ('','talk'):
            return 'stopped'
        samples,rate = made
        if header:
            header = '' if bad(header) else header[:160]
        async def title():
            head = header if own or not header or await fit(header) else ''       # there may be words of a viewer in it
            await asyncio.to_thread(show,head,shown,client,keep)
        titled = asyncio.ensure_future(title()) if titles else None
        sess = session()
        if sess:
            try:
                seen = window.heard_by_all.set(True)
                try:
                    await sess.emit('start','')
                    await sess.emit('token',shown)
                finally:
                    window.heard_by_all.reset(seen)
                # without "[Twitch]" in front of it: the page takes the brackets off, and then it looked like a word of hers
            except Exception as exc:
                problem('page',exc)
        if body:
            body.set_avatar_reaction(text=shown,mood=mood,gesture=gesture,duration=len(samples)/rate+1.5)
            body._IS_SPEAKING = True
        if began and good:
            try:
                began(len(samples)/rate)
            except Exception as exc:
                problem('next line',exc)
        await _aloud(sess,True)
        saying = events.begin(rank)
        try:
            words = speech_gate.line.set(dict(text=shown,public=True))
            try:
                if showing()=='tiktok':
                    import live_care
                    live_care.health.set('Speaking')
                    try:
                        heard = await live_care.bounded(asyncio.to_thread(speech_gate.play,samples,rate,born),
                                                       len(samples)/rate+10,'Playback timed out')
                    except asyncio.TimeoutError:
                        if born==speech_gate.epoch:
                            speech_gate.stop()
                        heard = False
                else:
                    heard = await asyncio.to_thread(speech_gate.play,samples,rate,born)
            finally:
                speech_gate.line.reset(words)
        finally:
            events.end(saying)
            if body:
                body._IS_SPEAKING = False
            await _aloud(sess,False)
        if titled:
            async def clear():
                await asyncio.wait([titled])
                await asyncio.to_thread(show,'','',client,keep)
            task = asyncio.ensure_future(clear())
            _later.add(task)
            task.add_done_callback(_done)
        if good and heard:
            import conversation
            conversation.said(shown,to,about,fixed=own)
            from Brain import notes as brain
            import character
            brain.after(to if to!='chat' else '',about,shown,True,own or character.hard(about))
        return 'filtered' if not good else 'said' if heard else 'stopped'

async def status(text):
    """What the page shows while she works on a line of her own: 'Thinking', or '' when that is over. A turn of Robin shows its own state."""
    sess = session()
    if not sess or not hasattr(sess,'emit') or getattr(sess,'task',None) and not sess.task.done():
        return
    try:
        await sess.emit('state',text or 'Standing by')
    except Exception as exc:
        problem('page',exc)
async def _aloud(sess,on):
    """The page shows that she speaks, from the first to the last sound."""
    if sess and hasattr(sess,'emit'):
        try:
            await sess.emit('playing',on)
        except Exception as exc:
            problem('page',exc)

_later = set()
def _done(task):
    _later.discard(task)
    if not task.cancelled() and task.exception():
        problem('subtitles',task.exception())

# ---- songs ----

async def sing(samples,rate,voice,who='maya',during=None,asked=False):
    """A song: samples is all of it, voice only her singing, for the mouth. during: a coroutine that runs along, for moves and lyrics.
    Stop, a command, the microphone, the sound button and the seizure log end it at once, like any sentence. Returns like say()."""
    body,side = find('maya_vtuber'),None
    try:
        async with _mouth():
            if not await gap(20,asked=asked):
                return 'late'
            if hushed():
                return 'stopped'
            born = speech_gate.epoch
            side = asyncio.ensure_future(during) if during else None
            if body:
                body._IS_SPEAKING = True
            try:
                return 'said' if await asyncio.to_thread(speech_gate.play,samples,rate,born,voice) else 'stopped'
            finally:
                if body:
                    body._IS_SPEAKING = False
    finally:
        if side:
            side.cancel()
            await asyncio.wait([side])
            if not side.cancelled() and side.exception():
                problem('song',side.exception())
        elif during:
            during.close()       # it never began

# ---- the mouth ----

_level = 0.
def mouth(now=None):
    """How far her mouth is open, 0 to 1, from the sound that is heard at this moment. None when her own voice is silent."""
    global _level
    row = speech_gate.now
    if not row:
        _level = 0.
        return None
    samples,rate,since = row
    at = int(((time.monotonic() if now is None else now)-since)*rate)
    part = samples[max(0,at):max(0,at)+int(rate*.04)]
    loud = float((part.astype('float32')**2).mean())**.5 if len(part) else 0.
    want = min(1.,max(0.,loud-.012)*5.5)
    _level += (want-_level)*(.7 if want>_level else .4)
    return round(_level,3)
