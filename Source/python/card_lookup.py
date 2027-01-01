"""Read the local card files once. No queries, user history or network access."""
from collections import defaultdict
from pathlib import Path
import json
import re
import unicodedata

ALIASES={
    "LFS":"Live for Speed","ETS2":"Euro Truck Simulator 2","ATS":"American Truck Simulator",
    "GT7":"Gran Turismo 7","FH5":"Forza Horizon 5","BOTW":"The Legend of Zelda: Breath of the Wild",
    "TOTK":"The Legend of Zelda: Tears of the Kingdom","Minecraft Java":"Minecraft",
    "Walle":"WALL-E","The US Office":"The Office",
    "Super Mario Brothers":"Super Mario Bros.","Animal Crossing New Horizons":"Animal Crossing: New Horizons",
    "Harry Potter and the Sorcerer's Stone":"Harry Potter and the Philosopher's Stone",
    "A New Hope":"Star Wars","Star Wars A New Hope":"Star Wars","Star Wars Episode IV":"Star Wars",
    "Episode IV":"Star Wars","Episode 4":"Star Wars",
    "Die Hard 2 Die Harder":"Die Hard 2","Die Harder":"Die Hard 2",
    "Se7en":"Se7en",
    "GoodFellas":"Goodfellas",
    "Pirates of the Caribbean Curse of the Black Pearl":"Pirates of the Caribbean: The Curse of the Black Pearl",
    "Curse of the Black Pearl":"Pirates of the Caribbean: The Curse of the Black Pearl",
    "Fellowship of the Ring film":"The Lord of the Rings: The Fellowship of the Ring",
    "LOTR Fellowship":"The Lord of the Rings: The Fellowship of the Ring",
    "Dune Part One":"Dune","Dune Part 1":"Dune",
    "Terminator 2":"Terminator 2: Judgment Day",
    "Home Alone 2":"Home Alone 2: Lost in New York",
    "Kill Bill Volume 1":"Kill Bill: Volume 1","Kill Bill Volume 2":"Kill Bill: Volume 2",
    "Indiana Jones":"Raiders of the Lost Ark",
    "Toy Story Part 2":"Toy Story 2","Toy Story Part Two":"Toy Story 2",
    "The Fellowship of the Ring":"The Lord of the Rings: The Fellowship of the Ring",
    "The Two Towers":"The Lord of the Rings: The Two Towers",
    "The Return of the King":"The Lord of the Rings: The Return of the King",
    "Back to the Future 2":"Back to the Future Part II","Back to the Future Two":"Back to the Future Part II",
    "Back to the Future 3":"Back to the Future Part III","Back to the Future Three":"Back to the Future Part III",
    "John Wick 2":"John Wick: Chapter 2","John Wick Chapter 2":"John Wick: Chapter 2",
    "John Wick 3":"John Wick: Chapter 3 – Parabellum","John Wick Chapter 3":"John Wick: Chapter 3 – Parabellum",
    "John Wick Parabellum":"John Wick: Chapter 3 – Parabellum",
    "John Wick 4":"John Wick: Chapter 4","John Wick Chapter 4":"John Wick: Chapter 4",
    "Mission Impossible":"Mission: Impossible",
    "Spider Verse":"Spider-Man: Into the Spider-Verse",
    "Into the Spider Verse":"Spider-Man: Into the Spider-Verse",
    "Amelie":"Amélie",
    "Satisfaction":"(I Can't Get No) Satisfaction",
    "I Can't Get No Satisfaction":"(I Can't Get No) Satisfaction",
    "Sweet Dreams":"Sweet Dreams (Are Made of This)",
    "Mr Brightside":"Mr. Brightside",
    "Someone like You":"Someone Like You",
}
MEDIA={"movie":"film","film":"film","movies":"film","series":"series","sitcom":"series","tv":"series",
       "show":"series","miniseries":"series",
       "book":"book","novel":"book","album":"album","record":"album","game":"game","videogame":"game",
       "song":"song","songs":"song","track":"song"}
NUM={"one":"1","two":"2","three":"3","four":"4","five":"5","six":"6","seven":"7","eight":"8",
     "nine":"9","ten":"10","ii":"2","iii":"3","iv":"4","v":"5","vi":"6","vii":"7","viii":"8"}
