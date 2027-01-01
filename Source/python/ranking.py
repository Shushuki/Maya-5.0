"""A ranking that Robin asks for. Every place needs a reason. Advice and a check, no brain of its own."""
import re

ASKED = re.compile(r"\brank(?:ing)?\b", re.I)
COUNT = dict(two=2, three=3, four=4, five=5, six=6)
PLACE = re.compile(r"\b(?:first|second|third|fourth|fifth|sixth|1st|2nd|3rd|4th|5th|6th|[1-6])\b", re.I)
REASON = re.compile(r"\b(?:because|since|why|as it|as they|for being|so that)\b", re.I)
BARE = re.compile(r"(?:these |the )?(?:five |5 |four |4 |three |3 |six |6 |two |2 )?(?:snacks|things|ones|items)", re.I)


def asked(text):
    raw = str(text or "")
    if re.search(r"\b(?:what|which|your|my|the) rank\b", raw, re.I):
        return False
    return bool(ASKED.search(raw)) and not re.search(r"\branked\b", raw, re.I)


def items(text):
    """The things Robin named, or []."""
    raw = str(text or "")
    m = re.search(r"rank(?:ing)?(?: these| this| the| my)?(?: \w+){0,3}\s*[:\-]\s*(.+)$", raw, re.I)
    if not m:
        m = re.search(r"rank\s+(.+)$", raw, re.I)
    if not m:
        return []
    body = re.sub(r"\b(?:please|for me|maya)\b", "", m.group(1), flags=re.I).strip(" .!?")
    if BARE.fullmatch(body):
        return []
    parts = [p.strip(" .!?") for p in re.split(r"\s*(?:,| and | or )\s*", body) if p.strip(" .!?")]
    return [p for p in parts if 1 <= len(p.split()) <= 6][:6]


def many(text):
    names = items(text)
    if names:
        return len(names)
    m = re.search(r"\b(two|three|four|five|six|[2-6])\b", text or "", re.I)
    if not m:
        return 3
    word = m.group(1).lower()
    return int(word) if word.isdigit() else COUNT[word]


def note(text):
    names = items(text)
    n = many(text)
    named = (" These are the things: " + ", ".join(names) + ".") if names else ""
    return (
        f"Robin asked for a ranking of {n} things.{named} "
        "Give a real ranking: every place, and a reason for each place. Do not skip a place, and do not only name a winner."
    )


def good(line, text):
    """True when the line is a real ranking with a reason for each place."""
    if not asked(text):
        return True
    said = str(line or "")
    n = many(text)
    names = items(text)
    if names and not all(name.lower() in said.lower() for name in names):
        return False
    return len(PLACE.findall(said)) >= n and len(REASON.findall(said)) >= n


def tidy(text):
    """A ranking may be longer than an ordinary line, or the last places would be cut."""
    import stage
    raw = str(text or "")
    old = stage._room
    stage._room = lambda: (8, 900)
    try:
        return stage.tidy(raw)
    finally:
        stage._room = old
