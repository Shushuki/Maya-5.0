"""Date, weather, appointments and what is planned. Parts are added in PARTS, so mail and calendar can join later."""
import asyncio
import re
from datetime import datetime,timedelta
import aiohttp
import appointments
import clock
import gcal
import gmail
import reminders
from config import env,title
from plugins_text import you

SKY = {0:'clear',1:'mostly clear',2:'partly cloudy',3:'cloudy',45:'foggy',48:'foggy with rime',51:'drizzling lightly',53:'drizzling',55:'drizzling heavily',
       56:'freezing drizzle',57:'freezing drizzle',61:'raining lightly',63:'raining',65:'raining heavily',66:'freezing rain',67:'heavy freezing rain',71:'snowing lightly',
       73:'snowing',75:'snowing heavily',77:'snow grains',80:'light rain showers',81:'rain showers',82:'heavy rain showers',85:'light snow showers',86:'heavy snow showers',
       95:'thunderstorms',96:'thunderstorms with hail',99:'thunderstorms with hail'}
SNOW = {71,73,75,77,85,86}
_place = {}

async def _get(url,params):
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as client:
        async with client.get(url,params=params) as r:
            r.raise_for_status()
            return await r.json()

class Unknown(ValueError):
    pass

def best(found,city):
    """A town in Norway with exactly this name comes first, unless a world city shares it."""
    home = next((p for p in found if p.get('country_code')=='NO' and p['name'].casefold()==city.casefold()),None)
    return home if home and (found[0].get('population') or 0)<1_000_000 else found[0]

async def forecast(city=None):
    """Only the name of the city goes to Open-Meteo. No account, no position from the PC."""
    asked,city = city,city or env('CITY','Brumunddal')
    if city not in _place:
        found = (await _get('https://geocoding-api.open-meteo.com/v1/search',dict(name=city,count=10))).get('results')
        if not found:
            raise Unknown(city)
        _place[city] = best(found,city)
    place = _place[city]
    data = await _get('https://api.open-meteo.com/v1/forecast',dict(latitude=place['latitude'],longitude=place['longitude'],timezone='auto',forecast_days=2,
        wind_speed_unit='ms',current='temperature_2m,weather_code,wind_speed_10m',
        daily='weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum,wind_gusts_10m_max'))
    abroad = asked and place.get('country_code')!='NO' and place.get('country')
    return place['name']+(', '+place['country'] if abroad else ''),data

def degrees(n):
    n = round(n)
    return f"{'minus ' if n<0 else ''}{abs(n)}"

def weather_words(name,data,day=0):
    d = {k:v[day] for k,v in data['daily'].items()}
    low,high = d['temperature_2m_min'],d['temperature_2m_max']
    span = f"{degrees(low)} degrees" if round(low)==round(high) else f"between {degrees(low)} and {degrees(high)} degrees"
    if day:
        sky = SKY.get(d['weather_code'],'changeable')
        sky = {'drizzling':'drizzle','raining':'rain','snowing':'snow'}.get(sky.split()[0],None) or sky
        text = f"Tomorrow in {name}: {sky}, {span}."
    else:
        now = data['current']
        text = f"In {name} it is {degrees(now['temperature_2m'])} degrees and {SKY.get(now['weather_code'],'changeable')}. Today {span}."
    chance = d.get('precipitation_probability_max')
    if chance is not None and chance>=30:
        text += f" {round(chance)} percent chance of {'snow' if d['weather_code'] in SNOW else 'rain' if low>1 else 'rain or snow'}."
    if (d.get('wind_gusts_10m_max') or 0)>=14:
        text += f" Strong gusts, up to {round(d['wind_gusts_10m_max'])} metres per second."
    if low<=0 and (d.get('precipitation_sum') or 0)>=.2:
        text += ' It may be slippery.'
    return text

async def weather(day=0,city=None):
    try:
        return weather_words(*await (forecast(city) if city else forecast()),day)
    except Unknown:
        return f'I do not know a place called {city or env("CITY","Brumunddal")}.'
    except (aiohttp.ClientError,asyncio.TimeoutError,ValueError,KeyError,IndexError,TypeError):
        return 'I could not get the weather.'

async def planned(day=0):
    now = datetime.now()
    date = (now+timedelta(days=day)).date()
    rows = [(datetime.fromtimestamp(r['due']),r) for r in reminders.items() if r['kind'] in ('alarm','reminder')]
    rows = [(at,r) for at,r in rows if at.date()==date]
    when = 'tomorrow' if day else 'left today'
    if not rows:
        return f'No reminders {when}.'
    things = [f"{at:%H:%M}, {you(r['text']) if r['text'] else 'alarm'}" for at,r in rows[:6]]
    more = f' And {len(rows)-6} more.' if len(rows)>6 else ''
    return f"{len(rows)} reminder{'s' if len(rows)!=1 else ''} {when}: "+'; '.join(things)+'.'+more

