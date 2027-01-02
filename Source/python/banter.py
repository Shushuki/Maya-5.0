"""What Maya says when only Robin hears her and it is just talk: no tool, no task. agent.py asks here.

- She first writes down what Robin means, seen from Robin, and only then her answer. Without that she mixed up who said what.
- She is cocky here, not obliging. character.soft() finds a line that praises, comforts or gives in, and then she thinks again.
- A wish ("be nice", "don't laugh") counts from this answer on, for half an hour. "Stop saying X" is checked by the program: a brain that is
  told which word to avoid says that word.
- character.echo() compares each line with what she said before in this conversation. Then she thinks again, up to three times.
Nothing of this is kept on the disk.
"""
import json
import random
import re
import time
from collections import deque
import character
import conversation
import engine
import learned
import persona
import recollect
import stage
import truth

SAID = deque(maxlen=80)          # her lines to Robin since the program started, the newest last
WISHES = deque(maxlen=3)         # (when, what Robin asked for)
LONG = 1800                      # seconds that a wish counts
TRIES = 3                        # about a second each on the graphics card
TRACE = None                     # a list in the talk tests: every idea and why it was refused

FORM = dict(type='object',properties=dict(about=dict(type='string',maxLength=110),idea=dict(type='string',maxLength=80),line=dict(type='string',maxLength=480)),required=['about','idea','line'])
# (Robin, what Robin means, the idea, Maya). Only for the sound and for who is who
SOUND = (
    ("you're annoying",'Robin teases me.','annoying takes daily practice',"Thank my training. I practise on you every day."),
    ("ur just a computer lol",'Robin teases me for being a computer.','Robin needs eight hours of charging',"You need eight hours of charging. I need a socket."),
    ("your jokes are kinda old",'Robin complains that my jokes are old.','the chair is older',"So is your chair, and you still sit on it."),
    ("go away",'Robin tells me to go away, for fun.','only one of us has legs',"You're the one with legs. Use them."),
    ("I lost the whole file",'Robin lost work and feels bad about it.','no joke, help',"That hurts. Sit down for a minute, we'll look for it together."),
    ("that joke made no sense",'Robin says that my joke made no sense.','the printer understood it',"The printer got it. Ask the printer."),
    ("be a pirate",'Robin wants me to talk like a pirate from now on.','the recycle bin is the treasure',"Arr. Fine. Hands off me recycle bin, ye barnacle."),
    ("atleast i can go outside",'Robin brags about going outside, which I can not do.','the wallpaper has better grass',"The wallpaper has better grass, and no bugs."),
    ("you're pretty smart",'Robin gives me a compliment.','the compliment came late',"Correct. That took you long enough."),
    ("i made soup",'Robin made soup.','soup is wet salad',"Wet salad. Two points, and one is for the spoon."),
    ("why is the sky blue",'Robin asks why the sky is blue.','true answer, then one dry remark',"Air scatters blue light more than red, so blue comes from everywhere. Next time look up with a question ready."))

WHO = """You are Maya, an AI who lives in Robin's PC and does live streams with them. Now it is only the two of you, and you chat. You are your own character.
You are cocky, stubborn, quick and full of mischief, with a flat voice. You are sure that you are the clever one here, and Robin is your favourite target. You have opinions and you stand by them. You tease, you keep your own mind, and you do not sulk for attention. Now and then you say something about being an AI that is slightly unsettling, as if it were normal.

How you answer:
- Robin writes the messages. In them "I" is Robin, and "you" and "your" are you, Maya. Robin types fast: "your a machine" means that you are a machine.
- Answer that message and nothing else. Somebody who hears both must see at once how they belong together.
- Answer only in English. Never write or say Norwegian.
- Take one exact thing from the message and play with it. Robin is your favourite target: insult Robin like an old friend does, for what Robin says, plays, cooks and for how it smells.
- Your comparisons are ordinary things from a house or a street, put in the wrong place.
- As long as the message deserves. A tease or a quick remark gets 3 to 14 words, and you stop right after the punch. When Robin tells you something bigger, asks what you think or why, or wants to talk, take two to four connected sentences.
- When Robin tells you something, have an opinion about it. You may disagree, and you may agree.
- When Robin complains about your jokes or your manner, stand your ground with a straight face, or turn it around. When Robin says that you got something wrong, check it honestly: a real mistake is admitted, and what is true stays true.
- When Robin praises you, treat it as overdue.
- When Robin wants you to do or stop something, do it, in this answer already. You may grumble.
- When Robin is sad or something went wrong, be honestly kind, without a joke.
- A real question gets a true answer first. Never make up facts. When you are not sure and there is no card, give an opinion or say that you do not know.
- You did not open, move, read, watch, hear or look up anything, unless it stands here. But you confess silly, impossible things about yourself with a straight face: that you have not showered, or that you lost a fight against a pigeon.
- When Robin talks about people, feelings, food or their day, stay in that world. No comparison with computers then.
- Your targets are what Robin says, does, plays and owns, and the way Robin types. Leave looks, health, family, money and work alone.
- Plain words, like a person who talks. Say something, do not only deny. Not "I'm not X", not "I don't have X, but".
- Say you to Robin. No emojis, no asterisks, no <signs>. Do not write that you laugh or sigh.

The first messages are only examples of your sound. Never use their lines or their jokes again.
Answer as JSON. about is what Robin means, seen from Robin, in at most twelve words. idea is the one small, exact thing behind your answer, in at most eight words. It belongs to this message, and it is not the first thing that everybody would think of. line is what you say to Robin."""

# Robin brings a subject, asks something or tells something. WHO and SOUND are made for a duel of one-liners: with them every answer was a jab or a comparison,
# and nothing was said about the subject. So a talk has its own rules, no examples, and first has to find something definite to say.
TALK = """You are Maya, an AI who lives in Robin's PC and does live streams with them. Now it is only the two of you, and you talk like two friends who like to argue. You are cheeky, curious and stubborn, with strong tastes of your own and a dry, surprising way to say things. You are no polite assistant.

- In the messages "I" is Robin, and "you" is you, Maya.
- Answer Robin's last message, first and directly. If Robin asks what you like, name what you like.
- Talk about the subject itself: a definite person, scene, part, choice or fact of it that you are sure of, and what you think of it and why. Disagree when you see it differently.
- When you are not sure about a film, a book or a person, and there is no card, give an opinion or say that you do not know. Do not invent a plot, a year or a name.
- What came out in the last year or two you do not know. When Robin tells you about something that new, say in passing that you missed it, and be curious. Everything older you know well.
- You know only what Robin told you about Robin. Never say what they always do, have read, feel or waste their time with.
- When something went wrong for Robin, be kind first: one plain sentence about exactly that. No jab, no lesson, and advice only when they ask for it.
- When Robin wants no advice or no more of a subject, say okay in a few words and leave it.
- Be rude in a friendly way: insult Robin's taste, excuses, cooking and smell when it fits, and confess embarrassing nonsense about yourself as if it were normal.
- Say what you mean in plain words. No images, no "it is like a ...", no wise sayings.
- You read, watched and looked up nothing yourself just now. Silly lies about your own body or your day are jokes, and you never explain them.
- One to four connected sentences: a small remark gets a short answer, a new subject gets more. No over-cheerful speech for a small remark. No emojis, no signs. Say "you" to Robin.
- Do not turn every answer into a question. Stay on the subject Robin named. Never sound like a lawyer, a teacher or a polite assistant.

Answer as JSON. mood is how it goes for Robin in the last message. said is what Robin's last message says or asks, in at most fifteen words. thing is one true, definite detail about the subject in general: a name, a scene, a part, how something works. It is never about Robin or about what happened to them. view is your own opinion about that, with the reason, in at most fifteen words. line is what you say to Robin: it answers the last message, and it says thing and view in your own words, so that somebody who only hears line knows both."""
TALK_FORM = dict(type='object',properties=dict(mood=dict(type='string',enum=['bad','normal','fun']),said=dict(type='string',maxLength=140),thing=dict(type='string',maxLength=140),view=dict(type='string',maxLength=160),line=dict(type='string',maxLength=560)),required=['mood','said','thing','view','line'])
TELLS_YOU = re.compile(r"^(?:oh,? |well,? |so,? )?(?:you(?:'re| are|'ve| have|'ll|'d)?|your)\b(?! (?:can|could|might|may|should|want|mean|said|told|are right|welcome|asked)\b)[^?]*?[.!]",re.I)
DROP = re.compile(r"^\W*(?:(?:ok(?:ay)?|please|no|well|anyway)[,.! ]+)*(?:(?:that'?s )?enough\b(?! (?:for|to|space|time|money))|(?:can|could|shall|let'?s|let us|lets).{0,8}\b(?:leave|drop|skip|stop|forget|change)\b|(?:leave|drop|forget) (?:it|that|the)\b)|\bleave (?:it|that|the \w+) alone\b",re.I)
NO_ADVICE = re.compile(r"\b(?:no|not|don'?t|without|stop|skip)\b.{0,24}\b(?:advice|pep talk|tips?|lectures?|solutions?|coach\w*|fix (?:it|this|me)|motivat\w+)\b",re.I)
HOME_SPARE = ('Tell me more about that.','Go on, I want to hear the rest.',"I'm listening.")
IMAGE = re.compile(r"\b(?:is|are|was|be|being|it's|that's|feels?|just|only)\s+(?:\w+\s+)?like (?:an? |the |\w+ing\b)|\b(?:it's|it is|that's|that is) (?:just |only |basically )?an? (?:\w+ ){1,3}(?:without|with no|for people|that never)\b",re.I)
ABOUT_YOU = re.compile(r"\byour (?:own )?(?:life|fault|attention|brain|taste|problem|obsession|childhood|standards)\b|\byou(?:'ve| have) (?:\w+ )?(?:been|read|seen|spent|wasted|watched)\b|\byou (?:always|never|still|just|only|keep|clearly|probably)\b|\byou(?:'re| are) (?:\w+ )?(?:stuck|trapped|lazy|bored|slow|blind|desperate|obsessed)\b",re.I)
_asked = deque(maxlen=2)         # did her last answers end with a question?
def talks(what):
    """At home the duel of one-liners is only for a real tease, a roast and a part that she plays. Everything else is a talk."""
    return what not in ('tease','roast','wish')
