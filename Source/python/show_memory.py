"""Who asked what, inside one show. Switch OFF to stop it.

Nothing is kept after the show. Nothing personal. A name and a short public question only.
"""
import re
from collections import OrderedDict

ON = True
MOST = 80
PERSONAL = re.compile(
    r'\b(?:address|phone|password|health|ill|sick|family|mother|father|live[sd]? where|home town|real name)\b',
    re.I,
)

_rows = OrderedDict()        # user -> list of short questions


def enabled():
    return bool(ON)


def clear():
    _rows.clear()


def note(user, text):
    if not enabled():
        return False
    user = str(user or '').strip()[:40]
    text = ' '.join(str(text or '').split())
    if not user or not text or PERSONAL.search(text) or len(text) > 140:
        return False
    if '?' not in text and not text.lower().startswith(('what', 'why', 'how', 'who', 'when', 'where')):
        return False
    rows = _rows.setdefault(user.lower(), [])
    rows.append(text)
    del rows[:-4]
    while len(_rows) > MOST:
        _rows.popitem(last=False)
    return True


def asked(user):
    return list(_rows.get(str(user or '').lower(), ()))


def recall(user):
    """A note for her, or ''."""
    rows = asked(user)
    if not rows:
        return ''
    return 'Earlier in this show ' + user + ' asked: ' + rows[-1]
