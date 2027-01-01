import asyncio
import visual
from result_link import Elsewhere
from registry import jarvis_tool,schema,choice

WORDS = dict(type='string',minLength=2,maxLength=120)

@jarvis_tool('show_picture','Find a picture and a short description of one thing, place, animal or well-known subject, and show it as a card on the page.',schema(['query'],query=WORDS))
async def show_picture(query):
    return await visual.picture_card(query)

@jarvis_tool('compare_items','Compare two or three products or subjects side by side on the page, with prices from Komplett.no, and recommend one. Returns the short spoken answer.',
             schema(items=dict(type='array',items=WORDS,minItems=2,maxItems=3)))
async def compare_items(items=None):
    items = items or await visual.these()
    if len(items)<2:
        return 'Which ones? Say for example: compare the RX 7800 XT with the RTX 4070.'
    return await visual.compare(items)

@jarvis_tool('price_card','What a product costs at Komplett.no, with a card on the page.',schema(['query'],query=WORDS))
async def price_card(query):
    found = await visual.price_card(query)
    if not found:
        raise Elsewhere()          # not sold there: the ordinary way looks further
    return found

@jarvis_tool('brief_topic','A short brief about a subject from an encyclopedia and a web search, with a card on the page.',schema(['topic'],topic=WORDS))
async def brief_topic(topic):
    return await visual.brief(topic)

@jarvis_tool('close_visualizer','Close the card or the stream on the page.',schema(what=choice('card','stream','all')),'low')
async def close_visualizer(what='card'):
    return 'Closed.' if await visual.close(what=what) else 'There is nothing open.'

@jarvis_tool('visualizer_size','Make the card or stream on the page small, normal or full screen.',schema(['size'],size=choice('small','normal','fullscreen'),window=choice('card','stream')),'low')
async def visualizer_size(size,window=''):
    if not await visual.resize(size,window):
        return 'There is nothing open.'
    return dict(small='In the corner.',normal='Normal size.',fullscreen='Full screen.')[size]

@jarvis_tool('open_source','Open the source of the card in Firefox.',schema(position=dict(type='integer',minimum=1,maximum=3)),'low')
async def open_source(position=1):
    import firefox
    card = visual.current
    links = [i['url'] for i in card['items'] if i['url']] or [card['url']] if card else []
    if not card or position>len(links) or not links[position-1]:
        return 'That card has no such link.'
    await asyncio.to_thread(firefox.open_tab,links[position-1])
    return 'Opening the source.'

def parse(text: str):
    return None