async def appointed(day=0):
    if not gcal.ready():
        return ''
    now = datetime.now()
    start = now.replace(hour=0,minute=0,second=0,microsecond=0)+timedelta(days=day)
    try:
        rows = await gcal.events(start if day else now,start+timedelta(days=1))
    except gcal.Problem as exc:
        return 'About your calendar: '+str(exc)
    when = 'tomorrow' if day else 'today'
    if not rows:
        return f'No appointments {when}.'
    return f"{len(rows)} appointment{'s' if len(rows)!=1 else ''} {when}: "+appointments.listing(rows,limit=5)

async def mailed(day=0):
    if day or not gcal.ready('mail'):
        return ''
    try:
        rows,more,_ = await gmail.search(gmail.NEW.replace('3d','1d')+' category:primary')
    except gcal.Problem as exc:
        return 'About your mail: '+str(exc)
    if not rows:
        return 'No new mail.'
    gmail.remember(rows)
    return f"{len(rows)}{' or more' if more else ''} new mail{'s' if len(rows)!=1 else ''}, from {gmail.people(rows)}."

PARTS = [weather,appointed,planned,mailed]

def greeting(now):
    return 'Good morning' if 4<=now.hour<12 else 'Good afternoon' if now.hour<18 else 'Good evening'

async def text(day=0,now=None):
    now = now or datetime.now()
    date = now+timedelta(days=day)
    stamp = f"{clock.DAYS[date.weekday()].title()} {date.day} {clock.MONTHS[date.month-1].title()}"
    head = f"Tomorrow is {stamp}." if day else f"{greeting(now)}, {title()}. It is {stamp}, {now:%H:%M}."
    try:
        import calm_day
        if calm_day.enabled() and not day:
            return await calm_day.text(day,now)
    except Exception:
        pass
    parts = await asyncio.gather(*(part(day) for part in PARTS),return_exceptions=True)
    return ' '.join([head,*(p for p in parts if isinstance(p,str) and p)])

BRIEF = r'(?:(?:my|the|a|your) )?(?:(?:morning|daily|day) )?(?:briefing|brief|overview|rundown)'
def parse(s):
    low = re.sub(r',? (?:maya|sir)$','',s.lower()).strip(' .!,')
    if re.fullmatch(r"(?:a )?(?:very )?good morning|"+r"(?:(?:give|read|tell)(?: me)? |start |play )?"+BRIEF+r"(?: please| now)?|brief me|what(?:'s| is| does) my day(?: look)?(?: like)?|how does (?:my day|today) look|what(?:'s| is) (?:happening|planned|up|on) today|what do i have today",low):
        return 'briefing',dict(day='today')
    if re.fullmatch(r"(?:what does|how does|what(?:'s| is)) (?:tomorrow|my day tomorrow)(?: look)?(?: like)?|"+r"(?:(?:give|read|tell)(?: me)? )?"+BRIEF+r" for tomorrow|what(?:'s| is) (?:happening|planned|on) tomorrow|what do i have tomorrow",low):
        return 'briefing',dict(day='tomorrow')
    m = re.fullmatch(r"(?:what(?:'s| is| will)|how(?:'s| is)) (?:the )?weather(?: (?:be|look))?(?: like)?(?: (today|tomorrow|now|right now|outside))?|(?:is it (?:cold|warm|raining|snowing|(?:going to|gonna) (?:rain|snow|be (?:cold|warm)))|will it (?:rain|snow|be (?:cold|warm))|(?:will there be|is there going to be|is there) (?:any |much |a lot of )?(?:rain|snow|wind)|do i need (?:a jacket|an umbrella))(?: (today|tomorrow|now|outside))?",low)
    if m:
        return 'home_weather',dict(day='tomorrow' if 'tomorrow' in (m[1],m[2]) else 'today')
    m = re.fullmatch(r"(?:(?:what(?:'s| is| will)|how(?:'s| is)) (?:the )?(?:weather|forecast|temperature)(?: (?:be|look))?(?: like)?|(?:the )?(?:weather|forecast)|how (?:cold|warm) is it|(?:is|will) it (?:be )?(?:cold|warm|rain(?:ing)?|snow(?:ing)?))(?: (today|tomorrow|now|right now))? (?:in|for|at) ([^\W\d_][\w' .-]{1,40}?)(?: (today|tomorrow|now|right now))?",low)
    if m and not re.search(r'\b(?:next|this|on|monday|tuesday|wednesday|thursday|friday|saturday|sunday|week|weekend|morning|evening|night|january|february|march|april|may|june|july|august|september|october|november|december|general|space|here|home|my)\b',m[2]):
        return 'home_weather',dict(day='tomorrow' if 'tomorrow' in (m[1],m[3]) else 'today',city=m[2].strip().title())
    m = re.fullmatch(r'(?:(?:give|read|tell)(?: me)? |start |brief )?(?:me )?(?:'+BRIEF+r' )?(.+)',low)
    if m and re.search(r'\b(?:briefing|brief)\b',low):
        found = clock.when(m[1],alarm=True)
        if found and found[1] is not None:
            return 'set_reminder',dict(kind='briefing',due=found[0].timestamp(),repeat=str(found[1]))
    if re.fullmatch(r'(?:cancel|stop|turn off|delete)(?: my| the)?(?: (?:morning|daily|automatic))? briefings?',low):
        return 'cancel_reminder',dict(which='all briefing')
    return None
