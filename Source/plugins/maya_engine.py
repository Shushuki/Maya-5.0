"""Two Mayas. "Switch to Maya 3", "switch to Maya Classic", "which Maya are you?". The choice itself is in python/engine.py."""
import json
import random
import re
from pathlib import Path
import activity
import agent
import armory
import conversation
import emergency
import engine
import phrases
import stage
import team
from registry import choice,jarvis_tool,schema

def _pick_prediction():
    """A ready prediction about the show, when Robin starts one without a question."""
    try:
        rows = json.loads((Path(__file__).resolve().parent.parent/'python'/'predictions.json').read_text(encoding='utf-8')).get('predictions') or []
        text = str(random.choice(rows).get('prediction') or '').strip()
    except Exception:
        return ''
    if not text:
        return ''
    text = text.rstrip('. ')
    return (text if text.endswith('?') else text+'?')[:140]

@jarvis_tool('switch_maya','Switch between Maya Classic and Maya 3, or tell which one is on.',schema(which=choice('classic','three','ask')),'low')
def switch_maya(which='ask'):
    return engine.tell() if which=='ask' else engine.use(which=='three')

class Shown(str):
    """Only for the page: agent.py does not speak it."""
    aloud = True

PLAY = re.compile(r"(?:start|hold|open|begin|do|play|let'?s (?:have|do|play|start)) (?:a |an |the |another |one |some )?(?:(?P<vote>(?:quick |silly )?vote)|(?P<court>(?:silly )?court(?: of maya)?)|(?P<convince>convince (?:me|you)(?: round| game)?)|(?P<story>story)|(?P<trivia>trivia(?: round| game| question)?))(?: with (?:the )?chat)|(?:(?:ask|do|start|play|read) )?(?:chat )?(?:the |a |our |today'?s )?(?P<question>question of the day)(?: (?:to|with) (?:the )?chat)?",re.I)
OWN = re.compile(r"(?:the|our|my|today'?s|tonight'?s) question of the day is[:,]? (?P<q>\S.{5,120})",re.I)
OVER = re.compile(r"(?:stop|end|cancel|skip|finish) (?:the |this )(?:round|activity|vote|court|story)(?: with (?:the )?chat)?",re.I)
@jarvis_tool('chat_round','A round that Maya 3 plays with chat on a stream: a vote, a silly court, "convince me", a story, trivia, the question of the day or a prediction. stop ends the one that runs.',schema(kind=choice('vote','court','convince','story','trivia','question','prediction','stop'),question=dict(type='string',maxLength=140)),'low')
def chat_round(kind='vote',question=''):
    rounds = conversation.rounds
    if not rounds:
        return 'That works during a show with Maya 3.'
    if kind=='stop':
        if not rounds.running():
            return 'There is no round right now.'
        rounds.stop()
        return 'The round is over.'
    if rounds.running():
        return 'One round at a time. The one that runs has to end first.'
    if kind=='prediction' and not question:
        question = _pick_prediction()
        if not question:
            return 'Tell me what chat should predict, for example: start a prediction, will I win this race.'
    if kind=='prediction' and rounds.guessed:
        return 'One prediction still waits for its end. Say "the prediction is yes", "the prediction is no" or "cancel the prediction".'
    if kind in ('question','prediction','vote') and question:
        if stage.bad(question):
            return 'I do not ask that on a stream.'
        dict(question=rounds.ask,vote=rounds.choose,prediction=rounds.predict)[kind](question)
        return 'I ask chat that in a moment.'
    return 'I start it in a moment.' if rounds.want(kind) else 'I do not know that one.'

@jarvis_tool('settle_prediction','How the prediction of chat ended. Only Robin knows it: yes, no, or cancel.',schema(['end'],end=choice('yes','no','cancel')),'low')
def settle_prediction(end):
    rounds = conversation.rounds
    if not rounds or not rounds.guessed:
        return 'There is no prediction that waits for its end.'
    if end=='cancel':
        rounds.guessed = None
        return 'The prediction is cancelled.'
    return rounds.settle(end=='yes')
