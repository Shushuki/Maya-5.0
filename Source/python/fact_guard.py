"""Fact support hints for casual speech. Advice only. No lookup or output."""
import re

NA = ("no advice", ())

# Keep returned excerpts as the original clauses.
MEDIA = r"(?:plot|story|ending|film|book|series|movie|novel|episode|game|album|song|show|scene|middle|opening)"
ORDINAL = r"(?:first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th)"
NUMWORD = (
    r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
    r"twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|"
    r"hundred|thousand|million|billion)"
    r"(?:-(?:one|two|three|four|five|six|seven|eight|nine))?"
)
PERSON = r"(?:i|you|we|they|chat|robin|maya|he|she)"

FACT = re.compile(
    rf"""(?ix)
    \b(?:the\s+)?{MEDIA}
    \s+(?:is|was|has|opens|ends|starts|takes|follows|features|centres|centers|tells|shows|reveals|sold|won|came|stars|includes|contains|uses|begins|costs|cost|premiered|debuted)\b
    |\b(?:scientists|researchers|experts|studies|historians|records|data|a\s+study)\s+(?:have\s+)?(?:show|found|say|prove|confirm|discovered|shows|proved|revealed|suggest|agree|report)\b
    |\b(?:directed|created|written|invented|designed|published|produced|released|founded|discovered|recorded|composed|painted|built|filmed|starred|voiced|wrote|won|cost|died|born|first\s+appeared|set\s+in|based\s+on|according\s+to|largest|smallest|oldest|fastest|only\s+known)\b
    |\b(?:[a-z]+)\s+(?:said|claimed|announced|plays|played|portrays|sang|stars\s+as)\b
    """
)
WORLD = re.compile(
    rf"""(?ix)
    \b(?:comes?|came|coming)\s+from\s+(?!me\b|my\b|being\b|wanting\b|a\s+place\s+of\b)
    |\b(?<!i\s)(?<!you\s)(?<!we\s)(?:has|have|had)\s+(?:a|an|the)?\s*(?:\d+|{NUMWORD})\s+[a-z]{{3,}}
    |\b(?:dies|die|died|dying)\b
    |\b{ORDINAL}\s+(?:book|film|movie|season|episode|part|chapter)\b
    |\b(?:is|are|was|were)\s+[a-z]+\s+enough\s+to\b
    |\b(?:they|people|someone|somebody)\s+found\b
    |\b(?:is|are|was|were)\s+from\b
    |\b(?:lives?|lived)\s+in\b
    |\b(?!{PERSON}\b)[a-z]{{3,}}s?\s+can\s+[a-z]+
    |\b(?!{PERSON}\b)[a-z]{{3,}}s?\s+never\s+[a-z]+
    """
)
NUMBER = re.compile(
    rf"""(?ix)
    \b\d+(?:[.,]\d+)*%?
    |\b{NUMWORD}\s+(?:years?|episodes?|awards?|copies|people|days?|minutes?|hours?|kilometres?|kilometers?|metres?|meters?|miles?|chapters?|films?|seasons?|times|songs?|albums?|books?|players?|tracks?|percent|brains?|hearts?|knees?|livers?|stomachs?|lives)\b
    """
)
NAME = re.compile(
    r"\b[A-Z][a-z]{1,}(?:[- ][A-Z][a-z]+){1,4}\b"
    r"|\b[A-Z][a-z]{2,} (?=(?:lives|runs|goes|finds|returns|saves|is from|travels|leaves|builds|flees|becomes|was|wins|discovers|dies|died)\b)"
)
QUOTE = re.compile(r'''"[^"\n]+"|“[^”\n]+”|(?<!\w)'[^'\n]+'(?!\w)''')
IMAGINE = re.compile(
    r"^(?:imagine\b|pretend\b|what if\b|once upon a time\b|fiction:|joke:|in my (?:dream|imaginary|made.up|invented|fictional|version|story|joke|head|fantasy)|i (?:dreamt|dreamed|imagined|made this up|invented a story)|let.s pretend|here.s a joke|if i were\b)",
    re.I,
)
OPINION = re.compile(
    r"^(?:i (?:loved?|liked?|prefer|hate|enjoy|adore|rate|give|would pick)|my favou?rite|to me|for me|in my opinion|i.d give|it feels|i wish)\b",
    re.I,
)
HYPER = re.compile(
    r"\b(?:a (?:million|billion|trillion|gazillion) times|forever and a day|[0-9]+ out of (?:10|ten)|\d+/10|a bazillion|a zillion)\b",
    re.I,
)
MEDIA_OPINION = re.compile(
    rf"""(?ix)
    \b(?:that|this|the)\s+{MEDIA}\s+(?:is|was|feels|felt|looks|looked|has|have)\s+
    (?:my\b|so\b|really\b|pretty\b|kind\s+of\b|a\s+bit\b|just\b|too\b|very\b|such\b|quite\b|a\s+warm\b|a\s+cozy\b|a\s+cosy\b|a\s+slog\b
    |good|great|fun|funny|boring|bored|slow|messy|comfort|warm|cozy|cosy|perfect|fine|lovely|wild|nice|sweet|soft|loud|quiet|odd|weird|cute|sad|happy|long|short|tired)
    |\b{MEDIA}\s+bored\s+me\b
    |\bhits\s+different\b
    |\bi\s+kind\s+of\s+love\b
    |\bthe\s+third\s+act\s+feels\b
    """
)
HARD_IN_OPINION = re.compile(
    rf"""(?ix)
    \b(?:comes?|came)\s+from\b
    |\b(?:dies|die|died)\b
    |\b(?:released|wrote|directed|discovered|recorded|built|won)\b
    |\b(?:plot|story)\s+is\s+a\b
    |\b(?:ends|opens)\s+(?:with|in)\b
    |\b(?:scientists|researchers|experts)\b
    |\b\d{{3,4}}\b
    |\b{ORDINAL}\s+(?:book|film|movie|season)\b
    """
)
WORLD_STRONG = re.compile(
    rf"""(?ix)
    \b(?:comes?|came|coming)\s+from\s+(?!me\b|my\b|being\b|wanting\b|a\s+place\s+of\b)
    |\b(?:dies|die|died|dying)\b
    |\b{ORDINAL}\s+(?:book|film|movie|season|episode|part|chapter)\b
    |\b(?:is|are|was|were)\s+[a-z]+\s+enough\s+to\b
    |\b(?:they|people|someone|somebody)\s+found\b
    |\b(?:is|are|was|were)\s+from\b
    |\b(?:lives?|lived)\s+in\b
    |\b(?!{PERSON}\b)[a-z]{{3,}}s?\s+can\s+[a-z]+
    |\b(?!{PERSON}\b)[a-z]{{3,}}s?\s+never\s+[a-z]+
    """
)
SPLIT = re.compile(r"(?<=[.!?;])\s+|\s+(?:but|and yet|however)\s+", re.I)
QUESTION = re.compile(r"(?i)^(?:did|does|do|is|was|are|were|when|who|where|how|can|could|which|what)\b")


