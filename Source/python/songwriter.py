"""Songs that Maya writes herself: from the words of the brain to notes and chords. Nothing here makes a sound or loads a model.

write()   asks the local brain for a title, two verses and a chorus, checks every line, and keeps the best of a few drafts.
compose() gives every syllable a place and a pitch, and returns the sheet: chords, notes for the singer, and the times of the lyrics.
The words, the melody and the music are new each time, so the songs are her own. singer/sing.py turns a sheet into sound.
"""
import functools
import json
import random
import re
from pathlib import Path

WORDS = Path(__file__).resolve().parent.parent/'singer'/'cmudict.dict'   # the CMU Pronouncing Dictionary, free to use, see its licence beside it
SHORT,LONG = 4,10                # syllables in a line of two bars
VOWELS = {'AA','AE','AH','AO','AW','AY','EH','ER','EY','IH','IY','OW','OY','UH','UW'}
WEAK = set('a an the and or but of to in on at for with from by as is am are was be been it its it\'s i i\'m you he she we they me my your his her our their that this so if than then do does can will just i\'ll you\'re we\'re when'.split())

# ---- how words sound ----

@functools.lru_cache(1)
def book():
    out = {}
    with open(WORDS,encoding='utf-8') as f:
        for line in f:
            word,_,rest = line.partition(' ')
            if word and '(' not in word:
                out[word] = rest.split('#')[0].split()
    return out

RULES = [('tion','SH AH0 N'),('sion','ZH AH0 N'),('ough','OW1'),('augh','AO1'),('eigh','EY1'),('igh','AY1'),('tch','CH'),('dge','JH'),('sch','S K'),('ch','CH'),('sh','SH'),('th','TH'),('ph','F'),('wh','W'),('ck','K'),('ng','NG'),('qu','K W'),
    ('kn','N'),('wr','R'),('ee','IY1'),('ea','IY1'),('oo','UW1'),('ou','AW1'),('ow','OW1'),('oa','OW1'),('oi','OY1'),('oy','OY1'),('ai','EY1'),('ay','EY1'),('ey','IY0'),('au','AO1'),('aw','AO1'),('ie','IY1'),('ue','UW1'),('ew','UW1'),
    ('ar','AA1 R'),('er','ER0'),('ir','ER1'),('or','AO1 R'),('ur','ER1'),('a','AE1'),('b','B'),('c','K'),('d','D'),('e','EH1'),('f','F'),('g','G'),('h','HH'),('i','IH1'),('j','JH'),('k','K'),('l','L'),('m','M'),('n','N'),('o','AA1'),('p','P'),
    ('r','R'),('s','S'),('t','T'),('u','AH1'),('v','V'),('w','W'),('x','K S'),('y','IY0'),('z','Z')]
OPEN = dict(a='EY1',e='IY1',i='AY1',o='OW1',u='UW1',y='AY1')

def guess(word):
    """The sounds of a word that is in no dictionary, letter by letter."""
    word = re.sub(r'(.)\1+',r'\1\1',re.sub('[^a-z]','',word))
    m = re.fullmatch(r'(.*?)([aeiou])([^aeiouwxy])e',word)
    if m:
        return guess(m[1])+[OPEN[m[2]]]+guess(m[3])
    out,at = [],0
    while at<len(word):
        if word[at:at+1]==word[at-1:at] and word[at] not in 'aeiou' and at:
            at += 1
            continue
        if word[at] in 'aeiouy' and at==len(word)-1 and at:
            if word[at]!='e' or not any(x[-1].isdigit() for x in out):
                out += [dict(a='AH0',e='IY0',i='IY0',o='OW0',u='UW0',y='IY0')[word[at]]]
            break
        letters,sounds = next((r for r in RULES if word.startswith(r[0],at)),('',''))
        out += sounds.split()
        at += max(1,len(letters))
    return out

