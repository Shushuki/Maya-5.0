"""Signs in a chat message that say something about her last line: a laugh, praise, a complaint, a wish for more. Words only, no model. A sign is a hint and no proof."""
import re

LAUGH = re.compile(r"\b(?:lo+l+|lmf?ao+|rofl|(?:ha){2,}h?|(?:he){2,}h?|kekw|lul|omegalul|i(?:'?m| am) (?:dying|crying|dead))\b|[\U0001F602\U0001F923\U0001F606\U0001F639\U0001F480]",re.I)
GOOD = re.compile(r"\b(?:that(?:'?s| is| was) (?:so |really |too |actually )?(?:funny|hilarious|good|great|gold)|good one|you(?:'?re| are) (?:so |really |too |actually )?(?:funny|hilarious|the best|awesome|great)|i love (?:you|her|this|maya)|best (?:stream|ai|answer)|she(?:'?s| is) (?:so |really |too )?(?:funny|hilarious|good|great)|nice one)\b",re.I)
MORE = re.compile(r"^(?:\W*maya\W*)?(?:more|another(?: one)?|one more|again|do (?:it|that) again|tell us more|go on|keep going)\b(?!.*\b(?:question|time)\b).{0,24}$",re.I)
WRONG = re.compile(r"\b(?:that(?:'?s| is) not what i (?:asked|said|meant)|not what i (?:asked|said|meant)|you (?:already|just) said that|you(?:'?re| are)? (?:keep )?repeat(?:ing)?(?: yourself)?|(?:that|this|it) (?:makes|made) no sense|what (?:are you|is she) (?:even )?talking about|that(?:'?s| is) (?:wrong|not true|not right)|you didn'?t answer|answer (?:my|the) question|i never said that|wrong (?:person|name)|i(?:'?m| am) not \w+,? (?:that|maya))\b",re.I)
DULL = re.compile(r"\b(?:(?:this|that|it|she|maya|stream)(?:'?s| is| was)? (?:so |really |kinda |a bit )?(?:boring|not funny|cringe)|you(?:'?re| are) (?:so |really )?(?:boring|not funny)|not funny)\b",re.I)
HURT = re.compile(r"\b(?:that (?:was|is|'s) (?:\w+ )?(?:mean|rude|too far)|that hurt|stop (?:insulting|roasting) me)\b",re.I)
def sign(text):
    """laugh, good, more, wrong, dull, hurt or ''. A complaint counts before a laugh."""
    text = str(text or '').replace('\u2019',"'")
    for name,rule in (('wrong',WRONG),('hurt',HURT),('dull',DULL),('more',MORE),('good',GOOD),('laugh',LAUGH)):
        if rule.search(text):
            return name
    return ''
ASKS = re.compile(r"\?\s*$|\b(?:maya|she)\b.*\?|^\W*(?:maya\W+)?(?:what|how|who|why|when|where|which|can you|could you|do you|did you|are you|will you|would you|have you)\b",re.I)
def direct(text):
    """Somebody asks her something, as far as a program can tell."""
    return bool(ASKS.search(str(text or '')))

# ---- what Robin says about her last line ----

