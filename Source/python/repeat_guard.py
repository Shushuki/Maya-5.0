"""One ephemeral guard per show. Only remember lines that were heard.

Advice only. Same names and return values as the first repeat_guard.py.
A repeat is the same line, the same question, a worn opening or ending,
a worn joke shape, or the same concrete object with the same idea.
One ordinary word is not enough. Staying on the present subject is fine.
"""
import re
from collections import deque, Counter

NA = ("no advice", "")
NEAR = 6    # so many last lines count as the present subject

# Extra aliases only. The main check does not need this list.
OBJECTS = {
    "toaster": r"toasters?|toast(?:ed|ing)?|bread (?:machine|maker)s?",
    "fridge": r"fridges?|refrigerators?|ice ?boxes?",
    "socks": r"socks?|foot warmers?|stockings?",
    "laundry chair": r"(?:clothes|laundry|jackets?) (?:on |over )?(?:a |the |your )?chair|chair (?:full|covered) (?:of|in) clothes",
    "umbrella": r"umbrellas?|parasols?",
    "alarm clock": r"alarm clocks?|wake up clocks?",
    "moon": r"moon|lunar surface",
    "pigeon": r"pigeons?|city doves?",
    "suitcase": r"suitcases?|luggage",
    "sneakers": r"sneakers?|trainers?|running shoes?",
}
IMAGES = [(k, re.compile(r"\b(?:" + v + r")\b")) for k, v in OBJECTS.items()]
SHAPES = [
    ("fake promotion", r"\b(?:promoted|appointed) .{1,50} (?:to|as) (?:the )?(?:boss|manager|chief|director|ceo)\b"),
    ("not X but X", r"\b(?:isn t|is not|aren t|are not) .{1,55} (?:it s|it is|they re|they are) (?:a |an |just )"),
    ("walk into a bar", r"\bwalks? into (?:a|the) bar\b"),
    ("rent", r"\b(?:pay|pays|paying|owes?) (?:me |the )?rent\b"),
    ("review", r"\b(?:zero|one|\d+) (?:stars?|out of (?:ten|10)) .{0,15}would not\b"),
    ("plot", r"\b(?:secretly|clearly) (?:planning|plotting) (?:a|an|the|my) "),
    ("trial", r"\b(?:on trial for|found guilty of|charged with the crime of)\b"),
]
STOP = set(
    """i me my mine you your yours he him his she her hers it its we us our they them their
    a an the this that these those there here
    and or but if then than so because as of to for from in on at by with without into onto
    over under across about after before again also just only even still yet already
    is are was were be been being am do does did done doing have has had having
    can could would should may might must will shall
    not no nor yes
    what which who whom whose when where why how
    pick choose rather prefer like best favorite favourite
    very really quite almost more most much many few
    all any some each every both either neither
    up down out off away back
    too also
    let lets
    """.split()
)
# Common words. One of these alone is not a concrete object.
ORDINARY = set(
    """about actually after again all also always chat come day done down each even every
    first get go going good got had has have here how just know last like little look make
    many more most much must need never new next now once one only other our out over own
    people place put really right said same say see should some still such take tell than
    that them then there these they thing this those through time today tonight
    morning evening night afternoon week month hour minute second year
    something someone somebody nothing everything anything everyone everybody anyone anybody
    room house home door window wall floor street road park city town world life problem
    win tea coffee rain food lunch dinner breakfast kitchen bathroom garden shed desk
    counter cupboard drawer hand hands eye eyes head face name names word words line lines
    talk show stream small big long short quiet loud cold hot warm clear ready late early
    full empty blue red green old fine sure kind left real true whole half
    man woman person child children friend friends viewer viewers robin maya
    monday tuesday wednesday thursday friday saturday sunday
    outside inside beside wait start need buy sit stand hang wash rinse polish
    wooden plastic steel case strap key keys wheel wheels chain oil bag crumbs filter
    shade arm arms sill parcel button buttons battery ribbon wire valve handle jug petrol
    idea ideas game games break hourly smell moved move feels feel try glass
    tent fog whale noisy silent dance summer winter sport train bus star stars
    lunch robin churchill salmon runner runners lace laces sculpture contest travel plan
    plans air stroll moonlit
    walk walks walked
    six seven eight nine ten
    badly every moment
    """.split()
)
# Extra synonym groups. Canonical form is the first word.
SYNONYMS = (
    ("toaster", "toast", "breadmachine", "breadmaker"),
    ("fridge", "refrigerator", "icebox"),
    ("sock", "stocking", "footwarmer"),
    ("umbrella", "parasol"),
    ("alarmclock", "wakeupclock"),
    ("moon", "lunarsurface"),
    ("pigeon", "citydove"),
    ("suitcase", "luggage"),
    ("sneaker", "trainer", "runningshoe"),
    ("blender", "mixer"),
    ("vacuum", "hoover", "vacuumcleaner"),
    ("bicycle", "bike"),
    ("elevator", "lift"),
    ("cactus", "cacti"),
    ("kettle", "teakettle"),
    ("wateringcan",),
    ("lawnmower",),
    ("ironingboard",),
    ("coathanger",),
    ("judge", "judgement", "judgment", "judgemental", "judgmental", "score"),
    ("hide", "vanish", "disappear"),
    ("eat", "swallow", "devour"),
    ("complain", "moan", "grumble"),
    ("hill", "climb"),
    ("practice", "practise", "rehearse"),
    ("ring", "chime"),
    ("avoid", "dodge"),
    ("write", "type"),
    ("rude", "insult", "insulting"),
    ("leak", "drip"),
    ("launch", "throw", "fling"),
    ("refuse", "strike", "resign"),
    ("hunt", "stalk"),
    ("own", "owns", "run", "runs"),
    ("sing", "hum"),
    ("think", "thought", "thinking"),
    ("lose", "drop"),
    ("ride", "board"),
    ("purpose", "spite", "deliberate", "deliberately"),
    ("level", "straight"),
    ("letter", "post"),
    ("visitor",),
    ("meeting", "meet"),
    ("hero", "heroes"),
    ("unused", "nobody"),
    ("sun", "sunlight"),
    ("hot", "hotter", "hottest"),
    ("oven", "microwave"),
    ("thermos", "thermoses", "thermose"),
)
CANON = {}
for group in SYNONYMS:
    root = group[0]
    for word in group:
        CANON[word] = root