@functools.lru_cache(4096)
def sounds(word):
    """(sounds, known). Endings and two words in one are taken apart before anything is guessed."""
    word,all_ = re.sub("[^a-z']",'',word.lower().replace('\u2019',"'")),book()
    for form in (word,word.strip("'"),word.replace("'",'')):
        if form in all_:
            return tuple(all_[form]),True
    if word.endswith("in'") and word[:-1]+'g' in all_:
        return (*all_[word[:-1]+'g'][:-1],'N'),True
    for end,extra in (("'s",'z'),('s','z'),('ing','IH0 NG'),('ed','d'),('y','IY0'),('er','ER0'),('ly','L IY0'),('less','L AH0 S'),('ness','N AH0 S')):
        root = word[:-len(end)]
        for base in (root,root+'e',root[:-1] if root[-1:]==root[-2:-1] else ''):
            if word.endswith(end) and len(base)>2 and base in all_:
                said,last = all_[base],all_[base][-1]
                if extra=='z':
                    more = ['IH0','Z'] if last in ('S','Z','SH','CH','JH','ZH') else ['S'] if last in ('P','T','K','F','TH') else ['Z']
                elif extra=='d':
                    more = ['IH0','D'] if last in ('T','D') else ['T'] if last in ('P','K','F','S','SH','CH','TH') else ['D']
                else:
                    more = extra.split()
                return (*said,*more),True
    for cut in range(3,len(word)-2):
        if word[:cut] in all_ and word[cut:] in all_:
            return (*all_[word[:cut]],*(x.replace('1','2') for x in all_[word[cut:]])),True
    said = guess(word)
    if said and not any(x[-1].isdigit() for x in said):
        said = said[:1]+['AH1']+said[1:]
    return tuple(said),False

def cut(said):
    """The sounds of a word per syllable. One consonant between two vowels opens the next syllable, of several the first closes one."""
    v = [i for i,x in enumerate(said) if x[-1].isdigit()]
    edges = [0]+[b-1 if b-a==2 else a+2 if b-a>2 else b for a,b in zip(v,v[1:])]+[len(said)]
    return [tuple(said[a:b]) for a,b in zip(edges,edges[1:])]

def words(line):
    return re.findall(r"[a-z]+(?:'[a-z]+)*'?",str(line).lower().replace('\u2019',"'").replace('-',' '))

def syllables(line):
    """[(sounds, weight, opens a word, word)]. Weight 2 wants a strong beat, 0 does not."""
    out = []
    for word in words(line):
        parts = cut(sounds(word)[0])
        for n,part in enumerate(parts):
            mark = next((x[-1] for x in part if x[-1].isdigit()),'0')
            weight = 0 if mark=='0' else (.6 if word in WEAK else 2) if len(parts)==1 else 2 if mark=='1' else 1
            out.append((part,weight,not n,word))
    return out

def rhyme(a,b):
    """0 no rhyme, 1 a near one, 2 a real one."""
    ends = []
    for line in (a,b):
        w = words(line)
        if not w:
            return 0
        said = sounds(w[-1])[0]
        last = max((i for i,x in enumerate(said) if x[-1] in '12'),default=max((i for i,x in enumerate(said) if x[-1].isdigit()),default=0))
        ends.append((w[-1],tuple(x.rstrip('012') for x in said[last:]),next((x.rstrip('012') for x in reversed(said) if x[-1].isdigit()),'')))
    (wa,ta,va),(wb,tb,vb) = ends
    return 0 if wa==wb else 2 if ta==tb else 1 if va==vb else 0

# ---- the words ----

MOODS = ('happy','silly','dreamy','sad','angry','epic')
FORM = dict(type='object',required=['a_idea','b_mood','c_title','d_rhymes','e_verse_one','f_chorus','g_verse_two'],properties=dict(a_idea=dict(type='string',maxLength=200),b_mood=dict(type='string',enum=[*MOODS]),
    c_title=dict(type='string',maxLength=40),d_rhymes=dict(type='array',items=dict(type='string',maxLength=30),minItems=3,maxItems=3),**{k:dict(type='array',items=dict(type='string',maxLength=60),minItems=4,maxItems=4) for k in ('e_verse_one','f_chorus','g_verse_two')}))