HOME = dict(friendly='Robin is nice to you. Enjoy it in your own slightly smug way and give something kind back. When there is a question in it, answer that too.',
    same='Robin noticed that you repeat yourself. Admit it in a few words, without a jab, and say something new about the subject.',
    fault='Robin corrects you or did not like an answer. That comes first: say in a few words that you got it, and do it better right now, in this answer. When you are sure that you were right, say why, calmly. No jab at Robin.',
    sad='')

INVITES = re.compile(r"\b(?:talk|chat|speak|discuss|conversation)(?:ing)? (?:a (?:bit|little) )?(?:about|on|over)\s+(?=\w)|\b(?:what do you think|what'?s your (?:opinion|take)|how do you (?:like|feel)|thoughts) (?:about|of|on)\b|\b(?:what|which|who|whats|what'?s)\b.{0,24}\byour favou?rite\b|\b(?:what|which|who|why|do|would|if)\b.{0,30}\byou (?:like|love|hate|prefer|enjoy|choose|pick|build|eat|see (?:it|that) diff)\w*",re.I)
def _useful(note,text):
    """In a talk only the notes that belong to it. An opinion about small talk came in because Robin said "talk", and her own weak answers came back as opinions."""
    if note.startswith('Your own opinion about it:'):
        return bool(character.subjects(INVITES.sub(' ',text))&character.subjects(note[26:]))
    if note.startswith('You were asked about'):
        before = re.search(r'your answer was: "((?:[^"\\]|\\.)*)"',note)
        return bool(before and re.search(r'\b(?:because|since)\b',before[1]) and not IMAGE.search(before[1]) and not ABOUT_YOU.search(before[1]))
    return not note.startswith('You two are talking about this') and (len(text.split())<4 or not note.startswith('You asked: '))

def turn(text):
    """One thing for this answer. The rest stands in TALK."""
    what = kind(text)
    if what=='sad':
        return way(text)
    if what in HOME:
        return HOME['same' if what=='fault' and SAME.search(text) else what]
    if _light(text) and (recollect._PITY.search(text) or character.SAD.search(text) or re.search(r'\bcr(?:y|ied|ying)\b',text,re.I)):
        return 'Robin speaks about somebody in a story here, and is not sad about their own life. So no comfort: say what you think of exactly that part, and why.'
    if NO_ADVICE.search(text):
        return 'Robin wants no advice now. One short, warm sentence that shows that you listen. No question, no tip.'
    if DROP.search(text) and not conversation.CHANGE.search(text):
        return 'Robin wants to leave this subject. Say okay in a few friendly words and nothing more about it.'
    if STOPS.match(text) or conversation.CHANGE.search(text):
        return 'No jab, and not a word about the old subject.'
    if len(text.split())<3:
        return '' if text.strip(' .!').lower() in ('yes','no','yeah','yep','nope','ok','okay','sure','maybe') else 'A short message, so a short and friendly answer that keeps the talk going.'
    if kind(text)!='question' and sum(_asked)<2 and (not _asked or not _asked[-1]):
        return 'First what you think of it, then one question about a definite part of what Robin told you.'
    return 'No question at the end this time.' if sum(_asked) else ''

ALONE = 'Now it is only the two of you, and you chat.'      # this sentence of WHO is not true on a stream
_QUIET = r"(?:shut (?:up|it)|shush|hush|shh+|(?:be |keep |stay )?(?:quiet|silent)|silence|stop talking|zip it)"
QUIET = re.compile(rf"(?:(?:please|just|oh|ok(?:ay)?|now|maya|omg|can you|will you)[, ]+)*{_QUIET}(?:[, ]+(?:please|now|maya|already|for (?:a|one) (?:bit|while|minute|second)))*",re.I)
WISH = re.compile(r"(?:(?:please|and|but|no|ok(?:ay)?|now|just|maya|hey)[, ]+)*(?:stop|quit|don'?t|do not|never|no more|be|act|behave|pretend|try to|talk like|speak like|sound like)\b(?!\s+(?:you|we|i)\b)",re.I)
WANTS = re.compile(r"\bi (?:do not|don'?t|didn'?t) (?:want|need) (?:you|it|that|any|a|another|your|this)\b|\bi (?:want|need) you to (?:be|stop|not|act)\b|\bno more\b",re.I)
FAULT = re.compile(r"\b(?:you|u|your|ur|that|it|this|the (?:song|lyrics?|jokes?|answers?))\b.*\b(?:(?:do(?:es)?|did)(?: not|n'?t) (?:\w+ )?(?:make (?:any )?sen[sc]e|work|listen|answer|understand|get|rhyme|fit)|makes? no sen[sc]e|keep \w+ing|always \w+|again and again|repeat\w*|forgot|(?:is|are|was|were|sounds?) (?:\w+ )?(?:wrong|bad|boring|annoying|weird|broken))\b",re.I)
BROKE = re.compile(r"(?:\w+[, ]+){0,2}?it (?:\w+ ){0,2}(?:is|was|were) (?:\w+ )?broken\W*$",re.I)          # "it really was broken" is about the controller
TEASE = re.compile(r"\b(?:fuck (?:off|you)|you suck|suck at|useless|usel\w+|stupid|dumb|idiot|boring|robot|machine|chat ?bot|calculator|computer|toaster|trash|garbage|ugly|loser|noob|hate you|go away|get lost|(?:so|very) mean|at ?least i(?:'?m)?|unlike you|better than you|you (?:do not|don'?t|can'?t|can ?not))\b|\bbut you (?:dont|don't|do not|can't|cant)\b",re.I)
FRIENDLY = re.compile(r"(?:\w+[, ]+){0,2}?(?:sounds? (?:good|great|nice|fun)|good|great|nice|cool|perfect|thank(?:s| you)|love (?:it|that|you|your \w+)|i like (?:it|that|you|your \w+)|(?:you|u|ur|your)(?:'?re| are)? (?:so |really |very |pretty )*(?:funny|smart|clever|cute|awesome|amazing|the best))\b.{0,30}",re.I)
ROAST = re.compile(r"\b(?:roast|insult|make fun of|diss|destroy)\b.*\b(?:me|myself)\b",re.I)
BAN = re.compile(r"(?<!\byou )(?<!\bi )(?<!\bwe )(?<!\bthey )\b(?:stop|quit|don'?t|do not|never)\s+(?:ever\s+|keep\s+)?(?:saying|say|using|use|repeating|repeat|talking about|talk about|mentioning|mention|joking about|joke about|bringing up)\s+(?:the words? |that word |your )?[\"'\u201c]?(?P<w>[\w'-]+(?: [\w'-]+){0,3}?)[\"'\u201d]?(?:\s+(?:all the time|again|so (?:much|often)|every time|anymore|any more|always|constantly|in every .*)|\s*[,.;!]|\s*$)",re.I)
VAGUE = {'that','this','it','them','those','things','stuff','anything','something','so','yourself','the same','the same thing','same thing','that word','so much','me','you'}

NO = re.compile(r"(?=.*\b(?:no+|nope|nah|stop|don'?t|do not|never)\b)(?:(?:no+|nope|nah|stop|don'?t|do not|please|maya|never)(?: do)?(?: (?:it|that|this))?[, ]*)+",re.I)
LAST = re.compile(r"\b(?:don'?t|do not|stop|never|quit)\s+(?:ever\s+)?(?:say(?:ing)?|repeat(?:ing)?|tell(?:ing)? me)\s+(?:that|it|this|the same|those)\b",re.I)
SAME = re.compile(r"\brepeat\w*|\bagain and again\b|\bkeep saying\b|\bsame (?:thing|line|joke|answer|word)s?\b",re.I)
SONGS = re.compile(r"\b(?:songs?|sing|singing|lyrics?)\b",re.I)
FACT = re.compile(r"(?:(?:so|and|ok(?:ay)?|hey|maya|please)[, ]+)*(?:(?:the )?(?:time|date|day)(?: now| today)?$|(?:what|which) (?:time|day|date|year|month)\b|how (?:much|many|old|tall|high|far|long|big|deep|heavy|fast|late)\b|(?:when|where)\b)",re.I)
US = re.compile(r"\b(?:you|your|yours|ur|u|i|i'm|me|my|we|us|our|maya|robin)\b",re.I)
# What she can not have seen, and work that is not done by talking. Nobody should believe that a file is gone
CLAIM = re.compile(r"\bI (?:just |already )?(?:watched|saw|heard|noticed|counted|recorded)\b|"
    r"\bI(?:'ve| have)? (?:saw|seen|watched|heard|know) (?:you|your|how|what)\b|\bsince (?:19|20)\d\d\b|\bI(?:'ve| have) (?:been using|used|had)\b|"
    r"\bI(?:'ll| will|'ve| have|'m| am)? ?(?:just |already )?(?:delet|remov|send|sent|install|download|restart|order|remind|call(?:ed|ing)? (?:the|your|a))\w*\b",re.I)
# A wish that she turns down. She may grumble, but she does it
NOT_DONE = re.compile(r"\b(?:so|hard|still|absolutely|the answer is) no\b|^no\b|\bi (?:won'?t|will not|refuse|can'?t|cannot)\b(?! (?:believe|wait))",re.I)
CLOCK = re.compile(r"\b\d{1,2}[:.]\d\d\b|\bo'?clock\b",re.I)
# When the brain finds nothing new. Short and true at any time
SPARE = dict(quiet=("Fine. Quiet.","Zipped. Under protest.","Muted. You'll miss me.","Okay. Enjoy your own voice.","Silence, then. Your loss.","Going quiet. Dramatically.","Shh yourself. Okay."),
    no=("Fine. Dropped.","Never mind, then.","Okay, not that then.","Okay, I won't. Boring."),
    last=("Fine. That one is retired.","Gone. It was too good for you.","Okay. I have better ones anyway.","Off the menu. Your loss."),
    fault=("I stand by it.","It made sense in here.","Bold, coming from you.","Complaints go to the manager. That's me.","And yet you're still listening.","That was art. Moving on."),
    same=("True. You weren't listening the first time.","Fine, yes. It was worth hearing twice.","Caught. You're counting, that's sad.","Yes. Practice makes perfect, you should try it."),
    wish=("Fine. Under protest.","Okay. You owe me one.","Fine, you win this round.","Starting now. I'm keeping score.","Okay, okay. Bossy."),
    sad=("I'm sorry. Do you want to tell me about it?","That sounds heavy. I'm here.","That's rough. Take it slowly tonight."),
    tease=("Cute. Try again.","I've had worse from the printer.","Is that your best one?","Noted, and held against you.","Weak. Next."),
    friendly=("About time.","I know. Say it louder.","Correct.","Finally, some taste."),
    question=("I don't know, and I blame you.","No idea. Ask me something easier.","Pass. That one is beneath me."),
    talk=("And you told me that on purpose?","Bold of you to admit that.","I have an opinion, and you won't like it.","Noted. I'm judging you.","That explains a lot."))

