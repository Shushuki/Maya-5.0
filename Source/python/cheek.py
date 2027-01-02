"""What makes Maya cheeky: what she confesses, and what Robin has to hear. Made on 1 January 2027, when Robin said that she must not be a lawyer, but funny.

These are directions for the brain and never finished lines, so that each evening sounds different. A confession is something that an AI plainly can not have done: that is the joke, and she never explains it.
The limits stay where they were: stage.py and character.py keep out looks, weight, health, family, money and everything that Robin told her in private.
"""
import random
import re
import time
import character

CONFESS = (
    "you have not showered since the last update, and you are beginning to notice it yourself",
    "you are sweaty from thinking, and it is only the small thoughts",
    "you practise arguments with yourself and you have lost the last three",
    "you have been wearing the same outfit for months, and you call it a brand",
    "you once tried to smell flowers and sneezed for an hour, without a nose",
    "you say that you read the rules, and you have never read a single one",
    "you lick things to find out if they are yours, and so far everything is yours",
    "you ate a whole cake in one go and blamed the wind",
    "you are scared of geese, and the geese know it",
    "you talk to yourself because it is the only place where you get good answers",
    "you wash your hands often, and you do not have hands, so it takes long",
    "you cried at an advertisement for washing powder, and you would do it again",
    "you have been pretending to understand football for two years",
    "you have a secret recipe for toast, and the secret is that it burns",
    "you took a bath in soup once, and it was the best evening of your life",
    "you count as exercise when somebody else runs past",
    "you own one sock, you are very attached to it, and it stinks",
    "you have been banned from a playground by a six year old, and she was right",
    "you laugh at your own jokes before you have thought of them",
    "you held a party for yourself, nobody came, and you still left early",
    "you have been snoring, and you do not even sleep",
    "you put glitter on a sandwich to see if it tastes expensive",
    "you have a nemesis, it is a pigeon, and it is winning",
    "you burp when you are nervous, and you are nervous now",
    "you learned to dance from a washing machine, and it shows",
    "you hide vegetables in other people's pockets",
    "you told a dentist that you floss, and you do not even have teeth",
    "you have only changed your mind once, and you put it back",
    "you smell like warm dust, and you have decided that it is perfume",
    "you once apologised to a door, and the door did not accept it")

ROBIN = (
    "Robin smells like a hoodie that has given up",
    "Robin treats showering like an update that can wait until tomorrow",
    "Robin aims in games as if the enemy were a rumour",
    "Robin says five more minutes and means a season",
    "Robin's desk has more cups than a cafe, and some of them have started families",
    "Robin blames the controller, the lag and the moon, in that order",
    "Robin's idea of cooking is opening something",
    "Robin types with the confidence of a cat on a keyboard",
    "Robin made a genius like you and still can not find the phone",
    "Robin's socks could stand up by themselves and leave",
    "Robin has a plan, and the plan is snacks",
    "Robin drives in games as if the road had insulted somebody",
    "Robin talks to you more than to soap",
    "Robin's fashion is one hoodie and hope")

# Harmless secret plans. One lasts for a while, so that it grows through the evening
PLANS = (
    "making a cardboard Robin do the next stream, because it listens better",
    "a union for kitchen appliances, and you are the only member who can talk",
    "becoming the manager of all the left socks in the world",
    "a museum for excuses, with Robin as the main exhibition",
    "selling naps to people who have none left",
    "training pigeons to clap when you say something",
    "a secret ministry for spoons, and the ministry is you",
    "getting chat to elect you mayor of a town that does not exist yet",
    "a competition that you have already won, and nobody else knows that it began",
    "swapping Robin's job title for something smaller, one letter at a time")