RULES_TEXT = """You are Maya, a cheeky AI girl who lives in a computer and streams. You write the words of your own songs. Answer with JSON only.
a_idea: one sentence with the story or the joke of this song. It must be about the subject, and seen from an unexpected side.
b_mood: one of happy, silly, dreamy, sad, angry, epic.
c_title: one to four words that also appear in the chorus.
d_rhymes: three pairs of short words that rhyme perfectly, one pair for each part. They fit the subject.
e_verse_one, f_chorus, g_verse_two: four lines each. Line two ends with the first word of its pair, and line four with the second.
How the lines work:
- Every line has five to eight words, mostly short ones, and can be sung in one breath: six to nine syllables.
- Lines one and three may rhyme too. Never rhyme a word with itself.
- Every line is correct, natural English that a friend would say. Never bend a sentence for a rhyme.
- The verses show things that happen: what you see, hear and do. Verse two goes on with the story, it does not say verse one again.
- The chorus says the feeling in plain words that are easy to shout along. Its first line has the title in it.
- Plain English words only. No names of real people, bands, songs or brands. No numbers in digits, no brackets, no sound effects.
- Everything is new. Never use a line of a song that exists."""
SAMPLE = ('an old umbrella',dict(a_idea='The umbrella is happy only when everybody else is miserable, because rain is its day off from the cupboard.',b_mood='silly',c_title='Pray for Rain',d_rhymes=['day / play','flow / go','inside / pride'],
    e_verse_one=["I've been standing by the door",'counting every sunny day','Dust is falling to the floor','while the others go and play'],
    f_chorus=['So pray for rain with me tonight','Let the silver rivers flow','You can hold my hand so tight','I will go where puddles go'],
    g_verse_two=['Now the clouds are turning black','everybody runs inside','You are bringing me right back','and I open up with pride']))

def clean(line):
    line = str(line or '').replace('\u2019',"'").replace('\u2018',"'").replace('\u2014',', ').replace('\u2013',', ').replace('-',' ')
    return ' '.join(re.sub(r"[^A-Za-z' ,?!.]",' ',line).split()).strip(' ,.') 

def headline(text):
    small = {'a','an','the','and','or','of','to','in','on','at','for','with','by'}
    rows = clean(text)[:40].split()
    return ' '.join(x.lower() if n and x.lower() in small else x[:1].upper()+x[1:].lower() for n,x in enumerate(rows))

def wrong(line):
    """What is wrong with a line, or ''."""
    count = len(syllables(line))
    if not count:
        return 'empty'
    if re.search(r'\d',str(line)):
        return 'digits'
    return 'too short' if count<SHORT else 'too long' if count>LONG else ''

def score(song,subject=''):
    """How good a draft is as a song. The higher the better."""
    parts = [song[k] for k in ('verse','chorus','second')]
    every = [l for p in parts for l in p]
    good = 0
    for p in parts:
        good += 1.5*max(rhyme(p[1],p[3]),(rhyme(p[0],p[1])+rhyme(p[2],p[3]))/2)+.4*rhyme(p[0],p[2])
        counts = [len(syllables(l)) for l in p]
        good -= .3*(abs(counts[0]-counts[2])+abs(counts[1]-counts[3]))
    good -= 3*sum(bool(wrong(l)) for l in every)
    good -= 1.*sum(not sounds(w)[1] for l in every for w in words(l))
    good -= 3*(len(every)-len({' '.join(words(l)) for l in every}))
    heads = [words(l)[:2] for l in every if words(l)]
    good -= .7*sum(heads.count(h)>2 for h in heads)
    title = set(words(song['title']))-WEAK
    good += 1.5*bool(title and title<=set(w for l in song['chorus'] for w in words(l)))
    wanted = {w.rstrip('s') for w in words(subject)}-WEAK
    good += 1.*bool(not wanted or wanted&{w.rstrip('s') for l in every+[song['title']] for w in words(l)})
    return round(good,2)

async def write(subject,ask,check=None,mood='',drafts=6,taken=(),rng=None):
    """The words: dict(title, mood, idea, verse, chorus, second). ask(messages, form, temperature, tokens) is one call to the brain. check(text) says whether it may be said to viewers."""
    rng,found = rng or random.Random(),[]
    talk = [dict(role='system',content=RULES_TEXT),dict(role='user',content='Write a song about '+SAMPLE[0]+'.'),dict(role='assistant',content=json.dumps(SAMPLE[1])),
            dict(role='user',content=f'Write a song about {subject}.'+(f' It is {mood}.' if mood else ''))]
    for n in range(drafts+3):
        if n>=drafts and found:
            break
        try:
            row = json.loads(await ask(talk,FORM,.85+.05*(n%3),700))
            song = dict(title=headline(row['c_title']),mood=mood or row['b_mood'],idea=str(row['a_idea'])[:200],
                **{k:[clean(l) for l in row[f]][:4] for k,f in (('verse','e_verse_one'),('chorus','f_chorus'),('second','g_verse_two'))})
        except (ValueError,KeyError,TypeError):
            continue
        if song['mood'] not in MOODS or not words(song['title']) or any(len(song[k])!=4 or not all(map(words,song[k])) for k in PARTS) or song['title'].lower() in taken:
            continue
        for part in PARTS:
            for i,line in enumerate(song[part]):
                if wrong(line):
                    song[part][i] = await again(line,song[part],i,ask)
        if any(wrong(l) for k in PARTS for l in song[k]):
            continue
        song['score'] = score(song,subject)
        found.append(song)
    # The best draft is read again and mended. When bad lines stay in it, the next one gets its turn.
    best = None
    for song in sorted(found,key=lambda s:-s['score'])[:4]:
        song,bad = await proofread(song,ask)
        song['score'] = round(score(song,subject)-2.5*bad,2)
        if best and song['score']<=best['score']:
            continue
        if check and not await check(' / '.join([song['title'],*song['verse'],*song['chorus'],*song['second']])):
            continue
        best = song
        if not bad:
            break
    if not best:
        raise ValueError('No draft was good enough.')
    return best

