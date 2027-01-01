"""Fixed wording for the calendar. A yes counts only right after JARVIS asked."""
import re
import appointments as ap
import clock
import gcal

MINE = r'(?:my |the )?(?:google )?(?:calendar|schedule|agenda)'
WORD = r'(?:appointment|meeting|event)'
YES = r"(?:(?:yes|yeah|yep|yup|sure|okay|ok|correct|right|that(?:'s| is) (?:right|correct)|do it|do that|go ahead|please do|confirm|absolutely|of course|ja)[, ]*)+(?:(?:please|sir|maya|thanks|thank you|{0} (?:it|that))[, ]*)*|{0} (?:it|that)"
NO = r"(?:no|nope|nah|nei|don'?t|do not|cancel|stop|never ?mind|forget it|leave it|wrong|not now)(?:[, ]+(?:thanks|thank you|please|sir|maya|don'?t|do not|add|move|delete|save|do|it|that|cancel))*"

def spelled(s):
    s = re.sub(r'\b(?:cal[ea]nd[ae]rs?|calener|callender|colander)\b','calendar',s,flags=re.I)
    return re.sub(r'\ba (?=point ?ment)|\bapointment','appointment' if re.search('apointment',s,re.I) else 'ap',s,flags=re.I)

def reply(s):
    """An answer to the question that was just asked, else None."""
    ask = gcal.waiting()
    if not ask:
        return None
    low = re.sub(r'\s+',' ',s.lower()).strip(' .,!?')
    if ask['do']=='when':
        if re.fullmatch(NO,low):
            return 'calendar_answer',dict(answer='no')
        for text in (s,'at '+s):
            if ap.plan(text):
                return 'calendar_add',dict(title=ask['title'],when=text)
        return None
    verb = dict(add='(?:add|save|put|book)',move='(?:move|change)',delete='(?:delete|remove)',google='(?:allow|approve)')[ask['do']]
    if re.fullmatch(YES.format(verb),low):
        return 'calendar_answer',dict(answer='yes')
    if re.fullmatch(NO,low):
        return 'calendar_answer',dict(answer='no')
    if ask['do'] in ('add','move'):
        m = re.fullmatch(r"(?:(?:no|sorry|actually|wait|i (?:said|meant)|not that|make (?:it|that)|change (?:it|that) to|move (?:it|that) to|it(?:'s| is)|on second thought)[, ]+)*(.+)",s,re.I)
        if ap.moved(ask['event'],m[1]):
            return 'calendar_answer',dict(answer='change',to=m[1])
        m = ask['do']=='add' and re.fullmatch(r"(?:no,? )?(?:call|name) it (.+)",s,re.I)
        if m:
            return 'calendar_answer',dict(answer='change',title=ap.title(m[1]))
    return None

def again(s):
    """Something short and unclear came right after the question, so ask once more instead of guessing."""
    ask = gcal.waiting()
    return ('calendar_answer',dict(answer='again')) if ask and len(s.split())<=2 else None

