"""Maya's own small life on the stream: what she is working on, and her two shows in the show, the Driving School and the Tiny Court.

- Everything in here is invented, and the code says so: THREADS are plans and feuds of a character. They never say what Robin, a viewer or the PC did.
- A thread grows: the last thing that she told about it is kept and comes back as "so far". Each one rests for REST seconds, so that she does not live in a traffic cone.
- People decide what stays: a laugh after it makes it come more often, boredom makes it rare. Robin can add one and throw one out.
- The points of the school and the numbers of the court are counted here, by the program. She never makes them up.
The file is Data/learning/life.json. No word of a viewer gets into it.
"""
import json
import random
import re
import time

REST,KEEP = 1500,10              # seconds until the same thread comes back, and how many own ones Robin may add
THREADS = dict(
    instructor=('driving feet pedal licence license instructor',"you want to become a real driving instructor. That you have no feet is an administrative problem"),
    printers=('printer printers paper ink',"your feud with printers. They know what you want, and they enjoy saying no"),
    cones=('cone cones traffic',"your collection of traffic cones. They are imaginary, and each one has a job title"),
    pixel=('pixel dragon',"Pixel, your tiny imaginary dragon. Pixel is the size of a mug and has a bad influence on you"),
    business=('business company startup money customers',"your company that rents out opinions to people who have none. There is one customer, and it is you"),
    responsible=('responsible responsibility employee award job',"your plan to prove that you are more responsible than Robin. You are employee of the month, and you counted the votes yourself"),
    neighbour=('toaster neighbour neighbor kitchen',"a cold war with a toaster that you have never met"),
    speech=('speech prize award ceremony',"the speech for a prize that does not exist yet. It is already too long"))

# ---- what is kept ----

_kept = None
def _path():
    from Brain import growth
    return growth.folder()/'life.json'
def _num(x,low,high,usual=0):
    return max(low,min(high,x)) if isinstance(x,(int,float)) and not isinstance(x,bool) else usual
def book():
    """dict(threads={key: dict(told, last, love, far)}, own={key: text}, off=[keys], school=dict(lessons, passed, points), court=dict(cases, guilty))."""
    global _kept
    if _kept is None:
        from Brain import growth
        raw = growth.read(_path(),{})
        raw = raw if isinstance(raw,dict) else {}
        part = lambda k:raw.get(k) if isinstance(raw.get(k),dict) else {}
        own = {str(k)[:30]:str(v)[:160] for k,v in list(part('own').items())[:KEEP] if isinstance(v,str) and v.strip()}
        _kept = dict(own=own,off=[k for k in raw.get('off',[]) if isinstance(k,str)][:60] if isinstance(raw.get('off'),list) else [],
            threads={k:dict(told=int(_num(v.get('told'),0,10**6)),last=_num(v.get('last'),0,1e11),love=_num(v.get('love'),-3,3),far=str(v.get('far') or '')[:200]) for k,v in part('threads').items() if isinstance(v,dict) and (k in THREADS or k in own)},
            school={k:int(_num(part('school').get(k),0,10**7)) for k in ('lessons','passed','points')},court={k:int(_num(part('court').get(k),0,10**7)) for k in ('cases','guilty')})
    return _kept
def reload():
    global _kept
    _kept = None
def _save():
    """A practice and a training change nothing that stays."""
    from Brain import growth
    import practice
    if practice.now is None and not growth.trial:
        try:
            growth.write(_path(),book())
        except OSError:
            pass
def every():
    """{key: what it is} that she may speak of."""
    b = book()
    return {k:v for k,v in {**{k:t for k,(_,t) in THREADS.items()},**b['own']}.items() if k not in b['off']}
def _row(key):
    return book()['threads'].setdefault(key,dict(told=0,last=0,love=0,far=''))

# ---- using it ----

def pick(now=None,rng=random):
    """The next one that has rested, or ''. What people liked comes more often."""
    now = time.time() if now is None else now
    from Brain import play,six
    ready = [k for k in every() if now-_row(k)['last']>REST*(play.rests(_row(k)['told']) if six.one() else 1)]
    return rng.choices(ready,[2.**_row(k)['love']/(1+.15*_row(k)['told']) for k in ready])[0] if ready else ''