# ---- she reads her own words again ----

PROOF = """You are a strict proofreader of song lyrics. You get a verse and one line of it. Answer with JSON only.
a_means: what the line says, in other plain words. If you can't say it, write "nothing".
b_fault: the word or words that are wrong, or "none". A fault is broken grammar, a wrong preposition, a word that does not fit, or a sentence that means nothing.
c_good: true when a native speaker could say the line and everybody understands it. Pictures and jokes are fine, such as a clock that laughs or a cat that is a king. Lines may be half a sentence that goes on in the next line."""
JUDGED = dict(type='object',required=['a_means','b_fault','c_good'],properties=dict(a_means=dict(type='string',maxLength=120),b_fault=dict(type='string',maxLength=60),c_good=dict(type='boolean')))
_HALL,_CLOCK = "I put my shoes on in the hall\nand run outside to catch the bus\n{}\nand every cloud is watching us","My phone is dead, my tea is cold\nthe couch has eaten my last sock\nI'm twenty but I feel so old\n{}"
PROVED = ((_HALL,'The rain is painting on the wall','The rain makes marks on the wall.','none',True),(_HALL,'I wait the bus with a tall','nothing','wait the bus, with a tall',False),
    (_CLOCK,"and I'm been sleeping by the clock",'I slept next to the clock.',"I'm been sleeping",False),(_CLOCK,'and time is running from the clock','Time goes by fast.','none',True))
async def sense(part,line,ask):
    """'' when a line is good English and means something, else what is wrong with it."""
    rows = [dict(role='system',content=PROOF)]
    for verse,said,means,fault,good in PROVED:
        rows += [dict(role='user',content=verse.format(said)+f'\n\nLine: {said}'),dict(role='assistant',content=json.dumps(dict(a_means=means,b_fault=fault,c_good=good)))]
    try:
        row = json.loads(await ask([*rows,dict(role='user',content='\n'.join(part)+f'\n\nLine: {line}')],JUDGED,0,90))
        return '' if row['c_good'] else str(row['b_fault'])[:60] or 'nothing'
    except (ValueError,KeyError,TypeError):
        return ''

PARTS = ('verse','chorus','second')
@functools.lru_cache(1)
def common():
    """Everyday words, the most common first."""
    return [w for w in WORDS.with_name('common.txt').read_text('utf-8').split('\n') if w and w[0]!='#']

def rhymes(word,least=2):
    """Everyday words that rhyme with this one. The dictionary knows them, the brain only thinks that it does."""
    said = [x.rstrip('012') for x in sounds(word)[0]]
    return [w for w in common() if w not in WEAK and rhyme(w,word)>=least and [x.rstrip('012') for x in sounds(w)[0]]!=said]

def near(a,b):
    """Do two lines say nearly the same?"""
    a,b = set(words(a)),set(words(b))
    return len(a&b)>=max(3,.6*min(len(a),len(b)))