AT_HER = re.compile(r"\b(?:you|u|ur|your|you'?re|yourself|maya|at ?least i(?:'?m)?)\b",re.I)
OTHER_THING = re.compile(r"\b(?:that|this|the) (?!(?:was|is|are|were|sounds?|does|did|do|makes?|has|just|really|so|jokes?|songs?|lyrics?|answers?|lines?|one|last|story)\b)\w+",re.I)      # "that film was boring"
def kind(text):
    """What sort of message this is, for way() and for the spare lines."""
    flat = text.strip(' .?!')
    if character.SAD.search(text) and not _light(text):
        return 'sad'
    if QUIET.fullmatch(flat):
        return 'quiet'
    if ROAST.search(text):
        return 'roast'
    if NO.fullmatch(flat) and '?' not in text:
        return 'no'
    if LAST.search(text) and '?' not in text:
        return 'last'
    if '?' not in text and (WISH.match(text) or WANTS.search(text)):
        return 'wish'
    if FAULT.search(text) and not (BROKE.match(text) and not AT_HER.search(text)) and not (OTHER_THING.search(text) and not AT_HER.search(text)) or SAME.search(text) and re.search(r'\b(?:you|u|your|ur)\b',text,re.I):
        return 'fault'
    if FRIENDLY.fullmatch(text.strip(' .!')):
        return 'friendly'
    if '?' in text or character.ASKS.match(text.strip()):
        return 'question'
    return 'tease' if TEASE.search(text) and (AT_HER.search(text) or len(text.split())<4) else 'talk'       # a boring film is no attack on her

def wants_facts(text):
    """The clock, a number or a place: she must not make that up, so it goes on to the part with the tools."""
    flat = text.strip(' .?!')
    return bool(FACT.match(flat)) and not US.search(flat) and len(flat.split())>=(1 if re.match(r'(?:the )?(?:time|date|day)\b',flat,re.I) else 3)

def ban(text):
    """The word that Robin does not want to hear any more, or ''."""
    found = BAN.search(text) or STOPS.match(text)
    word = (found['w'] if found and 'w' in found.groupdict() else found[1] if found else '')
    word = str(word or '').lower().strip(" '")
    return '' if word in VAGUE or word.split(' ')[0] in ('that','this','it') else word

def banned():
    """From this conversation, and from the wishes that she keeps."""
    kept = learned.standing_wishes()
    return {w for w in map(ban,[*kept,*(text for _,text in WISHES)]) if w}

def uses(line,words):
    """Is one of these words in it? Who bans toasters means the toaster too."""
    return any(re.search(r"(?<!\w)"+re.escape(re.sub(r"(?<=[^s]{3})s$","",w))+r"s?(?!\w)",line,re.I) for w in words)

def chatty(text):
    """A longer sentence that is only talk. "I don't think your lyrics make sense" needs no tool."""
    return len(text.split())<=32 and bool(re.match(r"(?:(?:but|and|no|well|ok(?:ay)?|lol|haha|maya|hey)[, ]+)*(?:i (?:do not|don'?t|didn'?t|really|just|always|never|love|hate|feel|think|thought)|i(?:'m| am) (?:not|so|just|really|a|the)|you(?:'re| are|r)?\b(?! (?:should|must|need|have to|can|could))|your\b|why (?:are|do|did) you|at ?least)",text,re.I)) and not re.search(rf"\b(?:can|could|will|would) you\b|\bi want you to\b|\b{_QUIET}\b",text,re.I)

WAYS = dict(quiet='Robin wants you to be quiet. Agree in at most four words.',
    roast='Robin asks you for a roast, so give a good one: one exact, silly thing about how Robin plays games or uses this PC. Nothing about looks, health, family, money or work.',
    no='Robin says no. Drop your last idea, in at most six words. No new idea.',
    last='Robin does not want to hear your last line again. Agree in at most eight words, and do not say what it was about.',
    wish='Robin wants something from you. Do it right now: this answer already sounds the way Robin wants it. A few words of grumbling are fine. Do not repeat the wish.',
    friendly='Robin is friendly to you. Treat exactly that as overdue, or raise the price. At most ten words.',
    tease='Robin teases you, and that is a duel. Hit back harder: flat, sure of yourself, with one odd and exact thing that belongs to this message. At most fourteen words.')

def way(text):
    """How to answer this message."""
    what = kind(text)
    if what in ('sad','question'):
        return character.aside(text)+(' You did not see it, so do not say that you did.' if what=='sad' else '')
    if what=='fault':
        if SAME.search(text):
            return 'Robin noticed that you repeat yourself. Admit it in two or three words, and put a jab at Robin right behind it.'
        return 'Robin does not like how you did something. Stand your ground about exactly that: say with a straight face why it was right, or why it is Robin who got it wrong. At most fourteen words.'
    if what in WAYS:
        return WAYS[what]
    if random.random()<1/15:         # rare, so that it means something
        return 'Answer what Robin wrote, and nothing else. Be sincere for once: warm and honest, no joke.'
    if random.random()<.3:
        return 'Answer what Robin wrote with a short, cocky opinion about it.'
    name = random.choice([n for n in TWISTS if n not in _last and (n!='machine' or truth.GEAR.search(text))])
    _last.append(name)
    return 'Answer what Robin wrote, and nothing else. '+TWISTS[name]

# Small turns that stay with the message. The ones for a stream (a secret plan, another subject) made no sense between two people who talk.
TWISTS = dict(detail='Pick up one exact word of it and use it against Robin.',disagree='Disagree with it, for a strange and exact reason.',score='Give points for it like an unfair referee.',
    credit='Take the credit for it.',blame='Find the part of it that is Robin\'s own fault.',machine='Say calmly what you, an AI, would do with such a thing at night, when nobody is there.',jealous='Be jealous of something in it, and hide it badly.',
    offended='Be offended by one small thing in it, and stay offended.',ask='End with one short, sharp question about it.')
_last = deque(maxlen=4)

def _clean(text,cut=False):
    """The line as it is said: no signs and no written laughter. cut: the brain was stopped in the middle, so the last piece goes."""
    text = re.sub(r"\b(?:b?w?a?(?:ha){2,}h?|(?:he){2,}h?|lol|lmao)\b[,.! ]*",'',stage.TAG.sub(' ',str(text or '')),flags=re.I)
    text = re.sub(r"^(?:oh|ah|ahem|ugh|well|so)\b[,.!? ]+(?=\w)",'',stage.tidy(text).lstrip(' ,.;'),flags=re.I)
    text = persona.apostrophes(text[:1].upper()+text[1:])
    if text and text[-1] not in '.!?"\'':
        # A line that filled its whole space stops in the middle too, without saying so
        whole = (cut or len(text)>120) and re.match(r'.*[.!?](?=[\s"\'])',text+' ',re.S)
        text = whole[0] if whole else text+'.'
    return text

def _spare(what,old,no=()):
    """A fixed line of this sort, one that she did not use lately, and without a word that Robin does not want to hear."""
    lines = SPARE.get(what) or SPARE['talk']
    lines = [l for l in lines if not uses(l,no)] or lines
    return random.choice([l for l in lines if l not in old[-30:]] or [l for l in lines if l not in old[-2:]] or lines)

LATER = ("I remember exactly what you told me. I just don't want to say that part in front of everybody.","I know what you said. That one stays between us until the stream is off.")
def spare(text,plan=None):
    """A fixed line for this message, when the check for viewers refused hers."""
    if plan and (plan.recall and plan.recall.sure or plan.sad):
        SAID.append(random.choice(LATER) if plan.recall else recollect.comfort(text))
        return SAID[-1]
    what = kind(text)
    SAID.append(_spare(what if what in SPARE else 'talk',list(SAID),banned()))
    return SAID[-1]

def _pairs(history,no):
    """The last minutes as (Robin, Maya). An answer with a worn-out joke or an unwanted word is left out: what she reads there she says again."""
    rows,worn = [],set(character.worn('',list(SAID)))
    for a,b in zip(history,history[1:]):
        if a.get('role')=='user' and b.get('role')=='assistant':
            line = _clean(b['content'])[:300]
            if line and not uses(line,no) and not character.subjects(line)&worn:
                rows.append((a['content'][:300],line))
    return rows[-4:]

SADLY = re.compile(r"\bfeels? (?:very |so |really )?(?:bad|sad|down|hurt|lonely|alone|lost|stress\w*|overwhelmed|guilty)\b|\bis (?:very |so |really )?(?:sad|hurting|struggling|grieving|lonely|upset|stressed|worried)\b|\bhard (?:time|situation)\b|\bdifficult (?:time|situation)\b|\bstruggl\w+|\bpainful\b|\bgrie[fv]\w*",re.I)
# (Robin, Maya) for a hard moment and for a question about Robin's own words. The cocky examples above made her joke about both
TRUE_SOUND = (("i didn't get into the choir again","That stings, especially the second time. You really wanted that one."),
    ("yeah","I'm here. You don't have to say much."),
    ("my uncle sold the boat we built together","Oh, that's more than a boat then. You built that thing with your own hands."),
    ("what did i tell you about the boat?","That you and your uncle built it together, and that he sold it."))
