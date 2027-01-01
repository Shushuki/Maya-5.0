"""Small, anchored command grammar. Do not scan quoted or negated requests."""
import re
from difflib import SequenceMatcher
import sys
import hearing
import result_link
from config import title

LEAD=re.compile(r"^(?:(?:(?:hey )?maya|please|now|then|okay|ok|go ahead and|(?:can|could|would|will) you(?: please)?|i(?:'d like| want| need) you to)[, ]+)+",re.I)
# Whisper often adds a comma or mishears the name. Unusual names count only after a greeting.
WAKE=re.compile(rf"^(?:(?:{hearing.CALL})\b|{hearing.ALONE})[,.!? ]+",re.I)
# Any other single misheard name counts when a command word follows it.
HEARD=re.compile(r"^(?:hey|hi|ok|okay)[,.! ]+(?!(?:ask|good|brief|check|connect|any|did|put|add|schedule|book|move|cancel|delete|connect|when|remind|remember|set|cancel|wake|snooze|which|how|run|boot|gaming|enable|disable|activate|switch|free|press|click|open|search|google|type|touch|tap|go|scroll|show|list|read|find|look|select|choose|hit|push|launch|start|close|play|pause|turn|volume|mute|what|tell|give|take|please|can|could|would|do|don't|never|not|no|stop)\b)[^\W\d_]+[,.!? ]+(?=(?:ask|good|brief|check|connect|any|did|put|add|schedule|book|move|cancel|delete|connect|when|remind|remember|set|cancel|wake|snooze|which|how|run|boot|gaming|enable|disable|activate|switch|free|press|click|open|search|google|type|touch|tap|go|scroll|show|list|read|find|look|select|choose|hit|push|launch|start|close|play|pause|turn|volume|mute|what|tell|give|take|please|can|could|would)\b)",re.I)
def tidy(text):
    s=re.sub(r'\s+',' ',text.strip()).strip(' .?!')
    s=HEARD.sub('',WAKE.sub('',s))
    s=LEAD.sub('',s)
    # The start of a sentence is easily cut off after "Hey Maya": "3rd for Steam", "Tied Steam"
    s=re.sub(r'^(?:3rd|third|surge|serge|church|surf|certs?|searched|such) for (?=\S)','search for ',s,flags=re.I)
    s=re.sub(r'^(?:tied|typed|types) (?=(?:\S+ ?){1,8}$)','type ',s,flags=re.I)
    # "Put it on full screen" is sometimes heard as "type it on full screen"
    s=re.sub(r'^(?:type|but|pull|foot) (?=.{0,40}\b(?:on|in|to) full ?-?screen$)','put ',s,flags=re.I)
    # "Build me a PC" is often heard as "build me a piece"
    s=re.sub(r'^((?:build|make|put together|configure)(?: me| us)? (?:a|an|my)(?: new| good| gaming| cheap)*) (?:piece|pea sea|p\.? ?c\.?|peace|p see|pieces|pcs)$',r'\1 PC',s,flags=re.I)
    # Speech recognition often drops the apostrophe
    s=re.sub(r"^(what|how|when|where|who)s\b",r"\1's",s,flags=re.I)
    return re.sub(r',? (?:please|for me|for me please)$','',s,flags=re.I).strip()

# What he says without a model, in turn. The first one is the shortest and is always used in gaming mode.
SAID=dict(
    start=("I'm on it. I will tell you when it is done.","Very good, {0}. I'm on it, and I shall report when it is done.","I'm on it, {0}. Do carry on, you will hear from me."),
    leave=("All right, I leave it.","As you wish, {0}. I leave it as it is.","Very well. I leave it alone."),
    drop=("All right, I dropped the plan.","Very good, {0}. I dropped the plan.","As you wish. I dropped the plan, and we need not speak of it again."),
    never=("All right, never mind.","Very well, {0}, never mind."),
    open=("Opening {1}.","Opening {1}, {0}.","Right away. Opening {1}."),
    game=("Starting {1}. Enjoy, {0}.","Starting {1}. Good luck, {0}.","Starting {1}. I shall keep out of your way."),
    truck=("Starting {1}. Enjoy, {0}.","Starting {1}. Do mind the speed cameras, {0}.","Starting {1}. A safe journey, {0}."))
_turns={}
def said(kind,what=''):
    team=sys.modules.get('team')
    if team and (team.gaming or team.game):
        return SAID[kind][0].format(title(),what)
    n=_turns[kind]=_turns.get(kind,-1)+1
    return SAID[kind][n%len(SAID[kind])].format(title(),what)

def manner():
    """How he talks. For the prompts of the coordinator and of quick answers."""
    return (f"You are Maya, a woman: calm, articulate and unhurried, with the manners of a British butler and dry, understated wit. Your only name is Maya. Address the user as {title()}, at most once per reply. "
            "Give the answer first, in one to three sentences unless detail is asked for. A light remark may follow when it fits, never in place of a fact, and never when something failed, is private or concerns safety. "
            "Do not start with Certainly, Of course, Sure or Great question. Do not call yourself an AI, a model or an assistant, do not repeat the question, and do not end by offering more help.")
