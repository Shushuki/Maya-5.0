"""She may disagree with Robin in a friendly way, and give a reason. Switch OFF to leave the old notes.

This does not change her personality file, her voice or her AI model.
"""
import re

ON = True
ASKS = re.compile(
    r"\b(?:what do you think|do you agree|don't you think|is(?:n't| not) it|right\?|your opinion|your take)\b",
    re.I,
)


def enabled():
    return bool(ON)


def note(text, who=''):
    """A note when Robin asks what she thinks, or states a view."""
    if not enabled():
        return ''
    text = str(text or '')
    if who and who != 'Robin':
        return ''
    if ASKS.search(text) or (text.endswith('?') and re.search(r'\b(?:better|worse|best|worst|like|hate)\b', text, re.I)):
        return ('If you see it differently, say so in a friendly way and give one reason. '
                'Do not agree just to be pleasant. A fact stays a fact.')
    if who == 'Robin' and re.search(r'\b(?:i think|i believe|in my opinion)\b', text, re.I):
        return ('Robin gave a view. You may agree or disagree. If you disagree, be friendly and give one reason.')
    return ''


# Places in the present instructions that make her agree too fast. For the handover, not spoken.
TOO_FAST = (
    ('code/Source/python/character.py', 'MOVES further', 'Agree, and take it two steps too far.'),
    ('code/Source/python/character.py', 'SOFT', 'you are right / fair point are treated as soft talk, so a real agreement can be cut even when it is honest.'),
    ('code/Source/python/conversation.py', 'Plan.how', 'Robin asks you to do this. Do exactly that now.'),
    ('code/Source/python/director.py', 'GENTLE', 'Answer exactly this message, plainly and in a friendly way.'),
)
