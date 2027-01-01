"""What the user wants Jarvis to look at, point to, press or type. Returns (kind, arguments) or None."""
import re

THING = r'(?:window|program|app|application|dialog|dialogue|box|popup|pop-up|message|error(?: message)?|warning|notification|screen|page|picture|image|photo|chart|graph|table|text|document|menu|form|settings?)'
GAME = r'(?:quest|item|tooltip|sign|map|mission|route|job|spell|talent|dashboard|warning light|light|symbol|icon|gauge)'
HOLD = re.compile(r"what(?:'s| is| am| do| does| have)? (?:i(?:'m| am)? )?(?:holding|hold|got in my hands?|have in my hands?|this in my hands?|in my hands?)(?: up)?(?: in my hands?)?(?: here)?(?: right now| now)?"
    r"|(?:look at|see|describe|read|check|identify|(?:can|do) you (?:see|tell me|know)|tell me|guess) (?:this in my hand|what (?:i(?:'m| am) holding|i have in my hands?|is in my hands?)(?: up)?|the (?:thing|object) in my hand)"
    r"|(?:read|what does) (?:this|the) (?:label|box|bottle|package|packet|card|letter|receipt|ingredients?)(?: list)?(?: say| here)?"
    r"|(?:can|do) you see me|what(?:'s| is) (?:in front of (?:you|the (?:web)?cam(?:era)?|me)|behind me|around me)"
    r"|(?:look|see)(?: at (?:me|this|it))? (?:through|with|using|on) (?:the |my |your )?(?:web)?cam(?:era)?(?:,? (?:and )?(?P<more>.+))?"
    r"|what (?:do|can) you see (?:through|with|on|in) (?:the |my |your )?(?:web)?cam(?:era)?",re.I)
WINDOW = re.compile(rf"(?:what(?:'s| is)|read|explain|describe|check|look at|summari[sz]e|translate|help me (?:with|understand)|tell me about|what does|what do)(?: me)? (?:this|the open|the current|my current|these) {THING}(?: (?:mean|say|show|do|do i do|here|for me|about|is it))*(?: mean| say)?"
    r"|what am i looking at|what (?:do|can) you see(?: now| here)?|what (?:window|program|app) (?:is this|am i in|is open)",re.I)
PLAY = re.compile(rf"(?:what(?:'s| is)|read|explain|describe|what does|look at|translate) (?:this|that|the) {GAME}(?: (?:mean|say|show|do|here|for))*(?: mean| say)?|what should i do (?:here|now|next)|where am i(?: now| here)?|what is happening(?: here)?",re.I)
WHERE = re.compile(r"(?:(?:show me |tell me )?where (?:do|should|can|must|would) i (?:click|press|tap|go|find|change|turn|set|type|write)\b(?P<a>.*)"
    r"|(?:show me |tell me )?(?:which|what) (?:button|menu|option|setting|tab|icon) (?:do|should|must|can) i (?:click|press|use|choose|open|need)(?: on)?(?P<b>.*)"
    r"|(?:show me |tell me )?where(?:'s| is) (?:the |my )?(?P<c>.+? (?:button|menu|option|setting|settings|icon|field|tab|link|box|checkbox|bar))"
    r"|(?:point (?:to|at|me to)|highlight) (?:the |my )?(?P<d>.+?))(?P<ctx> (?:on|in) (?:my|the|this) (?:screen|window|program|app))?",re.I)
CLICK = re.compile(r"(?P<verb>click|press|tap|hit|push|select|tick|check|untick|uncheck)(?: on)? (?:the |on the )?(?P<what>.+?)",re.I)
TYPE = re.compile(r"(?P<verb>type|write|enter|fill in) (?P<text>.+?)(?: (?:in|into|on) (?:the |my )?(?P<into>.+?))?",re.I)
DRAG = re.compile(r"(?:drag|slide)(?: and drop)? (?:the |my |that |this )?(?P<what>.+?)(?: (?:all the way|a (?P<bit>little|bit|little bit)))? (?:(?:to the |to |over to the )?(?P<way>left|right|up|down)(?: (?P<much>a (?:little|bit|little bit|lot)|(?P<px>\d{1,4}) pixels?))?|(?:to|onto|into|on top of|over to|on|in) (?:the |my |that )?(?P<to>.+))",re.I)
HERE = re.compile(r"\s*\b(?:(?:on|in) (?:my|the|this) (?:screen|window|program|app|dialog|box)|(?:on|in) this (?:window|program|app|dialog)|here)$",re.I)
CLOSER = re.compile(r"(?:(?:and )?(?:look|take a) closer(?: look)?|zoom in|enlarge)(?: (?:at|on|to) (?:the |that |this )?(?P<what>.+))?",re.I)
ABOUT = re.compile(r"(?:and )?(?:what else (?:do|can) you see|what else is (?:there|on it|in it)|(?:what|who|how many|which|where|is there|are there|can you read|read|describe)\b.{0,90}\b(?:in|on|from) (?:the|that|this) (?:picture|image|photo|last look)|read (?:it|the text)(?: again| out| out loud)?|what does it say)",re.I)
CHANGED = re.compile(r"what(?:'s| has| is)? (?:changed|different|new (?=here|on |since ))(?: ?(?:now|here|on (?:my|the) screen|since (?:last time|then|before)))*|(?:compare|check) (?:it|this|that) (?:with|to|against) (?:the )?(?:last|previous|old) (?:one|picture|image|time|look)|look again(?: and compare)?",re.I)
FORGET = re.compile(r"(?:forget|delete|clear|throw away) (?:the|that|your|my|all) (?:last )?(?:picture|image|photo|screenshot|look)s?(?: of (?:me|my screen))?",re.I)

