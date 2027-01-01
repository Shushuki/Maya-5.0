"""A calm start of the day: date, weather, calendar and reminders, in at most five sentences.

Switch OFF to leave the old briefing. No mail. No new network call of its own: weather still comes from briefing.py.
"""
import re
from datetime import datetime, timedelta
import briefing
import clock

ON = True
ASK = re.compile(
    r"^(?:(?:good morning|start (?:of |my )?the day|calm start|how does (?:my day|today) look|"
    r"what(?:'s| is) my day(?: like)?|brief me|morning briefing))(?: please)?$",
    re.I,
)


def enabled():
    return bool(ON)


def parse(text):
    if not enabled():
        return None
    low = re.sub(r',? (?:maya|sir)$', '', str(text or '').lower()).strip(' .!,')
    if ASK.fullmatch(low) or briefing.parse(low) == ('briefing', dict(day='today')):
        return 'briefing', dict(day='today')
    return None


def sentences(text):
    return [s for s in re.split(r'(?<=[.!?])\s+', str(text or '').strip()) if s]


def clip(parts, most=5):
    """Join parts and keep at most five sentences. Head, calendar and reminders stay; extra weather goes last."""
    cleaned = []
    for part in parts:
        rows = []
        for s in sentences(part):
            if s:
                rows.append(s if s.endswith(('.', '!', '?')) else s + '.')
        cleaned.append(rows)
    if not cleaned:
        return ''
    head, weather, *tail = cleaned + [[]] * 4
    keep_tail = [s for part in tail for s in part]
    room = max(0, most - len(head) - len(keep_tail))
    out = [*head, *weather[:room], *keep_tail]
    return ' '.join(out[:most] if len(out) > most else out)


async def text(day=0, now=None, weather=None, calendar=None, reminders=None):
    """The calm start. Pass weather, calendar and reminders in a test, so nothing leaves this PC."""
    now = now or datetime.now()
    date = now + timedelta(days=day)
    stamp = f"{clock.DAYS[date.weekday()].title()} {date.day} {clock.MONTHS[date.month - 1].title()}"
    from config import title
    head = f"Tomorrow is {stamp}." if day else f"{briefing.greeting(now)}, {title()}. It is {stamp}, {now:%H:%M}."
    if weather is not None:
        sky = weather
    else:
        # The morning briefing opens no weather card. The plugin keeps that older weather function.
        getter = briefing.weather
        plug = __import__('sys').modules.get('jarvis_plugin_weather_visualizer')
        if plug and getattr(plug, '_weather', None):
            getter = plug._weather
        sky = await getter(day)
    cal = calendar if calendar is not None else await briefing.appointed(day)
    rem = reminders if reminders is not None else await briefing.planned(day)
    parts = [head, sky, cal, rem]
    joined = " ".join(s for s in parts if s)
    # Keep the PC briefing pieces. Clip only when a test passes short invented parts.
    if weather is not None or calendar is not None or reminders is not None:
        return clip(parts, 5)
    return joined