PREDICT = re.compile(r"(?:start|open|do|make) (?:a |the )?prediction[:,]? (?:that |about whether |whether |if )?(?P<q>\S.{5,120})|let (?:the )?chat predict[:,]? (?:whether |if )?(?P<r>\S.{5,120})",re.I)
# "let chat vote: soup or salad for tomorrow". Two answers, or it is no vote
VOTE = re.compile(r"(?:let (?:the )?chat (?:vote|decide|choose|pick)|(?:ask|tell) (?:the )?chat to (?:vote|decide)|(?:start|do|make|open|have) a vote)[:,]? (?:(?:on|about|between|for|whether|if) )?(?P<q>\S.{0,60}? or \S.{0,60})",re.I)
ENDED = re.compile(r"(?:the |our |chat'?s )?(?:answer to the |result of the )?prediction (?:is|was|came|ended) (?:(?P<yes>yes|true|right|with yes)|(?P<no>no|false|wrong|with no))|(?P<cancel>cancel|forget|drop) the prediction",re.I)

LOOK = re.compile(r"(?P<off>stop|don'?t|no more|never)?(?P<on>start|you (?:may|can))? ?(?:look|looking) (?:things|stuff|something|anything|facts) up(?: (?:by yourself|on (?:the )?(?:stream|web|internet)|again|any ?more|yourself|please|now))*",re.I)
@jarvis_tool('maya_looks_up','May Maya 3 look something up on the web by herself during a stream?',schema(on=choice('yes','no')),'low')
def maya_looks_up(on='yes'):
    activity.save('maya_looks_up',on!='no')
    return 'From now on I look things up during a stream when I want to know something.' if on!='no' else 'Good. I look nothing up by myself any more.'

@jarvis_tool('emergency_stop','Silence Maya at once, end her show without a goodbye and clear her texts from the screen. The stream in OBS goes on.',schema(),'low')
async def emergency_stop():
    return Shown(await emergency.stop())

def asked(s):
    """"whether I win this race" becomes "Will Robin win this race?", so that chat understands it."""
    s = s.strip(' .!?')
    s = re.sub(r'^i (?:will |am going to |can )?','will Robin ',s,flags=re.I)
    s = re.sub(r'^(will|can|do|am|did) i\b',lambda m:{'am':'is','do':'does'}.get(m[1].lower(),m[1])+' Robin',s,flags=re.I)
    s = re.sub(r'\bmy\b',"Robin's",s,flags=re.I); s = re.sub(r'\bi\b|\bme\b','Robin',s,flags=re.I)
    return s[0].upper()+s[1:]+'?'

def parse(text):
    """(tool, arguments), else None."""
    if emergency.asked(str(text)):
        return 'emergency_stop',{}
    said = re.sub(r'^(?:(?:hey |ok(?:ay)? )?maya[,.!]? )','',str(text).strip(),flags=re.I)
    for s in (said,phrases.tidy(text)):
        if found := engine.parse(s):
            return 'switch_maya',dict(which=found)
        if m := PLAY.fullmatch(s.strip(' .!?')):
            return 'chat_round',dict(kind=m.lastgroup)
        if m := ENDED.fullmatch(s.strip(' .!?')):
            return 'settle_prediction',dict(end=m.lastgroup)
        if m := PREDICT.fullmatch(s.strip(' .!?')):
            return 'chat_round',dict(kind='prediction',question=asked(m['q'] or m['r']))
        if re.fullmatch(r'(?:start|open|do|make) (?:a |the )?prediction',s.strip(' .!?'),re.I):
            return 'chat_round',dict(kind='prediction',question='')
        if m := VOTE.fullmatch(s.strip(' .!?')):
            return 'chat_round',dict(kind='vote',question=asked('x '+m['q'])[2:-1])
        if m := OWN.fullmatch(s.strip()):
            return 'chat_round',dict(kind='question',question=m['q'].strip(' .!?').capitalize()+'?')
        if OVER.fullmatch(s.strip(' .!?')) and conversation.rounds:
            return 'chat_round',dict(kind='stop')
        if (m := LOOK.fullmatch(s.strip(' .!?'))) and bool(m['off'])!=bool(m['on']):
            return 'maya_looks_up',dict(on='no' if m['off'] else 'yes')
    return None

armory.INSIDE |= {'switch_maya','maya_looks_up','chat_round','settle_prediction','emergency_stop'}         # a part of Maya herself, so no card in the Tool armory
team.HIDDEN += ('switch_maya','maya_looks_up','chat_round','settle_prediction','emergency_stop')          # only the user's own sentence, never a model
_direct = agent.direct
def direct(text):
    return (parse(text) if len(text)<200 else None) or _direct(text)
agent.direct = direct