COMMON=set("""up friends lost community discovery bad blue journey cars portal coco emma persuasion
interstellar nevermind folklore revolver thriller gravity celeste sherlock frasier matilda 1989 21 25
theoffice thebear thefame theinvisibleman time out timeout alien aliens heat casino psycho jaws fargo
titanic dune matrix shawshank departed shining terminator parasite frozen jaws
getout her arrival spotlight moonlight snatch logan joker halloween scream predator thething
yourname 1917 thewire thecrown succession vertigo chernobyl ozark dunkirk theavengers
unforgiven birdman memento theprestige robocop amelie
imagine yesterday letitbe one creep heroes yellow happy respect september hello clocks
believer radioactive royals satisfaction hallelujah madworld cometogether basketcase
whatsgoingon losingmyreligion someonelikeyou badguy fastcar shouldistayorshouldigo
rocky chinatown prisoners zodiac taxidriver standbyme cityofgod purplerain borntorun
wishyouwerehere sweetdreams herecomesthesun thriller""".split())
ADAPTATIONS={"thehobbit","thefellowshipofthering","thetwotowers","thereturnoftheking","thewonderfulwizardofoz",
             "thelittleprince","theinvisibleman","thesecretgarden","matilda","emma","theoffice","littlewomen",
             "janeeyre","treasureisland","charlottesweb","thebfg","prideandprejudice","thewaroftheworlds",
             "thetimemachine","charlieandthechocolatefactory","thelegendofzelda","donkeykong","sonicthehedgehog",
             "avatarthelastairbender",
             "harrypotterandthephilosophersstone","harrypotterandthesorcerersstone",
             "harrypotterandthechamberofsecrets","harrypotterandtheprisonerofazkaban",
             "harrypotterandthegobletoffire","harrypotterandtheorderofthephoenix",
             "harrypotterandthehalfbloodprince",
             "thelastofus","westworld","howlsmovingcastle",
             "thriller","purplerain","borntorun","wishyouwerehere",
             "bohemianrhapsody","mammamia","standbyme"}
INDEX=defaultdict(set)
CARDS=[]
HERE=Path(__file__).resolve().parent


def _words(s):
    s=unicodedata.normalize("NFKD",s.lower().replace("’","").replace("'",""))
    return re.findall(r"[a-z]+|[0-9]+",s.encode("ascii","ignore").decode())


def _start(w):
    yield w
    if len(w)>=3 and w.isalpha():
        for i in range(len(w)):
            yield w[:i]+w[i+1:]


def _near(a,b):
    """One insert, deletion, substitution or adjacent transposition."""
    if a==b:
        return True
    if abs(len(a)-len(b))>1 or min(len(a),len(b))<5:
        return False
    if re.findall(r"\d+",a)!=re.findall(r"\d+",b):
        return False
    if len(a)<len(b):
        a,b=b,a
    i=0
    while i<len(b) and a[i]==b[i]:
        i+=1
    if len(a)>len(b):
        return a[i+1:]==b[i:]
    return a[i+1:]==b[i+1:] or (a[i:i+2]==b[i:i+2][::-1] and a[i+2:]==b[i+2:])


def _card_paths():
    paths=[]
    local=HERE/"cards.json"
    old=HERE.parent.parent/"chatgpt-r3"/"4-cards"/"cards.json"
    if local.is_file():
        paths.append(local)
    elif old.is_file():
        paths.append(old)
    extra=HERE/"cards2.json"
    if extra.is_file():
        paths.append(extra)
    return paths


def _init():
    data=[]
    for path in _card_paths():
        chunk=json.loads(path.read_text(encoding="utf8"))
        if type(chunk)!=list:
            raise ValueError("cards file is not a list")
        data.extend(chunk)
    aliases=defaultdict(list)
    titles={row["title"] for row in data}
    for a,b in ALIASES.items():
        if b in titles:
            aliases[b].append(a)
    for i,row in enumerate(data):
        for name in [row["title"],*aliases[row["title"]]]:
            words=_words(name)
            if not words:
                continue
            for key in _start(words[0]):
                INDEX[key].add((tuple(words),i))
    CARDS.extend(data)


try:
    _init()
except Exception:
    INDEX.clear()
    CARDS.clear()


