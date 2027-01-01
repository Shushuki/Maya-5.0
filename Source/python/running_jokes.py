"""A funny thing from this show may come back later, at most three times. Switch OFF to stop it.

Never about a real person's looks, health, family or private life. Nothing is kept after the show.
"""
import re

ON = True
MOST = 3
PRIVATE = re.compile(
    r'\b(?:looks?|ugly|pretty|face|hair|weight|fat|health|ill|sick|hospital|family|mother|father|sister|brother|'
    r'wife|husband|child|kids?|address|phone|password|live[sd]?|home town)\b',
    re.I,
)

_jokes = []          # dict(text, n)


def enabled():
    return bool(ON)


def clear():
    _jokes.clear()


def note(text):
    """Keep a short public line that might be funny later. Returns True when it was kept."""
    if not enabled():
        return False
    text = ' '.join(str(text or '').split())
    if not 8 <= len(text) <= 80 or PRIVATE.search(text):
        return False
    if any(row['text'] == text for row in _jokes):
        return False
    _jokes.append(dict(text=text, n=0))
    if len(_jokes) > 12:
        del _jokes[0]
    return True


def due():
    """One joke that may come back, or None."""
    if not enabled():
        return None
    for row in _jokes:
        if row['n'] < MOST:
            return row
    return None


def told(row):
    if row in _jokes:
        row['n'] += 1
        return row['n']
    return 0


def task(row):
    return ('Come back once to this earlier moment from this show, in one short sentence, then leave it: '
            + row['text'] + ' Do not talk about looks, health, family or private life.')
