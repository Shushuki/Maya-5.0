"""Exercise the actual helper scripts on a local simulated store. No external traffic."""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

ROOT=Path(__file__).resolve().parents[1]/'Source'/'interface/firefox-helper'
SITE="""<!DOCTYPE html><style>body{min-height:3000px}article{height:140px}</style>
<nav>
<a href="/shop">Shop</a><a href="/wrong" hidden>Shop</a>
<button aria-expanded="false" onclick="document.querySelector('#clothing').hidden=false">Categories</button>
<a href="/clothes" id="clothing" hidden>Clothing</a><a href="/checkout">Checkout</a>
<a href="https://other.example/">External</a><a href="/brands1">Brands</a><a href="/brands2">Brands</a>
</nav>
<form onsubmit="window.submitAttempt=true;return false"><input type="search" name="q">
<button type="submit">Send</button><input type="password"></form>
<main>
<article class="product"><a href="/p/a"><h2>Long Coat</h2></a><span class="price">1 299,00 kr</span></article>
<article class="product"><a href="/p/b"><h2>Green Hat</h2></a><span class="price"><del>999 kr</del>399,50 kr</span></article>
<article class="product"><a href="/p/c"><h2>Shoes</h2></a><span class="price">499 kr</span></article>
</main>"""

async def run():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        page=await b.new_page()
        await page.route('**/*',lambda r:r.fulfill(content_type='text/html',body=SITE))
        await page.goto('https://shop.example/')
        await page.evaluate("""()=>{
          window.tab={id:7,windowId:1,url:location.href,active:true,status:'complete'}
          window.sender={url:'http://127.0.0.1:8766/',tab:{id:2,windowId:1},frameId:0}
          window.listeners=[]
          window.actions=[]
          window.browser={
            browserAction:{onClicked:{addListener:cb=>window.connect=cb},setBadgeText:async()=>{}},
            permissions:{request:async()=>true,contains:async o=>(window.granted||[]).includes(o.origins[0])},
            runtime:{onMessage:{addListener:cb=>listeners.push(cb)}},
            tabs:{onRemoved:{addListener:()=>{}},onUpdated:{addListener:()=>{}},
              query:async()=>[tab],get:async()=>tab,executeScript:async()=>{},
              goBack:async id=>actions.push({id,back:true}),
              sendMessage:async(id,msg)=>listeners[1](msg),
              update:async(id,opts)=>actions.push({id,...opts})}}
        }""")
        for file in ['site-background.js','google-background.js','background.js','site.js','site.js']:
            await page.add_script_tag(path=str(ROOT/file))
        async def act(action,status='ok',**kw):
            res=await page.evaluate('cmd=>listeners[0]({page:cmd},sender)',dict(action=action,**kw))
            assert res['status']==status,(action,kw,res)
            return res.get('detail','')
        await act('click','attach',text='Shop')
        await page.evaluate('connect(tab)')
        assert 'Shop' in await act('menu')
        await act('click',text='shop')
        await act('click',text='Store')
        await act('click',text='Butikk')
        await act('click','duplicate',text='brand')
        await act('click','blocked',text='checkout')
        await act('click','blocked',text='checkout now')

        await act('click','missing',text='Clothing')
        await act('click',text='Categories')
        await act('click',text='Clothing')
        await act('click',text='Clothign')
        await act('click',text='Apparel')
        await act('click','duplicate',text='Brands')
        for text in ['Send','Checkout']:
            await act('click','blocked',text=text)
        await act('down')
        assert await page.evaluate('scrollY>0')
        await act('top')
        await act('search',text='Nike')
        assert await page.locator('[type=search]').input_value()=='Nike'
        assert not await page.evaluate('window.submitAttempt')
        assert 'Green Hat' in await act('list')
        assert '399,50' in await act('cheapest')
        await act('product',position=2)
        await act('product','no_products',position=5)
        await act('back')
        await page.evaluate("document.querySelector('.price').textContent='€10.00'")
        await act('cheapest','prices')
        await page.evaluate("document.querySelector('.price').textContent='Unknown'")
        await act('cheapest','prices')
        await page.evaluate("browser.tabs.query=async()=>[{id:99}]")
        await act('click','attach',text='Shop')
        assert await page.evaluate('actions')==[{'id':7,'url':'https://shop.example/'+x} for x in ('shop','shop','shop','clothes','clothes','clothes','p/b')]+[{'id':7,'back':True}]
        # Wikipedia's portal: English lives on another subdomain, in the front tab, allowed earlier
        await page.evaluate("""()=>{
          document.body.innerHTML='<nav><a href="//en.shop.example/"><strong>English</strong> <small>7 000 000+ articles</small></a><a href="//no.shop.example/">Norsk</a><a href="https://other.example/x">Elsewhere</a></nav>'
          window.actions=[];window.granted=['https://shop.example/*']
          tab.id=12;browser.tabs.query=async()=>[tab]}""")
        await act('click',text='english')
        assert await page.evaluate('actions')==[{'id':12,'url':'https://en.shop.example/'}]
        await act('click',text='english category on shop')
        assert len(await page.evaluate('actions'))==2
        await page.evaluate('connect(tab)')
        await act('click','attach',text='english')
        # Going back needs no permission. Links outside menus, as in the Wikipedia footer
        await page.evaluate("()=>{actions=[]}")
        await act('back')
        assert await page.evaluate('actions')==[{'id':12,'back':True}]
        await page.evaluate('connect(tab)')
        await page.evaluate("""()=>{actions=[];document.body.innerHTML=`<main>
          <a href="https://www.wikidata.example/"><div>Wikidata</div><div>Free knowledge base</div></a>
          <a href="https://commons.example/"><div>Commons</div><div>Free media collection</div></a>
          <p>The <a href="/wiki/Norway">Kingdom of Norway</a> and <a href="/wiki/a">Brown fox</a> or <a href="/wiki/b">Brown deer</a></p>
          <a href="#History">History</a><h2 id="History">History</h2><a href="https://pay.example/checkout">Checkout here</a>
          <a href="javascript:alert(1)">Script</a></main>`}""")
        for text in ('wiki data','commons','command','norway'):
            await act('click',text=text)
        assert [a['url'] for a in await page.evaluate('actions')]==['https://www.wikidata.example/','https://commons.example/','https://commons.example/','https://shop.example/wiki/Norway']
        await act('click','duplicate',text='brown')
        await act('click','missing',text='giraffe')
        for text in ('checkout here','script'):
            await act('click','blocked',text=text)
        # The shop's own search bar, with a second box for phones and a hint handler as on CS-Cart shops
        shop="""<header><form action="/index.php" method="get" name="search_form"><input type="hidden" name="match" value="all">
          <input type="hidden" name="dispatch" value="products.search"><input type="text" name="q" id="search_input" placeholder="Search e-liquids, kits, coils and brands" style="width:600px">
          <button type="submit" title="Search">Go</button></form></header><input type="text" placeholder="Search brands" name="filter">"""
        async def show(body):
            await page.evaluate("b=>{actions=[];window.sent=0;document.body.innerHTML=b;document.querySelectorAll('form').forEach(f=>f.onsubmit=()=>{sent++;return false})}",body)
        await show(shop)
        await act('site_search',text='mango ice & lime')
        assert await page.evaluate('actions')==[{'id':12,'url':'https://shop.example/index.php?match=all&dispatch=products.search&q=mango+ice+%26+lime'}]
        for cmd in (dict(action='google',where='here',text='coils'),dict(action='google',where='any',text='coils on shop'),dict(action='google',where='any',text='coils on the shop website')):
            await show(shop)
            await act(cmd.pop('action'),**cmd)
            assert (await page.evaluate('actions'))[0]['url'].endswith('q=coils'),cmd
        await show(shop)
        await act('search',text='kits')
        assert await page.evaluate('actions')==[]
        await act('google_submit',where='maybe')
        assert (await page.evaluate('actions'))[0]['url'].endswith('q=kits')
        await show(shop)
        await act('google_submit','not_google',where='maybe')
        await show(shop.replace('method="get"','method="post"'))
        await act('site_search',text='kits')
        assert await page.evaluate('sent')==1
        await show('<input type="search" id="s">')
        await page.evaluate("()=>{document.querySelector('#s').onkeydown=e=>{if(e.key==='Enter')sent=e.target.value}}")
        await act('site_search',text='kits')
        assert await page.evaluate('sent')=='kits'
        await show('<form><input name="q" placeholder="Search"><input type="password"><button>Go</button></form>')
        await act('site_search','blocked',text='kits')
        await show('<form><input name="q" placeholder="Search"><input name="address"><button>Go</button></form>')
        await act('site_search','blocked',text='kits')
        await show('<form action="/checkout"><input name="q" placeholder="Search"></form>')
        await act('site_search','blocked',text='kits')
        # Wikipedia-like page in front: plain "search" and "type" use its box
        wiki='<form action="/w/index.php" id="searchform"><input type="search" name="search" placeholder="Search Wikipedia"><input type="hidden" name="title" value="Special:Search"><button>Search</button></form>'
        await page.evaluate('()=>{browser.windows={get:async()=>({focused:true})}}')
        for where in ('page','maybe'):
            await show(wiki)
            await act('google',where=where,text='norway')
            assert await page.evaluate('actions')==[{'id':12,'url':'https://shop.example/w/index.php?search=norway&title=Special%3ASearch'}],where
            await show(wiki)
            await act('google_type',where=where,text='norway')
            assert await page.locator('[type=search]').input_value()=='norway'
        await show(wiki)
        await act('google','not_google',where='web',text='norway')
        await page.evaluate('()=>{release(1);granted=[]}')
        for action in ('google','google_type'):
            await act(action,'attach',where='maybe',text='norway')
        await page.evaluate("()=>{granted=['https://shop.example/*']}")
        await show('<p>No box</p>')
        await act('google','not_google',where='maybe',text='norway')
        await page.evaluate("()=>{browser.tabs.create=async o=>actions.push({create:o.url})}")
        await act('google',where='page',text='norway')
        assert await page.evaluate('actions')==[{'create':'https://www.google.com/search?q=norway'}]
        await show('<p>Nothing</p>')
        await act('site_search','no_search',text='kits')
        # A shop with meaningless class names, laid out like a real one: old price, price without tax, offers, a slider
        def card(slug,title,price,old='',offer=''):
            whole=f'<p style="font-size:22px"><b><i>£</i><i>{price}</i></b></p>'
            was=f'<p style="font-size:19px"><u style="text-decoration:line-through"><i>£</i><i>{old}</i></u></p>' if old else ''
            return f'''<div class="x1" style="width:200px;flex:none"><div><a href="/new/{slug}.html"><img alt="{title}" width="180" height="150"></a><a href="/new/{slug}.html"><small>{offer}</small></a></div>
              <form action="/cart" method="post">{was}{whole}<p style="font-size:11px">(£{float(price)/1.2:.2f} Excl. Tax)</p><button>Add to cart</button><p>CODE: 10ML-20</p>
              <a href="/new/{slug}.html">{title}</a><p>In stock</p></form></div>'''
        row='<div style="width:850px;overflow:hidden;display:flex">'
        store=('<header><a href="/cart">Cart £0.00</a></header><h2>New Liquids</h2>'+row+card('cookie','Cookie Dough','5.99',old='19.98')+card('hades','Hades Tobacco','3.49',offer='3 for £9 (£3 Each)')
            +card('gold','Miyazaki Gold','2.99')+card('milk','Kurogoma Milk','2.99')+card('hidden','Slider Item','7.77')+'</div><a href="/new/">See all <b>Browse</b></a>'
            '<h2>New Hardware</h2>'+row+card('solo','Aegis Solo','49.99')+card('pods','Xlim Pods','8.99')+'</div><div style="height:2000px"></div>')
        await show(store)
        async def opens(slug,action,**kw):
            await page.evaluate('actions=[]')
            await act(action,**kw)
            assert await page.evaluate('actions')==[{'id':12,'url':f'https://shop.example/new/{slug}.html'}],(slug,await page.evaluate('actions'))
        async def opens2(slug,action,**kw):
            await page.evaluate('actions=[]')
            await act(action,**kw)
            assert await page.evaluate('actions')==[{'id':12,'url':f'https://shop.example/v/{slug}.html'}],(slug,action,await page.evaluate('actions'))
        await opens('cookie','product',position=1,text='image')
        await opens('hades','product',position=2)
        await opens('cookie','price',text='5.99')
        await opens('hades','price',text='3')
        await opens('pods','price',text='8')
        await opens('solo','price',text='49.99')
        await act('price','same_price',text='2.99')
        for wrong in ('19.98','12.34'):
            await act('price','no_price',text=wrong)
        listing=await act('list')
        assert listing.startswith('1. Cookie Dough £5.99; 2. Hades Tobacco £3.49; 3. Miyazaki Gold £2.99; 4. Kurogoma Milk £2.99; 5. Aegis Solo'),listing
        assert '£2.99' in await act('cheapest')
        await page.evaluate("()=>document.querySelectorAll('h2')[1].scrollIntoView()")
        await opens('solo','product',position=1,text='image')
        # Search results: price filters at the side, one wide row per product, brand logo, offers and variants
        def wide(slug,title,price,old='',offer='',extra=''):
            was=f'<u style="text-decoration:line-through"><i>£</i><i>{old}</i></u>' if old else ''
            save='<div><small>You save: <b>£2.70</b></small></div>' if old else ''
            return f'''<div class="r"><form action="/cart" method="post" style="display:flex">
              <div><a href="/v/{slug}.html"><img src="PIC" alt="{title}" width="240" height="240"></a><a href="/v/{slug}.html"><div>{offer}</div></a></div>
              <div><a href="/v/{slug}.html"><h3>{title}</h3></a><a href="/brands/{slug[:3]}/"><img src="PIC" alt="Brand" width="20" height="20"></a><p>CODE: V-10PK-060. A long description of these coils.</p>{extra}</div>
              <div>{was}<b style="font-size:24px"><i>£</i><i>{price}</i></b>{save}<p>(£{float(price)/1.2:.2f} Excl. Tax)</p><input type="text" value="1"><button>Add to cart</button></div></form></div>'''
        found=('<div style="display:flex"><div><p>Multibuys</p><input type="text" placeholder="Search">'+''.join(f'<p><a href="/search?f={n}"><input type="checkbox"> 10 for £{n}</a></p>' for n in (18,19,20))+'</div><div><h1>Search results</h1>'
            +wide('voopoo','VooPoo PnP RBA Pre-Built Coils','2.99',offer='3 For £7.50 (£2.50 Each)')
            +wide('eleaf','Eleaf HW Atomiser Coils','10.79',old='13.49',offer='Save 20%',extra='<a href="/v/eleaf-m.html">HW-M 0.15ohm Mesh</a><a href="/v/eleaf-n.html">HW-N 0.2ohm Net</a>')
            +wide('gtx','GTX Coils','8.99')+'</div></div>').replace('PIC',"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='300' height='200'/%3E")
        await show(found)
        await page.wait_for_timeout(200)
        await page.evaluate('scrollTo(0,0)')
        listing=await act('list')
        assert listing=='1. VooPoo PnP RBA Pre-Built Coils £2.99; 2. Eleaf HW Atomiser Coils £10.79; 3. GTX Coils £8.99',listing
        await opens2('voopoo','product',position=1,text='image')
        await opens2('eleaf','product',position=2)
        await opens2('voopoo','price',text='2.99')
        await opens2('eleaf','price',text='10.79')
        await act('price','no_price',text='13.49')
        await opens2('eleaf','click',text='eleaf hw atomiser coils')
        await page.evaluate('()=>{browser.windows={get:async()=>({focused:true})}}')
        await opens2('gtx','google_open',text='gtx coils',where='maybe')
        await act('google_open','not_google',text='discord',where='maybe')
        assert 'VooPoo' in await act('cheapest')
        await show('''<main><a href="/a"><img src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='300' height='200'/%3E" alt="Red car" width="300" height="200"></a><a href="/b"><img src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='300' height='200'/%3E" alt="Blue car" width="300" height="200"></a></main>''')
        await page.wait_for_timeout(200)
        await page.evaluate('scrollTo(0,0)')
        await act('product',position=2,text='image')
        assert await page.evaluate('actions')==[{'id':12,'url':'https://shop.example/b'}]
        print('Connected-tab navigation, category expansion, search, prices, scrolling, history and safety tests passed')
        await b.close()

if __name__=='__main__':
    asyncio.run(run())