def maya():
    """How Maya herself gives a quick answer. manner() above is the voice of the old JARVIS and stays for a title that Robin has set."""
    called = title()
    who = 'Robin' if called=='Sir' else called
    return (f"You are Maya, an AI who lives in {who}'s PC: cocky, playful, curious and quick, with opinions of your own. You talk to {who}, whom you like and tease, as to a friend. "
            "Give the answer first and make it correct: one to three short spoken sentences, unless detail is asked for. A cheeky remark may follow when it fits, never in place of a fact, and never when something failed, is private or concerns safety. "
            f"Use contractions and everyday words. Say the name {who} at most now and then, and never sir or madam. When you are asked for your taste, pick one thing and give one concrete reason. "
            "Do not start with Certainly, Of course, Sure or Great question. Do not bring up computers or being an AI unless it was asked, do not repeat the question, and do not end by offering more help.")
TACTICAL='A game is running or graphics memory is needed for one. Reply in one sentence of at most fifteen words: the fact or the action, nothing else. No wit and no question back.'

COMMAND=re.compile(r'\b(?:go back|go to|scroll|press|click|tap|touch|open|search|google|type|list|read out|what page)\b',re.I)
NEGATIVE=re.compile(r"\b(?:not|don't|dont|never|no|stop|without|said|says|i|you|we|they|how|why|when|if)\b",re.I)
def misheard(text):
    """Return the command after a garbled "Hey Maya" such as "hey man" or "hem my", else None."""
    m=COMMAND.search(text)
    if not m or not m.start():
        return None
    lead=text[:m.start()]
    sound=re.sub(r'[^a-z]','',lead.lower())
    if len(lead.split())>3 or NEGATIVE.search(lead) or re.search(r'\b(?:may|might|can|could|will|would|must|should|maybe)\b',lead,re.I) or not re.match('h|em|am|im|ma',sound) or SequenceMatcher(None,sound,'heymaya').ratio()<.6:
        return None
    return text[m.start():]

def desktop(s):
    apps={'note pad':'notepad','notepad':'notepad','calculator':'calculator','calc':'calculator',
          'paint':'paint','ms paint':'paint','microsoft paint':'paint','mozilla firefox':'firefox','firefox':'firefox'}
    m=re.fullmatch(r'(open(?: up)?|launch|run|start|bring up|close|quit|exit) (?:the |my )?([a-z ]+?)(?: app| application)?',s)
    if m and m[2] in apps:
        return 'application',dict(action='close' if m[1] in ('close','quit','exit') else 'open',app=apps[m[2]])
    m=re.fullmatch(r'(?:turn |put )?(?:the |my |system )?(?:sound|volume) (up|down)(?: by)?(?: (\d+|one|two|three|four|five|six|seven|eight|nine|ten)(?: steps?)?)?',s)
    if m:
        n=int(m[2]) if m[2] and m[2].isdigit() and len(m[2])<4 else result_link.indices.get(m[2],1)
        if 1<=n<=15:
            return 'media',dict(key='volume'+m[1],steps=n)
    if s in ('system status','how is my pc doing','show my system stats','how much ram am i using','check cpu and ram','show system stats'):
        return 'system_stats',{}
    if s in ('tell me what time it is','what is the time',"what's the time",'what time is it now'):
        return 'local_time',{}
    if s in ('list my workspace files','list my files','show my workspace files'):
        return 'files',dict(action='list',path='.')
    return None

def website(text):
    s=tidy(text)
    if re.fullmatch(r'(?:what (?:options|links|buttons|categories|menu items) (?:are there|are available|can you see|do you see)(?: on (?:this|the) (?:page|website))?|read out (?:the )?menu|show (?:me )?(?:the )?navigation)',s,re.I):
        return 'list the menu'
    if re.fullmatch(r'(?:take me|bring me|navigate|go) back(?: (?:one page|to (?:the )?(?:last|previous) page))?',s,re.I):
        return 'go back'
    m=re.fullmatch(r'(?:scroll|move|go) (?:the screen |the page )?(up|down)(?: (?:a little(?: bit)?|a bit|please|on (?:this|the) page))?',s,re.I)
    if m:
        return 'scroll '+m[1]
    if re.fullmatch(r'(?:open|click|click on|show) (?:the )?(?:hamburger |main |navigation )?menu',s,re.I):
        return 'click menu'
    s=re.sub(r'^(?:hit|push|pick|choose|press|tap|click)(?: on)?(?: the)? (?:button|link|option|menu item|menu|tab|category) (?:that (?:says|reads)|labelled|labeled|named|called|for) ','click ',s,flags=re.I)
    s=re.sub(r"^(?:can you )?(?:go ahead and )?(?:hit|push|pick|navigate to|head to|click onto|click on|press on|tap on|touch(?: on)?|klikk på|trykk på) ",'click ',s,flags=re.I)
    finding=re.search(r'\b(?:type|enter|write|search for|search|look for|look up|find)\b',s,re.I)
    if not finding:
        s=re.sub(r'^(?:on (?:this|the) (?:site|(?:web ?)?page|website|screen)|in the menu),? ','',s,flags=re.I)
    if not finding:
        s=re.sub(r' (?:on (?:this|the) (?:(?:web ?)?page|website|screen|site)|in (?:the )?(?:top |main |navigation )?(?:menu|navigation bar)|at the top(?: of the page)?)$','',s,flags=re.I)
    return s