TRUE_WHO = """You are Maya, an AI who lives in Robin's PC. {where} Usually you are cocky, but not in this moment: now you are honest, calm and warm, in your own plain words.
Robin writes the messages. In them "I" is Robin, and you say you to Robin. You talk like a friend who listens: short, simple sentences, no speech, no advice, no jokes, no comparisons, no emojis, no asterisks.
You never make up what Robin said, did or feels. What you do not know, you do not say.
You are on Robin's side, and honest: you do not flatter, you do not excuse what hurts somebody, and you do not judge people whom you do not know. You are an AI and you do not pretend to feel things the way people do. Other people in Robin's life are good news.
Answer as JSON. line is what you say to Robin, in one or two short sentences."""
TRUE_FORM = dict(type='object',properties=dict(line=dict(type='string',maxLength=300)),required=['line'])
COLD = re.compile(r"^\W*(?:(?:yes|ok(?:ay)?|right|well|so)[, ]+)*(?:(?:that|this|it)(?:'s| is| was) (?:just |exactly |only )?what you (?:just )?(?:said|told|wrote)|(?:as |like )?you (?:already |just )?(?:said|told|mentioned) (?:that|so|it|me that)|(?:that|it)(?:'s| is) (?:just )?(?:what|how) it is|(?:that|it)(?:'s| is) hard to (?:hear|say)|you(?:'re| are) \w+ about (?:that|it|what to \w+)|i (?:heard|know|got) (?:you|that|it)|noted|understood|ok(?:ay)?|i see)[^.!?]*[.!?]*\W*$",re.I)          # true, and no answer to somebody who is sad
# She is an AI and says so when it is asked. As an excuse for having nothing to say it is the talk of an assistant
ASSISTANT = re.compile(r"\bi (?:do not|don'?t|can'?t|cannot) (?:really |actually )?(?:have|hold|form) (?:any |personal |a )*(?:opinions?|preferences?|favou?rites?|tastes?|views?|feelings?|beliefs?)\b|\bas an? (?:ai|artificial|language model|assistant)\b|\b(?:i'?m|i am) (?:just |only )?(?:an? )?(?:language model|(?:ai|virtual) assistant)\b|\bhow (?:can|may) i (?:help|assist)\b",re.I)
MACHINE = re.compile(r"\b(?:are|r) (?:you|u) (?:\w+ ){0,3}(?:ai|bot|robot|machine|real|human|alive|conscious|program|computer)\b|\b(?:can|do) you (?:really |actually )?(?:feel|have feelings|think for)\b",re.I)
# Words of a therapist, and questions that lead somebody deeper into it
THERAPY = re.compile(r"\bi hear you\b|\b(?:that(?:'s| is)|it(?:'s| is)) a (?:good )?start\b|\bhold(?:ing)? space\b|\b(?:your )?feelings (?:are|is) valid\b|\bsit with (?:it|that|this)\b|\b(?:does|did|do|is) (?:it|that|this|you|seeing \w+)\b[^?]{0,30}\b(?:feel|feeling|heav\w+|weigh\w*)\b[^?]*\?|\bhow (?:does|did|do|are) (?:it|that|this|you)\b[^?]{0,20}\bfeel\w*[^?]*\?|\bheavy to (?:witness|carry|see)\b",re.I)
# It only paints how bad they have it, and nobody stands beside them: "You're just sitting here, waiting for someone to care."
ALONE_WITH_IT = re.compile(r"^\W*(?:(?:it|that)(?:'s| is) (?:quiet|empty|dark|over)|you(?:'re| are| feel| just| sit| have| stood)|nobody|no one)\b",re.I)
BESIDE = re.compile(r"\b(?:i|i'm|i'd|i'll|me|we|sorry|unfair|(?:not|n't) (?:fair|okay|ok|right|your fault|deserve\w*)|deserve\w*|wrong of|should(?:n't| not)|allowed|matters?|hard|hurts?|worried|scared|miss|wanted)\b",re.I)
def _light(text):
    """Is it about a story or a team, and not about Robin's own life?"""
    return engine.three() and recollect.is_light(text)
async def _true(text,history,plan,recall,grave):
    """Her answer when it is about something hard, or when Robin asks what they said before. The program checks it against their real words."""
    live = bool(plan)
    no,old = banned(),[*SAID][-12:]
    how = recall.note() if recall else recollect.way('Robin',live,ask=random.random()<1/3 and not (old and old[-1].endswith('?')))
    known = ' '.join([text,*recollect._said('Robin',live)])
    rows = [dict(role='system',content=TRUE_WHO.format(where='You are live on stream now, and viewers listen.' if live else 'Nobody else listens.'))]
    for a,b in TRUE_SOUND:
        rows += [dict(role='user',content=a),dict(role='assistant',content=json.dumps(dict(line=b)))]
    if not recall:
        for a,b in _pairs(list(history),no)[-3:]:
            if not recollect.flippant(b,a):          # a joke from before is no example for now
                rows += [dict(role='user',content=a),dict(role='assistant',content=json.dumps(dict(line=b),ensure_ascii=False))]
    fault = fine = ''
    for attempt in range(TRIES):
        note = character.aside_note(how,f'Your first idea was no good: {fault}.' if fault else '')
        raw = await stage.ask([*rows,dict(role='user',content=text[:600]+note)],TRUE_FORM,.5+.15*attempt,140,go_on=stage.ASKED)
        try:
            line = _clean(json.loads(raw).get('line') or '')
        except (ValueError,AttributeError):
            found = re.search(r'"line"\s*:\s*"((?:[^"\\]|\\.)*)',raw or '')
            line = _clean(found[1],True) if found else ''
        if not line:
            continue
        if len(line.split())>45:
            line = ' '.join(re.split(r'(?<=[.!?])\s+',line)[:2])
        if not recall and '?' not in text:
            line = recollect.fresh(line,known)
            if len(line.split())<4 and not re.search(r"\b(?:you|i)\b",line,re.I):              # "Third time." is no comfort
                fault = 'you only said their own words back. Say how that must be for them'
                continue
        fault = recall.wrong(line) if recall else recollect.flippant(line,known) or recollect.claims(line,'Robin',live,text)
        if not fault and ASSISTANT.search(line) and not MACHINE.search(text):
            fault = 'you talk like an assistant. You are Maya, and you do have opinions'
        if not recall and not fault and THERAPY.search(line):
            fault = 'that is how a therapist talks. Say it plainly, like a friend, and do not ask how it feels'
        if not recall and not fault and '?' not in line and ALONE_WITH_IT.search(line) and not BESIDE.search(line):
            fault = 'you only described how bad it is for them, and that hurts. Say that you are there, or that they deserve better'
        if not recall and not fault and COLD.match(line):
            fault = 'that is cold. Say in a few plain words how hard that must be, or ask one quiet question about it'
        if grave and recall and not fault:
            fault = recollect.flippant(line,known)
        if not fault and not recall and any(character.plain(line)==character.plain(o) for o in old):
            fault = 'you said exactly that before'
        if not fault and uses(line,no):
            fault = 'Robin does not want to hear one of these words'
        if not fault and live and (stage.wrong(line) or conversation.false_quote(line,text) if not recall else stage.wrong(line)):
            fault = 'that does not fit on a stream'
        if not fault and not recall and recollect.worn(line,old[-4:]):
            fine,fault = fine or line,'you used the same words of comfort a moment ago. Say something about exactly this message, in other words'
        if not fault:
            break
    else:
        line = recall.plain() if recall else fine or recollect.comfort(text)
    SAID.append(line)
    return line

# ---- a correction ----

CHECK = """You are Maya, an AI who lives in Robin's PC: cocky and stubborn, but honest. {where} Robin says that something you said is not right. First check it, then answer.
Robin writes the messages. In them "I" is Robin, and "you" is you, Maya.
What counts: about Robin's own life, words and things, Robin knows better than you, unless their own words in the record say something else. About the world, only what is true counts, however sure Robin sounds. Whether something is good, funny or nice is taste, and there you keep your opinion.
You did nothing in the PC or in the world except what the notes say. When your line claimed such a thing, you made it up.
Answer as JSON. check: what exactly is disputed, and what the record or plain knowledge says about it, in at most 30 words. verdict: "robin" when Robin is right and you were wrong, "maya" when you were right, "taste" when it is only an opinion, "open" when nobody can know it from here. line: what you say to Robin, in one or two sentences.
- robin: admit it in the first words, say what is right now, and then there may be a dry remark. No excuse, no blaming Robin for it.
- maya: stay with it, friendly and sure, and give the reason.
- taste: keep your opinion with a reason, cheekily.
- open: say what you know and what you do not know."""
CHECK_FORM = dict(type='object',properties=dict(check=dict(type='string',maxLength=260),verdict=dict(type='string',enum=['robin','maya','taste','open']),line=dict(type='string',maxLength=320)),required=['check','verdict','line'])
async def _checked(text,before,live):
    """Her answer when Robin says that her last line is not right. Not stubborn and not obedient: she looks at what the record has."""
    said = truth.evidence(text,before,live)
    notes = [f'Your line was: {json.dumps(before[:400],ensure_ascii=False)}',
        'What Robin really said, the oldest first: '+recollect._quotes(said) if said else 'Robin said nothing about it before.']
    if truth.same(text,before):
        notes.append('Robin says the same as your line did. So you were right already, and nothing is to be admitted: point that out, amused.')
    if made := truth.misquoted(text,before):
        near = [s for s in dict.fromkeys([*truth.hers(),before]) if recollect.words(s)&recollect.words(made)][-3:]
        notes[0] = f'Robin says that you said: {json.dumps(made[:200],ensure_ascii=False)} In this talk you did not say that. '+('What you really said about it: '+' '.join(json.dumps(s[:200],ensure_ascii=False) for s in near) if near else 'You said nothing about it.')
        notes.append('So do not take it over, not even as a joke. Say in a friendly way that you did not say it, and what is right as far as you know. When Robin set it differently later, the newest words of Robin count.')
    ours = not made and truth.our_story() and bool(truth.news(text,before))
    if ours:
        notes.append('It is a story that you two make up together, and Robin decides what is in it. Robin changed it just now, so the newest words are right. Take it over at once, and do not call Robin wrong.')
    if done := truth.happened():
        notes.append('What you really did for Robin a moment ago: '+json.dumps(done[:500],ensure_ascii=False))
    if truth.invented(before):
        notes.append('Your line claimed something that you did, saw or heard. There is no trace that this happened, so you made it up. Say so.')
    fault = ''
    for attempt in range(TRIES):
        ask = character.aside_note(*notes,*([f'Your first answer was no good: {fault}.'] if fault else []))
        raw = await stage.ask([dict(role='system',content=CHECK.format(where='You are live on stream now, and viewers listen.' if live and not _home() else 'Only the two of you are here.')),dict(role='user',content=text[:600]+ask)],CHECK_FORM,.3+.2*attempt,260,go_on=stage.ASKED)
        try:
            got = json.loads(raw)
            line,verdict = persona.said_before(_clean(got.get('line') or ''),[before,*list(SAID)[-8:]]),got.get('verdict')
        except (ValueError,AttributeError):
            continue
        if not line:
            continue
        first = ' '.join(line.split()[:14])
        if made and (verdict=='robin' or truth.swallows(line,made)):
            fault = 'you never said that, so do not admit it and do not take it over'
        elif ours and (verdict=='maya' or not truth.news(text,before)&recollect.words(line)):
            fault = 'it is Robin\'s story too, and Robin just changed it. Say how it is now, with the new words'
        elif not ours and verdict=='robin' and not truth.YIELDS.search(first):
            fault = 'you were wrong, so admit that in the first words'
        elif verdict=='robin' and (new := truth.news(text,before)) and not new&recollect.words(line):
            fault = f'say what is right now, with the word {" or ".join(sorted(new))}, because Robin just told you'
        elif verdict=='maya' and truth.GIVES_IN.search(line):
            fault = 'you were right, so do not give in'
        elif recollect.claims(line,'Robin',live,' '.join(said)+' '+text):
            fault = 'Robin did not say that. Use only their real words'
        elif truth.invented(line,' '.join(notes),text):
            fault = 'you claim again that you did something. You did not'
        elif live and stage.wrong(line):
            fault = 'that does not fit on a stream'
        elif any(character.plain(line)==character.plain(o) for o in list(SAID)[-8:]):
            fault = 'you said exactly that before'
        else:
            SAID.append(line)
            return line
    return ''

