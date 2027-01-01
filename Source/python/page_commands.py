"""Deterministic voice and typed routes for the user's connected site."""
import re
import result_link

PICK=r'(?:click|press|select|choose|open|tap|pick|show(?: me)?|go to|take)(?: on)?'
THING=r'(?:image|picture|photo|pic|item|product|thing|one)'
def shop(text):
    """A product by its place or price: "press the first image", "open the 5.99 one"."""
    s=re.sub(r'\s+',' ',text.strip().lower()).strip(' .?!')
    s=re.sub(r' (?:on|from) (?:this|the) (?:page|site|website|shop|store|screen)$','',s)
    num=result_link.number
    m=re.fullmatch(PICK+r' (?:the )?(?:('+num+r') (?:product )?(?:image|picture|photo|pic|item|product|thing)|(?:image|picture|photo|pic|item|product) (?:number |#)?('+num+r'))',s)
    if m:
        place=result_link.indices[m[1] or m[2]]
        return 'firefox_page',dict(action='product',position=place,**(dict(text='image') if re.search(r'image|picture|photo|pic\b',s) else {}))
    amount=r'(?P<sign>[£$€]|kr\.? ?)?(?P<whole>\d{1,5})(?:(?:[.,]| point | )(?P<part>\d{2}))?(?P<word> ?(?:£|\$|€|pounds?|quid|dollars?|euros?|kroner|krone|kr\.?|nok))?'
    m=re.fullmatch(PICK+r' (?:the )?(?:'+THING+r' )?(?P<link>(?:for|at|that costs?|that is|costing|priced(?: at)?|with (?:the )?price(?: of)?) )?(?:the )?'+amount+r'(?: '+THING+r')?',s)
    if m and (m['sign'] or m['part'] or m['word'] or m['link']):
        return 'firefox_page',dict(action='price',text=m['whole']+('.'+m['part'] if m['part'] else ''))
    return None

def parse(text):
    clean = re.sub(r'\s+',' ',text.strip()).strip(' .?!')
    clean = re.sub(r'^(?:(?:(?:hey )?maya|please|could you|would you|can you|now|then)[, ]+)+','',clean,flags=re.I)
    clean = re.sub(r',? please$','',clean,flags=re.I)
    s=clean.lower()
    def cmd(action,**args):
        return 'firefox_page',dict(action=action,**args)
    if s=='previous page' or re.fullmatch(r'(?:(?:go|move|head|take me|bring me|navigate) )?back(?: (?:a|one|1)(?: little)?(?: (?:page|bit|step|little))?| to (?:the )?(?:previous|last) (?:page|site|website)| again| now| please)?(?: (?:in firefox|on (?:this|the) (?:page|site|website|tab)))?|go to (?:the )?(?:previous|last) page',s):
        return cmd('back')
    m=re.fullmatch(r'scroll (?:the page )?(?:(?:all the way )?to (?:the )?)?(up|down|top|bottom)(?: a bit| one page)?',s)
    if m:
        return cmd(m[1])
    if s in ('what page am i on','where am i in firefox','which page am i on','what website am i on'):
        return cmd('page')
    if re.fullmatch(r'(?:show|list|read|tell me)(?: me)? (?:the )?(?:website |site |navigation )?(?:menu|menu items|menu options|navigation links)',s):
        return cmd('menu')
    if re.fullmatch(r'(?:list|show|read)(?: me)? (?:the )?(?:visible )?products(?: on (?:this |the )?page)?',s):
        return cmd('list')
    if re.fullmatch(r'(?:find|show|tell|what is|which is|highlight)(?: me)? (?:the )?(?:cheapest|lowest priced)(?: product| item| one)?(?: on (?:this |the )?page)?',s):
        return cmd('cheapest')
    action=r'(?:click(?: on)?|press(?: on)?|select|choose|open|go to|tap(?: on)?|take me to)'
    num=result_link.number
    m=re.fullmatch(action+r' (?:the )?(?:('+num+r') (?:item|product)|(?:item|product) (?:number |#)?('+num+r')|(?:the )?(cheapest) (?:item|product))',s)
    if m:
        if m[3]:
            return cmd('lowest')
        return cmd('product',position=result_link.indices[m[1] or m[2]])
    m=re.fullmatch(r"(?:(?:click(?: on)?|open|select|focus) (?:(?:the|this|that|my) )?search (?:bar|box|field)(?:,? (?:and |then |and then )?)?|)(?:type|enter|write) (.+?) (?:in|into) (?:(?:the|this|that|my) )?search (?:bar|box|field)",clean,re.I)
    if not m:
        m=re.fullmatch(r"(?:(?:click(?: on)?|open|select|focus) (?:(?:the|this|that|my) )?search (?:bar|box|field),? (?:and |then |and then )?(?:type|enter|write)(?: in)?|search (?:this site|this website|this page) for) (.+)",clean,re.I)
    if m:
        query=m[1].strip(' "\'“”')
        enter=re.fullmatch(r'(.+?),? (?:and then|and|then) (?:(?:hit|press|click)(?: on)? (?:the )?(?:enter|return|search)(?: button| key)?|submit(?: it)?|search)',query,re.I)
        if enter and len(enter[1])<=200:
            return cmd('google',text=enter[1],where='here')
        if not query or len(query)>200 or re.search(r'\b(?:and|then) (?:hit|press|click|submit)\b',query,re.I):
            return cmd('clarify')
        return cmd('site_search' if s.startswith('search ') else 'search',text=query)
    if re.fullmatch(action+r' (?:(?:the|this|that|my) )?search (?:bar|box|field)',s):
        return cmd('focus')
    m=re.fullmatch(action+r' (?:the )?(.+?)(?: on (?:this|the) (?:website|page|site)| (?:in|on|from) (?:the )?(?:navigation |website )?menu)?',s)
    if not m:
        return None
    label=m[1].strip(' "\'“”')
    explicit=bool(re.match(r'(?:click|press|select|tap|choose)\b',s))
    page_context=bool(re.search(r'\b(?:menu|category|link|button|tab|on this (?:page|site|website))\b',s))
    if not explicit and not page_context and label not in ('shop','store','products','clothing','contact','contact us','about','about us','support','collections','home page','butikk','klær'):
        return None
    if re.fullmatch(r'(?:ctrl|shift|alt|control|windows|f\d+|enter|escape|space|return|tab|backspace|delete|mouse|key|at|coordinates?|x \d+)(?:\b.*)?',label):
        return None
    label=re.sub(r'^(?:menu item|button|link|category)(?: called| named)? ','',label)
    label=re.sub(r' (?:menu item|menu|button|category|link|tab)$','',label).strip(' "\'“”')
    if not label or len(label)>90 or re.search(r'\b(?:and then|then click|then press)\b',label):
        return cmd('clarify')
    return cmd('click',text=label)