FIVE = dict(type='object',required=['lines'],properties=dict(lines=dict(type='array',items=dict(type='string',maxLength=60),minItems=5,maxItems=5)))
async def better(song,part,i,ask,rng=random):
    """Another line for a bad one: it fits the melody, rhymes with its partner, and passes the same reading."""
    rows,old,mate = song[part],song[part][i],words(song[part][(i+2)%4])[-1]
    others = [l for k in PARTS for n,l in enumerate(song[k]) if (k,n)!=(part,i)]
    verse = '\n'.join(l if k!=i else '...' for k,l in enumerate(rows))
    top = (rhymes(mate) or rhymes(mate,1))[:40] if i%2 else []
    name = set(words(song['title']))
    keep = part=='chorus' and name<=set(words(old)) and not any(name<=set(words(l)) for l in rows if l!=old)      # the only line with the title
    for n,heat in enumerate((.6,.8,1.)):
        ends = top[:8] if not n else rng.sample(top,min(8,len(top)))
        if i%2 and not ends:
            return None
        how = f'Do it once for each of these last words: {", ".join(ends)}. The given word is the very last word of its line, as in "floor": "I dance around the kitchen floor".' if ends else 'Write five different ones.'
        form = dict(type='object',required=ends,properties={e:dict(type='string',maxLength=60) for e in ends}) if ends else FIVE
        try:
            new = json.loads(await ask([dict(role='system',content='You help with the words of a song. Answer with JSON only.'),dict(role='user',content=f'The song is called "{song["title"]}". {song["idea"]}\n\n{verse}\n\n'
                f'Write a new line for the place with the dots, so that the verse makes sense and goes on with the story. {how} Every line is correct, natural English and says something that no other line says. It is short, six to nine syllables.'+(f' It has the words "{song["title"]}" in it.' if keep else ''))],form,heat,200))
            found = [clean(new.get(e)) for e in ends] if ends else [clean(l) for l in new['lines']]
        except (ValueError,KeyError,TypeError,AttributeError):
            continue
        fits = [l for k,l in enumerate(found) if words(l) and not wrong(l) and (not ends or words(l)[-1]==ends[k]) and not any(near(l,o) for o in others) and (not keep or n==2 or name<=set(words(l)))]
        fits.sort(key=lambda l:(keep and not name<=set(words(l)),abs(len(syllables(l))-len(syllables(old)))))
        for line in fits:
            if not await sense([line if k==i else l for k,l in enumerate(rows)],line,ask):
                return line
    return None

def loose(rows):
    """Does this part not rhyme at all?"""
    return not rhyme(rows[1],rows[3]) and not (rhyme(rows[0],rows[1]) and rhyme(rows[2],rows[3]))

async def proofread(song,ask,rounds=2):
    """Read every line again, and mend the bad ones and the last line of a part without a rhyme. Returns (song, how many lines are still bad)."""
    song = {k:list(v) if isinstance(v,list) else v for k,v in song.items()}
    todo = [(p,i) for p in PARTS for i in range(4)]
    for _ in range(rounds):
        faults = [(p,i) for p,i in todo if i==3 and loose(song[p]) or await sense(song[p],song[p][i],ask)]
        if not faults:
            return song,0
        todo = []
        for p,i in faults:
            new = await better(song,p,i,ask)
            if new:
                song[p][i] = new
            else:
                todo.append((p,i))
        if not todo:
            return song,0
    return song,len(todo)

LINE = dict(type='object',required=['line'],properties=dict(line=dict(type='string',maxLength=60)))
async def again(line,part,i,ask):
    """One line that is too long or too short, said in another way. The end stays, because it may carry the rhyme."""
    count = len(syllables(line))
    way = 'shorter: six or seven short words' if count>LONG else 'longer: six or seven short words'
    for heat in (.5,.9):
        try:
            new = clean(json.loads(await ask([dict(role='system',content='You mend one line of a song. Answer with JSON only.'),
                dict(role='user',content='\n'.join(part)+f'\n\nSay the line "{line}" {way}. Keep the meaning, and keep the last word "{(words(line) or [""])[-1]}" at the end.')],LINE,heat,50))['line'])
        except (ValueError,KeyError,TypeError):
            continue
        if not wrong(new):
            return new
    return line

# ---- the melody ----

STYLES = dict(happy=('pop',(98,106)),silly=('bounce',(104,112)),dreamy=('lofi',(80,88)),sad=('ballad',(72,78)),angry=('rock',(112,122)),epic=('dance',(114,120)))
MAJOR,MINOR = (0,2,4,5,7,9,11),(0,2,3,5,7,8,10)
# Chords as steps of the scale, four bars each: (verse, chorus)
ROUNDS = dict(major=(((0,4,5,3),(3,0,4,5)),((0,5,3,4),(0,4,5,3)),((0,2,3,4),(3,4,0,5)),((5,3,0,4),(0,4,5,3)),((0,3,0,4),(3,4,5,0))),
              minor=(((0,5,2,6),(5,6,0,0)),((0,3,5,6),(0,5,2,6)),((0,6,5,6),(5,2,6,0)),((0,2,6,3),(0,6,5,6))))
