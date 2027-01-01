"""Moods show in how long she speaks. Switch OFF to leave length as it was.

Short when annoyed, longer when excited. The length changes slowly. A mood never makes her mean.
"""
import time

ON = True
STAYS = 90                       # seconds before the spoken length may change

_now = dict(kind='', at=0.)


def enabled():
    return bool(ON)


def clear():
    _now['kind'], _now['at'] = '', 0.


def _name(mood):
    if mood is None:
        return ''
    name = getattr(mood, 'name', '') or ''
    if name:
        return name
    if hasattr(mood, 'strong'):
        return mood.strong() or ''
    return ''


def want(mood):
    """'short', 'long', or '' for the usual length."""
    name = _name(mood)
    if name in ('competitive', 'frustrated', 'frustration', 'bored', 'boredom'):
        return 'short'
    if name in ('excited', 'energy', 'playful', 'amusement'):
        return 'long'
    return ''


def length(mood, now=None):
    """The length that counts now. It stays for STAYS seconds, so she does not jump."""
    if not enabled():
        return ''
    now = time.monotonic() if now is None else now
    wish = want(mood)
    if not _now['kind']:
        _now['kind'], _now['at'] = wish, now
        return wish
    if wish != _now['kind'] and now - _now['at'] >= STAYS:
        _now['kind'], _now['at'] = wish, now
    return _now['kind']


def size(kind, mood, usual):
    """A size name, or the usual one when the mood does not change length."""
    how = length(mood)
    if how == 'short' and kind in ('reply', 'react', 'go_on', 'change'):
        return 'brief' if usual in ('thought', 'reply', 'story') else usual
    if how == 'long' and kind in ('reply', 'go_on', 'change') and usual in ('reply', 'reaction', 'brief'):
        return 'thought'
    return usual


def note():
    """A note for the brain. Never mean because of a mood."""
    if not enabled():
        return ''
    how = _now['kind']
    if how == 'short':
        return 'You are a bit short right now. Use fewer words. Stay dry, never mean.'
    if how == 'long':
        return 'You are lively right now. You may use a few more words. Stay friendly, never mean.'
    return 'A mood never makes you mean.'