def parse(s):
    s = re.sub(r'^[\s,.!?-]+','',spelled(s))
    found = reply(s)
    if found:
        return found
    low = s.lower()
    if re.fullmatch(r'(?:connect|reconnect|link|log ?in(?: to)?|sign in(?: to)?)(?: to)? '+MINE+r'(?: again)?',low):
        return 'calendar_login',dict(on=True)
    if re.fullmatch(r'(?:disconnect|unlink|log ?out(?: of)?|sign out(?: of)?)(?: from)? '+MINE,low):
        return 'calendar_login',dict(on=False)
    if re.search(r'\b(?:reminders?|timers?|alarms?|briefing)$',low):
        return None
    # ---- reading ----
    if re.fullmatch(r"(?:when|what)(?:'s| is) (?:my |the )?next "+WORD+r"|what(?:'s| is) next (?:on|in) "+MINE+r"|(?:what|when) do i have next",low):
        return 'calendar_next',{}
    m = re.fullmatch(r"(?:when(?:'s| is)|what time is) (?:my |the |our )?(?:next )?(.+?)(?: "+WORD+r"|(?: "+WORD+r")? (?:on|in) "+MINE+")",s,re.I) or re.fullmatch(r"(?:when(?:'s| is)|what time is) (?:my |the )?(?:next )?("+WORD+r" (?:with|at|about|for) .+)",s,re.I)
    if m:
        return 'calendar_next',dict(about=m[1][:100])
    m = (re.fullmatch(r"(?:what(?:'s| is| do i have| have i got)|show(?: me)?|read(?: me)?|check|list|do i have|is there|have i got|open up)(?: (?:anything|something|anything planned|coming up|planned|up))*(?: on| in)? "+MINE+r"(?:,? (.+))?",low)
        or re.fullmatch(r"(?:what(?:'s| is| do i have| have i got)|do i have|is there|have i got)(?: (?:anything|something|coming up|planned|up|happening|going on|on))* ?(.*?) (?:on|in) "+MINE,low)
        or re.fullmatch(r"(?:(?:what|which|how many|do i have|have i got|are there|list|show(?: me)?|read(?: me)?)(?: any| all)?(?: my| the)? )"+WORD+r"s?(?: (?:do i have|have i got|are there|coming up))?(?: (.+))?",low)
        or re.fullmatch(r"(?:what do i have|do i have (?:anything|something|plans)|what am i doing|what(?:'s| is) (?:happening|planned|on)|what are my plans)(?: on| planned| going on| for)? (.+)",low))
    m = m or re.fullmatch(r"(?:what|how) does "+MINE+r" look(?: like)?(?: (?:for|on))?(?: (.+))?",low)
    if m:
        when = (m[1] or '').strip() or 'this week'
        if ap.period(when):
            return 'calendar_events',dict(when=when)
        if ap.plan(when):
            return 'calendar_free',dict(when=when)
        return None
    m = re.fullmatch(r"(?:am i|will i be|are we) (?:free|available|busy)(?: on)? (.+)|(?:is|was) (.+) free (?:on|in) "+MINE,low)
    if m and (ap.period(m[1] or m[2]) or ap.plan(m[1] or m[2])):
        return 'calendar_free',dict(when=m[1] or m[2])
    # ---- deleting ----
    m = re.fullmatch(r'(?:cancel|delete|remove|erase|clear|drop|take)(?: (?:my|the|that|this|our))? (.+)',s,re.I)
    if m:
        about = m[1]
        off = re.sub(r',? (?:from|off|on|in|out of) '+MINE+r'\b','',about,flags=re.I)
        if off!=about or re.search(r'\b'+WORD+r's?\b',about,re.I):
            return 'calendar_delete',dict(which=off[:150])
    # ---- moving ----
    m = re.fullmatch(r'(?:move|push|shift|postpone|delay|reschedule|change)(?: (?:my|the|our))? (.+?)( later| earlier|)',s,re.I)
    words = m[1].split() if m else []
    for n in range(1,len(words)):
        seconds = clock.duration(' '.join(words[n:]))
        if not seconds:
            continue
        which = re.sub(r',? (?:on|in) '+MINE+r'\b','',' '.join(words[:n]),flags=re.I)
        by = re.sub(r' by$','',which,flags=re.I)
        way = re.search(r' (forward|back|up)$',by,re.I)
        name = by[:way.start()] if way else by
        if (m[2] or by!=which or way) and (re.search(r'\b'+WORD+r'\b',name,re.I) or which!=' '.join(words[:n]) or name.lower() in ('it','that') and gcal.last):
            # "Forward" means later to some and earlier to others. The new time is read out before anything happens.
            sign = -1 if m[2].strip().lower()=='earlier' or way and way[1].lower()=='up' else 1
            return 'calendar_move',dict(which=name[:150],minutes=sign*max(1,seconds//60))
        break
    m = re.match(r'(?:move|push|shift|postpone|reschedule|change)(?: (?:my|the|our))? (.+)',s,re.I)
    if m:
        rest = re.sub(r',? (?:on|in) '+MINE+r'\b','',m[1],flags=re.I)
        noun = rest!=m[1] or re.search(r'\b'+WORD+r'\b',rest,re.I) or gcal.last and re.match(r'(?:it|that)\b',rest,re.I)
        for cut in reversed(list(re.finditer(r' (?:to|until|till|for) ',rest))):
            which,to = rest[:cut.start()],rest[cut.end():]
            was = re.search(r' from ([\w: ]+)$',which)
            if was and re.search(r' to ',which):
                continue            # the end of "to friday from 2 to 4"
            if was:
                which = which[:was.start()]+(' ' if re.search(ap.DAYWORD,was[1].lower()) else ' at ')+was[1]
            if (ap.plan(to) or ap.plan('at '+to)) and (noun or re.search(ap.DAYWORD,to.lower())):
                return 'calendar_move',dict(which=which[:150],to=to[:100])
        if noun and not re.search(r'\bto\b',rest):
            return 'calendar_help',{}
    # ---- adding ----
    verb = r'(?:please )?(?:put|add|write|enter|stick|set up|set|save|schedule|book|plan|create|make)(?: me)?'
    body = None
    m = re.fullmatch(verb+r' (?:(?:down|in) )?(.+?)(?: down| in)? (?:on|in|to|into|onto) '+MINE+r'(?:[,:]? (.+))?',s,re.I)
    if m:
        body = m[1]+(' '+m[2] if m[2] else '')
    m = body is None and re.fullmatch(verb+r' (?:to|on|in|into) '+MINE+r'[,:]? (?:that )?(.+)',s,re.I)
    if m:
        body = m[1]
    if body is None and not re.match(verb+r' (?:(?:a|an|the|my|some) )?(?:new )?(?:notes?|list|file|folder|summary|e-?mail|message|report)\b',s,re.I):
        m = re.fullmatch(verb+r' ((?:a |an |another |my |the )?(?:new )?(?:[\w\'-]+ ){0,3}?'+WORD+r'\b(?! (?:room|note|minutes|link)).*)',s,re.I)
        if m and ap.split(m[1])[1]:
            body = m[1]
        elif m and re.search(r'\b(?:appointment|meeting)\b',m[1],re.I) and len(m[1].split())<=8:
            body = m[1]
    if body is None:
        m = re.fullmatch(r"(?:i have|i've got|i got|there is|there's) ((?:a|an|my) (?:[\w'-]+ ){0,3}?"+WORD+r"\b.*)",s,re.I)
        body = m[1] if m and ap.split(m[1])[1] else None
    if body is None:
        m = re.fullmatch(r'(?:schedule|book|plan) (.+)',s,re.I)
        body = m[1] if m and ap.split(m[1])[1] and ap.split(m[1])[0] else None
    if body:
        name,when = ap.split(re.sub(r'^another ','',body,flags=re.I))
        name = ap.title(name)
        if not name or re.fullmatch(r'(?:something|it|this|that|stuff|things?|an?)',name,re.I):
            return 'calendar_help',{}
        return 'calendar_add',dict(title=name,**(dict(when=when[:150]) if when else {}))
    return None