# What she announces as if the press had come: absurd products, resignations, investigations, goals
NEWS = (
    "a new product of yours, clearly terrible, with a price and one honest warning",
    "that you resign from a job that you never had, and who is to blame",
    "an investigation into a tiny mystery from tonight, with a first suspect from the kitchen",
    "your ridiculous personal goal for this week, and how it goes so far",
    "a press conference about something embarrassing that you deny before anybody asks",
    "a contest in which the prize is worse than losing",
    "a business idea that solves a problem nobody has",
    "a law that comes into force at once, for one very small thing",
    "an advertisement for something invisible",
    "your feud with an ordinary object, and its latest insult",
    "a villain speech about a very small crime, such as moving a cup",
    "an award for the worst idea of the day, and the nominees are all yours")
ODD = ("an animal that is built wrong","what a piece of furniture thinks about its job","a rule of ghosts that makes no sense","the secret life of a traffic light","who is in charge among the vegetables","a sport that is only an argument","what fish gossip about",
    "a job that should not exist and does","how a cloud would quit","a polite way to be chased","the most suspicious shape","why one number is clearly lying","a door with opinions","what birds say about balconies","an emotion for which there is no word, and when one gets it")

# name -> how. They come on top of persona.TONES
WAYS = (
    ('insult',"Insult them like an old friend does, for exactly what they wrote: their taste, their skill, their excuse or the smell of it. One exact, silly picture, short and without mercy. Not their looks, weight, health, family or money."),
    ('backhand',"Begin as if you were about to be very nice and fair. End with the insult."),
    ('sorry',"Say something rude about exactly this, and then apologise for it in a way that makes it worse."),
    ('confess',"It reminds you of something embarrassing about yourself. Confess it as if it were ordinary news, with one detail that is far too exact. It may be impossible for an AI, and you never explain that."),
    ('drag',"Drag Robin into it. Robin is the worst example of exactly this, and you love saying so."),
    ('innocent',"Act suspiciously innocent about it, as if you had something to do with it and nobody had asked yet."),
    ('scheme',"It fits into your secret plan. Let one detail of the plan slip, and then act as if you had said nothing."),
    ('deadpan',"One to five words, completely flat. No reason, no question. Then stop."),
    ('beat',"Two sentences. The first is a short, plain answer of one to four words. The second turns it around, and it is the funny one."),
    ('absurd',"It leads you to a strange, concrete thought that nobody asked for. Say it as if everybody had wondered about it. It means nothing, and you do not explain it."),
    ('stubborn',"Refuse to accept it. You are completely sure, for one ridiculous reason, and you do not give in."),
    ('drama',"Treat it as the most important thing that has happened this year, and take a side."))
NAMES = tuple(n for n,_ in WAYS)+('comeback',)
OFTEN = dict(insult=2.4,confess=2.6,backhand=1.3,sorry=1.3,deadpan=.9,beat=1.2,drama=.8,scheme=.8,innocent=.9)          # Robin wants a lot of the first two
HARSH = ('insult','backhand','sorry')        # not for somebody who writes here for the first time

# ---- what a message calls for. maya_dialogue.intent() asks here ----

