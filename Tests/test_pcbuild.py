"""Choosing PC parts from real offers (read at Komplett.no on 23 December 2026), and reading the shop's page."""
import re
import sys
import unittest
from unittest.mock import patch
import pcbuild
import registry
import tasks
import test_tasks

registry.discover()
shop = sys.modules['jarvis_plugin_shop']
KIND = dict(cpu='prosessorer',mb='hovedkort/amd-socket',gpu='skjermkort',ram='minnebrikker',ssd='harddiskerssd/ssd-m2',psu='stroemforsyning/enheter',case='kabinetterbarebone/midi-tower',rack='kabinetterbarebone/rack',air='vifterkjoelingvannkjoeling/cpu-luftkjoeling',aio='vifterkjoelingvannkjoeling/cpu-vannkjoeling')
REAL = """cpu|AMD Ryzen 7 9800X3D CPU|Socket-AM5, 8-Core, 16-Thread, opp til 5.2GHz|1|4149
cpu|AMD Ryzen 5 9600X CPU|Socket-AM5, 6-Core, 12-Threads, 3.9GHz/5.4, uten kjøler|1|1839
cpu|AMD Ryzen 7 9700X CPU|Socket-AM5, 8-Core, 16-Threads, 5.5/3.8GHz, uten kjøler|1|2989
cpu|AMD Ryzen 9 9950X CPU|Socket-AM5, 16-Core, 32-Threads, 5.7/4.3GHz, uten kjøler|1|5489
cpu|AMD Ryzen 5 7500X3D CPU|Socket AM5, 6-kjerner, 12-tråder, 4,0/4,5 GHz|1|2449
cpu|AMD Ryzen 5 7600 CPU|Socket AM5, 6-Core, 12-Thread, 4.0/5.2GHz, 65W, inkl. kjøler|1|2163
cpu|AMD Ryzen 7 5700X CPU|Socket-AM4, 8-core, 16-thread, 3.4/4.6Ghz, 65w, 36MB cache|1|1189
mb|ASRock B850M-X WIFI R2.0 Hovedkort|AM5, mATX, DDR5, 1x PCIe 5.0, 2x M.2|1|1495
mb|Gigabyte B850 EAGLE WIFI6E Hovedkort|AM5, ATX, DDR5, 1x PCIe 5.0, 3x M.2|1|1649
mb|Gigabyte B850M D3HP Hovedkort|AM5, B850|1|1035
mb|Asus TUF Gaming B850I WIFI NEO Hovedkort|Mini-ITX, AM5, DDR5, 1x PCIe 5.0, 2x M.2|0|942
gpu|ASUS Dual GeForce RTX 3050 V2 OC|Skjermkort, PCIe 4.0, 8GB GDDR6|1|4790
gpu|ASUS Dual GeForce RTX 3050 OC|Skjermkort, PCI Express 4.0, 6GB GDDR6|1|3890
gpu|Gigabyte GeForce RTX 5050 Windforce OC 8G|Skjermkort, PCI Express 5.0, 8GB GDDR6, 128bit|1|5890
gpu|Gigabyte GeForce RTX 5060 WINDFORCE MAX OC V2|Skjermkort, PCI Express 5.0, 8 GB GDDR7|1|6390
gpu|Gigabyte GeForce RTX 5060 Ti EAGLE OC|Skjermkort, PCI Express 5.0, 8GB GDDR7|1|6890
gpu|Asus Dual GeForce RTX 5060 Ti OC|Skjermkort, PCI Express 5.0, 16 GB GDDR7|1|10690
gpu|Sapphire AMD Radeon RX 9060 XT PULSE Gaming OC|Skjermkort, PCI Express 5.0, 16GB GDDR6|1|9490
gpu|Gigabyte Radeon RX 9070 GRE GAMING OC|Skjermkort, PCI Express 5.0, 12GB GDDR6|1|9464
gpu|Gigabyte AMD Radeon RX 9070 XT Gaming OC|Skjermkort, PCI Express 5.0, 16GB GDDR6|1|13490
gpu|XFX AMD Radeon AI Pro R9700 32GB|Grafikkort, 32GB GDDR6|1|26528
ram|Corsair Vengeance 6000MHz DDR5 32GB|2x16GB, CL38, AMD EXPO & Intel XMP minnekit|1|6790
ram|Kingston FURY Beast 6000MHz DDR5 16GB (sort)|1x16GB, AMD EXPO, Intel XMP, CL36|1|3639
ram|Kingston FURY Beast RGB DDR5 6000MHz 16GB|2x8GB, AMD EXPO, CL36, Intel XMP|1|4345
ram|Kingston FURY Impact DDR5 5600MHz 16GB|1x16GB, CL40, 16Gbit, SODIMM|1|1998
ssd|Kingston NV3 SSD 1TB|6000/4000 MB/s, M.2, PCIe 4.0|1|1690
ssd|Kingston NV3 SSD 500GB|5000/3000 MB/s, M.2, PCIe 4.0|1|1213
ssd|Kingston NV3 SSD 2TB|6000/5000 MB/s, M.2, PCIe 4.0|1|3195
psu|Asus Prime 650W Bronze PSU|ATX12V, 80 Plus Bronze, aktiv PFC|1|762
psu|Cooler Master MWE Gold 850 V3 PSU|ATX 3.1, 850W, 80 PLSU Gold, Fully Modular|1|999
psu|ASUS TUF Gaming 750W Gold EVO (2026)|ATX 3.1, 80Plus Gold, PCIe 5.1-kompatibel|1|990
psu|Corsair SF Series SF750 80 PLUS Platinum SFX PSU|ATX 3.1, 80 PLUS Platinum, Fully Modular|1|678
case|Mission SG GGX 1.2 kabinett|ATX, 1x USB 3.0, 2x USB 2.0, opptil 34,5cm GPU|1|299
case|Phanteks NV5 MKII Mid Tower (sort)|E-AT/ATX/Micro-ATX/Mini-ITX, Steel chassis, Tempered glass|1|899
case|be quiet! Pure Base 501 LX Mid Tower|ATX/M-ATX/Mini-ITX, herdet glass|1|899
rack|Sliger CX4200e chassis 4U|EATX og 240 mm vannkjølingsstøtte. 4U|1|190
air|Cooler Master Hyper 212 Spectrum V3 ARGB kjøler|LGA 1851/1700/1200/115x, AM5/4, 650-1750 RPM ±10 %, 27,2 dB(A)|1|247
air|Noctua NH-D15 CPU Kjøler|LGA1851/1700/1200/115x, AM4/AM5, 300~1500 RPM|0|149
aio|Thermaltake LA240 ARGB Sync AIO Kjøler|LGA 2066, AM5/4|1|99"""
def offers(skip=()):
    rows=[]
    for i,line in enumerate(REAL.splitlines()):
        k,name,spec,stock,price=line.split('|')
        if k not in skip: rows.append(dict(name=name,spec=spec,stock=stock=='1',price=int(price),path=f'/product/{i+100}/datautstyr/pc-komponenter/{KIND[k]}/x',url=f'https://www.komplett.no/product/{i+100}'))
    return rows