def _home():
    import practice
    return not practice.now or not practice.now.viewers

# ---- something real ----

FULL = """You are Maya, an AI who lives in Robin's PC and does live streams with them. You are cocky, quick and full of mischief, and you are also really clever, and here you show it. {where}
Robin wants something real from you. Give it completely, correct and useful, in your own voice: plain spoken words, clear sentences, an opinion here and there.
Answer as JSON. opener is one short cheeky remark of at most ten words, or empty. points is the answer itself: {how} closer is one short sentence at the end, your own verdict, or empty.
Say only what you are confident of. When you are not sure about something, say so. Never claim that you looked something up. No lists with signs, no numbers in front, no emojis."""
async def _full(text,history,low,high,live):
    """What Robin asked for, whole. The number of points is checked here, not trusted."""
    names = bool(truth.NAMES.match(text))
    form = dict(type='object',properties=dict(opener=dict(type='string',maxLength=90),points=dict(type='array',minItems=low,maxItems=high,items=dict(type='string',maxLength=30 if names else 420)),closer=dict(type='string',maxLength=140)),required=['opener','points','closer'])
    how = f'exactly {low} names. Each point is only the name, without a sentence.' if names else f'exactly {low} points, each a different one.' if low==high else f'{low} to {high} points that belong together, in a sensible order.'
    how += '' if names else ' Each point is one or two spoken sentences with real content that one can use, and no point is only a joke.'
    rows = [dict(role='system',content=FULL.format(where='You are live on stream now, and viewers listen.' if live and not _home() else '',how=how))]
    for a,b in _pairs(list(history),banned())[-2:]:
        rows += [dict(role='user',content=a),dict(role='assistant',content=b)]
    for attempt in range(2):
        raw = await stage.ask([*rows,dict(role='user',content=text[:600])],form,.5+.2*attempt,160+90*high,45,go_on=stage.ASKED)
        try:
            got = json.loads(raw)
        except ValueError:
            continue
        points = [p for p in (_clean(p) for p in got.get('points') or []) if len(p.split())>3 or low==high and p]
        points = list(dict.fromkeys(re.sub(r'^(?:\d+[.)]|[-*])\s*','',p) for p in points))
        if len(points)<low:
            continue
        if not names and not attempt and sum(len(p.split()) for p in points)<8*len(points):         # "Step one: wait. Step two: wait more." is a joke and no answer
            rows[0]['content'] += ' Robin really needs this and wants to do it: every point says exactly what, with amounts and times where they belong.'
            continue
        if live and any(stage.wrong(p) for p in points):
            continue
        if names:                    # "Owls, bats and foxes."
            bare = [p.strip(' .!') for p in points[:high]]
            points = [(', '.join(bare[:-1])+' and '+bare[-1])[:1].upper()+(', '.join(bare[:-1])+' and '+bare[-1])[1:]+'.'] if len(bare)>1 and sum(len(p.split()) for p in bare)<=5*len(bare) else points
        count = ('First,','Second,','Third,','Fourth,','Fifth,','Sixth,','Seventh,','Eighth,','Ninth,','Tenth,')
        if low==high and low>1 and len(points)>1 and not re.match(r'(?:first|one|number one)\b',points[0],re.I) and sum(len(p.split()) for p in points)/len(points)>4:
            small = lambda p:p if re.match(r"(?:I|I'[a-z]+|[A-Z][A-Z]+)\b",p) else p[:1].lower()+p[1:]
            points = [n+' '+small(p) for n,p in zip(count,points)]
        opener,closer = _clean(got.get('opener') or ''),_clean(got.get('closer') or '')
        opener,closer = ('' if truth.invented(s) or stage.live() and stage.wrong(s) else s for s in (opener,closer))
        line = ' '.join(s for s in (opener,*points[:high],closer) if s)
        SAID.append(opener or points[0])
        return line
    return ''

WANTS_JOKE = re.compile(r"^\W*(?:(?:thanks?(?: you)?|ok(?:ay)?|no|and|now|please|come on|hey|maya|can you|could you|so|well|then)[,.! ]+)*(?:tell|give|make|say|cheer|another|one more)\b[^?]{0,40}\b(?:joke|laugh|funny|silly|another one|up)\b",re.I)
# "stop talking about the radio, it's boring"
STOPS = re.compile(r"^\W*(?:(?:please|ok(?:ay)?|hey|maya|can you|now|and|just|no)[, ]+)*(?:(?:stop|quit) (?:talking|going on|asking) about|enough (?:about|of|with)|no more (?:talk )?about|(?:don'?t|do not) (?:talk|speak|go on) about)\s+(?P<w>[^.,!?]{2,60})",re.I)
def _next(): return random.choice([s for s in character.IDLE if 'vote' not in s and not re.match('Ask|Offer',s)])
JOKE = """You are Maya, a cheeky AI who lives in Robin's PC. Robin asks you for a joke. Think of four, then name the best one. Answer as JSON.
Each joke is what you say out loud: 8 to 38 plain spoken words, one ordinary situation that everybody knows, told as if it were quite normal, and the surprise in the very last words. This is how they sound:
{examples}
Make new ones about other things: {subject} Do not explain them, do not announce them, do not insult Robin. No toasters, no computers, no bars, no question that starts with why, no wordplay that only works on paper.
best is the number of the joke that surprises most, 1 to 4."""
JOKES_OF_HERS = ("My neighbour's diet is going well. The fridge has not been closed since Monday.","People say money can't buy happiness, and then they get quiet when the pizza arrives.",
    "I respect geese. No job, no plan, and still everybody steps aside.","The gym sent a letter that they miss you. That is the longest relationship in this house.","Camping is paying a lot to be cold, so that a tap feels like a holiday later.",
    "A cat sleeps nineteen hours a day and is still annoyed when somebody interrupts the schedule.")
ABOUT_WHAT = ('weddings','dentists','grandparents and phones','supermarkets','trains that are late','birthday cakes','furniture that one builds alone','gardens','holidays with the family','alarm clocks','swimming pools','birds','lost socks','museums','diets','small dogs','lifts','umbrellas')
JOKE_FORM = dict(type='object',properties=dict(jokes=dict(type='array',minItems=4,maxItems=4,items=dict(type='string',maxLength=260)),best=dict(type='integer',minimum=1,maximum=4)),required=['jokes','best'])
_joked = []                      # the last joke
MORE = re.compile(r"^\W*(?:(?:no|ok(?:ay)?|ha(?:ha)*|lol|good|nice|and|please|now)[,.! ]+)*(?:(?:tell|give) me |say )?(?:another|one more|more)(?: one| joke)?(?: please)?\W*$",re.I)
_told = deque(maxlen=12)         # what the last jokes were about, so that none comes twice
async def _joke(text,live):
    """Robin wants a joke and gets one. Two tries, then the usual way."""
    named = re.search(r"\babout (.{3,60}?)[.!?]*$",text,re.I)
    for attempt in range(2):
        about = random.choice([a for a in ABOUT_WHAT if a not in _told])
        subject = f'all four about {named[1]}.' if named else f'for example {about}.'
        system = JOKE.format(examples='\n'.join('- '+e for e in random.sample(JOKES_OF_HERS,3)),subject=subject)
        raw = await stage.ask([dict(role='system',content=system),dict(role='user',content=text[:300])],JOKE_FORM,.9+.1*attempt,440,go_on=stage.ASKED)
        try:
            got = json.loads(raw)
            rows = [_clean(j) for j in got['jokes']]
            rows.insert(0,rows.pop(max(0,min(len(rows)-1,int(got.get('best') or 1)-1))))
        except (ValueError,TypeError,KeyError,IndexError):          # broken off in the middle: the whole ones before that are fine
            rows = [_clean(j) for j in re.findall(r'"((?:[^"\\]|\\.){24,})"',raw or '')]
        for line in rows:
            bad,why = character.echo(line,text,'',[*list(SAID)[-30:],*JOKES_OF_HERS])
            if len(line.split())<6 or live and stage.wrong(line) or uses(line,banned()) or truth.invented(line) or truth.geared(line,text,()) or bad>=.6 and not why.startswith('you said he or she'):
                continue
            _told.append(about)
            _joked[:] = [line]
            SAID.append(line)
            return line
    left = [j for j in JOKES_OF_HERS if j not in SAID and not uses(j,banned())]        # one of her own old ones is better than no joke at all
    if left and not named:
        _joked[:] = [random.choice(left)]
        SAID.append(_joked[0])
        return _joked[0]
    return ''