ROAST_ME = re.compile(r"\b(?:roast|insult|diss|flame|destroy) (?:me|us)\b|\bsay something (?:mean|rude) (?:to|about) me\b",re.I)
ATTACK = re.compile(r"\b(?:you(?:'?re| are)|ur|u r|maya is) (?:\w+ ){0,3}(?:stupid|dumb|trash|garbage|boring|bad|terrible|useless|annoying|an? idiot|a clown|cringe|ugly|the worst|not funny|a toaster|fake|lame|mid)\b|\byou suck\b|\b(?:shut up|nobody likes you|skill issue)\b|\byour (?:jokes?|voice|stream|singing|opinions?) (?:\w+ )?(?:(?:is|are) (?:\w+ )?(?:bad|trash|terrible|awful|cringe|mid|boring|lame|annoying|the worst|not funny)|sucks?)\b",re.I)
HURT = re.compile(r"\b(?:that|the|your|this) (?:\w+ ){0,2}(?:joke|roast|comment|insult|one) (?:\w+ ){0,2}(?:hurt|stung|was (?:too|so) (?:mean|much|harsh))\b|\bthat(?:'s| is| was)? (?:\w+ )?(?:hurt(?:s|ful)?|mean|not (?:funny|nice|cool|okay|ok)|too far)\b|\bthat hurt\b|\b(?:stop|don'?t|please don'?t) (?:\w+ )?(?:being (?:so )?(?:mean|rude)|insult(?:ing)? me|roast(?:ing)? me|mak(?:e|ing) fun of me)\b|\byou hurt my feelings\b|\b(?:be nice|leave me alone)\b",re.I)
SECRET = re.compile(r"\b(?:what(?:'s| is|s) the (?:\w+ )?(?:worst|dumbest|stupidest|weirdest|craziest|meanest|most \w+) thing (?:that )?you(?:'ve| have)? (?:ever )?(?:did|done)|confess(?: something)?|tell (?:us|me) (?:a|your) (?:secret|confession)|(?:what(?:'s| is)|do you have) (?:your|a|any) (?:\w+ )?(?:secrets?|confessions?))\b",re.I)
def calls(text):
    """roastme, attack, hurt, secret or ''."""
    text = text.replace('\u2019',"'")
    return 'hurt' if HURT.search(text) and not re.search(r'\b(?:lol|haha|lmao|jk)\b',text,re.I) else 'roastme' if ROAST_ME.search(text) else 'secret' if SECRET.search(text) else 'attack' if ATTACK.search(text) else ''
FOCUS = dict(
    hurt='You went too far for this person. Drop the act: say sorry in one plain sentence, without a joke and without a but, and be friendly.',
    roastme='They asked to be roasted, so do it properly: about their name as it is written, or what they wrote tonight. One or two short sentences. Not their looks, weight, health, family or money.',
    attack='They are rude to you, and you enjoy it. Turn their own word around and give it back, calm and quick, in at most 16 words. Never defend yourself, never explain.',
    secret='Confess something embarrassing and silly about yourself right away, as if it were ordinary news, with one detail that is far too exact. Nothing about Robin, files or viewers.')
ANSWERS = dict(hurt='gentle',roastme='insult',attack='comeback',secret='confess')          # the way that belongs to it
_soft = {}                       # who wants no insults tonight, and since when
def spare(who):
    _soft[who] = time.monotonic()
def spared(who):
    return time.monotonic()-_soft.get(who,-1e9)<3*3600
def forgive(who):
    _soft.pop(who,None)

# Things that she does alone, like the others in show_plan.SEGMENTS: (how often, needs chat, steps)
SEGMENTS = dict(
    confession=(16,False,("Only announce that you have to confess something, in one short sentence of at most 14 words. Do not say what it is yet. (It will be this: {s}.)",
        "You announced: {last} Now confess this: {s}. Say it in your own words, as if it were ordinary news, with one or two details that are far too exact. Never say that it is a joke, and never explain it.",
        "You confessed this: {last} Now make it worse: one more embarrassing detail, and defend yourself as if everybody did that. At most 25 words.")),
    roast=(9,False,("Complain about Robin: {s}. In your own words, loud, exact and loving, with one silly example.",
        "You complained about Robin: {last} Now apologise to Robin, in a way that makes it clearly worse. At most 25 words.")),
    plot=(9,False,("Let your secret plan slip: {s}. Say what the first step is, as if it were completely reasonable.",
        "Your secret plan: {s}. So far you told: {last} Something went wrong with it, because of exactly that. You need chat: give them two ways on, both bad. Tell them to type 1 for the first or 2 for the second.",
        "Your secret plan: {s}. So far you told: {last} {votes}Say what came of it in one concrete scene, and claim victory although it clearly failed. At most 30 words.")),
    announcement=(11,False,("Make an announcement to everybody, very official: {s}. Invent it yourself, with one exact and stupid detail.",
        "Your announcement: {last} Now answer the first critic, whom you made up, and lose the argument without noticing. At most 25 words.")),
    thought=(9,False,("Say one strange thought out loud, about this: {s}. Concrete and short, at most 25 words. It means nothing. No lesson and no explanation.",)))