VERSE,CHORUS = (57,66),(61,70)   # the range in which her singing voice sounds best
STRONG = [3,0,1,0,2,0,1,0]*2
ORDER = (('intro',2),('verse',8),('chorus',8),('second',8),('chorus',8),('outro',2))
STOPS = {'P','T','K','B','D','G','CH','JH'}

def rhythm(line,taste,rng):
    """A start for every syllable, in eighths of the two bars. -1 is an upbeat. Stressed syllables go to strong places, and the last one gets room."""
    s,n = syllables(line),0
    n = len(s)
    slots = range(-2,13)
    def place(i,at):
        w,hard = s[i][1],STRONG[at%16]
        cost = {2:(2.2,.7,.15,0),1:(1.,.3,.1,.3),.6:(.35,.2,.7,1.3),0:(0,.3,1.5,2.6)}[w][hard]+taste[at%16]
        if at==-2:
            cost += 1.2
        if not i:
            cost += .25*max(0,at-1)+(1.5 if at==-1 and w==2 else 0)
        if i==n-1:
            cost += {8:.1,10:.5,12:0,9:.8,11:.7,7:.9,6:1.2}.get(at,2.5)
        return cost
    even = 11/max(1,n-1)
    best = {at:(place(0,at),(at,)) for at in slots if at<=4}
    for i in range(1,n):
        new = {}
        for at in slots:
            for was,(cost,path) in best.items():
                gap = at-was
                if gap<1 or gap>(3 if not s[i][2] else 5):
                    continue
                c = cost+place(i,at)+.22*abs(gap-min(2,max(1,even)))**1.5+(.5 if gap>2 and not s[i][2] else 0)+{0:.45,.6:.25}.get(s[i-1][1],0)*max(0,gap-1)**1.4
                if at not in new or c<new[at][0]:
                    new[at] = c,(*path,at)
        best = new
    return min(best.values())[1] if best else tuple(range(-1,n-1))

def longest(part,eighth):
    """How long a syllable can be held, in seconds, before the singer starts saying it twice."""
    vowel = next(x.rstrip('012') for x in part if x[-1].isdigit())
    stop = part[-1] in STOPS
    return .42 if stop and vowel in ('AH','IH','EH','UH') else .95 if stop or vowel in ('AH','IH','EH','UH') else 2.1

def tones(chord,scale,tonic):
    return {(tonic+scale[(chord+k)%7])%12 for k in (0,2,4)}

def tune(line,places,chords,scale,tonic,curve,span,end,last,rng,eighth):
    """A pitch for every syllable: close to the curve of this phrase, a tone of the chord where it is strong or long, small steps otherwise."""
    n,low,high = len(places),*span
    allowed = [p for p in range(low,high+1) if (p-tonic)%12 in scale]
    ends = [*places[1:],14]
    best = None
    for i,at in enumerate(places):
        chord = tones(chords[0 if at<8 else 1],scale,tonic)
        hold,hard = ends[i]-at,STRONG[at%16]
        x = (at+2)/14*(len(curve)-1)
        k = min(len(curve)-2,int(x))
        aim = low+(high-low)*(curve[k]+(curve[k+1]-curve[k])*(x-k))
        new = {}
        for p in allowed:
            here = .42*abs(p-aim)+(0 if p%12 in chord else .25+.55*hard*(hard>1)+.45*(hold>1))+rng.random()*.25
            if i==n-1:
                here += 0 if p%12 in end else 4
                here += .5*abs(p-last)/4 if last else 0
            if best is None:
                new[p] = here,(p,)
                continue
            for q,(cost,path) in best.items():
                step = abs(p-q)
                move = .4 if not step else 0 if step<=2 else .15 if step<=4 else .5 if step==5 else 1.3 if step==7 else 5
                if not step and len(path)>1 and path[-2]==q:
                    move += 1.1
                if len(path)>1 and path[-2]==p and step:
                    move += 1.2  # not up and down between the same two notes
                if step>4 and len(path)>1 and abs(path[-1]-path[-2])>4:
                    move += 1.5
                c = cost+here+move
                if p not in new or c<new[p][0]:
                    new[p] = c,(*path,p)
        best = new
    return min(best.values())[1]

