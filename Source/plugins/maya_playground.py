"""The playground by voice: "Maya, make a ridiculous website about yourself", "find something funny", "show your latest creation", "hide the presentation".

Only Robin's own microphone and keyboard come here (agent.direct), no viewer, no Discord and no line of hers. What others would see or what allows a viewer's wish asks for a yes in the window first.
"""
import asyncio
import re
import agent
import armory
import stage
import team
from registry import jarvis_tool, schema, choice, STRING

def _name(c):
    return f'"{c["title"]}"'
def _go(page):
    import playground
    if playground.tell:
        playground.tell('note',dict(text='',how='go',go=page))

@jarvis_tool('playground','Maya builds a website, game, quiz or meme, looks up something strange, or stops that.',schema(('do',),do=choice('open','website','game','quiz','meme','find','choose','stop','pause','fix','change','requests','discord','see','save','status','hide'),about=STRING),'low')
async def playground_(do='status',about=''):
    import play_maker as maker
    import play_store as store
    import playground as p
    about = about.strip()
    try:
        if do in ('open','see','requests','discord'):
            _go({'open':'play:over','see':'play:studio','requests':'wishes','discord':'discord'}[do])
            return 'Here it is.'
        if do in ('website','game','quiz'):
            if not about:
                r = await p.think_up(do)
                j = maker.own(do,r['title']+'. '+r['text'],'Robin')
                return f'I have an idea: {r["title"]}. I begin.'
            maker.own(do,about,'Robin')
            return 'Good, I begin. You see it grow in the Coding Studio.'
        if do=='meme':
            p._spawn(p._meme(about,''),'Making a meme')
            return 'Give me a moment, comedy is a craft.'
        if do=='find':
            r = await p.find.look(about)
            told = p.say(p.find.story(r),80)
            p.find.mark(r['id'],told=told)
            return 'I found something. I tell it in a moment.' if told else f'{r["title"]}. '+' '.join(re.split(r'(?<=[.!?])\s',r['text'])[:2])
        if do=='choose':
            async def go():
                p.note(await p.choose(),'ok','play:over')
            p._spawn(go(),'Having an idea')
            return 'Finally. I pick something.'
        if do=='stop':
            said = maker.stop()
            return 'I stop building.' if said else 'I am not building anything.'
        if do=='pause':
            return ('I pause the building.' if maker.job.pause else 'I go on building.') if maker.pause() else 'I am not building anything.'
        if do=='hide':
            return p.hide()
        if do in ('fix','change','save'):
            rows = sorted((c for c in store.rows() if c['versions'] and store.FILE[c['kind']].endswith('html')),key=lambda c:-c['changed'])
            if not rows:
                return 'I have not built anything yet.'
            if do=='save':
                return f'{_name(rows[0])} is kept already. Every version is.'
            maker.repair(rows[0]['id']) if do=='fix' else maker.change(rows[0]['id'],about)
            return f'I work on {_name(rows[0])}.'
        d = p.doing()
        return d['text'] or 'Nothing at the moment. That is very unlike me.'
    except (ValueError,RuntimeError,PermissionError,KeyError,OSError) as exc:
        return str(exc.args[0] if exc.args else exc)[:220]

@jarvis_tool('playground_public','Puts her newest creation on the stream, or allows a wish of a viewer.',schema(('do',),do=choice('show','approve','reject'),about=STRING),'high')
async def playground_public(do='show',about=''):
    import play_requests as wishes
    import play_store as store
    import playground as p
    try:
        if do=='show':
            rows = sorted((c for c in store.rows() if c['versions'] and not c['practice']),key=lambda c:-c['changed'])
            if not rows:
                return 'There is nothing to show yet.'
            v = store.version(rows[0],rows[0]['now'])
            if not v['ok']:
                return f'{_name(rows[0])} still has a fault, so look at it first.'
            return p.present(rows[0]['id'],v['n'],v['sha'])
        wait = [r for r in wishes.rows if r['state']=='pending']
        words = [w for w in re.findall(r'\w+',about.lower()) if len(w)>2 and w not in ('the','request','wish','from','that','one')]
        hits = [r for r in wait if all(w in (r['kind']+' '+r['text']+' '+r['who']).lower() for w in words)] if words else wait
        if not hits:
            return 'No wish like that is waiting.'
        if len(hits)>1:
            _go('wishes')
            return f'{len(hits)} wishes fit. Which one? '+' Or '.join(f'the {r["kind"]} from {stage.name(r["who"])}' for r in hits[-3:])+'?'
        r = hits[0]
        if do=='reject':
            p.refuse(wishes.decide(r['id'],r['version'],'rejected'))
            return 'Rejected.'
        if r['warn']:
            _go('wishes')
            return 'There is a warning on that one. Look at it in the window.'
        return (await p.panel(dict(do='approve',id=r['id'],version=r['version'])))['said'] or 'She begins.'
    except (ValueError,RuntimeError,PermissionError,KeyError,OSError) as exc:
        return str(exc.args[0] if exc.args else exc)[:220]

