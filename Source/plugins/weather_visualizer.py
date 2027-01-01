"""The weather as a card on the page, with a moving sky: sun, moon, clouds, fog, rain, snow or lightning.

The questions, the home city and the spoken sentence stay those of briefing.py. This adds the figures for the card, and a few more sentences
such as "Show me the weather in Tokyo". Data: Open-Meteo.com, no key. Only the name of the city and its position go there.
The page gets a 'visualizer' message with mode 'weather'. A new question changes the card that is open. Without a page, or on the phone,
everything goes as before. interface: noctilux-preview/live-src/weather.js draws it."""
import asyncio
import re
import time
import agent
import aiohttp
import briefing
import journal
import mind
import phrases
import registry
import sfx
import visual
import weather_truth
from config import env

# WMO code: what the sky looks like, how much of it is cloud (0-1), and how hard it falls (0-1)
SCENE = {0:('clear',0,0),1:('clear',.25,0),2:('clouds',.55,0),3:('clouds',1,0),45:('fog',.9,.6),48:('fog',.9,.8),
         51:('rain',.9,.15),53:('rain',.95,.25),55:('rain',1,.4),56:('rain',.9,.2),57:('rain',1,.4),61:('rain',.95,.4),63:('rain',1,.65),65:('rain',1,1),66:('rain',.95,.45),67:('rain',1,.9),
         71:('snow',.9,.3),73:('snow',.95,.6),75:('snow',1,1),77:('snow',.9,.35),80:('rain',.65,.4),81:('rain',.8,.7),82:('rain',1,1),85:('snow',.7,.45),86:('snow',.95,.9),
         95:('storm',1,.7),96:('storm',1,.85),99:('storm',1,1)}        # below .9 the sun or the moon looks through, as it does with showers
CURRENT = 'temperature_2m,relative_humidity_2m,apparent_temperature,is_day,weather_code,wind_speed_10m,wind_direction_10m'
DAILY = ('weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum,wind_gusts_10m_max,'
         'relative_humidity_2m_mean,wind_speed_10m_max,wind_direction_10m_dominant')
WRONG = (aiohttp.ClientError,asyncio.TimeoutError,ValueError,KeyError,IndexError,TypeError)
asked = {}               # the city and the day of the card, for "update the weather"

async def look(city):
    """(place, forecast), with the figures for the card."""
    name = city or env('CITY','Brumunddal')
    if name not in briefing._place:
        # "London, UK" is not in the list of places, "London" is. The card shows which one it became.
        for words in dict.fromkeys((name,name.split(',')[0].strip())):
            found = words and (await briefing._get('https://geocoding-api.open-meteo.com/v1/search',dict(name=words,count=10))).get('results')
            if found:
                briefing._place[name] = briefing.best(found,words)
                break
        else:
            raise briefing.Unknown(name)
    place = briefing._place[name]
    return place,await briefing._get('https://api.open-meteo.com/v1/forecast',dict(latitude=place['latitude'],longitude=place['longitude'],timezone='auto',
        forecast_days=2,wind_speed_unit='ms',current=CURRENT,daily=DAILY))

def number(n):
    return round(n) if isinstance(n,(int,float)) else None

def figures(place,data,day):
    """What the card shows. A figure that Open-Meteo left out is None, never a guess."""
    now,d = data['current'],{k:v[day] for k,v in data['daily'].items()}
    code = int((d if day else now)['weather_code'])
    sky,cloud,power = SCENE.get(code,('clouds',.7,0))
    wind,way = (d.get('wind_speed_10m_max'),d.get('wind_direction_10m_dominant')) if day else (now.get('wind_speed_10m'),now.get('wind_direction_10m'))
    return dict(code=code,sky=sky,cloud=cloud,power=power,words=briefing.SKY.get(code,'changeable'),night=not day and now.get('is_day')==0,
        temp=number(d['temperature_2m_max'] if day else now['temperature_2m']),feels=None if day else number(now.get('apparent_temperature')),
        low=number(d['temperature_2m_min']),high=number(d['temperature_2m_max']),humidity=number(d.get('relative_humidity_2m_mean') if day else now.get('relative_humidity_2m')),
        wind=round(wind,1) if isinstance(wind,(int,float)) else None,way=number(way),chance=number(d.get('precipitation_probability_max')),
        at='' if day else str(now.get('time',''))[11:16])

def card(number_,title,day,loading=False,where='',**more):
    return dict(id=number_,mode='weather',title=visual.cut(title,80),where=visual.cut(where,100),day='tomorrow' if day else 'today',loading=loading,
                items=[],points=[],text='',best=None,reason='',url='',source='',save='' if loading else visual.place(),**more)

def note(c):
    rows = [f"# Weather in {c['title']}",'',f"{c['day'].title()}{' at '+c['at'] if c['at'] else ''}: {c['words']}.",'']
    rows += [f'- {name}: {c[key]}{unit}' for name,key,unit in (('Temperature','temp',' °C'),('Feels like','feels',' °C'),('Lowest','low',' °C'),('Highest','high',' °C'),
             ('Humidity','humidity',' %'),('Wind','wind',' m/s'),('Chance of rain or snow','chance',' %')) if c[key] is not None]
    return '\n'.join([*rows,'','Source: https://open-meteo.com/',''])