IRREGULAR = {
    "fell": "fall",
    "fallen": "fall",
    "falling": "fall",
    "falls": "fall",
}

PHRASES = (
    (re.compile(r"\bwatering cans?\b"), " wateringcan "),
    (re.compile(r"\blawn ?mowers?\b"), " lawnmower "),
    (re.compile(r"\bironing boards?\b"), " ironingboard "),
    (re.compile(r"\bcoat hangers?\b"), " coathanger "),
    (re.compile(r"\bvacuum cleaners?\b"), " vacuum "),
    (re.compile(r"\balarm clocks?\b"), " alarmclock "),
    (re.compile(r"\bwake up clocks?\b"), " alarmclock "),
    (re.compile(r"\bbread (?:machine|maker)s?\b"), " toaster "),
    (re.compile(r"\bice ?boxes?\b"), " fridge "),
    (re.compile(r"\bfoot warmers?\b"), " sock "),
    (re.compile(r"\brunning shoes?\b"), " sneaker "),
    (re.compile(r"\bcity doves?\b"), " pigeon "),
    (re.compile(r"\blunar surface\b"), " moon "),
    (re.compile(r"\bbrass horns?\b"), " trombone "),
)
TOAST_SAFE = re.compile(r"\b(?:raise|propose|give) a toast\b|\btoast to\b|\bin a pickle\b")
WORD = re.compile(r"[a-z0-9]+")
KEEP_S = ("ss", "us", "is", "os", "ous", "ias")


