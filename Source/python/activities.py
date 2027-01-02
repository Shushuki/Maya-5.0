"""Rounds that Maya 3 plays with chat, one at a time: a vote, the silly court, "convince me", a story that chat steers, trivia, the question of the day, and a prediction.

A supplier like show_plan.py: no loop and no voice. director.step asks due() and gets the next step as an Item, when its time has come.
- A step waits for chat: some seconds, or until something happened, like the right answer. In the meantime she talks on with everybody.
- A gift, a raid or somebody with a hard time pauses the round. Afterwards she comes back to it with a few words, or it ends when it took too long.
- Votes, arguments, winners and points are taken from what viewers really wrote. A result line with another number or without the winner is refused,
  and the program has a plain one ready. Between two rounds there is a break, and the same kind comes back much later.
"""
import datetime
import json
import random
import re
import time
from collections import Counter
from dataclasses import dataclass,field
import practice
import stage

BREAK,SAME,LONGEST = (240,480),900,420       # seconds between two rounds, until the same kind again, and the longest one
PEOPLE,NEAR = 2,180              # so many different people wrote within so many seconds, or there is nobody to play with
AWAY = 75                        # so long after her last step she says what it was about

@dataclass
class Step:
    task: str                    # {s} subject, {last} what she said in the step before, {found} what chat did
    wait: tuple = (0,0)          # seconds after the step before: at the earliest, and at the latest
@dataclass
class Item:
    kind: str = 'talk'
    task: str = ''
    about: str = ''
    segment: str = ''
    said: object = field(default=lambda line='',now=0.:None,repr=False)
    check: object = None         # may this line stand for the step?
    plain: str = ''              # what the program says when no line of hers is right

VOTE = 'Tell them to type 1 for the first or 2 for the second.'
ROUNDS = dict(
    vote=(Step("Let chat decide this: {s}. Say in half a sentence why it matters to you, and give the two answers. "+VOTE),
        Step("The vote about {s} is over. {found}Tell chat the result with exactly these numbers, and say what you make of the losing side.",(30,45))),
    court=(Step("The court of Maya is open, and chat is the jury. The accused: {s}. Read out one silly charge, and say exactly what it did."),
        Step("The court goes on. You said: {last} Name one piece of evidence that is far too exact. Then tell chat to type 1 for guilty or 2 for not guilty.",(10,18)),
        Step("The court ends. The accused was {s}. {found}Give the verdict that chat voted for, with exactly these numbers, and one silly punishment or an apology.",(30,45))),
    convince=(Step("Challenge chat to convince you of the opposite. Your opinion, and it is firm: {s}. Give one reason, and ask for their best argument."),
        Step("You challenged chat about this: {s}. {found}Say whose argument came closest and what is good about it, and whether you change your mind. You may really change it.",(45,75))),
    story=(Step("Tell the beginning of a small story about this: {s}. It happened to you in the PC. Stop where you have to decide, and give chat two ways to go on. "+VOTE),
        Step("Your story about {s}. So far you told: {last} {found}Go on exactly the way that chat chose, and stop where something goes wrong.",(28,45)),
        Step("Your story about {s}. So far: {last} Tell how it ended. Do not thank chat, and do not say what they chose.",(12,20))),
    trivia=(Step("Ask chat this trivia question, word for word, and tell them to write the answer: {s} Do not tell the answer and give no hint."),
        Step("The trivia question was: {s} {found}Tell chat, with the answer, and say what you think of their speed.",(4,50))),
    question=(Step("Ask chat the question of the day, word for word: {s} Say that it is the question of the day, give your own answer in half a sentence, and tell them to write theirs."),
        Step("The question of the day was: {s} {found}Pick the answer you like best, name who wrote it, and say why. Then say whether you still stand by yours.",(60,110))),
    prediction=(Step("Robin wants chat to predict this: {s} Ask them that. Tell them to type 1 for yes or 2 for no, and say what you expect. It is only for fun, nobody can win or lose anything."),
        Step("The prediction is closed. The question was: {s} {found}Tell chat these exact numbers, and that Robin will say how it ends. You do not know how it ends.",(45,75))))