def curves(rng,chorus):
    """The shape of the phrases of one part. The first and the third line share theirs, and that is what makes a tune easy to remember."""
    def shape(kind):
        a,b = rng.uniform(0,.25),rng.uniform(.8,1.1)
        return dict(arch=(a,b,(a+b)/2,a),rise=(a,(a+b)/2-.1,(a+b)/2+.1,b),fall=(b,b-.1,(a+b)/2,a),valley=(b,a,a+.1,b-.15))[kind]
    first = rng.choice(('arch','fall','rise') if chorus else ('arch','rise','valley'))
    second = rng.choice([k for k in ('arch','rise','fall','valley') if k!=first])
    return [shape(first)]*1+[shape(second)]+[None]+[shape('fall' if chorus else rng.choice(('arch','fall')))]

def interest(tune_):
    """How much there is to listen to in a tune: it uses its range, repeats a shape, and does not swing between two notes."""
    p = [x[3] for x in tune_]
    swing = sum(a==c!=b for a,b,c in zip(p,p[1:],p[2:]))/len(p)
    still = sum(a==b for a,b in zip(p,p[1:]))/len(p)
    leaps = sum(3<=abs(a-b)<=7 for a,b in zip(p,p[1:]))/len(p)
    top = max(p)
    return .35*min(6,len(set(p)))+.12*min(9,top-min(p))-5*swing-2.5*max(0,still-.2)-4*abs(leaps-.22)-.15*max(0,p.count(top)-4)

def melody(*args):
    """The most interesting of a few dozen tunes."""
    return max((_melody(*args) for _ in range(24)),key=interest)

def _melody(lines,chords,scale,tonic,chorus,rng,eighth):
    """Notes of one part of eight bars: [(slot from the start, eighths, sounds, pitch, 2 new or 3 held, word opens)]."""
    span,taste = CHORUS if chorus else VERSE,[rng.uniform(0,.8) for _ in range(16)]
    shapes = curves(rng,chorus)
    shapes[2] = shapes[0]
    out = []
    for i,line in enumerate(lines):
        two = chords[i*2%4],chords[(i*2+1)%4]
        s = syllables(line)
        places = rhythm(line,taste,rng)
        home = tones(0,scale,tonic) if i==3 else tones(two[1],scale,tonic)
        if i==3 and (tonic%12) in tones(two[1],scale,tonic):
            home = {tonic%12}    # the part ends at home
        pitches = tune(line,places,two,scale,tonic,shapes[i],span,home,0,rng,eighth)
        for k,(at,p) in enumerate(zip(places,pitches)):
            part = s[k][0]
            gap = (places[k+1] if k+1<len(places) else (14.8 if i==3 else 14.4 if at>=11 else 13.5))-at
            hold = min(gap,longest(part,eighth)/eighth)
            hold = max(hold,min(gap,.8))
            out.append((i*16+at,round(hold,3),part,p,2,s[k][2]))
            if k==len(places)-1 and hold*eighth>1.1 and i!=2 and rng.random()<.45:
                steps = [q for q in (p-2,p-1,p+1,p+2) if span[0]<=q<=span[1] and (q-tonic)%12 in scale]
                if steps:        # a small turn on the last word: up or down one step, and back
                    a = out.pop()
                    turn = rng.choice(steps)
                    out += [(a[0],1.,part,p,2,a[5]),(a[0]+1,1.,part,turn,3,False),(a[0]+2,round(hold-2,3),part,p,3,False)] if hold>2.8 else [a]
    return out