def lookup(sentence,*,spoilers=False):
    """Return a copy of one card, or None when unsupported or ambiguous."""
    try:
        if type(sentence)!=str or not 1<=len(sentence)<=240 or type(spoilers)!=bool:
            return None
        words=_words(sentence)
        if not words or len(words)>40 or any(len(w)>35 for w in words):
            return None
        if set(words)&{"sequel","prequel","remake","sequels","spinoff","second","third","fourth","fifth"}:
            return None
        if words==["second","one","i","cant","remember","it"] or (
                "remember" in words and set(words)&{"second","third","one"} and len(words)<=8):
            return None
        normal=" ".join(words)
        unknown=(
            "shrek forever after","shrek the third","the hidden world","jurassic park the lost world",
            "the lost world jurassic park","jurassic world","mario kart 8 deluxe",
            "the two thrones","beyond the spider verse","sonic the hedgehog mania",
            "sonic the hedgehog cd","half life alyx","half life opposing force",
            "portal stories","the next generation movies","minecraft dungeons","minecraft legends",
            "paddington in peru","finding dory","monsters university",
            "the hobbit an unexpected journey","the desolation of smaug","battle of the five armies",
            "mission impossible 2","mission impossible ii","mission impossible 3","mission impossible iii",
            "mission impossible ghost protocol","mission impossible rogue nation","mission impossible fallout",
            "mission impossible dead reckoning","mission impossible the final reckoning",
            "john wick chapter 5","a quiet place part ii","a quiet place part 2","a quiet place day one",
            "scream 2","scream 3","scream 4","scream 5","scream vi","halloween kills","halloween ends",
            "avengers age of ultron","avengers infinity war","avengers endgame",
            "iron man 2","iron man 3","black panther wakanda forever",
            "the bourne supremacy","the bourne ultimatum","the bourne legacy","jason bourne",
            "indiana jones and the kingdom of the crystal skull","indiana jones and the dial of destiny",
            "spider man across the spider verse","across the spider verse",
            "the hunger games catching fire",
        )
        titles_compact={"".join(_words(c["title"])) for c in CARDS}
        if any(phrase in normal and "".join(phrase.split()) not in titles_compact for phrase in unknown):
            return None
        hits=[]
        for pos,first in enumerate(words):
            choices=set()
            for key in _start(first):
                choices.update(INDEX.get(key,()))
            for title,i in choices:
                end=pos+len(title)
                if end>len(words):
                    continue
                raw=words[pos:end]
                got=[NUM.get(x,x) if y.isdigit() else x for x,y in zip(raw,title)]
                compact="".join(title)
                exact="".join(got)==compact
                if not exact and not _near("".join(got),compact):
                    continue
                rest=words[:pos]+words[end:]
                kinds={MEDIA[t] for t in rest if t in MEDIA}
                row=CARDS[i]
                if kinds and kinds!={row["type"]}:
                    continue
                if any(t.isdigit() and t!=str(row["year"]) for t in rest):
                    continue
                if set(rest)&{"episode","volume","chapter"}:
                    continue
                if "part" in rest and "hallows" not in compact and "dune" not in compact:
                    continue
                if end<len(words) and (words[end] in NUM or words[end] in {"uk","deluxe","returns","begins","origins","junior","world","vr"}):
                    continue
                if row["title"]=="The Office" and "uk" in rest:
                    continue
                if row["title"]=="The Legend of Zelda" and end<len(words):
                    continue
                if row["title"]=="Toy Story" and "lightyear" in rest:
                    continue
                if row["title"]=="Portal" and "stories" in rest:
                    continue
                if row["title"]=="Star Wars" and set(rest)&{"mandalorian","clone","rebels","andor"}:
                    continue
                if compact in COMMON or compact in {"alien","heat","casino","jaws","psycho","fargo","dune"}:
                    prior=words[pos-1] if pos else ""
                    after=words[end] if end<len(words) else ""
                    if not (prior in MEDIA or after in MEDIA or str(row["year"]) in rest):
                        continue
                if not kinds and str(row["year"]) not in rest:
                    if compact in ADAPTATIONS:
                        continue
                hits.append((pos,end,i,exact))
        if any(h[3] for h in hits):
            hits=[h for h in hits if h[3]]
        ids={i for p,e,i,_x in hits if not any(a<=p and b>=e and (a<p or b>e) for a,b,_i,_y in hits)}
        if len(ids)!=1:
            return None
        item=CARDS[ids.pop()].copy()
        item["discussion"]=list(item["discussion"])
        if not spoilers:
            item.pop("spoiler",None)
        return item
    except Exception:
        return None