OFTEN = dict(vote=3,court=3,convince=3,story=2,trivia=2,question=2,prediction=1)
# One for each day, the same all day, in turn. Robin can set another one
QUESTIONS = ["Which sound in your home would you miss first?","What is the most useless thing you own and would never throw away?","Which food is better cold than warm?","What do you always say wrong on purpose?","Which small thing makes a day good?",
    "What would you put in a vending machine that is not food?","Which chore would you give to a robot, and which one would you keep?","What is the strangest thing you ever fixed with tape?","Which word should be used more often?","What is the best thing to look at from a window?",
    "Which animal would be the worst neighbour?","What did you believe for far too long?","Which smell takes you back somewhere at once?","What is the right number of blankets?","Which thing gets better when it is old?","What would your chair say about you?",
    "Which weather is good for doing nothing?","What is the best sandwich, and what ruins it?","Which invention should somebody take back?","What do you do first when the power goes out?","Which sock survives, the left or the right, and why?"]
def today(day=None): return QUESTIONS[(day or datetime.date.today()).toordinal()%len(QUESTIONS)]
SMALL = re.compile(r"\W*(?:hi|hello|hey|hej|lol|lmao|haha+|yes|no|ok(?:ay)?|gg|bye|wow|nice|same|true|maya|good (?:morning|evening|night)|[12])(?: (?:maya|everyone|all|chat|robin))?\W*|!.*",re.I)      # no answer to a question

# "2", "!vote 1", "2 for the spoon obviously", "i say 1". Not "2 hours ago" and not "1 or 2"
VOTE = re.compile(r"\W*(?:(?:i(?:'?m| am| will|'?ll)?|my|vote|votes?(?: is)?|say|pick|choose|take|type|going|go|with|for|team|option|number|definitely|obviously|maybe|ok|maya)\W+)*([12])(?:\W*$|[!.,:)]+(?!\d)|\s+(?:for|because|cause|bc|since|is|all|obviously|definitely|of course|please|pls|the|lol|haha|every|always|any day|100)\b)(?!.*\b(?:or|and) [12]\b)")

def named(line,who):
    """Is this viewer named? She says "Lunchbox Lou", and the chat writes lunchbox_lou."""
    plain = lambda t:re.sub(r'[\W_]+','',t.lower())
    said = stage.name(who)
    return len(plain(who))>3 and plain(who) in plain(line) or any(n and re.search(rf'(?<!\w){re.escape(n)}(?!\w)',line,re.I) for n in {who,said}-{'someone'})

ENDED = re.compile(r"\b(?:robin|they|he|she) (?:already |just |has |have )*(?:says?|said|won|lost|wins|loses|finish\w*|crash\w*|did it|made it)\b|\b(?:is|was|it'?s) (?:all |already )?(?:over|finished|decided)\b|\bscreen\b|\b(?:i|we) (?:can |could )?(?:see|saw)\b",re.I)      # nobody told her how it ended
BOARD = dict(vote='Vote: type 1 or 2',court='Type 1 for guilty, 2 for not guilty',convince='Convince me of the opposite',trivia='Trivia: write the answer',question='The question of the day',prediction='Prediction: 1 for yes, 2 for no')
NOBODY = re.compile(r"\b(?:nobody|no ?one|none of (?:you|that|it))\b",re.I)

class Round:
    def __init__(self,kind,subject,now,trivia=None):
        self.kind,self.subject,self.trivia = kind,subject,trivia
        self.step,self.last,self.began,self.at,self.paused = 0,'',now,now,None
        self.tries = 0
    @property
    def steps(self):
        return ROUNDS[self.kind]