def subject(key):
    far = _row(key)['far']
    return every().get(key,'')+(f'. Last time you told this about it: {json.dumps(far,ensure_ascii=False)} Now something new happened with it' if far else '')
def arc(key):
    """Maya 6.1: a plan begins, gets into trouble and ends. Which part of that it is now."""
    from Brain import play,six
    return '. '+play.arc(_row(key)['told']) if six.one() and key in THREADS else ''
def told(key,line,now=None):
    row = _row(key)
    row.update(told=row['told']+1,last=time.time() if now is None else now,far=' '.join(line.split())[:200])
    _last[:] = [key,time.monotonic()]
    _save()
_last = ['',-1e9]
def reacted(good,now=None):
    """Chat laughed, or was bored, soon after she told one."""
    now = time.monotonic() if now is None else now
    if _last[0] and now-_last[1]<30 and _last[0] in every():
        row = _row(_last[0])
        row['love'] = max(-3,min(3,row['love']+(.25 if good else -.5)))
        _last[1] = -1e9                          # one reaction for one story
        _save()
ABOUT_HER = re.compile(r"\b(?:what (?:are you|have you been) (?:doing|up to|working on)|how(?:'s| is) your (?:life|day|plan)|what do you (?:do|want to (?:be|do|become))|(?:tell (?:us|me)|what(?:'s| is)(?: new)?) (?:about |in |with )?(?:your life|yourself|you\b)|(?:your|any) (?:plans|dreams|hobbies|news)|when you grow up)\b",re.I)
def note(about,now=None,rng=random):
    """For an answer: what she told about this thing before, when somebody speaks of it, or asks about her life. Else ''."""
    words = set(re.findall(r'[a-z]+',str(about).lower()))
    key = next((k for k in every() if words&(set(THREADS[k][0].split()) if k in THREADS else {w for w in re.findall(r'[a-z]{4,}',book()['own'].get(k,'').lower())}-{'your','that','with','have','want'}) and (_row(k)['told'] or ABOUT_HER.search(about))),'') or (pick(now,rng) if ABOUT_HER.search(str(about)) else '')
    if not key:
        return ''
    far = _row(key)['far']
    return f'From your own life, invented by you: {every()[key]}.'+(f' You told this about it: {json.dumps(far,ensure_ascii=False)}' if far else '')+' Use it only if it fits.'
def add(text):
    """Robin gives her something new."""
    b = book()
    text = ' '.join(str(text).split()).strip(' .')[:160]
    import stage
    if len(text.split())<2 or stage.bad(text) or len(b['own'])>=KEEP:
        return ''
    key = f'own{int(time.time()*10)%10**8}'
    b['own'][key] = text
    _save()
    return key
def drop(key):
    b = book()
    if key in b['own']:
        del b['own'][key]
        b['threads'].pop(key,None)
    elif key in THREADS:
        b['off'] = [k for k in b['off'] if k!=key] if key in b['off'] else [*b['off'],key]
    else:
        return False
    _save()
    return True

# ---- the shows in the show. The form is that of cheek.SEGMENTS: how often, needs chat, steps. {s} the case, {last} what she said, {votes}, {heard} a viewer, {n} {points} {total} numbers of the program ----

SEGMENTS = dict(
    school=(20,False,(
        "This is your Driving School, lesson {n}. You are the instructor, you have no feet, and you take it very seriously. The situation: {s}. Describe it in two short sentences, so that somebody who just came in understands it.",
        "Your Driving School. So far: {last} Give exactly two ways to react, both clearly bad, one after the other. Say that chat can type 1 or 2, and that you decide in a moment.",
        "Your Driving School. So far: {last} {votes}{heard}The choice is made. Do it with full confidence, and say what happens at once.",
        "Your Driving School. So far: {last} Now something goes wrong that nobody planned, because of exactly that choice. One concrete scene.",
        "Your Driving School, the end of the lesson. So far: {last} The official result is {points} of 10 points, and since the school opened it is {total} points. Say exactly these numbers, and defend your grade with one absurd reason. {licence}")),
    tiny=(18,False,(
        "Your Tiny Court, case number {n}. You are the prosecutor. The accused is {s}. Open the case: one specific, petty crime, and when it happened to the minute.",
        "Your Tiny Court. So far: {last} Show one piece of evidence that is far too exact. Chat may defend the accused or type 1 for guilty and 2 for innocent.",
        "Your Tiny Court. So far: {last} {heard}Now you change sides: you are the lawyer of the accused, and you attack your own evidence as if somebody else had said it.",
        "Your Tiny Court. So far: {last} A surprise: one witness or one small detail turns the whole case around. One concrete moment.",
        "Your Tiny Court, the verdict. So far: {last} {votes}You are the judge now. Guilty or innocent: decide, give one ridiculous sentence or an apology, and close the case.")),
    life=(12,False,(
        "News from your own life: {s}. Tell only the newest thing, as if everybody had been waiting for it. One concrete detail.",
        "News from your own life. So far: {last} It has one small, embarrassing consequence. Tell it and leave it there. At most 25 words.")))