def _stem(word):
    w = IRREGULAR.get(word, CANON.get(word, word))
    if len(w) <= 3:
        return CANON.get(w, w)
    if w.endswith("shoes") and len(w) >= 5:
        w = w[:-1]
    elif w.endswith("ies") and len(w) > 4:
        w = w[:-3] + "y"
    elif w.endswith(("ches", "shes", "xes", "zes", "sses", "oes")) and len(w) > 4:
        w = w[:-2]
    elif w.endswith("s") and len(w) > 3 and not w.endswith(KEEP_S):
        w = w[:-1]
    if w.endswith("ingly") and len(w) > 6:
        w = w[:-5]
    elif w.endswith("edly") and len(w) > 5:
        w = w[:-4]
    elif w.endswith("ing") and len(w) > 5:
        w = w[:-3]
        if len(w) > 3 and w[-1] == w[-2] and w[-1] not in "aeiou":
            w = w[:-1]
    elif w.endswith("ied") and len(w) > 4:
        w = w[:-3] + "y"
    elif w.endswith("ed") and len(w) > 4:
        w = w[:-2]
        if len(w) > 3 and w[-1] == w[-2] and w[-1] not in "aeiou":
            w = w[:-1]
    for suf in ("ment", "ness", "able", "ible", "ful", "ous", "ive", "less", "ally", "al", "ly"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            w = w[: -len(suf)]
            break
    if w.endswith("ment") and len(w) > 7:
        w = w[:-4]
    return CANON.get(w, w)


def _weight(stem):
    if stem in STOP or stem in ORDINARY or len(stem) <= 2:
        return 0.25
    if len(stem) >= 5:
        return 2.1
    return 1.2


def _tokens(line):
    text = line.lower().replace("’", "'").replace("'", "")
    text = TOAST_SAFE.sub(" ", text)
    for rx, repl in PHRASES:
        text = rx.sub(repl, text)
    return WORD.findall(text)


def _content(line):
    stems = []
    objects = set()
    weights = {}
    for raw in _tokens(line):
        if raw in STOP:
            continue
        stem = _stem(raw)
        if not stem or stem in STOP:
            continue
        stems.append(stem)
        w = _weight(stem)
        weights[stem] = max(weights.get(stem, 0.0), w)
        if stem not in ORDINARY and len(stem) >= 4 and w >= 1.2:
            objects.add(stem)
    return stems, objects, weights


def _features(line):
    if type(line) is not str or not line.strip() or len(line) > 512:
        raise ValueError()
    words = WORD.findall(line.lower().replace("’", "'"))
    if not words:
        raise ValueError()
    s = " ".join(words)
    visible = TOAST_SAFE.sub("", s)
    listed = {name for name, rx in IMAGES if rx.search(visible)}
    shapes = {name for name, rx in SHAPES if re.search(rx, s)}
    q = line.rstrip().endswith("?")
    core = frozenset(w for w in words if w not in STOP) if q else None
    stems, objects, weights = _content(line)
    objects |= listed
    return {
        "s": s,
        "listed": listed,
        "shapes": shapes,
        "start": tuple(words[:4]),
        "end": tuple(words[-4:]),
        "q": core,
        "objects": objects,
        "weights": weights,
        "set": set(stems),
    }


def _same_idea(new, old):
    shared_obj = (new["objects"] & old["objects"]) | (new["listed"] & old["listed"])
    shared = new["set"] & old["set"]
    idea_hits = []
    rare_hits = []
    score = 0.0
    for stem in shared:
        w = max(new["weights"].get(stem, 0.25), old["weights"].get(stem, 0.25))
        score += w
        if w >= 1.2:
            rare_hits.append(stem)
        if stem not in shared_obj and w >= 1.2:
            idea_hits.append(stem)
    if shared_obj and idea_hits:
        return "same object and idea: " + min(shared_obj)
    if len(rare_hits) >= 2 and score >= 2.4:
        return "same idea: " + min(rare_hits)
    return None


class RepeatGuard:
    def __init__(self):
        self.history = deque(maxlen=384)

    def remember(self, line):
        try:
            self.history.append(_features(line))
        except Exception:
            return None

    def check(self, line, *, requested=False, follow_up=False):
        try:
            if type(requested) != bool or type(follow_up) != bool:
                return NA
            feat = _features(line)
            if requested:
                return "fine", "requested callback"
            opening = ending = 0
            hit = None
            near = set()
            far = Counter()
            for i, old in enumerate(reversed(self.history)):
                if feat["s"] == old["s"] and (len(feat["s"].split()) >= 3 or feat["q"] is not None):
                    return "repeated", "same question" if feat["q"] is not None else "same line"
                if feat["q"] and old["q"] and len(feat["q"]) >= 2 and feat["q"] == old["q"]:
                    return "repeated", "same question"
                if follow_up and feat["q"] is not None:
                    continue
                if i < 28:
                    opening += len(feat["start"]) == 4 and feat["start"] == old["start"]
                    ending += len(feat["end"]) == 4 and feat["end"] == old["end"]
                if not hit and feat["shapes"] & old["shapes"]:
                    hit = "same joke: " + min(feat["shapes"] & old["shapes"])
                if i < NEAR:                     # the talk of this moment is not a repeat
                    near |= old["objects"] | old["listed"]
                    continue
                far.update((feat["objects"] | feat["listed"]) & (old["objects"] | old["listed"]))
                if not hit:
                    hit = _same_idea(feat, old)
            if opening >= 2:
                return "repeated", "same opening"
            if ending >= 2:
                return "repeated", "same ending"
            worn = [k for k, n in far.items() if n >= 2 and k not in near and _weight(k) >= 1.2]
            if not hit and worn:
                hit = "came back again: " + min(worn)
            return ("repeated", hit) if hit else ("fine", "")
        except Exception:
            return NA

    def avoid(self):
        try:
            counts = Counter()
            for row in list(self.history)[-60:]:
                for name in row["listed"]:
                    counts[name] += 1
                for name in row["objects"]:
                    counts[name] += 1
            return [k for k, _n in counts.most_common(5)]
        except Exception:
            return []