class Activities:
    def __init__(self,plan=None,trivia=(),points=None,rng=random,slow=1.):
        """plan: the show plan, which has the subjects. trivia: rows with q, a and aliases. points: function(name) that adds one point and gives the sum. slow: 2 with Robin, who talks too."""
        self.plan,self.rng,self.slow = plan,rng,slow
        self.trivia,self.points = [r for r in trivia if len(r['q'])<140],points
        rng.shuffle(self.trivia)
        self.now_,self.next_at,self.when,self.count,self.wanted = None,None,{},0,''
        self.winner = None
        self.pick = ''               # what Robin wants chat to vote about
        self.bet,self.guessed = '',None                # what Robin wants predicted, and (question, {name: 1 or 2}) that waits for its end
        self.question,self.asked = '',False           # Robin's own question of the day, and whether tonight had one
    # ---- what chat did ----
    @staticmethod
    def voters(turns,since):
        """{name: '1' or '2'}. Everybody counts once, with the last vote."""
        return {t.who.lower():m[1] for t in turns if t.who and t.at>=since and len(t.text)<60 and (m := VOTE.match(t.text.strip().lower()))}
    @staticmethod
    def votes(turns,since):
        """(for 1, for 2)."""
        n = Counter(Activities.voters(turns,since).values())
        return n['1'],n['2']
    @staticmethod
    def arguments(turns,since,short=3):
        """The best things that people wrote since then, one of each: the longest that is no question."""
        best = {}
        for t in turns:
            if t.who and t.who!='Robin' and t.at>=since and short<=len(t.text.split())<=40 and not (short==1 and SMALL.fullmatch(t.text.strip())) and not t.text.strip().endswith('?') and len(t.text)>len(best.get(t.who,'')):
                best[t.who] = t.text
        return sorted(best.items(),key=lambda r:-len(r[1]))[:4]
    def _right(self,turns):
        """Who had the answer first."""
        r = self.now_
        for t in turns:
            if t.who and t.at>=r.at:
                guess = re.sub(r'^!guess\s*','',t.text.lower()).strip(' .!?"\'')
                if any(a.lower()==guess or re.search(rf'(?<!\w){re.escape(a.lower())}(?!\w)',guess) and len(guess.split())<=6 for a in r.trivia['aliases']):
                    return t.who
        return ''
    # ---- the round ----
    def board(self,turns):
        """What viewers may read while a question is open: dict(title, text, count), or None. It was said aloud already."""
        r = self.now_
        if not r or r.paused is not None or not r.step or r.kind=='court' and r.step<2 or r.kind not in BOARD:
            return None
        count = '%d : %d'%self.votes(turns,r.at) if r.kind in ('vote','court','prediction') else ''
        return dict(title=BOARD[r.kind],text=r.subject[0].upper()+r.subject[1:],count=count)
    def running(self):
        return self.now_ is not None
    def pause(self,now):
        if self.now_ and self.now_.paused is None:
            self.now_.paused = now
    def resume(self,now):
        r = self.now_
        if r and r.paused is not None:
            r.at,r.paused = r.at+(now-r.paused),None        # chat gets the time back
    def mislead(self,line):
        """A question to chat is open. A line of her own must not tell the answer, and she would only make up a wrong hint."""
        r = self.now_
        if not r or r.kind!='trivia' or r.step==0:
            return ''
        told = any(re.search(rf'(?<!\w){re.escape(a)}(?!\w)',line,re.I) for a in {r.trivia['a'],*r.trivia['aliases']})
        return 'your question to chat is still open. Not a word about it, and no hint' if told or re.search(r'\b(?:guess|answer|hint|clue|riddle)\b',line,re.I) else ''
    def stop(self,now=None):
        """The round is over, however it went."""
        now = time.monotonic() if now is None else now
        if self.now_:
            self.when[self.now_.kind] = now
        self.now_,self.winner = None,None
        self.next_at = now+self.rng.uniform(*BREAK)*self.slow
    def missed(self,refused=True):
        """The line of this step was not said. After two that were refused, or four that came at a bad moment, the round is over, or she would try the same line for ever."""
        if self.now_:
            self.now_.tries += 2 if refused else 1
            if self.now_.tries>=4:
                self.stop()
    def want(self,kind):
        """Robin asked for this one. It begins at the next chance."""
        self.wanted = kind if kind in ROUNDS else ''
        return bool(self.wanted)
    def due(self,turns,now):
        """Is the next step of the running round ready to be told, also when others wait?"""
        r = self.now_
        if self.wanted and not r:
            return True
        if not r or r.paused is not None:
            return False
        if now-r.began>LONGEST:
            return True
        low,high = r.steps[r.step].wait
        past = now-r.at
        if past<low:
            return False
        if past>=high:
            return True
        if r.kind=='trivia':
            return bool(self._right(turns))
        if r.kind=='convince':
            return len(self.arguments(turns,r.at))>=3
        if r.kind=='question':
            return len(self.arguments(turns,r.at,1))>=4
        return len({t.who for t in turns if t.who and t.at>=r.at})>=6         # enough of them voted, no need to wait longer
    def may_begin(self,turns,now):
        if not practice.allows('activities'):
            return False
        if self.next_at is None:
            self.next_at = now+self.rng.uniform(90,200)*self.slow       # she says hello and settles first
        return now>=self.next_at and len({t.who.lower() for t in turns if t.who and t.who!='Robin' and now-t.at<NEAR})>=PEOPLE
    def ask(self,question):
        """Robin's own question of the day. It is asked at the next chance."""
        self.question = question
        return self.want('question')
    def choose(self,question):
        """Robin wants a vote about exactly this, with two answers."""
        self.pick = question
        return self.want('vote')
    def predict(self,question):
        """Robin wants chat to predict something. Only one waits for its end at a time."""
        self.bet = question
        return self.want('prediction')
    def settle(self,yes):
        """Robin says how it ended. Who was right, as a line."""
        if not self.guessed:
            return ''
        question,votes = self.guessed
        self.guessed = None
        right = [n for n,v in votes.items() if v==('1' if yes else '2')]
        said = [n for n in map(stage.name,right) if n!='someone'][:5]
        return f'The prediction is settled: {"yes" if yes else "no"}. '+(f'{len(right)} of {len(votes)} had it right'+(': ' if len(said)==len(right) else ', for example ')*bool(said)+', '.join(said)+'.' if right else 'Nobody had it right.')
    def _begin(self,now):
        kind,self.wanted = self.wanted,''
        left = getattr(self.plan,'left',{})
        can = [k for k in ROUNDS if (self.trivia if k=='trivia' else kind==k or not self.asked if k=='question' else kind==k and self.bet if k=='prediction' else left.get(k) or kind==k=='vote' and self.pick) and (k==kind or not kind and now-self.when.get(k,-1e9)>=SAME)]
        if not can:
            self.next_at = now+120
            return False
        from Brain import six
        if six.on() and len(can)>1:
            can = [k for k in can if k!='court']         # the Tiny Court in Brain/life.py took over
        kind = self.rng.choices(can,[OFTEN[k] for k in can])[0]
        row = self.trivia[0] if kind=='trivia' else None
        self.now_ = Round(kind,row['q'] if row else self.question or today() if kind=='question' else self.bet if kind=='prediction' else self.pick if kind=='vote' and self.pick else left[kind][0],now,row)
        return True
    def next(self,turns,now):
        """The next Item, or None. A new round begins only when there are people for it."""
        r = self.now_
        if r and now-r.began>LONGEST and r.step<len(r.steps)-1:       # it was interrupted for too long. Nobody remembers it
            self.stop(now)
            return None
        if not r:
            if not (self.wanted or self.may_begin(turns,now)) or not self._begin(now):
                return None
            r = self.now_
        elif not self.due(turns,now):
            return None
        found,check,plain = self._found(turns)
        step = r.steps[r.step]
        task = step.task.format(s=r.subject.rstrip('.')+('?' if r.kind in ('trivia','question','prediction') and not r.subject.endswith('?') else ''),last=json.dumps(r.last[-420:],ensure_ascii=False),found=found)
        if r.step and now-r.at>AWAY:
            task = 'Something else came in between. Take chat back to it with a few words. '+task
        here = r.step
        def said(line='',at=0.):
            if self.now_ is not r or r.step!=here:
                return
            at = at or now
            if here==0:
                self.count += 1
                if r.kind=='question':
                    self.asked = True
                elif r.kind=='prediction':
                    self.bet = ''
                elif r.kind=='vote' and r.subject==self.pick:
                    self.pick = ''
                else: (self.trivia if r.kind=='trivia' else self.plan.left[r.kind])[:] = [x for x in (self.trivia if r.kind=='trivia' else self.plan.left[r.kind]) if (x['q'] if r.kind=='trivia' else x)!=r.subject]
                if hasattr(self.plan,'used') and r.kind not in ('trivia','question','prediction'):
                    self.plan.used.append(r.subject)
            r.step,r.at,r.tries = here+1,at,0
            r.last = (r.last+' '+line).strip() if r.kind=='story' else line
            if r.step>=len(r.steps):
                self.stop(at)
        return Item('talk',task,r.subject,r.kind,said,check,plain)
    def _found(self,turns):
        """(what chat did, in words for her, the check of her line, a plain line of the program)."""
        r = self.now_
        numbers = lambda line:[int(n) for n in re.findall(r'(?<![\w.])\d+(?![\w.]*\d)',line)]
        if r.kind=='trivia':
            answer = r.trivia['a']
            says = lambda line:any(re.search(rf'(?<!\w){re.escape(a)}(?!\w)',line,re.I) for a in {answer,*r.trivia['aliases']})
            if r.step==0:
                want = set(re.findall(r'[a-z]{4,}',r.subject.lower()))
                return '',lambda line:not says(line) and len(want&set(re.findall(r'[a-z]{4,}',line.lower())))>=.7*len(want),f'Trivia time. {r.subject} Write your answer in chat.'
            who = self._right(turns)
            if not who:
                return f'Nobody had it. The answer is {answer}. ',lambda line:says(line),f'Nobody had it. The answer is {answer}.'
            if not self.winner:
                self.winner = who,self.points(who) if self.points else 0       # one point, also when the line has to be made twice
            points = f' That makes {self.winner[1]} trivia points.' if self.winner[1]>1 else ''
            return f'{who} had it first. The answer is {answer}.{points} ',lambda line:says(line) and named(line,who),f'{who} had it first. The answer is {answer}.{points}'
        if r.kind=='question':
            if r.step==0:
                want = set(re.findall(r'[a-z]{4,}',r.subject.lower()))
                return '',lambda line:'?' in line and len(want&set(re.findall(r'[a-z]{4,}',line.lower())))>=.7*len(want),f'Here is the question of the day. {r.subject} Write me your answer.'
            rows = self.arguments(turns,r.at,1)
            if not rows:
                return 'Nobody answered. Do not invent an answer of somebody. ',lambda line:True,'Nobody answered the question of the day. I keep it for later.'
            return 'What they wrote: '+' '.join(f'{who}: {json.dumps(text,ensure_ascii=False)}' for who,text in rows)+' Some of that may be ordinary talk and no answer. When none of it answers the question, say that nobody really answered. ',lambda line:any(named(line,who) for who,_ in rows) or bool(NOBODY.search(line)),'That was the question of the day. Tomorrow there is another one.'
        if r.kind=='vote' and r.step==0 and r.subject==self.pick:              # Robin asked for exactly this one, so it is put to chat in any case
            first,second = (s.strip(' .,?') for s in re.split(r'\s+or\s+',r.subject,maxsplit=1,flags=re.I))
            want = set(re.findall(r'[a-z]{4,}',f'{first} {second}'.lower()))
            words = lambda s:set(re.findall(r'[a-z]{3,}',s.lower()))
            def right(line):         # both answers, and 1 is the first one: the card and the result count it like that
                m = re.search(r'\b(?:1|one)\b(.*?)\b(?:2|two)\b',line,re.I)
                return bool(m) and len(want&words(line))>=.6*len(want) and bool(words(m[1])&(words(first)-words(second))) and not words(m[1])&(words(second)-words(first)-{'for','the','and'})
            return '',right,f'Chat, this one is yours: {first} or {second}? Type 1 for {first}, or 2 for {second}.'
        if r.kind=='prediction':
            if r.step==0:
                want = set(re.findall(r'[a-z]{4,}',r.subject.lower()))
                return '',lambda line:'?' in line and bool(re.search(r'\b(?:1|one)\b.*\b(?:2|two)\b',line,re.I)) and len(want&set(re.findall(r'[a-z]{4,}',line.lower())))>=.8*len(want),f'Make a prediction, chat. {r.subject} Type 1 for yes or 2 for no.'
            votes = self.voters(turns,r.at)
            self.guessed = (r.subject,votes) if votes else None
            a,b = self.votes(turns,r.at)
            if not votes:
                return 'Nobody predicted anything. ',lambda line:not numbers(line) and not ENDED.search(line),'Nobody made a prediction, so nobody can be wrong.'
            return f'{a} said yes and {b} said no. ',lambda line:set(numbers(line))<={a,b} and not ENDED.search(line),f'The prediction is closed. {a} said yes and {b} said no. Robin will tell us how it ends.'
        if r.kind=='convince' and r.step==1:
            rows = self.arguments(turns,r.at)
            if not rows:
                return 'Nobody brought an argument. ',lambda line:True,'Nobody brought an argument, so I am still right.'
            return 'What they wrote: '+' '.join(f'{who}: {json.dumps(text,ensure_ascii=False)}' for who,text in rows)+' Some of that may be ordinary talk and no argument. When none of it is one, say so. ',lambda line:any(named(line,who) for who,_ in rows) or bool(NOBODY.search(line)),'I read all of that, and I am still right.'
        last = r.step==len(r.steps)-1
        if r.kind in ('vote','court') and last:
            a,b = self.votes(turns,r.at)
            names = ('guilty','not guilty') if r.kind=='court' else ('the first','the second')
            if not a+b:
                return 'Nobody voted. ',lambda line:not numbers(line),'Nobody voted, so I decide it alone, and I decide later.'
            result = f'{a} for {names[0]} and {b} for {names[1]}'+(', so it is a tie' if a==b else '')
            if r.kind=='court':
                verdict = lambda line:a==b or bool(re.search(r"\bnot guilty\b|\binnocent\b|\bfree to go\b",line,re.I))==(b>a)
                return f'The votes: {result}. ',lambda line:set(numbers(line))<={a,b} and verdict(line),f'The votes are in: {result}. The court is closed.'
            return f'The votes: {result}. ',lambda line:set(numbers(line))<={a,b},f'The votes are in: {result}.'
        if r.kind=='story' and r.step==1:
            a,b = self.votes(turns,r.at)
            return (f'Chat chose the {"first" if a>b else "second"} way. ' if a!=b else 'It is a tie, so you choose. ' if a else 'Nobody chose, so you choose, and you may complain about that. '),lambda line:True,''
        asks = 'type 1' in r.steps[r.step].task.lower()
        return '',(lambda line:bool(re.search(r'\b(?:1|one)\b.*\b(?:2|two)\b',line,re.I))) if asks else (lambda line:True),''