def parse(text,front='',game=False,looked=None,names=()):
    """front: 'program' when an ordinary program is in front, 'browser' for Firefox, '' when unknown or Jarvis himself.
    looked: seconds since the last picture. names: the open programs, in small letters."""
    s = re.sub(r'\s+',' ',text.strip()).strip(' .?!')
    if FORGET.fullmatch(s):
        return 'forget',{}
    m = HOLD.fullmatch(s)
    if m:
        return 'camera',dict(question=m['more'] or s)
    if looked is not None:
        if CHANGED.fullmatch(s):
            return 'changed',{}
        m = CLOSER.fullmatch(s) if looked<150 else None
        if m:
            return 'closer',dict(what=(m['what'] or '').strip())
        if looked<150 and ABOUT.fullmatch(s):
            return 'last',dict(question=s)
    m = WHERE.fullmatch(s)
    if m:
        goal = next((m[k] for k in 'abcd' if m[k] is not None),'').strip(' ,')
        goal = re.sub(r'^(?:to|in order to|for|on|here|if i want to)\b\s*','',goal).strip()
        if m['c'] or m['d']:
            goal = re.sub(r' (?:button|menu|option|icon|field|tab|link|checkbox|bar)$','',goal,flags=re.I)
        # "Where can I find a good pizza" is not about the screen.
        need = bool(m['ctx'] or HERE.search(s) or re.search(r'\b(?:click|press|tap)\b|\b(?:button|menu|option|setting|icon|tab)\b',s,re.I) or front=='program' and (m['d'] or re.search(r'\bi (?:change|turn|set)\b',s,re.I)))
        return ('where',dict(goal=HERE.sub('',goal),said=s)) if need else None
    if game and PLAY.fullmatch(s):
        return 'look',dict(question=s)
    if WINDOW.fullmatch(s):
        return 'look',dict(question=s)
    here = bool(HERE.search(s))
    program = front=='program'
    rest = HERE.sub('',s)
    m = DRAG.fullmatch(rest)
    if m and not re.search(r'\b(?:and then|then|slideshow|slide show|slides?)\b',m['what'],re.I):
        what = m['what'].strip(' "“”')
        if m['way']:
            small,lot = m['bit'] or re.search(r'little|bit',m['much'] or ''),re.search(r'lot',m['much'] or '')
            return 'drag',dict(what=what,way=m['way'].lower(),far=int(m['px']) if m['px'] else 40 if small else 300 if lot else 120)
        return 'drag',dict(what=what,to=m['to'].strip(' "“”'))
    m = TYPE.fullmatch(rest)
    if m and not re.search(r'\b(?:and|then) (?:press|hit|click|send)\b',rest,re.I):
        into = (m['into'] or '').strip()
        # "Write a note" and "type cats in the search box" of a website are for others.
        if here or into.lower() in names or program and (m['verb'].lower()=='type' or re.search(r'\b(?:box|field|bar)$',into,re.I)):
            return 'type',dict(text=m['text'].strip(' "“”'),into=into)
        return None
    m = CLICK.fullmatch(rest) or re.fullmatch(r'(?P<verb>open|show|go to)(?: up)? (?:the )?(?P<what>.+? (?:menu|tab)(?: in .+)?)',rest,re.I)
    if m:
        window = next((n for n in names if m['what'].lower().endswith((' in '+n,' in the '+n+' window'))),'')
        clear = m['verb'].lower() in ('click','press','tap','open','show','go to') or re.search(r'\b(?:button|box|checkbox|option)$',rest,re.I)
        if not (here or window or program and clear):
            return None
        raw = re.sub(r' in (?:the )?'+re.escape(window)+r'(?: window)?$','',m['what'],flags=re.I) if window else m['what']
        what = re.sub(r'^(?:button|link|icon|option|tab|field)(?: called| named)? ','',raw.strip(' "“”'))
        what = re.sub(r' (?:button|link|icon|option|tab|key|menu)$','',what)
        if not what or len(what)>80 or re.fullmatch(r'(?:enter|escape|esc|space|tab|return|f\d+|(?:ctrl|alt|shift|windows|control)\b.*|play|pause|stop|it|this|that|there)',what,re.I) or re.search(r'\band (?:then )?(?:click|press|type)\b',what,re.I):
            return None
        return 'click',dict(what=what,window=window)
    return None
