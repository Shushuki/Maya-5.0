"""Fixed wording for mail."""
import re
import gmail

MAIL = r'(?:g ?mails?|e-?mails?|mails?|inbox|mailbox)'
NTH = dict(first=1,second=2,third=3,fourth=4,fifth=5,one=1,two=2,three=3,four=4,five=5,**{str(n):n for n in range(1,6)})
NTHS = '|'.join(NTH)

# What speech recognition makes of "mail". It only counts in a short sentence that can hardly mean anything else.
LIKE = r'(?:males?|mel|mael|main|nail|nails|meal|meals|mile|miles|mayo|mill|mall|mate|may|made|mailed|male box)'
def spelled(s):
    s = re.sub(r'^[\s,.!?-]+','',s)
    s = re.sub(r'\b(?:g[ -]?mail|gee mail|jee mail)\b','gmail',s,flags=re.I)
    s = re.sub(r'\be[ -]mail','email',s,flags=re.I)
    s = re.sub(r'^(?:(?:just|now|then|also|quickly) )?(?:go (?:and |ahead and )?|(?:i|we) (?:want|need|would like|wanna)(?: you)? (?:to )?|let\'?s |try to )(?=check|read|connect|look|see|open)','',s,flags=re.I)
    s = re.sub(r'^(?:check|checked|checking|chuck|jack|chek|czech|shake|chick),? (?=(?:out |on |up on |through |up )?(?:my|me|the|any|new|for|if|email|mail|gmail)\b)','check ',s,flags=re.I)
    s = re.sub(r'^(?:connect|connected|connecting|collect|correct|kinect),? (?=(?:to |with |up )?(?:my|me|the|email|mail|gmail)\b)','connect ',s,flags=re.I)
    s = re.sub(r'^check (?:out|up on|up|on|through) ','check ',s,flags=re.I)
    s = re.sub(r'^(?:go|look) through ','check ',s,flags=re.I)
    s = re.sub(r'^connect (?:with|up) ','connect ',s,flags=re.I)
    s = re.sub(r'^((?:check|connect|read) )me ',r'\1my ',s,flags=re.I)
    s = re.sub(r'^((?:check|connect|read|any)(?: for| to)?(?: my| any)?(?: new| unread| latest)?|do i have(?: any)? new|(?:read|open|summari[sz]e) the (?:first|second|third|last|latest)) '+LIKE+r'(?= from |[ .!?]*$)',
               lambda m:m[1]+' mail' if re.search(r'\b(?:my|new|unread|latest|first|second|third|last)$',m[1],re.I) else m[0],s,flags=re.I)
    # "check if I have any new mail" and "see whether there is mail" ask the same as "do I have any new mail"
    return re.sub(r'^(?:check|see|look|tell me|find out) (?:if|whether|and see if) (?:i(?:\'ve| have)?(?: got| have| get)?|there(?:\'s| is| are))(?= .*\b(?:mails?|emails?|gmail)\b)','do i have',s,flags=re.I)