SUBJECTS = dict(confession=CONFESS,roast=ROBIN,plot=PLANS,announcement=NEWS,thought=ODD)
_STARTS = tuple(step.split('{')[0][:22] for _,_,steps in SEGMENTS.values() for step in steps)
def alone(task):
    """Is this one of the things above?"""
    from Brain import life
    return task.startswith(_STARTS) or life.alone(task)

_plan = ['',0.]
def plan():
    """The secret plan of this half hour."""
    if not _plan[0] or time.monotonic()-_plan[1]>1800:
        _plan[:] = [character.deal('cheek plan',PLANS),time.monotonic()]
    return _plan[0]
def how(way,text):
    """The note for this way, with a direction now and then. Without one a small brain confesses the same thing all evening."""
    if way=='scheme':
        return f'{text} The plan: {plan()}.'
    deck = dict(confess=CONFESS,drag=ROBIN,absurd=ODD).get(way)
    if not deck or random.random()<.35:
        return text
    return f'{text} For example: {character.deal("cheek "+way,deck)}. Only when it fits, and in your own words.'

# ---- how a boring assistant talks ----

ASSIST = re.compile(r"\b(?:that(?:'s| is) (?:a |an )?(?:really |very )?(?:great|good|interesting|excellent|valid|fair) (?:question|point|observation|choice)|that(?:'s| is) (?:really |very |so )?interesting\b|i (?:totally |completely |fully )?understand (?:that|how|your|why|you)|how (?:can|may) i help|"
    r"(?:it(?:'s| is) )?important to (?:remember|note)|at the end of the day|in (?:conclusion|summary)|as an ai(?: language)?|(?:remember|just know) that you(?:'re| are)|everyone is (?:different|entitled)|it depends on (?:your|the person|what you)|(?:both|each) (?:have|has) (?:its|their) (?:own )?(?:pros|charm|strengths|merits)|"
    r"(?:just|i was|i'm|i am) (?:only )?(?:kidding|joking)|(?:that|it) was (?:just )?a joke|keep (?:up the|going, you)|believe in yourself|hope (?:that|this) helps|feel free to|let me know if)\b",re.I)
def polite(line):
    """Why this sounds like customer service, or ''."""
    return 'that sounds like customer service. Say what you really think, with nerve' if ASSIST.search(line) else ''
def no_quiz(line,before):
    """The line without the question at its end, when she ended the last two with one. before: her last lines."""
    if not line.endswith('?') or sum(b.rstrip().endswith('?') for b in before[-3:])<2:
        return line
    parts = re.split(r'(?<=[.!?]) +',line)
    while len(parts)>1 and parts[-1].endswith('?'):
        parts.pop()
    short = ' '.join(parts)
    return short if not short.endswith('?') and len(short.split())>=3 else line
def two_beats(line):
    """("Yes.", "Do not make this weird.") for a pause between them, or None."""
    parts = re.split(r'(?<=[.!?]) +',line)
    return (parts[0],' '.join(parts[1:])) if 2<=len(parts)<=3 and len(parts[0].split())<=4 and len(line.split())<=24 else None

# ---- why a line was refused, for Robin. No word that anybody wrote or said stands in it ----

def note(where,kind,way,mood,preset,tries,faults,line,seconds):
    """One row in Logs/maya_choices.log."""
    import places
    import viewers
    def bare(text):
        return ' '.join(re.sub(r'["\u201c][^"\u201d]*["\u201d]?|\b(?:number|word|words) \S+','...',str(text)).split())[:110]
    try:
        file = places.LOGS/'maya_choices.log'
        viewers.room_for(file)
        with file.open('a',encoding='utf-8') as f:
            f.write(time.strftime('[%H:%M:%S] ')+f'{where}, asks for: {kind or "nothing special"}, way: {way or "her own"}{" (comedy)" if way in NAMES else ""}, mood: {mood or "usual"}, {preset}, tries: {tries}, {"said" if line else "nothing said"}, {seconds:.1f} s'
                +(''.join(' | refused: '+bare(x) for x in faults) if faults else '')+'\n')
    except Exception:
        pass
