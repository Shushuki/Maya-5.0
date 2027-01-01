"""Fixed grammar for searching or typing in the Google tab that is already open.

where: page  = the page in front if it has a search box, otherwise as any
       any   = use an open Google tab wherever it is (a search opens one only if none exists)
       here  = the search box of the page in front (other sites are filled, not submitted)
       front = only when Google is the page in front
       maybe = the page in front if it has a search box, otherwise hand the request to the local model
       web   = as maybe, but only for Google
"""
import re

GOOGLE=r'google(?:\.com|\.no)?(?: search)?(?: (?:bar|box|field|tab|page|website))?'
JOIN=r',? (?:(?:and then|and|then|to) )?'
LEADIN=re.compile(r'^(?:(?:open(?: up)?|go to|use|start|launch) firefox'+JOIN+r')?(?:(?:open(?: up)?|go to|use|on|in|select|focus|click(?: on)?|go into) (?:the |my )?'+GOOGLE+JOIN+r'|google,? (?=(?:search for|type|look up|find)\b))',re.I)
TAIL=re.compile(r' (?:on|in|into|with|using|via) (?:my |the |this )?(?:current |open |same )?(?:'+GOOGLE+r'|(?:current|same|open|this) tab|this tab)$',re.I)
HERE=re.compile(r' (?:in|into|on|with|using) (?:the |this |that )?search (?:bar|box|field)$',re.I)
SITE=r'(?:this|the|that)(?: (?:current|same|open))? (?:web ?site|site|web ?page|page|web ?shop|shop|store|web ?store)'
ON_SITE=(re.compile(r'(?:search|look)(?: (?:on|in|through))? '+SITE+r'(?:\'s search (?:bar|box|field))?(?: for)?,? (.+)',re.I),
         re.compile(r'(?:search(?: up)?(?: for)?|look(?: up| for)?|find|type(?: in)?|enter|write) (.+?) (?:(?:on|in|at|from|into|using|with) '+SITE+r'(?:\'s search (?:bar|box|field))?|(?:on|in|into|using|with) (?:the |this |that )?(?:web ?site|site|shop|store)(?:\'s)? search(?: (?:bar|box|field))?|here)',re.I),
         re.compile(r'(?:on|in) '+SITE+r',? (?:search(?: up)?(?: for)?|look(?: up| for)|find) (.+)',re.I))
ENTER=re.compile(r',? (?:and then|and|then) (?:(?:hit|press|click|push)(?: on)? (?:the )?(?:enter|return|search|go)(?: button| key)?|search(?: for it| it)?|submit(?: it)?|google it)$',re.I)
OTHER=re.compile(r'\b(?:my|the) (?:files?|folders?|documents?|workspace|pc|computer|email|e-mail|inbox)\b|\b(?:a|the) (?:file|folder)\b|\bfiles? (?:named|called)\b|\bworkspace\b'
                 r'|\b(?:on|in|into) (?:the |my )?(?:youtube|gmail|reddit|github|twitch|chatgpt|duckduckgo|discord|notepad|word|excel|terminal|chat|spotify|steam|clipboard)$',re.I)
RESEARCH=re.compile(r'\b(?:and|then) (?:then )?(?:summari[sz]e|tell|read|explain|compare|give|show|extract)\b',re.I)
CHAIN=re.compile(r'\b(?:and|then) (?:then )?(?:click|open|select|follow|scroll|go to)\b',re.I)
SERVICES=('maps','chrome','drive','docs','sheets','slides','calendar','photos','translate','earth','meet','play','home')

def parse(clean):
    if clean.lower() in ('search','search it','search that','google it','google that','submit the search','run the search','do the search','search now'):
        return cmd('google_submit','','front')
    if re.fullmatch(r'(?:(?:press|hit|push|click|tap)(?: on)? )?(?:the )?(?:enter|return)(?: (?:key|button))?',clean,re.I):
        return cmd('google_submit','','maybe')
    text=clean
    lead=LEADIN.match(text)
    if lead:
        text=text[lead.end():]
    submit=ENTER.search(text)
    if submit:
        text=text[:submit.start()]
    tail=TAIL.search(text)
    if tail:
        text=text[:tail.start()]
    explicit=bool(lead or tail)
    if not explicit:
        for pattern in ON_SITE:
            m=pattern.fullmatch(text)
            if m:
                query=m[1].strip(' "\'“”')
                typed=re.match(r'(?:type|enter|write)\b',text,re.I)
                if not query or RESEARCH.search(query) or re.fullmatch(r'(?:the )?(?:cheapest|lowest|products?|menu).*',query,re.I):
                    return None
                if len(query)>200 or CHAIN.search(query):
                    return 'firefox_page',dict(action='clarify')
                return 'firefox_page',dict(action='search' if typed and not submit else 'site_search',text=query)
    here=HERE.search(text)
    if here and not explicit:
        m=re.fullmatch(r'(?:search(?: up)?(?: for)?|look up|find|google) (.+)',text[:here.start()],re.I)
        query=m and m[1].strip(' "\'“”')
        return cmd('google',query,'here') if query and len(query)<=200 else None
    if not explicit and re.search(r'\bsearch (?:bar|box|field)\b|^search (?:this|the) (?:site|website|page|store|shop)\b',text,re.I):
        return None
    action,where,query='google','any' if explicit else 'maybe',None
    for pattern,mode in (
        (r'(?:(?:do|run) a )?google search(?: for)?[ ,:]+(.+)','any'),
        (r'search (?:on |in )?google(?: for)?[ ,:]+(.+)','any'),
        (r'search (?:the )?(?:web|internet|online)(?: for)? (.+)','any' if explicit else 'web'),
        (r'(?:do a search for|search(?: up)? for) (.+)','any' if explicit else 'page'),
        (r'google[ ,:]+(.+)','any'),
        (r'(?:search up|search|look up) (.+)',where),
        (r'(?:find|look for|show me) (.+)','any' if explicit else None),
        (r'type(?: in)? (.+)','type'),
        (r'(?:enter|write|put)(?: in)? (.+)','type' if explicit else None)):
        m=re.fullmatch(pattern,text,re.I) if mode else None
        if m:
            query=m[1].strip(' "\'“”')
            if mode=='type':
                action='google' if submit else 'google_type'
            else:
                where=mode
            break
    if not query or RESEARCH.search(query):
        return None
    if text.lower().startswith('google ') and query.lower() in SERVICES:
        return None
    if not explicit and 'google' not in text.lower() and OTHER.search(query):
        return None
    if len(query)>200 or CHAIN.search(query):
        return 'firefox_page',dict(action='clarify')
    return cmd(action,query,where)

def cmd(action,text,where):
    args=dict(action=action,where=where)
    if text:
        args['text']=text
    return 'firefox_page',args