def parse(s):
    s = spelled(s)
    low = s.lower().strip(' .?!')
    m = re.fullmatch(r'(dis)?(?:re)?connect(?: to| from)? (?:my |the )?(?:google )?'+MAIL+r'|(?:log ?in|sign in) to (?:my )?'+MAIL+r'(?: again)?|(log ?out|sign out) (?:of|from) (?:my )?'+MAIL,low)
    if m:
        return 'mail_login',dict(on=not (m[1] or m[2]))
    listed = gmail.recent()
    # ---- one mail ----
    whole = bool(re.search(r',? (?:word for word|in full|completely|out loud)$|^(?:read|show)(?: me)?(?: (?:the|my|that|this))? (?:whole|entire|full) ',low))
    one = re.sub(r',? (?:word for word|in full|completely|out loud|to me|aloud)$','',low)
    m = re.fullmatch(r'(read|summari[sz]e|open|show)(?: me)?(?: (?:the|my|that|this))?(?: (?:whole|entire|full))?(?: (?:new|unread))?(?: (first|second|third|fourth|fifth|last|latest|newest|most recent))?(?: (one|thing|it|'+MAIL+r'))?(?: number ('+NTHS+r'))?(?: (from|about) (.+?))?(?: (?:in|on) (?:gmail|firefox))?',one) or None
    what = m and (m[3] or '')
    if m and (re.fullmatch(MAIL,what) or listed and (m[1] in ('read','summarize','summarise') and (what or m[2] or m[4] or m[5]))
              or listed and re.search(r' in gmail$',one)) and not re.fullmatch(r'(?:open|show)(?: me)?(?: my| the)? (?:gmail|inbox|mailbox|e-?mails?|mails?)|(?:open|show)(?: me)? my '+MAIL+r' in (?:gmail|firefox)|(?:read|summari[sz]e)(?: me)? my (?:new |unread )?'+MAIL,one) \
            and not (re.fullmatch(r'e-?mails|mails|inbox|gmail|mailbox',what) and not m[2] or m[5]=='from' and re.fullmatch(r'today|yesterday',m[6])):
        args = {}
        if m[2] or m[4]:
            args['number'] = NTH.get(m[4] or m[2],0) or 1
            if m[2] in ('last','latest','newest','most recent'):
                args['latest'] = True
                args.pop('number')
        if m[5] and not re.fullmatch(r'today|yesterday',m[6]):
            args['sender' if m[5]=='from' else 'about'] = m[6][:100]
        if m[1] in ('open','show'):
            return ('mail_open',args) if m[1]=='open' else ('mail_read',args)
        return 'mail_read',dict(args,**(dict(whole=True) if whole else {}))
    if re.fullmatch(r"what(?:'s| is) (?:my|the) (?:last|latest|newest) "+MAIL,low):
        return 'mail_read',dict(latest=True)
    m = re.fullmatch(r'who (?:e-?mailed|mailed|wrote|has (?:e-?mailed|written)|sent)(?: to)? me(?: (?:an? |any )?'+MAIL+r')?(?: (today|yesterday))?',low)
    if m:
        return 'mail_list',dict(day=m[1]) if m[1] else {}
    m = re.fullmatch(r'what does (?:(it|that)|(?:the |that |my )?(?:(last|latest|newest|'+NTHS+r') )?(?:one|'+MAIL+r')(?: (from|about) (.+))?) say',low)
    if m and (listed or not m[1]):
        args = {}
        if m[2]:
            args.update(dict(number=NTH[m[2]]) if m[2] in NTH else dict(latest=True))
        if m[3]:
            args['sender' if m[3]=='from' else 'about'] = m[4][:100]
        return 'mail_read',args
    # ---- searching: "in Gmail" shows it in Firefox, "in my mail" reads it out ----
    find = r'(?:search(?: up)?(?: for)?|look(?: up)?(?: for)?|find|type(?: in)?|write|enter|open(?: up)?|show(?: me)?|put)'
    bar = r'(?: ?(?:search(?: ?(?:bar|box|field))?))?'
    m = (re.fullmatch(find+r' (.+?) (?:in|on|into|inside|at|from) (?:my |the )?(?:gmail|google mail)'+bar,s.strip(' .?!'),re.I)
         or re.fullmatch(r'(?:type(?: in)?|write|enter|put) (.+?) (?:in|on|into) (?:the |my )?(?:search(?: in| the| my)* '+MAIL+'|'+MAIL+r' search)(?: ?(?:bar|box|field))?',s.strip(' .?!'),re.I)
         or re.fullmatch(r'(?:search|look)(?: in| on| through)?(?: my| the)? gmail for (.+)',s.strip(' .?!'),re.I))
    if m and not re.fullmatch(r'(?:it|that|this|(?:the |that )?(?:first|second|third|last) (?:one|mail))',m[1],re.I):
        if re.fullmatch(r'(?:my |the |any |all )*(?:new |unread |latest )*(?:'+MAIL+'|firefox|a new tab)',m[1],re.I):
            return 'open_site',dict(site='gmail')
        what = re.sub(r'^(?:(?:the|my|any|all|some) )?(?:(?:new|latest) )?'+MAIL+r' (?:from|about) ','',m[1],flags=re.I)
        return 'mail_show',dict(about=what[:100])
    m = re.fullmatch(r'(?:search|look|find|check)(?: up)?(?: for)? (.+?) (?:in|on|from) (?:my |the )?'+MAIL,s.strip(' .?!'),re.I)
    if m and not re.search(r'\b'+MAIL+r'\b|^(?:if|whether|anything|something|it|that)\b',m[1],re.I):
        return 'mail_list',dict(about=m[1][:100])
    # ---- more than reading ----
    if re.fullmatch(r"(?:send|write|compose|draft|reply to|answer|respond to|delete|remove|archive|forward|trash|star|mark)\b.*\b"+MAIL+r"\b.*",low) and not re.search(r'\b(?:calendar|note|remind)\b',low):
        return 'mail_help',{}
    # ---- lists ----
    if re.fullmatch(r'(?:search|look|find)(?: up)?(?: for)? (?:gmail|google mail)',low):
        return None             # looking for the website itself
    ask = r"(?:(?:do|did|have) i (?:have|get|got|received?)|have i (?:got|gotten|received)|give|what|is there|are there|any|check|find|show|list|read|search|look|get|what(?:'s| is| are)|how many|which|tell me about)"
    day = lambda x:dict(day=x) if x in ('today','yesterday') else {}
    m = re.fullmatch(ask+r"(?: me)?(?: for)?(?: (?:any|all|an?|the|my|some))*(?: (?:new|unread|recent|latest))*(?: "+MAIL+r")(?: (?:do i have|did i get|have i got|are there))? (from|about|regarding) (.+)",low)
    if m:
        if m[2] in ('today','yesterday'):
            return 'mail_list',dict(day=m[2])
        rest = re.fullmatch(r'(.+?) (today|yesterday)',m[2])
        return 'mail_list',dict({'sender' if m[1]=='from' else 'about':(rest[1] if rest else m[2])[:100]},**day(rest and rest[2]))
    m = re.fullmatch(r"(?:search|look(?: in| through)?|check) (?:my |the )?"+MAIL+r" for (.+)",low)
    if m:
        if re.fullmatch(r'(?:anything |any |something )?(?:new|unread)(?: ones| (?:messages|'+MAIL+r'))?|messages',m[1]):
            return 'mail_list',{}
        return 'mail_list',dict(about=m[1][:100])
    m = re.fullmatch(r"(?:did|has|have) (.+?) (?:e-?mail(?:ed)?|mail(?:ed)?|written(?: to)?|write(?: to)?|sent) me(?: (?:an? |any |some )?(?:"+MAIL+r"|anything))?(?: (today|yesterday))?",low)
    if m and not re.match(r'(?:i|you|we)$',m[1]):
        return 'mail_list',dict(sender=m[1][:100],**day(m[2]))
    m = re.fullmatch(ask+r"(?: me)?(?: (?:up|in|on|at|for|through|new in|any|anything|something|all|an?|the|my|some|new|unread|recent|latest|important))*(?: "+MAIL+r")(?: (?:do i have|did i get|have i got|are there))?(?: (?:right )?now)?(?: (?:from )?(today|yesterday))?",low)
    if m or re.fullmatch(r"(?:you have|you've got|have i got|got|is there any|new) "+MAIL,low):
        return 'mail_list',day(m and m[1])
    return None
