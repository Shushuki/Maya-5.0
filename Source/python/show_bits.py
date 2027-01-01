"""Eight show segments that need no game. Data and rules only. Switch OFF to leave them out."""
ON = True

def enabled():
    return bool(ON)

# Each segment: start, steps, chat, end, nobody. No finished jokes.
BITS = dict(
    silly_court=dict(
        start='Open a silly court. Name one ordinary accused thing and the charge, in one sentence.',
        steps=(
            'Read the charge again in plain words. Ask chat to type 1 for guilty or 2 for not guilty.',
            'Give one piece of pretend evidence that is far too small. Ask if anyone has a better one.',
            'Give the verdict from the votes, or from your own view if nobody voted. Add a silly punishment that hurts nobody.',
        ),
        chat='Chat votes 1 or 2, or writes one short reason.',
        end='Close the court in one sentence and leave the subject.',
        nobody='If nobody writes, give the verdict yourself and close the court.',
        needs_chat=True,
        subjects=('the snooze button','the shopping bag that splits','the pen that only works uphill','Monday morning','the last biscuit'),
    ),
    truths=dict(
        start='Offer two truths and a lie about one ordinary subject. Do not say which is the lie yet.',
        steps=(
            'Ask chat to type 1, 2 or 3 for the lie.',
            'Wait for votes. Then say which one was the lie, and one true detail about the subject.',
            'Ask chat for one new true thing about the same subject, or move on.',
        ),
        chat='Chat types 1, 2 or 3.',
        end='Name the lie, thank the votes, and stop.',
        nobody='If nobody writes, reveal the lie yourself and stop.',
        needs_chat=True,
        subjects=('honey and bees','the moon','paper maps','cats','old clocks'),
    ),
    snack=dict(
        start='Ask chat to name a snack. Rate the idea of it, not a real person.',
        steps=(
            'If a snack was named, give a score from 1 to 10 and one reason.',
            'Ask whether the score is too kind or too mean.',
            'Give a final score and one rival snack.',
        ),
        chat='Chat names a snack or argues the score.',
        end='Lock the score and leave snacks.',
        nobody='If nobody names a snack, pick one ordinary snack, rate it, and stop.',
        needs_chat=False,
        subjects=('toast with jam','cold pizza','apple slices','salty popcorn','plain rice'),
    ),
    unpopular=dict(
        start='Give one unpopular opinion about an ordinary subject, and one reason.',
        steps=(
            'Ask chat to agree or disagree in a few words.',
            'Answer one reply. Stay with the subject.',
            'Say whether chat moved you, or not, and why.',
        ),
        chat='Chat agrees, disagrees, or gives a reason.',
        end='Keep or change the opinion in one sentence. Then stop.',
        nobody='If nobody writes, restate the opinion once and stop.',
        needs_chat=False,
        subjects=('breakfast rules','window seats','quiet carriages','soup as a meal','umbrellas'),
    ),
    choose=dict(
        start='Begin a short invented story. Stop at a fork with two doors or two roads.',
        steps=(
            'Ask chat to type 1 or 2 for the path.',
            'Follow the chosen path, or pick one if nobody voted. Stop at a second small fork.',
            'End the story in two sentences. No real people.',
        ),
        chat='Chat types 1 or 2.',
        end='Close the story. Do not start a second one at once.',
        nobody='If nobody writes, pick a path yourself and finish the story.',
        needs_chat=True,
        subjects=('a locked library at night','a bus that skips a stop','a map with one blank town','a parcel with no name','a lighthouse with two lamps'),
    ),
    mystery=dict(
        start='Give a daily mystery: one ordinary puzzle with a fair answer. No crime and no tragedy.',
        steps=(
            'Give the first clue.',
            'Give a second clue. Ask chat for a guess.',
            'Give the answer and why it fits.',
        ),
        chat='Chat guesses in a few words.',
        end='Say the answer even if nobody guessed, then stop.',
        nobody='If nobody writes, give both clues and the answer yourself.',
        needs_chat=False,
        subjects=('the missing teaspoon','the clock that jumped an hour','the letter with no stamp','the plant that leaned to the hall','the song that stops at the same word'),
    ),
    advice=dict(
        start='Ask chat to name a fictional character and a small problem. No real people.',
        steps=(
            'If a character was named, give one piece of advice in two sentences.',
            'Ask if the advice is too kind or too strict.',
            'Give a shorter second try, or keep the first.',
        ),
        chat='Chat names a fictional character and a small problem.',
        end='Stop after the advice. Do not invent a private life for a real person.',
        nobody='If nobody writes, pick a fictional character yourself, give advice, and stop.',
        needs_chat=False,
        subjects=('a dragon who lost a library card','a knight afraid of geese','a robot who cannot whistle','a pirate who hates maps','a wizard late for tea'),
    ),
    awards=dict(
        start='Open a tiny award show for ordinary things from this evening. No real person\'s looks or private life.',
        steps=(
            'Name one award and ask chat to nominate.',
            'Read at most three nominations that are safe. Pick a winner.',
            'Give a second small award, or close the show.',
        ),
        chat='Chat nominates an ordinary thing, a snack, a film, or a moment from the show.',
        end='Thank the nominees and close the awards.',
        nobody='If nobody writes, give two awards yourself for ordinary things, then stop.',
        needs_chat=False,
        subjects=('best quiet snack','best excuse for being late','best bus seat','best rainy sound','best tiny victory'),
    ),
)

def as_plan():
    """The same shape as show_plan.SEGMENTS."""
    out = {}
    for name, bit in BITS.items():
        steps = (bit['start'],) + tuple(bit['steps']) + (bit['end'] + ' ' + bit['nobody'],)
        out[name] = (2, bit['needs_chat'], steps)
    return out

def subjects():
    return {name: list(bit['subjects']) for name, bit in BITS.items()}

_MORE = None

def more_questions():
    """The 200 extra subjects, as questions without the question mark, for chatting. Read once."""
    global _MORE
    if _MORE is not None:
        return list(_MORE)
    import json
    from pathlib import Path
    try:
        rows = json.loads(Path(__file__).with_name('subjects_more.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        _MORE = []
        return []
    out = []
    for row in rows:
        if isinstance(row, dict) and isinstance(row.get('question'), str) and row['question'].endswith('?'):
            out.append(row['question'].rstrip('?').lower())
    _MORE = out
    return list(_MORE)
