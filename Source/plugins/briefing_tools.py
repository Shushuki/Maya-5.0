import re
import briefing
from registry import jarvis_tool,schema,choice

DAY = choice('today','tomorrow')
# A model often fills in every field: city '' or null, day 'now'. That is no reason to fail, so the tool sorts it out itself.
LOOSE = lambda text: dict(type=['string','null'],maxLength=200,description=text)
HOME = re.compile(r"(?:none|null|n/?a|unknown|undefined|default|local|home|here|(?:at |my |your |the |user'?s? )*(?:home ?(?:city|town)?|city|town|place|area|location|current location)|current location)?",re.I)

@jarvis_tool('briefing','Date, weather at home and reminders for today or tomorrow.',schema(day=DAY),'low')
async def brief(day='today'):
    return await briefing.text(day=='tomorrow')

@jarvis_tool('home_weather','Weather today or tomorrow. Give city only when the user names a place. Without it, the home city from the settings is used, so never ask the user for a city.',
             schema(day=LOOSE('today or tomorrow'),city=LOOSE('Only a place the user named')),'low')
async def home_weather(day='today',city=None):
    day = (day or 'today').strip().lower()
    if day not in ('','today','tomorrow','now','right now','current','currently','tonight','this morning','this afternoon','this evening'):
        return 'I only have the weather for today and tomorrow.'
    city = (city or '').strip(' .?!')
    return await briefing.weather(day=='tomorrow',None if HOME.fullmatch(city) else city)

def parse(text: str):
    return None