class Build(unittest.TestCase):
    def test_everything_fits(self):
        for budget in (9000,12000,15000,17000,20000,25000,30000,50000):
            b=pcbuild.choose(offers(),budget,'gaming');p=b['parts']
            self.assertEqual(b['total'],sum(o['price'] for o in p.values() if o))
            self.assertIn(p['motherboard']['form'],p['case']['fits']);self.assertGreaterEqual(p['power supply']['watt'],pcbuild.GPUS[p['graphics card']['key']][1])
            self.assertTrue(p['cooler'] or p['processor']['cooler']);self.assertTrue(all(o['stock'] for o in p.values() if o))
            self.assertEqual(b['within'],b['total']<=budget);self.assertNotIn('SODIMM',p['memory']['spec']);self.assertNotIn('AM4,',p['processor']['spec'])
            up=b['step'] and b['step']['parts'];self.assertTrue(not up or up['storage']['gb']>=p['storage']['gb'] and up['memory']['gb']>=p['memory']['gb'])
        self.assertFalse(pcbuild.choose(offers(),9000,'')['within'])
    def test_case_and_board(self):
        kinds=pcbuild.sort(offers());self.assertEqual({o['form'] for o in kinds['motherboard']},{'mATX','ATX'})      # no size named: left out
        b=pcbuild.choose(offers(),15000,'gaming')['parts'];self.assertEqual((b['motherboard']['form'],b['case']['price']),('ATX',299))     # cheapest pair, 1948 against 2394
        self.assertEqual(b['case']['room'],345)
        for s,f in {'E-AT/ATX/Micro-ATX/Mini-ITX':{'ATX','mATX','ITX'},'ATX / mATX / Mini-ITX':{'ATX','mATX','ITX'},'E-ATX (Maks bredde 277 mm)/ATX/M-ATX':{'EATX','ATX','mATX'},'AM5, Micro ATX, DDR5':{'mATX'}}.items():
            self.assertEqual(pcbuild.forms(s),f,s)
    def test_what_you_have_and_work(self):
        self.assertEqual(pcbuild.owned('15000 for gaming, I have a case and an SSD, but no graphics card'),{'case','storage'})
        self.assertEqual(pcbuild.owned("I don't have a case. I need a graphics card"),set())
        b=pcbuild.choose(offers(),15000,'gaming, I already have a graphics card');self.assertIsNone(b['parts']['graphics card']);self.assertGreaterEqual(b['parts']['power supply']['watt'],750)
        self.assertEqual(pcbuild.choose(offers(),27000,'video editing')['parts']['processor']['key'],'9950x')
        self.assertNotEqual(pcbuild.choose(offers(),27000,'gaming')['parts']['processor']['key'],'9950x')
        with self.assertRaisesRegex(RuntimeError,'memory'): pcbuild.choose(offers(('ram',)),20000,'')
    def test_prices_in_text(self):
        for text,n in {'AMD\n50+ stk. på lager.\n2 989,-':2989,'FLEX\n1 466,- /md.\n42 999,-':42999,'Før 3 490,-\n2 989,-':2989,'2 989,-\nFør 3 490,-':2989,'1\u00a0690,-':1690,'5 524,15':5524.15,'opptil 34,5cm GPU':None,'299,-':299}.items():
            self.assertEqual(shop.money(text),n,text)