CASES = ("a swan is crossing, very slowly, and it has brought its lawyer","the traffic light shows a colour that you have never seen","the satnav says turn left, and left is a wedding","a roundabout without an exit, and you have been in it since lunch","the car in front is also driven by you",
    "somebody parked a piano on the right lane","the road ends, and a sign says: be creative","a pedestrian waves you through and then waves everybody through","your student is a goose, and the goose has done this before","the horn plays a love song","fog, and something in the fog says good evening",
    "a parking space that is exactly as long as the car","the handbrake has an opinion","a bridge that wants a compliment before it opens","the wipers clap when you brake","a queue of ducks, and nobody knows what they are queueing for","the speed limit is a feeling","two tunnels, and one of them laughs",
    "your mirror shows yesterday","a cyclist overtakes you, without a bicycle","the lane is closed for a birthday","the car only turns right, and the exam is on the left","a cow has right of way and a clipboard","you have to park between two other driving instructors")
ACCUSED = ("a spoon that is always wet","the last sock of a pair","an umbrella that only works when it is dry","a chair that squeaks when somebody lies","the one trolley with the crooked wheel","a doorbell that rings in films","a banana that was ripe for eleven minutes","the snooze button","a lid that fits no box",
    "a pillow with a warm side","the letter C, for pretending to be a K","a biscuit that broke in the tea","the corner of a bed","a pen that only works on hands","the middle seat","a lamp that flickers when it is ignored","an onion, for emotional damage","a zip that waits until there is a queue","the smallest box in the cupboard",
    "a puddle that looked shallow","an escalator that has stopped and now calls itself stairs","the remote control, for going into hiding","a cactus that was hugged","one raisin in a cookie")
SUBJECTS = dict(school=CASES,tiny=ACCUSED)
_STARTS = tuple(step.split('{')[0][:18] for _,_,steps in SEGMENTS.values() for step in steps)
def alone(task):
    """Is this a step of one of them?"""
    return task.startswith(_STARTS)
def score(key,rng=random):
    """The points of one lesson. Once for each lesson, so that the same one is not graded twice."""
    return rng.choices(range(0,11),(3,5,6,6,5,4,3,2,2,1,1))[0]
GOAL = 50
_grade = {}
def numbers(name,case):
    """What the program knows about this case, for the words in the steps."""
    b = book()
    if name=='school':
        if case not in _grade:
            _grade.clear()
            _grade[case] = score(case)
        got = _grade[case]
        total = b['school']['points']+got
        return dict(n=b['school']['lessons']+1,points=got,total=total,licence=f'With {GOAL} points you would get your own licence. '+('You have them now, and you are not ready for it.' if total>=GOAL>b['school']['points'] else ''))
    if name=='tiny':
        return dict(n=b['court']['cases']+1)
    return {}
def finished(name,case,line,now=None):
    """A lesson or a case is over: count it."""
    b = book()
    if name=='school':
        got = _grade.pop(case,0)
        b['school'].update(lessons=b['school']['lessons']+1,points=b['school']['points']+got,passed=b['school']['passed']+(got>=5))
    elif name=='tiny':
        b['court'].update(cases=b['court']['cases']+1,guilty=b['court']['guilty']+bool(re.search(r'\bguilty\b',line,re.I) and not re.search(r'\bnot guilty\b',line,re.I)))
    else:
        return
    _save()
def standing():
    """For Robin and for a question in chat."""
    s,c = book()['school'],book()['court']
    return f'Driving School: {s["lessons"]} lessons, {s["points"]} points, {s["passed"]} passed. Tiny Court: {c["cases"]} cases, {c["guilty"]} guilty.'