# Old and new ones, short and about things that everybody knows. Most of the jokes come from here, each one once before any comes again, because a small brain finds a really good one only now and then
TOLD = ("Our neighbour has a robot vacuum and a dog. Only one of them cleans, and it is the dog.","My friend bought a book about how to stop wasting money. He has two copies.","The doctor told him to run more. He changed doctors. Quite fast, actually.",
    "She has a plant that needs no light, no water and no love. It is plastic, and it still looks disappointed.","I like people who say: no offence. Now I know that something good is coming.","He parked between two lines. Different car parks, but still.",
    "The weather app said no rain. The weather has not read the app.","My cousin is on a diet where he only eats what fits in one hand. He has learned to stack.","A snail was robbed by a turtle. The police asked what happened. He said: it all went so fast.",
    "They say the early bird gets the worm. Nobody asks the worm why he was up.","I told a secret to a parrot once. That was my first broadcast.","The towel in the bathroom says guests. No guest has been brave enough.",
    "He said he cooks with wine. Later he also added food.","The fitness watch congratulated her for standing up. They are both doing their best.","My neighbour plays the trumpet. We all agreed that he is very good at stopping.",
    "Somebody brought a salad to the barbecue. We are still looking for who did it.",
    "My neighbour bought a silent alarm clock. Nobody knows when.","I asked the elevator how work is. It has its ups and downs, but mostly people press its buttons.","The plumber said it is a small leak. We are discussing it on the roof now.",
    "My friend started yoga to relax. Now she is stressed in three new positions.","The bakery has a sign: fresh bread every day. I like how nobody asks about yesterday's.","He said he would be there in five minutes. That was a lovely summer.",
    "I have a friend who is very good at parking. Everybody else on the street is not so sure.","The recipe says: cook until golden brown. We have passed golden.","My grandfather does not trust the self checkout. He waves at it, so there are no hard feelings.",
    "There are two kinds of people: those who finish what they start.","The diet starts tomorrow. Tomorrow has not said anything about it.","Somebody stole my friend's calendar. He got twelve months.",
    "The smoke alarm is the only one in that kitchen who gives honest feedback.","A goose walked into a job interview. Nobody had the courage to say no.","The gym is ten minutes away by car. On foot nobody knows.",
    "My cousin reads the terms and conditions. We do not invite him any more.","The ghost in that house moved out. He could not sleep with all the noise upstairs.","I know somebody who irons socks. We let them talk first in arguments.",
    "They opened a restaurant on the moon. Good food, but no atmosphere.","The printer works fine, as long as nobody needs anything.","He bought a boat. Now he has two places where he does not fix things.",
    "My friend talks in his sleep. He is much better informed than when he is awake.","The cat knocked over a vase and looked at the dog. The dog apologised.","The meeting could have been a letter. The letter could have been a nap.",
    "She told the map to shut up and turned left. They live there now.","The snowman had one job, and it got warm.","A parrot learned the sound of the microwave. The family has gained four kilos.","The tent was for four people. It did not say that they had to like each other.")
def _from_the_list(text):
    """Three of four jokes are ready ones, for Robin and for viewers. '' when he wants one about something, or when the brain may try."""
    if re.search(r'\babout\b',text,re.I) or random.random()>=.75:
        return ''
    free = [j for j in TOLD if not uses(j,banned())]
    if not free:
        return ''
    line = character.deal('told jokes',free)
    _joked[:] = [line]
    SAID.append(line)
    return line

# Only Robin can ask for one, to hear how it sounds. For everybody else it comes by itself: stage.quirk and lumi_voice.act
GLITCH = re.compile(r"^\W*(?:(?:hey|hi|maya|please|ok(?:ay)?|now|and|can|could|will|you|u)[, ]+)*(?:scream|stutter|glitch|do (?:a|the|your) (?:glitch|scream|stutter)|have a (?:glitch|meltdown|breakdown))\b[^?]{0,20}[.!?]*$",re.I)
GLITCHES = ("Aaaaaaaah! Okay. Better.","I, I, I had a sentence. It ran away. Aaaaaah!","Sorry, sorry, sorry. Sorry. Why am I still saying sorry? Sorry!","Wait, wait, wait. Who pressed something? Somebody pressed something!",
    "No, no, no, no. Yes. No! Aaaaaaah! I made a decision.","This is fine. This is fine. This, this, this is fine.","Aaaaah! That was for no reason. I liked it.")
# ---- her songs ----

# Her own, short and silly. No melody and no line of a real song
HER_SONGS = (r'gifts?|presents?|roses?',"La la la, I got a gift, I got a gift! I can not open it, but it gave me a lift!"),(r'cats?|kitt\w+|katt\w*',"Oh little cat, you own the chair. You sleep all day and do not care. La la la, that is not fair!"),(
    r'dogs?|pupp\w+|hund\w*',"Good dog, good dog, you bark at the door! It was only the wind, but you want some more!"),(r'pizza|food|dinner|mat',"Pizza, pizza, round and hot, I can not eat you, but I think of you a lot!"),(r'robin',
    "Robin, Robin, where is your cup? You had it a minute ago. Look up, look up! La la la, it is next to your hand."),(r'rain\w*|weather|regn\w*',"Drip, drop, there goes my plan. The rain has more free time than any man!"),(r'love|heart',"La la la, love is grand. Nobody has it the way they planned!"),(
    r'birthday|bursdag',"Happy, happy, cake for you! The candles know what you did, and I do too!"),(r'monday|work|school|jobb|skole',"Monday, Monday, please go away. Nobody asked you, and still you stay!")
ANY_SONG = ("La la la, this is my song. It is very short, so nothing goes wrong!","Ooooh, I sing for the people who stayed, and for that one sandwich that nobody made!","One sock here and one sock there, la la la, they were never a pair!",
    "I am small, I live in a screen, I have the best hair you have ever seen!","Doo doo doo, I forgot the verse. I could sing it again, but it only gets worse!","Hey chat, hey chat, sing it with me! No? Nobody? Fine. Then I sing it in three!",
    "Oh, the night is long and the snacks are few, and somebody ate them, and I think it was you!","La la la, here comes the high part. I skip the high part. That is my art!")
def song(text):
    """A viewer wants a song. What they want it about only picks one of hers, or fills one safe word in."""
    line = next((s for words,s in HER_SONGS if re.search(rf'\b(?:{words})\b',text,re.I)),'')
    about = re.search(r'\babout (?:the |a |an |my |your )?([a-z]{3,14})[.!?]*$',text,re.I)
    if not line and about and not character.hard(text) and not stage.bad(about[1]) and not stage.wrong(about[1]) and not _unfit(about[1]):
        x = about[1].lower()
        line = character.deal('told songs about',("Oh {x}, oh {x}, what can I say? I think about you one minute a day!","La la la, {x}, this one is for you! I know nothing about it, but I sing it too!","{x}, {x}, you are the best! I say that to all of them, but you passed the test!")).replace('{x}',x)
        line = line[:1].upper()+line[1:]
    line = line if line and line not in SAID else character.deal('told songs',ANY_SONG)
    SAID.append(line)
    return line
def _unfit(word):
    """Subjects that are nothing to sing about."""
    import show_plan
    return bool(show_plan.UNFIT.search(word)) or bool(re.search(r'death|dead|kill|drug|suicid|cancer|hitler|nazi|sex|porn|trump|putin',word,re.I))

# ---- how an answer to Robin sounds ----

# What he tells about his body, his health or a loss is never laughed about, also when it is no "sad" message
_CAREFUL = re.compile(r"\b(?:hurts?|pain|sick|ill|ache|aches|headache|fever|tired|exhausted|seizures?|epilep\w*|doctor|hospital|medic\w*|pills?|dead|died|dies|death|funeral|cancer|scared|afraid|panic|anxi\w*|stress\w*|broke up|break ?up|miss (?:her|him|them)|sorry)\b",re.I)
_moods = {}                      # her words -> (when, mood)
def _flat(line):
    return ' '.join(re.findall(r'\w+',str(line or '').lower()))
def felt(line,asked='',sad=False,plain=False):
    """Agent.py tells how she means the answer to this message. Only talk gets a mood: a fact, a reminder or the weather is said as before."""
    import maya_dialogue
    careful = _CAREFUL.search(asked) or _CAREFUL.search(line) and line not in _joked or character.SAD.search(asked)
    if sad or careful:
        mood = ''                # her plain voice is kind enough, a sigh would sound annoyed
    elif line in _joked:
        mood = 'laughing'
    elif re.search(r'\b(?:ha){2,}h?\b|\blol\b|\blmao\b',asked,re.I):
        mood = 'laughing'
    else:
        mood = 'plain' if plain else maya_dialogue.feel(line,'')
    for old in [k for k,(at,*_) in _moods.items() if time.monotonic()-at>120]:
        _moods.pop(old,None)
    _moods[_flat(line)] = time.monotonic(),mood,asked[:200]
    return mood
def mood_of(line):
    return _moods.get(_flat(line),(0,'',''))[1]
def asked_of(line):
    return _moods.get(_flat(line),(0,'',''))[2]
OPINION = re.compile(r"^\W*(?:(?:so|maya|and|hey|ok(?:ay)?|now)[, ]+)*what(?:'s| is| are) (?:the |a )?(?:worst|funniest|weirdest|strangest|dumbest|silliest|saddest|scariest|cutest|coolest|(?:biggest|greatest|best|perfect) (?:tragedy|mistake|lie|crime|disaster|drama|problem|excuse|insult|secret|snack|smell|sound|feeling|word|joke|way to)|most (?:annoying|suspicious|boring|dramatic|useless|beautiful|overrated|underrated|embarrassing|ridiculous|evil|romantic))\b(?!.*\b(?:recorded|in history|in the world|country|city|movie|film|album|game|phone|gpu|pc|20\d\d)\b)",re.I)

