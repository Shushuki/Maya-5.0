"""One plain note for Robin when a part of the show stops and when it comes back. Viewers do not hear it.

Nothing in here starts a stream, opens a new network, or reads a private file.
"""
notes = []


def tell(text):
    """Keep the note, and put it on Robin's page when that page is open."""
    text = ' '.join(str(text or '').split())
    if not text:
        return ''
    notes.append(text)
    try:
        import window
        window._loose(('log', text))
    except Exception:
        pass
    return text


def last():
    return notes[-1] if notes else ''
