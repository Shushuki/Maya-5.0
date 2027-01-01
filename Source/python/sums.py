"""Sums in plain words: "what's twelve plus nineteen", "15% of 80", "seven times eight times two".

A language model guesses at numbers. The program works them out, tells her the result, and looks whether her answer has it. How she says it stays hers.
Only a question that is a sum from beginning to end counts. Everything else is no business of this file.
"""
import re
from fractions import Fraction

SMALL = dict(zip('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split(),range(20)))
TENS = dict(zip('twenty thirty forty fifty sixty seventy eighty ninety'.split(),range(20,100,10)))
BIG = dict(thousand=10**3,million=10**6,billion=10**9)
WORD = '|'.join([*SMALL,*TENS,'hundred',*BIG])
SPOKEN = re.compile(rf"\b(?:an? (?=hundred|thousand|million|billion))?(?:{WORD})(?:(?:[ -]| and )(?:{WORD}))*(?: point(?: (?:{'|'.join([*SMALL][:10])}))+)?\b",re.I)
def _value(words):
    whole,_,rest = words.lower().partition(' point ')
    total = part = 0
    for w in re.findall(r'[a-z]+',whole):
        if w in SMALL:
            part += SMALL[w]
        elif w in TENS:
            part += TENS[w]
        elif w=='hundred':
            part = (part or 1)*100
        elif w in BIG:
            total,part = total+(part or 1)*BIG[w],0
    return str(total+part)+('.'+''.join(str(SMALL[d]) for d in rest.split()) if rest else '')
def digits(text):
    """Numbers in words become digits."""
    text = SPOKEN.sub(lambda m:_value(m[0]),str(text))
    return re.sub(r'(?<=\d),(?=\d{3}\b)','',text)

ASK = re.compile(r"^(?:(?:hey|ok(?:ay)?|so|and|now|well|quick|quickly|maya|please|can you|could you|do you know|tell me|work out|figure out|calculate|compute|solve|add up)[ ,:]+)*"
    r"(?:(?:what(?:'s| is| are| does)?|how much(?: is| are| does)?|the (?:answer|result) (?:to|of)|is|calculate|compute|solve)[ :]+)*",re.I)
END = re.compile(r"(?: (?:equal(?:s|ed)?(?: to)?|make|makes|come to|give|please|maya|again|then|exactly|roughly|now)|[ ,?.!=])+$",re.I)
OPS = ((r'\b(?:to the power of|raised to)\b','^'),(r'\bsquared\b','^2'),(r'\bcubed\b','^3'),(r'(?:%|\bper ?cent(?:age)?)(?: of(?: the)?)? ?(?=[\d(])','/100*'),
    (r'\bhalf (?:of )?(?=\d)','1/2*'),(r'\b(?:twice|double)(?: of)? (?=\d)','2*'),(r'\bmultiplied (?:by|with)\b|\btimes\b|(?<=[\d )])[x×·](?=[\d (])','*'),(r'\bdivided by\b|\bover\b|÷','/'),
    (r'\bplus\b|\band\b|\badded to\b','+'),(r'\bminus\b|\bless\b|\btake away\b|[−–]','-'))
def expression(question):
    """The sum as "12+19", or ''."""
    s = ' '.join(str(question).replace('\u2019',"'").split())
    if len(s)>160:
        return ''
    s = END.sub('',ASK.sub('',s,count=1))
    s = digits(s).lower()
    for rule,sign in OPS:
        s = re.sub(rule,sign,s)
    s = s.replace(' ','')
    if not re.fullmatch(r'[\d.+\-*/^()]{3,80}',s) or not re.search(r'\d\)*[+\-*/^]\(*-?\d',s):
        return ''
    if re.fullmatch(r'\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}|\d+/\d+|\d+-\d+',s) and not re.search(r'plus|minus|divided|over|less|take away|÷|what|how much|calculate|compute|solve|\d [/-] \d',str(question),re.I):
        return ''                    # a date, a score or a telephone number
    return s

class _Read:
    """+ - * / ^ and brackets, exactly."""
    def __init__(self,s):
        self.parts,self.n = re.findall(r'\d+(?:\.\d+)?|[+\-*/^()]',s),0
        if ''.join(self.parts)!=s:
            raise ValueError
    def next(self,*signs):
        if self.n<len(self.parts) and self.parts[self.n] in signs:
            self.n += 1
            return self.parts[self.n-1]
    def sum(self):
        x = self.product()
        while sign := self.next('+','-'):
            y = self.product()
            x = x+y if sign=='+' else x-y
        return x
    def product(self):
        x = self.power()
        while sign := self.next('*','/'):
            y = self.power()
            x = x*y if sign=='*' else x/y
        return x
    def power(self):
        x = self.one()
        if self.next('^'):
            y = self.one()
            if y.denominator!=1 or abs(y)>40 or abs(x)>10**6:
                raise ValueError
            x = x**int(y)
        return x
    def one(self):
        if self.next('-'):
            return -self.one()
        if self.next('('):
            x = self.sum()
            if not self.next(')'):
                raise ValueError
            return x
        x = Fraction(self.parts[self.n])
        self.n += 1
        return x
def solve(question):
    """(the sum, the result as text), or None."""
    s = expression(question)
    try:
        if not s:
            return None
        read = _Read(s)
        x = read.sum()
        if read.n!=len(read.parts) or abs(x)>=10**15:
            return None
    except (ValueError,IndexError):
        return None
    except ZeroDivisionError:
        return s,''                  # there is no result, and she may say so
    text = str(x.numerator) if x.denominator==1 else f'{float(x):.4f}'.rstrip('0').rstrip('.')
    return s,text
def note(found):
    """For the brain, behind the question."""
    s,x = found
    return f'\n(Worked out by the program: {s} = {x}. Say this number in the first sentence, and no other result.)' if x else '\n(Dividing by zero has no result. Say so in your own way.)'
def right(answer,found):
    """Does her answer have the result?"""
    s,x = found
    if not x:
        return not re.search(r'\d',digits(answer).replace('0','',1)) or bool(re.search(r"zero|can(?:'t|not)|undefined|no (?:answer|result)|impossible|infinit",answer,re.I))
    numbers = re.findall(r'\d+(?:\.\d+)?',digits(answer))
    good = {x.lstrip('-')}
    if '.' in x:
        good |= {f'{float(x):.{n}f}'.lstrip('-').rstrip('0').rstrip('.') for n in (1,2,3)}
    own = set(re.findall(r'\d+(?:\.\d+)?',s))
    first = next((n for n in numbers if n not in own),'')         # "Twenty-one ... no, thirty-one" is no good answer
    return any(n in good for n in numbers) and (first in good or not first or len(own)>2)
def plain(found):
    return found[1].replace('-','Minus ',1)+'.' if found[1] else 'Nothing divides by zero. Not even me.'