_IT = r"(?:that|this|it|that one|that (?:joke|answer|line|one|reply|roast))"
_LEAD = r"(?:(?:hey |ok(?:ay)? |haha,? |lol,? |oh,? )*maya[,.! ]+)?(?:(?:haha|lol|ok(?:ay)?|no|yes|wow|damn|oh)[,.! ]+)*"
TEACH = (                        # (kind, does she answer that she noted it, the whole sentence)
    ('again',True,re.compile(_LEAD+r"(?:please )?(?:don'?t|do not|never) (?:repeat|tell|say|use|make) "+_IT+r"(?: (?:joke|line|one))?(?: (?:again|any ?more|ever again))*",re.I)),
    ('keep',True,re.compile(_LEAD+r"(?:please )?(?:remember|keep|save) (?:that|this) (?:joke|line|one|answer|roast)",re.I)),
    ('roast',True,re.compile(_LEAD+r"you (?:should|could) have (?:roasted|insulted|teased) (?:me|them|him|her|that (?:guy|person|viewer))(?: (?:there|for that|right there))?",re.I)),
    ('best',True,re.compile(_LEAD+r"(?:be more like (?:that|this)|(?:that(?:'?s| is| was)|this is) (?:exactly )?(?:the (?:maya|personality|humou?r) (?:i (?:want|like|love))|what i want(?:ed)?|how i want you)|more (?:of that|like that)(?: please)?)",re.I)),
    ('harsh',True,re.compile(_LEAD+r"(?:that (?:was|is)|that'?s|you were) (?:a bit |way |far |a little |much )?too (?:harsh|mean|rude|far)(?: (?:to|for|with) (?:them|him|her|that (?:guy|person|viewer)))?",re.I)),
    ('person',True,re.compile(_LEAD+r"(?:(?:that (?:was|is)|that'?s) (?:the )?wrong (?:person|viewer|name)|wrong person|you mixed (?:them|him|her|the viewers|people|those two) up|you mixed up (?:the )?(?:viewers|people|names))",re.I)),
    ('info',True,re.compile(_LEAD+r"(?:(?:that (?:was|is)|that'?s) (?:the )?wrong (?:info(?:rmation)?|facts?)|you made that up about (?:them|him|her|me))",re.I)),
    ('best',True,re.compile(_LEAD+r"(?:excellent|great|perfect|amazing) (?:comeback|personality)",re.I)),
    ('best',True,re.compile(_LEAD+r"(?:"+_IT+r"(?: was|'?s| is)) (?:so |really |completely |totally )?(?:unexpected|surprising)|i (?:really )?(?:didn'?t|did not) (?:see that coming|expect that)",re.I)),
    ('dull',True,re.compile(_LEAD+r"(?:"+_IT+r"(?: was|'?s| is)|you(?:'?re| are)(?: getting)?) (?:a bit |way |far |so )?(?:too )?(?:predictable|repetitive)",re.I)),
    ('roast',True,re.compile(_LEAD+r"(?:that was a )?missed (?:opportunity|chance)|you missed (?:a|an|the|that) (?:\w+ )?(?:opportunity|chance|joke)",re.I)),
    ('good',True,re.compile(_LEAD+r"(?:that was a )?(?:good|great|sweet|nice|perfect) reaction|"+_IT+r"(?: was|'?s| is) (?:so |really |very )?(?:sweet|kind)(?: of you)?",re.I)),
    ('misread',True,re.compile(_LEAD+r"you (?:misunderstood|misread|didn'?t understand) (?:them|him|her|me|that|it|the (?:question|viewer|joke))",re.I)),
    ('long',True,re.compile(_LEAD+r"(?:that (?:was|is)|that'?s|(?:that|your) answer (?:was|is)) (?:way |far |a bit |much )?too long",re.I)),
    ('dull',False,re.compile(_LEAD+r"(?:"+_IT+r"(?: was|'?s| is)) (?:so |really |kinda |a bit |pretty )?(?:boring|lame|bad|weak)",re.I)),
    ('bad',False,re.compile(_LEAD+r"(?:"+_IT+r"(?: was|'?s| is)(?:n'?t| not)) (?:so |really |very |that )?(?:funny|good)",re.I)),
    ('good',False,re.compile(_LEAD+r"(?:"+_IT+r"(?: was|'?s| is)) (?:so |really |actually |pretty |very |a )*(?:funny|hilarious|good(?: (?:one|answer|joke|line))?|great(?: answer)?|perfect|gold)",re.I)),
    ('good',False,re.compile(_LEAD+r"good (?:one|answer|joke)|nice one",re.I)))
def teaches(text):
    """(kind, does she say a word about it) for a sentence of Robin that is nothing but a verdict, else None."""
    s = ' '.join(str(text or '').replace('\u2019',"'").split()).strip(' .!')
    s = re.sub(r'[,.! ]+maya$','',s,flags=re.I)
    return next(((k,loud) for k,loud,rule in TEACH if rule.fullmatch(s)),None) if 3<=len(s)<=90 else None