def compose(song,seed=None):
    """The sheet of a song: everything that singer/sing.py needs."""
    rng = random.Random(seed if seed is not None else random.randrange(1<<30))
    mood = song['mood']
    style,(slow,fast) = STYLES[mood]
    bpm = rng.randint(slow,fast)
    minor = dict(happy=.1,silly=.15,dreamy=.5,sad=.85,angry=1.,epic=.7)[mood]>rng.random()
    scale = MINOR if minor else MAJOR
    tonic = rng.randint(60,67)
    verse,chorus = rng.choice(ROUNDS['minor' if minor else 'major'])
    eighth = 30/bpm
    tunes = dict(verse=melody(song['verse'],verse,scale,tonic,False,rng,eighth),chorus=melody(song['chorus'],chorus,scale,tonic,True,rng,eighth))
    state = rng.getstate()
    # The second verse has the tune of the first one, laid under its own words.
    rng2 = random.Random(0)
    rng2.setstate(state)
    tunes['second'] = _like(song['verse'],tunes['verse'],song['second'],verse,scale,tonic,rng2,eighth)
    bars,parts,lyrics,chords,bar = [],{},[],[],0
    for name,size in ORDER:
        bars.append(dict(name=name,start=bar,bars=size))
        chords += [(chorus if name in ('chorus','intro','outro') else verse)[k%4] if name!='outro' else (chorus[2] if not k else 0) for k in range(size)]
        if name in tunes:
            for i,line in enumerate(song[name]):
                first = min(x[0] for x in tunes[name] if i*16-2<=x[0]<i*16+14)
                lyrics.append(dict(at=round((bar*8+first)*eighth,2),line=line))
            parts.setdefault(name,[]).append(bar)
        bar += size
    sheet = dict(title=song['title'],mood=mood,style=style,bpm=bpm,minor=minor,tonic=tonic,bars=bar,chords=[sorted_chord(c,scale,tonic) for c in chords],sections=bars,lyrics=lyrics,seed=rng.randrange(1<<30),
        hook=[(at,size,p) for at,size,_,p,_,_ in tunes['chorus'] if at<16],parts=[dict(name=name,starts=[b*8*eighth for b in at],**notes(tunes[name],eighth)) for name,at in parts.items()])
    return sheet

def _like(old,tune_,lines,chords,scale,tonic,rng,eighth):
    """New words on a tune that is there already: the same shape, with the rhythm of the new words."""
    knots = {}
    for at,_,_,p,_,_ in tune_:
        knots.setdefault(at//16 if at%16<14 else at//16+1,[]).append((at,p))
    taste,out = [.4]*16,[]
    for i,line in enumerate(lines):
        rows = sorted(knots.get(i,[]))
        base = i*16
        used = {at-base for at,_ in rows}
        places = rhythm(line,[0 if k in used or k-16 in used else .7 for k in range(16)],rng)
        two,s = (chords[i*2%4],chords[(i*2+1)%4]),syllables(line)
        low,high = VERSE
        def near(x):
            a = max((r for r in rows if r[0]-base<=x),default=rows[0])
            return (a[1]-low)/(high-low)
        curve = [near(k*14/7-2) for k in range(8)]
        final = rows[-1][1] if rows else 0
        pitches = tune(line,places,two,scale,tonic,curve,VERSE,{final%12},final,rng,eighth)
        for k,(at,p) in enumerate(zip(places,pitches)):
            gap = (places[k+1] if k+1<len(places) else (14.8 if i==3 else 14.4 if at>=11 else 13.5))-at
            hold = max(min(gap,longest(s[k][0],eighth)/eighth),min(gap,.8))
            out.append((base+at,round(hold,3),s[k][0],p,2,s[k][2]))
    return out

def sorted_chord(step,scale,tonic):
    return [tonic-12+scale[(step+k)%7]+12*((step+k)//7) for k in (0,2,4)]

LEAD = 1.2                       # seconds of silence before the first note, so that the singer starts cleanly
def notes(tune_,eighth):
    """One part as SoulX-Singer reads it. offset: where the part begins, in seconds from its first bar."""
    begin = min(0,min(x[0] for x in tune_)*eighth)-LEAD
    rows,at = [],begin
    for slot,size,part,pitch,kind,_ in sorted(tune_,key=lambda x:x[0]):
        start = slot*eighth
        if start-at>.02:
            rows.append(('<SP>',start-at,0,1))
        elif rows and start<at:
            rows[-1] = (rows[-1][0],rows[-1][1]-(at-start),*rows[-1][2:])
        at = max(at,start) if start-at>.02 else start
        rows.append(('en_'+'-'.join(part),size*eighth,pitch,kind))
        at += size*eighth
    rows.append(('<SP>',.4,0,1))
    return dict(offset=round(begin,4),first=round(min(x[0] for x in tune_)*eighth,3),last=round(at,3),score=dict(index='part',language='English',time=[0,int((at+.4-begin)*1000)],text='',
        duration=' '.join(f'{r[1]:.4f}' for r in rows),phoneme=' '.join(r[0] for r in rows),note_pitch=' '.join(str(r[2]) for r in rows),note_type=' '.join(str(r[3]) for r in rows)))
