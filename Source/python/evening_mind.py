"""Her opinions stay the same all evening, unless somebody changed her mind. Switch OFF to leave the old notes.

Nothing personal is kept. The snapshot lives only until the show ends.
"""
ON = True
_snap = {}                       # key -> (text, level, moved)


def enabled():
    return bool(ON)


def clear():
    _snap.clear()


def begin():
    """Remember what she thinks at the start of this evening."""
    clear()
    if not enabled():
        return 0
    try:
        from Brain import character
        for o in character.every():
            _snap[o.key] = (o.text, o.level, o.moved())
    except Exception:
        pass
    return len(_snap)


def note(text):
    """A note when this message asks about something she already thinks."""
    if not enabled() or not _snap:
        return ''
    try:
        from Brain import character
        found = character.about(text, 1)
    except Exception:
        return ''
    if not found:
        return ''
    o = found[0]
    old = _snap.get(o.key)
    if not old:
        return ''
    if o.moved() > old[2]:
        return ''                # somebody changed her mind, with a reason
    return ('Your opinion about this is still: ' + old[0] +
            '. Keep it for the whole evening, unless a real new reason changed your mind. Say it in new words.')