async def send(emit,data):
    try:
        await emit('visualizer',data)
    except (ConnectionError,RuntimeError):
        pass                                         # a page that just closed never breaks the answer

def said(place,city,data,day):
    """The sentence of the briefing. Humidity and wind only when the user asked about them."""
    abroad = city and place.get('country_code')!='NO' and place.get('country')
    text = briefing.weather_words(place['name']+(', '+place['country'] if abroad else ''),data,day)
    row = journal.current.get()
    if row and re.search(r'\b(?:humid|humidity|wind|windy|report|conditions)\b',row.text,re.I):
        c = figures(place,data,day)
        parts = [f"humidity {c['humidity']} percent"]*(c['humidity'] is not None)+[f"wind {c['wind']:g} metre{'' if c['wind']==1 else 's'} per second"]*(c['wind'] is not None)
        if parts:
            text += ' '+', '.join(parts).capitalize()+'.'
    return text

_weather = briefing.weather                          # stays in briefing.PARTS: the morning briefing opens no card
async def weather(day=0,city=None):
    emit = visual.out.get()
    if emit is None or registry.away():
        return await _weather(day,city)
    day = int(bool(day))
    home = city or env('CITY','Brumunddal')
    # The card that is open keeps what it shows until the new weather is there
    fresh = not (visual.current and visual.current['mode']=='weather')
    if fresh:
        visual._number += 1
        visual.current = card(visual._number,home,day,True)
        await send(emit,visual.current)
        sfx.play('scan')
    mine = visual.current['id']
    try:
        place,data = await look(city)
        text = said(place,city,data,day)
        where = ', '.join(dict.fromkeys(p for p in (place.get('admin1'),place.get('country')) if p and p!=place['name']))
        new = card(mine,place['name'],day,where=where,**figures(place,data,day))
    except BaseException as exc:                     # also when the user says stop
        if fresh:
            await visual.shut(emit,mine)
        if isinstance(exc,briefing.Unknown):
            return f'I do not know a place called {home}.'
        if isinstance(exc,WRONG):
            return 'I could not get the weather.'
        raise
    visual.kept[:] = [k for k in visual.kept if k['id']!=mine][-5:]+[dict(id=mine,title='Weather in '+new['title'],text=note(new),when=time.time())]
    if visual.current and visual.current['id']==mine:                        # not when it was closed in the meantime
        visual.current = new
        asked.update(city=city,day=new['day'])
        await send(emit,new)
    return text
briefing.weather = weather

# ---- more ways to ask ----

SHOW = re.compile(r"(?:show|give|get|bring|pull|check|open|display|tell|read|fetch)(?: me)?(?: up)?(?: me)? (?:(?:the|a|an|today's) )?(?:(?:current|live|latest|real[- ]time) )*(?:weather|forecast)(?: (?:report|forecast|card|conditions|update))?(?P<rest>(?: .+)?)",re.I)
REPORT = re.compile(r"(?:what(?:'s| is) the |the |a )?(?:(?:current|live) )?(?:weather(?: (?:report|forecast|conditions|update|like))?|forecast|temperature)(?P<rest>(?: .+)?)",re.I)
FIGURE = re.compile(r"(?:(?:what(?:'s| is) the|show me the|tell me the) (?:(?:current) )?(?:humidity|wind speed|wind)|how (?:humid|windy|hot(?= is it (?:in|at|outside))) is it|is it (?:windy|humid|foggy|cloudy|sunny|stormy))(?P<rest>(?: .+)?)",re.I)
AGAIN = re.compile(r"(?:update|refresh|reload) (?:the )?(?:weather|forecast)(?: (?:card|report))?(?: now)?",re.I)
THERE = re.compile(r"(?:(?:show me |what(?:'s| is) )?(?:the )?weather there|(?:and |and what about |what about |how about ))(?: ?(?P<day>today|tomorrow|now))?",re.I)
# "Tell me a quick brief of the weather", "quick weather update", "tell me about the weather"
SHORT = r"(?:brief(?:ing)?|summary|overview|rundown|update|report|check)"
BRIEFLY = re.compile(rf"(?:(?:give|tell|read|show|get|do)(?: me)? |i(?:'d like| want| need| would like) |(?:can|could|may) i (?:get|have) )?(?:(?:a|an|the|your|today's) )?(?:(?:quick|short|brief|little|fast) )*(?:{SHORT} (?:of|on|about|for) (?:(?:the|today's) )?(?:weather|forecast)|(?:weather|forecast) {SHORT}|(?<=quick )weather|(?<=short )weather)(?P<rest>(?: .+)?)"
                     r"|(?:tell me|talk to me) about (?:the|today's) weather(?P<rest2>(?: .+)?)|how(?:'s| is) (?:the )?weather looking(?P<rest3>(?: .+)?)",re.I)
