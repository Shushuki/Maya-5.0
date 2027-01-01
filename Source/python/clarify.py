"""When she does not understand, she asks one short question, not a guess. Switch OFF to leave the old path."""
import re

ON = True
UNCLEAR = re.compile(
    r"^(?:\?+|huh+|hm+|uh+|erm+|what\??|asdf+|qwer+|zxcv+|\.+|…+|idk|dunno|something)$",
    re.I,
)
MUMBLE = re.compile(r"^[^aeiouy\s]{4,}$", re.I)


def enabled():
    return bool(ON)


def unclear(text):
    text = ' '.join(str(text or '').split()).strip(' .!')
    if not text:
        return True
    if UNCLEAR.fullmatch(text) or MUMBLE.fullmatch(text):
        return True
    words = text.split()
    return len(words) == 1 and len(words[0]) <= 2 and words[0].lower() not in ('ok', 'no', 'hi', 'yo', 'go')


def question(text=''):
    """One short question, never a guess."""
    if not enabled():
        return ''
    return 'What did you mean?'


def note(text):
    if enabled() and unclear(text):
        return 'You did not understand that. Ask one short question. Do not guess what they meant.'
    return ''
