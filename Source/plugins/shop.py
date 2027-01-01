"""Prices and stock from a Norwegian shop, read from its public search page. Nothing is put in a cart."""
import json
import re
import sys
from urllib.parse import urlencode,urljoin
from registry import jarvis_tool,schema

SHOP = 'https://www.komplett.no'
READ = r"""() => ({
  cards:[...document.querySelectorAll('a[href*="/product/"]')].map(a=>{const h=a.querySelector('h2,h3');
    return h&&{name:h.innerText,spec:(a.querySelector('p')||{}).innerText||'',image:(i=>i&&(i.currentSrc||i.src||i.dataset.src)||'')(a.querySelector('img')||(a.parentElement&&a.parentElement.querySelector('img'))),text:a.innerText,url:a.getAttribute('href')}}).filter(Boolean),
  data:[...document.querySelectorAll('script[type="application/ld+json"]')].map(s=>s.textContent.slice(0,400000))})"""
PRICE = re.compile(r'(?<![\d,.])(\d{1,3}(?:[ \u00a0\u202f.]\d{3})+|\d+),(?:-|(\d\d)(?!\d))')

def money(text):
    """The price to pay now, from the text of one product. Monthly payments and old prices do not count."""
    found = []
    for line in text.splitlines():
        if re.search(r'/ ?m(?:d|nd)|per m|\bfør\b|\bspar|veil|rabatt|klubb|medlem|frakt',line,re.I):
            continue
        found += [float(re.sub(r'\D','',m[1])+'.'+(m[2] or '0')) for m in PRICE.finditer(line)]
    return found[-1] if found else None

def product_id(url):
    m = re.search(r'/product/(\d+)',str(url or ''))
    return m and m[1]

def structured(texts):
    """What the shop itself declares for search engines: price and stock per product."""
    found = {}
    def walk(x):
        if isinstance(x,list):
            for y in x: walk(y)
        elif isinstance(x,dict):
            offer = x.get('offers')
            offer = offer[0] if isinstance(offer,list) and offer else offer
            key = product_id(x.get('url') or x.get('@id') or (offer.get('url') if isinstance(offer,dict) else ''))
            if key and isinstance(offer,dict):
                try:
                    found[key] = float(str(offer.get('price') or offer.get('lowPrice')).replace(',','.')),'InStock' in str(offer.get('availability',''))
                except ValueError:
                    pass
            for y in x.values(): walk(y)
    for t in texts:
        try:
            walk(json.loads(t))
        except (ValueError,RecursionError):
            continue
    return found

def products(raw):
    known,rows,seen = structured(raw['data']),[],set()
    for c in raw['cards']:
        key = product_id(c['url'])
        if not key or key in seen:
            continue
        seen.add(key)
        price,stock = known.get(key,(None,None))
        text = c['text']
        price = price or money(text)
        if stock is None:
            stock = bool(re.search(r'\d\+? ?stk\.? på lager|\bpå lager',text,re.I)) and not re.search(r'ikke på lager|utsolgt|0 stk',text,re.I)
        path = c['url'].split('?')[0]
        if price and 0<price<1_000_000:
            rows.append(dict(name=' '.join(c['name'].split())[:110],spec=' '.join(c['spec'].split())[:200],price=round(price),stock=stock,path=path,image=urljoin(SHOP,c.get('image') or '') if re.match(r'https?:|/',c.get('image') or '') else '',url=urljoin(SHOP,'/product/'+key)))
    return rows

async def find(query):
    """Products for one search, in the shop's own order."""
    web = sys.modules['jarvis_plugin_web_search']
    async with web.using:
        page = await web.current()
        await page.goto(SHOP+'/search?'+urlencode(dict(q=query)),wait_until='domcontentloaded',timeout=30000)
        try:
            await page.wait_for_selector('a[href*="/product/"] h3, a[href*="/product/"] h2',state='attached',timeout=8000)
        except Exception:
            pass
        return products(await page.evaluate(READ))

@jarvis_tool('shop_prices','Search the Norwegian shop Komplett.no and return exact products with price in kroner, stock and link. '
    'It sells computers, parts, phones, TVs, sound, gaming, household machines and more. Use short search words such as "gaming headset". Only reads.',
    schema(['query'],query=dict(type='string',minLength=2,maxLength=120)))
async def shop_prices(query):
    rows = await find(query)
    if not rows:
        return 'Komplett.no showed no products for this search. Try other words, or web_search.'
    import visual
    await visual.prices(query,visual.matching(query,rows,True) or visual.matching(query,rows))
    return 'Products at Komplett.no:\n'+'\n'.join(f"- {r['name']} | {r['spec']} | {r['price']} kr | {'in stock' if r['stock'] else 'not in stock'} | {r['url']}" for r in rows[:24])

def parse(text: str):
    return None