_X = r"(?: (?:now|please|for me|for us|for chat|for the stream|for the viewers))*"
_A = r"(?:a |an |another |one |some |your |the )?(?:new |small |little |tiny |funny |ridiculous |silly |stupid |strange |crazy |weird |original |browser )*"
SAYS = (
    ('open',re.compile(r"open (?:the |your |maya )?(?:creative )?playground")),
    ('requests',re.compile(r"(?:open|show)(?: me)? (?:the )?(?:viewer )?(?:request center|requests|wishes)")),
    ('discord',re.compile(r"open (?:the )?discord(?: page| settings)")),
    ('website',re.compile(r"(?:create|make|build|code) "+_A+r"(?:web ?site|web ?page|homepage)"+_X+r"(?:[,:]? ?(?:about|for|where|that|called|selling|which) (.+))?")),
    ('game',re.compile(r"(?:create|make|build|code) "+_A+r"(?:game|videogame)"+_X+r"(?:[,:]? ?(?:about|where|that|called|in which|with) (.+))?")),
    ('quiz',re.compile(r"(?:create|make|build|code) "+_A+r"(?:web ?site quiz|browser quiz|quiz page|quiz website)"+_X+r"(?:[,:]? ?(?:about|where|that) (.+))?")),
    ('meme',re.compile(r"(?:create|make|draw) "+_A+r"meme"+_X+r"(?:[,:]? ?(?:about|of|with|where) (.+))?")),
    ('find',re.compile(r"(?:find|show) (?:me |us )?something (?:funny|strange|weird|interesting|odd)(?: on the internet| online)?"+_X+r"()")),
    ('find',re.compile(r"surprise (?:me|us)(?: with something(?: interesting| funny| strange)?)?"+_X+r"()")),
    ('find',re.compile(r"(?:research|look up|find) ((?:strange|weird|funny|unusual|ridiculous|odd|crazy|silly) .+)")),
    ('choose',re.compile(r"(?:start (?:a |some )?creative (?:activity|project)|do something creative|(?:create|make|build) something(?: you (?:want|like))?)"+_X)),
    ('stop',re.compile(r"stop (?:everything you(?:'re| are) (?:creating|building|making|coding)|(?:building|coding|creating)(?: (?:the|that|your) \w+)?)"+_X)),
    ('pause',re.compile(r"(?:pause|continue|go on with) (?:the |your )?(?:building|coding)")),
    ('fix',re.compile(r"(?:fix|repair) (?:the|your|that|this) (?:web ?site|web ?page|game|quiz)"+_X)),
    ('change',re.compile(r"change (?:the|your|that|this) (?:web ?site|web ?page|game|quiz)[,: ]+(?:so that |to |and )?(.+)")),
    ('see',re.compile(r"(?:show me what you(?:'re| are) (?:coding|building|making|creating)|preview (?:your|the) (?:web ?site|game|creation)|open (?:the )?coding studio)")),
    ('save',re.compile(r"save (?:this|the|your) (?:project|web ?site|game|creation)")),
    ('hide',re.compile(r"(?:hide|clear|stop|close) (?:the |your )?presentation"+_X)))
HARD = (('show',re.compile(r"(?:show|present) (?:your |the )?(?:latest|newest|last) (?:creation|web ?site|game|meme)(?: on (?:the )?stream)?"+_X+r"()")),
    ('approve',re.compile(r"(?:approve|allow) (?:the |that |this )?(.{0,60}?)(?: (?:request|wish))")),
    ('reject',re.compile(r"(?:reject|refuse|deny) (?:the |that |this )?(.{0,60}?)(?: (?:request|wish))")))
DISCORD = re.compile(r"(connect|disconnect)(?: (?:from|to))? discord")
def parse(text):
    s = ' '.join(str(text or '').replace('\u2019',"'").split()).strip(' .!?')
    s = re.sub(r"^(?:(?:hey |ok(?:ay)? )?maya[,.! ]+)?(?:please |can you |could you |will you )*",'',s,flags=re.I)
    s = re.sub(r"(?:[, ]+(?:please|maya|now))+$",'',s,flags=re.I)
    low = s.lower()
    for name,rows in (('playground',SAYS),('playground_public',HARD)):
        for do,rule in rows:
            m = rule.fullmatch(low)
            if m:
                about = s[m.start(1):m.end(1)].strip() if rule.groups and m[1] else ''
                return name,dict(do=do,**(dict(about=about[:400]) if about else {}))
    if m := DISCORD.fullmatch(low):
        return 'playground_discord',dict(do=m[1])
    return None

@jarvis_tool('playground_discord','Connects her own Discord bot, or takes it off.',schema(('do',),do=choice('connect','disconnect')),'low')
async def playground_discord(do='disconnect'):
    import playground as p
    return (await p.panel(dict(do='discord',name=do)))['said']

NAMES = ('playground','playground_public','playground_discord')
armory.INSIDE |= set(NAMES)
team.HIDDEN += NAMES                       # only Robin's own sentence, never a model and never a viewer
_direct = agent.direct
def direct(text):
    return isinstance(text,str) and len(text)<400 and parse(text) or _direct(text)
agent.direct = direct