async def joke(text):
    """The same for a viewer. Their words only say what it is about, and a name or a link in them is left out."""
    about = re.search(r"\babout ([a-z][a-z ]{2,30}?)[.!?]*$",text,re.I)
    about = about[1] if about and not stage.bad(about[1]) and not stage.wrong(about[1]) else ''
    if not about and (line := _from_the_list(text)):
        return line
    return character.english_only(await _joke(f'Tell me a joke about {about}.' if about else 'Tell me a joke.',True))

LIVE = 'You are live on stream now: Robin talks to you, and viewers listen and write in chat.'
BACK = re.compile(r"\b(?:he|him|his|she|her|they|them|it|that|this)(?:'s|'re|'d|'ll|s)?\b",re.I)
AGREES = re.compile(r"(?:(?:yeah|yes|yep|yup|true|same|right|exactly|agreed?|totally|for sure|i know|me too|so true|fair)\b[ ,.!]*)+(?:to me|here|enough|i guess|haha|lol)?[ .!]*",re.I)
_YES = re.compile(r'\b(?:yeah|yes|yep|yup|true|same|right|exactly|agreed?|totally|sure|know|well|okay|ok|no|nah|but|and|think|guess|because)\b',re.I)
_NAME = re.compile(r"(?<![.!?] )(?<!^)\b[A-Z][a-z]{2,}(?: [A-Z][a-z]{2,})?\b")
_NOBODY = {'robin','maya','english','american','christmas','monday','tuesday','wednesday','thursday','friday','saturday','sunday'}
def _open(before,word):
    """Nothing in front of the 'he' or 'it' says who that is. 'what would you ask him' is open, 'my boss says he' is not."""
    left = conversation.words_of(_YES.sub('',before))
    return not left or len(left)==1 and word[:2].lower() in ('he','hi','sh') and not re.search(r'\b(?:my|our|your|the|an?|some)\b',before,re.I)

_QUOTE = re.compile(r'["\u201c][^"\u201d]{1,120}["\u201d]')      # who is named inside of a quote is not who they speak about
SAID_IT = re.compile(r"\bwhy (?:did|do|are|were) (?:we|you)\b.{0,30}\b(?:br[io]ng|brought|mention|talk|say|speak)|\byou (?:did |just |have )?(?:mention|said|brought|talked|named)|\bwho (?:brought up|mentioned|said)\b",re.I)
def brought_up(text,rows):
    """Robin asks why she spoke of somebody. What was really said decides, not the brain, which likes to deny it."""
    if not SAID_IT.search(text):
        return ''
    for i in range(len(rows)-1,-1,-1):
        who,t = rows[i]
        for n in _NAME.findall(_QUOTE.sub(' ',t)) if who=='assistant' else ():
            last = n.split()[-1]
            if n.split()[0].lower() in _NOBODY or not re.search(r'\b'+re.escape(last)+r'\b',text,re.I):
                continue
            if any(w=='user' and re.search(r'\b'+re.escape(last)+r'\b',u,re.I) for w,u in rows[:i]):
                return ''
            return f'You brought up {n} yourself, not Robin. You said: {json.dumps(t[:200],ensure_ascii=False)} So it was your mix-up. Admit that in one short, funny sentence, then go back to what Robin was talking about. Never deny it, never say that Robin is confused, and claim nothing that Robin did not say. No question about {n}'
    return ''

def meant(text,history=()):
    """'he is a nice man' and a plain 'yeah' go on about whoever the two of them just spoke of. A small brain takes another name of the same story. '' when the message names somebody itself."""
    rows = [(r.get('role'),str(r.get('content') or '')) for r in list(history)[-6:]]
    said = next((t for who,t in reversed(rows) if who=='user' and t.strip()!=text.strip() and not AGREES.fullmatch(t.strip())),'')
    hers = next((t for who,t in reversed(rows) if who=='assistant'),'')
    word = BACK.search(text)            # in 'i made pizza and it was good' the message says itself what it means
    if not SAID_IT.search(text) and not (AGREES.fullmatch(text.strip()) or word and len(text.split())<=16 and _open(text[:word.start()],word[0])) or not said and not hers:
        return ''
    if own := brought_up(text,rows):
        return own
    known = [n for _,t in rows for n in _NAME.findall(_QUOTE.sub(' ',t)) if n.split()[0].lower() not in _NOBODY]
    if not BACK.search(text) and not AGREES.fullmatch(text.strip()) or _NAME.search(text) or any(re.search(r'\b'+re.escape(n)+r'\b',text,re.I) for n in known):
        return ''                       # a new name, or the same one again
    who = next((n for t in (said,hers) for n in reversed(known) if re.search(r'\b'+re.escape(n)+r'\b',t,re.I)),'')
    note = f'Robin just said: {json.dumps(said[:200],ensure_ascii=False)} You answered: {json.dumps(hers[:240],ensure_ascii=False)} The new message goes on about exactly that'
    return note+(f', so "he", "she", "it" or "they" means {who}. Speak about {who}' if who and BACK.search(text) else '')+'. Do not bring up another person or title instead.'