class Shop(unittest.IsolatedAsyncioTestCase):
    async def test_page(self):
        from playwright.async_api import async_playwright
        page='''<a href="/product/1309696/datautstyr/pc-komponenter/prosessorer/amd-ryzen-7-9700x-cpu?queryid=1"><img><h3>AMD Ryzen 7 9700X CPU</h3><p>Socket-AM5, 8-Core</p><div>50+ stk. på lager.</div><div>2 989,-</div></a>
          <a href="/product/2/gaming/gaming-pc/x"><h3>Komplett-PC</h3><p>RTX 5080</p><div>0 stk. på lager</div><div>FLEX 1 466,- /md.</div><div>42 999,-</div></a><a href="/product/2/gaming/gaming-pc/x">again</a>
          <a href="/product/3/datautstyr/x"><h3>Sale</h3><p>x</p><div>999,-</div></a>
          <script type="application/ld+json">{"@type":"ItemList","itemListElement":[{"item":{"@type":"Product","name":"Sale","url":"https://www.komplett.no/product/3/datautstyr/x","offers":{"price":"899.00","availability":"https://schema.org/InStock"}}}]}</script>'''
        async with async_playwright() as p:
            try: b=await p.chromium.launch()
            except Exception: self.skipTest('Chromium is not installed')
            t=await b.new_page();await t.set_content(page);raw=await t.evaluate(shop.READ);await b.close()
        rows=shop.products(raw)
        self.assertEqual([(r['name'],r['price'],r['stock']) for r in rows],[('AMD Ryzen 7 9700X CPU',2989,True),('Komplett-PC',42999,False),('Sale',899,True)])
        self.assertEqual(rows[0]['url'],'https://www.komplett.no/product/1309696');self.assertIn('/pc-komponenter/prosessorer/',rows[0]['path'])

class Task(test_tasks.Tasks):
    async def test_pc_from_start_to_note(self):
        asked=[]
        async def find(q): asked.append(q);return offers()
        self.web('A test of the RTX 5060 at https://test.no/a says it is fine.')
        with patch.object(shop,'find',find):
            await self.say('build me a piece','x');said=await self.say('15000 kroner for sim racing')
            self.assertIn('read real prices at Komplett',said)
            await self.say('yes, start the task',test_tasks.test_team.use('web_search',query='rtx test'),'Test.no says it is fine. https://test.no/a','{"ok":true,"missing":""}');await self.finish()
        self.assertEqual(tuple(asked),pcbuild.SEARCHES);self.assertEqual([s['state'] for s in tasks.current.steps],['done']*3)
        note=(self.root/'Notes/Task Build a PC.md').read_text();b=tasks.current.built
        self.assertIn('| **Total** |',note);self.assertIn('Check yourself before you buy',note);self.assertIn('test.no',note);self.assertIn(f"{b['total']:,}".replace(',',' '),self.told[-1][0])
        self.assertNotIn('What is your budget',self.told[-1][0]);self.assertIn('For 1 015 kroner more than your budget',note)
        self.approve.assert_not_awaited()
        self.assertIn('| **Total** |',await self.say('Show me the note'))
        tasks.current=None;self.assertIn('It is called Task Build a PC',await self.say('show me the note'))
    async def test_shop_is_down(self):
        async def find(q): raise RuntimeError('no page')
        self.web('Nothing.')
        with patch.object(shop,'find',find):
            await self.say('build a pc for 15000 kr for gaming','x')
            await self.say('yes',test_tasks.plan(('Think','think')),'Parts unknown.','{"ok":true,"missing":""}',test_tasks.result('I could not read the shop.'));await self.finish()
        self.assertEqual([s['state'] for s in tasks.current.steps],['failed','done']);self.assertIsNone(tasks.current.built)
    async def test_no_note_without_asking(self):
        await self.say('Show me the way home',test_tasks.test_team.use('save_note',title='x',text='y'),'Which way?')
        self.assertFalse((self.root/'Notes').exists())
for n in [x for x in dir(test_tasks.Tasks)]:
    if n.startswith('test_'): setattr(Task,n,None)       # only the new ones here

if __name__=='__main__':
    unittest.main()