# A bare name of a place, right after she asked which one
PLACE = re.compile(r"(?:(?:it's|it is|i'm|i am|i live|i mean|i meant|we're|we are) )?(?:(?:in|for|at|from|near) )?(?P<city>[^\W\d_][^\W\d_'’.-]*(?:[ ,-]+[^\W\d_][^\W\d_'’.-]*){0,3}?)(?:,? (?P<day>today|tomorrow|now|right now))?",re.I)
WHICH = re.compile(r"\b(?:city|town|place|location|area|region|where)\b[^.!?]*\?|\bdo not know a place called\b|\b(?:tell|give|let) me (?:know )?(?:the|your|which|what) (?:city|town|place|location)\b",re.I)
HOMELY = re.compile(r"(?:at )?(?:home|here|my (?:home ?)?(?:city|town|place|home|location)|where i (?:live|am))",re.I)
# Answers that are no place. A word about health never becomes a question about the weather.
NEVER = frozenset(mind.COMMON|set("yes yeah yep no nope nah ok okay sure thanks thank stop cancel nothing never mind forget wait quiet silence shut close open hello hi hey bye later whatever anywhere everywhere nowhere somewhere dunno idk know don't sorry help lol haha maya jarvis good bad nice cool great fine again repeat any all him her he she they we us am seizure seizures attack fit false alarm tired bored sick hungry sleepy busy back done ready going gonna got just so but if then really very too play pause music start yesterday week month year last next past second seconds minute minutes hour started lasted ended log logs report reports note notes status timer reminder question watch watching screen talk maybe guess think wow funny weird true false right wrong exactly perfect shaking".split()))
SHUT = re.compile(r"(?:close|hide|dismiss|remove) (?:the )?(?:weather|forecast)(?: (?:card|report|window|overlay))?",re.I)
WINDOW = re.compile(r" (?:in|on) (?:the |your )?(?:visuali[sz]er|hud|overlay|screen)$",re.I)

def answered(s):
    """'Brumunddal' or 'in Oslo', when the sentence before was about the weather and she asked which place. Else None."""
    before = mind.past[-1] if mind.past else None
    if not before or time.time()-before.when>120 or before.private or before.secret or not re.search(r'\b(?:weather|forecast|temperature|rain|snow|cold|warm|windy|sunny)\b',before.said+' '+before.answer,re.I) or not WHICH.search(before.answer):
        return None
    m = PLACE.fullmatch(s)
    if not m or len(m['city'])>50:
        return None
    day = (m['day'] or '').lower() or ('tomorrow' if re.search(r'\btomorrow\b',before.said,re.I) else 'today')
    day = dict(day='tomorrow' if day=='tomorrow' else 'today')
    if HOMELY.fullmatch(m['city']):
        return 'home_weather',day
    if any(w in NEVER for w in re.findall(r"[^\W\d_]+(?:'[a-z]+)?",re.sub(r'(?<=\w) i (?=\w)',' ',m['city'].lower()))):
        return None
    return 'home_weather',dict(day,city=m['city'].strip(' ,.').title())

def parse(text):
    """(tool, arguments), else None."""
    s = WINDOW.sub('',phrases.tidy(text))
    here = visual.current and visual.current['mode']=='weather'
    if here and SHUT.fullmatch(s):
        return 'close_visualizer',{}
    if here and asked and (AGAIN.fullmatch(s) or THERE.fullmatch(s)):
        m = THERE.fullmatch(s)
        day = asked['day'] if not m or not m['day'] else 'tomorrow' if m['day'].lower()=='tomorrow' else 'today'
        return 'home_weather',dict(day=day,**({'city':asked['city']} if asked['city'] else {}))
    m = BRIEFLY.fullmatch(s) or SHOW.fullmatch(s) or REPORT.fullmatch(s) or FIGURE.fullmatch(s) or AGAIN.fullmatch(s)
    if not m:
        # "waht is teh wether in Oslo", and other short ways to ask only for the weather
        rest = weather_truth.loose(s)
        found = None if rest is None else briefing.parse('what is the weather'+rest)
        return found or answered(s)
    # briefing.py knows cities and days, and leaves out what it cannot answer, such as "on Friday". It has no comma in a name: "Paris, Texas"
    rest = next((m[k] for k in ('rest','rest2','rest3') if k in m.re.groupindex and m[k]),'')
    found = briefing.parse('what is the weather'+rest.replace(', ',' -- '))
    if found and 'city' in found[1]:
        found[1]['city'] = found[1]['city'].replace(' -- ',', ')
    return found

_direct = agent.direct
def direct(text):
    found = _direct(text)
    if found and not (found[0]=='firefox_page' and found[1].get('where')=='maybe') and found[0]!='gods_eye_do':
        return found
    mine = parse(text)
    # With the globe open, "show me the weather" without a city is about the globe
    return mine if mine and not (found and found[0]=='gods_eye_do' and not mine[1].get('city')) else found
agent.direct = direct

# The Research chatbot has a weather tool of its own. After the user allowed it, the card opens for that one too.
_spec,_risk,_report = registry.tools['weather']      # the plugins load in alphabetical order, so it is there already
async def report(city=None):
    found = await _report(city)
    if found!='City not found':
        await weather(0,city)
    return found
registry.tools['weather'] = _spec,_risk,report