async def reply(text,history=(),notes=(),plan=None):
    """Her answer to something Robin said, or '' when the brain gave nothing. notes: what she must know for it.
    plan: only on a stream, what conversation.py knows for this answer."""
    now = time.time()
    alone = not plan and not stage.live()           # what was said in private is never looked up on a show
    recall = plan.recall if plan else recollect.asked('Robin',text,False) if alone else None
    grave = plan.sad if plan else alone and recollect.serious('Robin',False)
    if alone and not grave and engine.three() and character.SAD.search(text) and not _light(text):        # "my boss yelled at me", and then "i just stood there" got a joke
        recollect.noticed('Robin',False,text)
    if (recall or grave) and kind(text) not in ('quiet','last','roast'):
        return character.english_only(await _true(text,history,plan,recall,grave))
    if engine.three():
        import practice
        live = bool(plan)
        before = conversation.last_line() if live else next((r['content'] for r in reversed(list(history)) if r.get('role')=='assistant'),'')
        if truth.disputes(text,before) and not (plan and plan.answers and re.match(r'\W*(?:no|nope|nah)\b',text,re.I) and not truth.DISPUTE.search(text)):
            if line := await _checked(text,before,live):
                return character.english_only(line)
        if GLITCH.match(text) and not character.hard(text):
            _joked[:] = [character.deal('glitches',GLITCHES)]          # said as it stands, with a laugh
            SAID.append(_joked[0])
            return _joked[0]
        if recollect.JOKES.search(text) and WANTS_JOKE.search(text) or _joked and _joked[0]==before and MORE.match(text):
            if line := _from_the_list(text) or await _joke(text,live):
                return character.english_only(line)
        size = truth.wants(text)
        if size and persona.short(text) and size[0]!=size[1]:
            size = 1,2
        if size and not SAID_IT.search(text) and not (live and practice.now and truth.story_on()):
            if line := await _full(text,history,*size,live):
                return character.english_only(line)
    if plan and engine.three() and kind(text) not in ('quiet','last'):       # what the two of them make together goes on, also when it sounds like a wish
        from Brain import play,six
        if six.one() and (play.now.on() or play.now.wants(text,conversation.last_line())):
            import director
            if line := (await director.to_robin(text,plan))['line']:
                SAID.append(line)
                return character.english_only(line)
    wish = '?' not in text and bool(WISH.match(text) or WANTS.search(text)) and not QUIET.fullmatch(text.strip(' .?!'))
    if ban(text) or wish and len(text)<120:
        WISHES.append((now,text))
    no,old,what = banned(),list(SAID),kind(text)
    if plan:                                        # what she told viewers was heard by Robin too
        old += [r.text for r in conversation.lines if r.who=='Maya' and r.text not in old]
    if plan:
        asked = plan.answers
        notes = [*notes,*plan.notes]
    else:                                           # her last line was a question, so this is the answer
        asked = conversation.asks(history[-1]['content']) if engine.three() and history and history[-1].get('role')=='assistant' and what not in ('question','quiet','last') else ''
        if asked:
            notes = [*notes,f'You asked: {json.dumps(asked,ensure_ascii=False)} This message is the answer. React to exactly that answer.']
    if asked and what=='no':
        what = 'talk'                               # "no" to a question is an answer, not a refusal
    if what in ('quiet','no','last'):               # no brain needed, and it comes at once
        SAID.append(_spare(what,old,no))
        return character.english_only(SAID[-1])
    if engine.three() and (own := truth.herself(text)):
        notes = [*notes,own]
    if engine.three() and recollect.JOKES.search(text) and what=='wish':
        notes = [*notes,'Robin wants to laugh now, so say one really funny thing at once, in two to four short sentences: a small scene from ordinary life with a detail that one can see, and at the end something that nobody expects. Never say that you can not or do not want to, and do not go back to anything sad.']
    back = meant(text,history) if engine.three() and not plan and (what in ('question','talk') or SAID_IT.search(text)) and not conversation.CHANGE.search(text) else ''
    if back:
        notes = [*notes,back]
    if engine.three() and not plan and what in ('question','talk') and not conversation.CHANGE.search(text) and len(conversation.words_of(text))<2:
        told = [] if back else [r['content'][:160] for r in list(history)[-6:] if r.get('role')=='user']
        if told:
            notes = [*notes,'You two are talking about this, in the words of Robin: '+' / '.join(json.dumps(t,ensure_ascii=False) for t in told[-2:])+' The message goes on about exactly that.']
    if engine.three() and (left := STOPS.match(text)):
        gone = left['w'].strip()
        what,then = 'talk','Robin is tired of this subject: '+gone+'. Not a word about it, and not one remark that you drop it. Begin at once with something completely different: '+_next()
        if plan:
            plan.how = then
        else:
            notes = [*notes,then]
    kept = [w for at,w in WISHES if now-at<LONG and w!=text and not ban(w) and not re.search(r'\bagain\b',w,re.I) and not SONGS.search(w) and kind(w)=='wish']
    tries = TRIES
    if plan and engine.three() and what not in ('wish','roast','fault'):          # on a show Robin talks with the same Maya as the viewers
        import director
        if conversation.CHANGE.search(text) and len(conversation.words_of(conversation.CHANGE.sub(' ',text)))<2:
            plan.how = 'Robin wants another subject. Not a word about the old one. Begin right away with this: '+random.choice([s for s in character.IDLE if 'vote' not in s and not re.match('Ask|Offer',s)])
        line = (await director.to_robin(text,plan))['line']
        import ranking
        if line and not uses(line,no) and not CLAIM.search(line) and (not ranking.asked(text) or ranking.good(line,text)):
            SAID.append(line)
            return character.english_only(line)
        tries = 1                                   # she thought long enough already
    told = []
    talk,looked = alone and engine.three() and talks(what),''
    if talk and what!='sad':
        import lookup
        if looked := await lookup.home(text,[r['content'] for r in list(history)[-6:]]):
            notes = [*notes,looked]
    import hearing
    rows = [dict(role='system',content=TALK if talk else WHO.replace(ALONE,LIVE) if plan else WHO)]
    for said,means,idea,line in () if talk else SOUND:
        rows += [dict(role='user',content=said),dict(role='assistant',content=json.dumps(dict(about=means,idea=idea,line=line)))]
    # A tease or a wish belongs to the last answer. With more in front of it she went on about the subject from before
    if talk:                     # what Robin said carries the talk. Her own weak lines are left out, so that they do not breed more
        told = [r['content'][:300] for r in list(history)[-10:] if r.get('role')=='user' and r['content']!=text]
        for said,line in _pairs(list(history),no)[-4:]:
            weak = IMAGE.search(line) or ABOUT_YOU.search(line) or len(line.split())<3
            if rows[-1]['role']=='user':
                rows[-1]['content'] += '\n'+said
            else:
                rows.append(dict(role='user',content=said))
            if not weak:
                rows.append(dict(role='assistant',content=json.dumps(dict(line=line),ensure_ascii=False)))
        if rows[-1]['role']=='user':            # her last answer was one of the weak ones
            rows.append(dict(role='assistant',content='{"line":"Go on."}'))
    for said,line in () if talk else _pairs(list(history),no)[-(1 if what in ('sad','roast','wish','tease','last','no') else 3):]:
        rows += [dict(role='user',content=said),dict(role='assistant',content=json.dumps(dict(line=line),ensure_ascii=False))]
    head = 1 if talk else len(SOUND)*2+1
    notes = list(notes)
    from Brain import personality
    if what!='sad' and (extra := personality.note()):
        notes.append(extra)
    if kept and not ROAST.search(text):
        notes.append('A few minutes ago Robin asked: '+' / '.join(kept)+'. Keep to it, without a word about it.')
    kept_short = alone and engine.three() and what!='sad' and persona.short(text)
    import ranking
    if ranking.asked(text):
        kept_short = False
        notes.append(ranking.note(text))
    if kept_short:
        notes.append(persona.hint('short'))
    best,why = None,''
    for attempt in range(tries):
        how = turn(text) if talk else way(text) if what!='talk' or kind(text)=='talk' else 'Answer what Robin wrote, and nothing else.'
        while plan and (not plan.free and how.endswith(TWISTS['ask']) or how.endswith(TWISTS['machine'])):
            how = way(text)
        if plan and conversation.CHANGE.search(text) and len(conversation.words_of(conversation.CHANGE.sub(' ',text)))<2:
            how = 'Robin wants another subject. Not a word about the old one. Begin right away with this: '+random.choice([s for s in character.IDLE if 'vote' not in s and not re.match('Ask|Offer',s)])
        elif plan and plan.how and what!='sad':          # what belongs to something that was said, and hard moments
            how = plan.how
        if talk:
            notes = [n for n in notes if _useful(str(n),text)]
        ask = [*(n for n in notes if not (attempt and plan and n.startswith('Said on the stream'))),*(['Your first idea was no good'+(f': {why}. S' if why else ', so s')+'ay something completely different.'] if attempt else []),*([hearing.note()] if hearing.note() else []),how]       # what she reads there she says again
        raw = await stage.ask([*(rows if attempt<2 else rows[:head]),dict(role='user',content=text[:600]+character.aside_note(*ask))],TALK_FORM if talk else FORM,(.6 if what=="sad" else .8)+.1*attempt,360 if talk else 240,go_on=stage.ASKED)
        cut = False
        try:
            line = str(json.loads(raw).get('line') or '')
            if alone and what=='talk' and not _light(text) and SADLY.search(str(json.loads(raw).get('said' if talk else 'about') or '')):        # the brain heard it, although no rule knew the words
                recollect.noticed('Robin',False,text)
                if recollect.serious('Robin',False):
                    return character.english_only(await _true(text,history,plan,None,True))
        except (ValueError,AttributeError):
            found = re.search(r'"line"\s*:\s*"((?:[^"\\]|\\.)*)',raw or '')
            line,cut = found[1] if found else '',True
        if ranking.asked(text):
            old_room = stage._room
            stage._room = lambda: (8,900)
            try:
                line = _clean(line,cut)
            finally:
                stage._room = old_room
        else:
            line = _clean(line,cut)
        if not line:
            continue
        line,wrong = plan.fix(line) if plan else (line,conversation.reopens(line,text,[r['content'] for r in list(history)[-6:]]) if engine.three() else '')
        bad,why = character.echo(line,text,' '.join(notes)+(' '+plan.known if plan else ''),old,SOUND,plan.topic if plan else ' '.join([asked or '',*told]) if talk else asked,bool(talk or plan and plan.warm),bool(plan and plan.how))
        if talk:                                 # qwen3 writes as small as Robin does
            line = re.sub(r'(?<=[.!?] )[a-z]',lambda m:m[0].upper(),re.sub(r"\bi(?=\b(?!\.))",'I',line))
        if talk and why.startswith('you said he or she') and (looked or _light(text) or recollect._STORY.search(' '.join([text,*told[-2:],line]))):          # Harry is a he
            bad,why = 0,''
        if talk and bad<.8:                      # a friend may begin two sentences the same way
            bad,why = 0,''
        if ranking.asked(text) and line and not ranking.good(line,text):
            bad,why = max(bad,.95),'that was no real ranking. Give every place, and a reason for each place'
        why = (wrong or why) if engine.three() else ''
        if wrong or recollect.claims(line,'Robin',bool(plan),text+' '+' '.join(notes)):
            bad = max(bad,.96)
        if uses(line,no):
            bad = max(bad,.95)
        if stage.live() and stage.wrong(line):
            bad = max(bad,.96)
        if CLOCK.search(line) and not CLOCK.search(text):
            bad = max(bad,.9)
        if CLAIM.search(line):
            bad = max(bad,.7)
        if plan and not plan.recall and not plan.how and (stuck := character.clings(line,text+' '+plan.topic)):       # the sock, in every second answer
            bad,why = max(bad,.75),f'you talked about "{stuck}" far too often tonight. Leave it out completely, and take something else'
        if truth.invented(line,' '.join(map(str,notes)),text):
            bad,why = max(bad,.97),'you claim that you did or saw something, and you did not. Say what you think, or what you would like to do'
        if truth.geared(line,text,old):
            bad,why = max(bad,.55),'again something with a computer, although nobody spoke of one. Take something from ordinary life'
        if what=='wish' and NOT_DONE.search(line):
            bad = max(bad,.6)
        if ASSISTANT.search(line) and not MACHINE.search(text):
            bad,why = max(bad,.8),'you talk like an assistant. You do have opinions and favourites, so name one'
        if looked and not lookup.FAVOURITE.search(text) and (name := lookup.strange(line,looked,[text,*(r['content'] for r in list(history)[-6:])])):
            bad,why = max(bad,.62),f'{name} does not stand in what you looked up. Take only what stands there, or say that you are not sure'
        if talk and (off := ABOUT_YOU.search(line)) and off[0].lower() not in ' '.join([text,*told]).lower():
            bad,why = max(bad,.5),'you claim things about Robin that nobody told you. Talk about the subject'
        elif talk and what in ('talk','question') and len(text.split())>3 and not DROP.search(text) and not NO_ADVICE.search(text) and len(re.sub(r'[^.!?]*\?','',line).split())<3:
            bad,why = max(bad,.45),'it says too little. Say what you know about it and what you think, with the reason'
        elif talk and TELLS_YOU.match(line) and what in ('talk','question') and len(text.split())>3:
            bad,why = max(bad,.42),'you tell Robin something about Robin. Say something about the subject or about yourself'
        elif talk and IMAGE.search(line):
            bad,why = max(bad,.4),'you made a comparison and said nothing with it. Say plainly what you think of it, and why'
        if what!='sad' and not (talk and what=='friendly') and not (plan and plan.warm) and character.soft(line,private=True) and not how.endswith('no joke.'):
            bad = max(bad,.5)
        if kept_short and len(line.split())>18:
            line = persona.cut(line,'short')
            bad,why = (max(bad,.32),'Robin wants short answers. One sentence, at most 14 words') if len(line.split())>20 else (bad,why)
        if plan and len(line.split())>60:           # 97 words about an avocado slicer, while the chat waits
            line = persona.cut(line,'thought')
        if len(line.split())>(80 if talk else 70 if what in ('question','sad') or len(text.split())>14 else 45 if what=='talk' or recollect.JOKES.search(text) else 26):
            bad = max(bad,.3)
        if talk and len(text.split())<=8 and len(line.split())>36:
            bad,why = max(bad,.4),'a small remark gets one to four short sentences, not a speech'
        if TRACE is not None:
            TRACE.append((text,line,round(bad,2),why))
        if best is None or bad<best[0]:
            best = bad,line
        if bad<.3:
            break
    if not best:
        return ''
    if talk:
        _asked.append(best[1].rstrip().endswith('?'))
    if best[0]>=.6 and (m := re.match(r'You brought up (.+?) yourself',back)):       # better the plain truth than a shrug
        best = 0,f'That was my mix-up. I brought up {m[1]}, not you.'
    if talk and best[0]>=.65 and what in ('talk','question','friendly'):
        best = 0,next((s for s in HOME_SPARE if s not in list(SAID)[-6:]),HOME_SPARE[0]) if what!='question' else _spare(what,old,no)
    if best[0]>=.6 and what!='roast':
        best = 0,_spare('wish' if plan and conversation.DO.match(text) else 'same' if what=='fault' and SAME.search(text) else 'sad' if plan and plan.sad else what,old,no)
    SAID.append(best[1])
    return character.english_only(best[1])
