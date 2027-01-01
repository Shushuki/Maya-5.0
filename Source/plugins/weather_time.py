from datetime import datetime
import aiohttp
from config import env
from registry import jarvis_tool, schema, STRING

@jarvis_tool('local_time','Local date, time and UTC offset',schema(),'low')
def local_time():
    return datetime.now().astimezone().isoformat(timespec='seconds')

@jarvis_tool('weather','Current weather via Open-Meteo. Supply city only.',schema(city=STRING),'high')
async def weather(city=None):
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as c:
        async with c.get('https://geocoding-api.open-meteo.com/v1/search',
                         params=dict(name=city or env('CITY','Brumunddal'),count=1)) as r:
            r.raise_for_status()
            places = (await r.json()).get('results')
            if not places:
                return 'City not found'
            p = places[0]
        fields = 'temperature_2m,apparent_temperature,precipitation,wind_speed_10m,weather_code'
        async with c.get('https://api.open-meteo.com/v1/forecast',
                         params=dict(latitude=p['latitude'],longitude=p['longitude'],current=fields)) as r:
            r.raise_for_status()
            data = await r.json()
            return p['name'],p.get('country'),data['current'],data['current_units']

def parse(text: str):
    return None

