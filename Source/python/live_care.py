"""TikTok-only health, turn handling and solo direction. No audio or account access."""
import asyncio
import re
import time
from collections import deque

HELLO = re.compile(r'(?:hi+|hey+|hello+|yo|hei+|heisann|hallo|god morgen|good morning)(?:[, ]+maya)?[!,. ?]*', re.I)
QUESTION = re.compile(r'(?:how|what|why|where|when|who|which|are you|do you|can you|have you|hva|hvem|hvor|hvordan|hvorfor|har du|er du|kan du|går det)\b', re.I)


def intent(text):
    text = text.strip()
    if HELLO.fullmatch(text):
        return 'hello'
    if text.endswith('?') or QUESTION.match(text):
        return 'question'
    if re.fullmatch(r'(godt nytt ?år|happy new year|merry christmas|god jul|happy birthday)(?: maya)?[!. ]*',text,re.I):
        return 'wish'
    return ''


def guidance(text):
    return {
        'hello': 'Greet this person briefly in English. Invite them into the current conversation with one concrete detail.',
        'question': 'Answer the actual question in your first sentence, in English even for Norwegian. Then give one specific reason or example if useful.',
        'wish': 'Return the same holiday or birthday wish warmly in English. Keep it short.',
    }.get(intent(text), 'Respond to one specific thing they said, in English. Give an opinion or build on their point.')


# The speaker improvises from premises, never from invented viewer history.
PREMISES = (
    'You get one reset button in a racing game, but your opponent chooses when to press it. Pick a strategy and defend it.',
    'Two players are stuck on the final boss. One knows the mechanics, one makes everyone laugh. Choose who leads the next attempt.',
    'Make a case for the worst possible superpower that would still be worth having. Give a scene where it actually saves the day.',
    'You can hear the background music in real life. Describe the precise moment it changes and what you do next.',
    'Pitch an absurd speedrun category for an ordinary errand. Give it one rule that creates a genuine dilemma.',
    'Imagine a horror game where the monster can only find you when you lie. Show the first awkward choice.',
    'Defend one unpopular opinion about skipping cutscenes. Give the strongest objection a fair shot.',
    'Invent a tiny mystery on a night drive. Give one clue and commit to a theory.',
    'Choose the one game mechanic you would bring into real life. Explain who immediately abuses it.',
    'Would you rather stream with a ten second delay on your voice or on your controls? Pick one and give a vivid example.',
    'Imagine you are the final boss and the player keeps leaving to do side quests. Pitch your next move.',
    'Pick the one sound that gives away a terrible teammate before the match starts. Act out the moment in words.',
)


def follow_up(choice, look, beats):
    """Keep the setup for one more beat only when the floor is free."""
    if (choice == 'change' and look.topic and beats == 1 and not
            (look.asked or look.running or look.waiting or look.event or look.due or look.typing)):
        return 'go_on'
    return choice


class Health:
    """Only fixed labels and timings reach the operator, never viewer messages."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.phase = 'Starting'
        self.since = time.monotonic()
        self.history = deque(maxlen=5)
        self.dropped = 0

    def set(self, phase):
        if self.phase != phase:
            self.phase, self.since = phase, time.monotonic()

    def issue(self, label):
        if self.history and self.history[-1][1] == label and time.monotonic()-self.history[-1][0] < 10:
            return
        self.history.append((time.monotonic(), label, time.strftime('%H:%M:%S')))
        try:
            import activity
            activity.event('tiktok_health', label)
        except Exception:
            pass

    def describe(self, paused, pending):
        phase = 'Paused' if paused else self.phase
        age = int(time.monotonic()-self.since)
        if not paused and age >= 15 and phase != 'Listening':
            phase += f' ({age//5*5}s)'
        last = f' | {self.history[-1][2]} {self.history[-1][1]}' if self.history else ''
        return f'{phase} | {pending} queued | {self.dropped} skipped{last}'


health = Health()


async def supervise(run, ended, report, sleep=asyncio.sleep):
    """Restart only the event reader. Keep the room, combos and chat alive."""
    delay = 2
    while not ended():
        started = time.monotonic()
        try:
            await run()
            reason = 'Reader exited'
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            reason = 'Reader error ' + type(exc).__name__
        if ended():
            return
        if time.monotonic()-started > 120:
            delay = 2
        report(reason, delay)
        await sleep(delay)
        delay = min(60, delay*2)


async def bounded(work, limit, label):
    try:
        return await asyncio.wait_for(work, timeout=limit)
    except asyncio.TimeoutError:
        health.issue(label)
        raise