def _norm(text):
    return " ".join(re.findall(r"[\w]+", text.casefold()))


def _opinion_only(part):
    if MEDIA_OPINION.search(part) and not HARD_IN_OPINION.search(part):
        return True
    if OPINION.search(part) and not HARD_IN_OPINION.search(part) and not WORLD_STRONG.search(part):
        return True
    return False


def check(line, source=""):
    """Return (action, tuple of exact unsupported fragments) or no advice."""
    try:
        if type(line) != str or type(source) != str or not line.strip() or len(line) > 600 or len(source) > 6000:
            return NA
        fragments = []
        hard = False
        evidence = " " + _norm(source) + " "
        for piece in SPLIT.split(line):
            part = piece.strip()
            if not part or not _norm(part):
                continue
            if IMAGINE.search(part):
                continue
            if part.endswith("?") and QUESTION.search(part):
                continue
            if _opinion_only(part):
                continue
            claim = FACT.search(part) or WORLD.search(part)
            quote = QUOTE.search(part)
            number = NUMBER.search(part)
            name = NAME.search(part)
            if not (claim or quote or number or name):
                continue
            if not claim and (OPINION.search(part) or HYPER.search(part) or part.endswith("?")):
                continue
            if " " + _norm(part) + " " in evidence:
                continue
            if not claim and quote and not number and not name:
                if " " + _norm(quote.group()) + " " in evidence:
                    continue
            fragments.append(part)
            if claim or number or quote or (name and len(name.group().split()) > 1):
                hard = True
        return ("look it up" if hard else "soften", tuple(fragments)) if fragments else ("fine", ())
    except Exception:
        return NA
