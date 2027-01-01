"""Choose PC parts that belong together, from real offers. No model is involved, so nothing can be made up."""
import re

SEARCHES = ('Ryzen AM5 CPU','B850 hovedkort','GeForce RTX skjermkort','RTX 5060','Radeon RX skjermkort 8GB','skjermkort 16GB',
            'DDR5 32GB 6000','DDR5 16GB 6000','NVMe SSD 1TB','strømforsyning 750W','strømforsyning 650W','kabinett ATX','luftkjøler CPU')

# Rough speed in games, RTX 5060 = 100. Only for choosing between offers, and never shown as a measurement.
GPUS = {'rtx 5090':(330,1000),'rtx 5080':(225,850),'rtx 5070 ti':(195,750),'rtx 5070':(160,650),'rtx 5060 ti':(115,600),'rtx 5060':(100,550),'rtx 5050':(76,550),'rtx 3050':(52,550),
        'rx 9070 xt':(187,750),'rx 9070 gre':(145,650),'rx 9070':(168,650),'rx 9060 xt':(107,550),'rx 7600 xt':(87,600),'rx 7600':(82,550),'arc b580':(92,600),'arc b570':(80,600)}
CPUS = {'9850x3d':132,'9950x3d':130,'9800x3d':130,'9900x3d':122,'7800x3d':118,'7600x3d':106,'7500x3d':100,'9950x':99,'9900x':97,'9700x':96,'9600x':93,'9600':91,'7700x':90,'7700':89,'7600x':88,'7600':86,'9500f':87,'7500f':83,'7500':82,'7400f':79,'8400f':70}
CORES = {'9950x3d':16,'9950x':16,'9900x3d':12,'9900x':12}
ORDER = ('processor','motherboard','graphics card','memory','storage','power supply','case','cooler')

def forms(text):
    """Sizes named in a text: ATX, mATX, ITX, EATX."""
    s = re.sub(r'micro[- ]?atx|\bm-?atx|\buatx','<m>',text.lower())
    s = re.sub(r'mini[- ]?itx|\bm-?itx','<i>',s)
    s = re.sub(r'\be-?atx','<e>',s)
    return {n for n,k in (('mATX','<m>'),('ITX','<i>'),('EATX','<e>')) if k in s}|({'ATX'} if re.search(r'\batx\b(?! ?\d)',s) else set())

def model(name,table):
    low = re.sub(r'\s+',' ',name.lower())
    for key in sorted(table,key=len,reverse=True):
        if re.search(r'(?<![a-z0-9])'+key.replace(' ',' ?')+r'(?![a-z0-9])',low):
            return key
    return None

def sort(rows):
    """Put every offer in stock into its kind, with what decides if it fits."""
    kinds = {k:[] for k in ORDER}
    for r in rows:
        path,name,spec = r['path'],r['name'],r['spec']
        both = name+' '+spec
        if not r['stock'] or '/pc-komponenter/' not in path or re.search(r'b-grade|demo|refurb',both,re.I):
            continue
        o = dict(r)
        if '/prosessorer/' in path and re.search(r'\bam5\b',spec,re.I):
            o['key'] = model(name,CPUS)
            o['cooler'] = bool(re.search(r'inkl\.? kjøler|med (?:wraith|kjøler)',spec,re.I))
            if o['key']: kinds['processor'].append(o)
        elif '/hovedkort/amd-socket/' in path and re.search(r'\bam5\b',spec,re.I) and re.search(r'\b(?:b850|b840|x870)',name,re.I):
            size = forms(spec) or forms(name)
            if len(size)==1:                    # an unknown size cannot be matched with a case
                o['form'] = size.pop()
                kinds['motherboard'].append(o)
        elif '/skjermkort/' in path:
            o['key'] = model(name,GPUS)
            gb = re.search(r'(\d+) ?gb',spec,re.I) or re.search(r'(\d+) ?gb?\b',name,re.I)
            o['gb'] = int(gb[1]) if gb else 0
            if o['key'] and 'pro' not in name.lower().split(): kinds['graphics card'].append(o)
        elif '/minnebrikker/' in path and re.search(r'ddr5',both,re.I) and not re.search(r'so-?dimm|impact|ecc|rdimm',both,re.I):
            gb,sticks = re.search(r'(\d+) ?gb',name,re.I),re.search(r'(\d) ?x ?(\d+) ?gb',spec,re.I)
            if gb and int(gb[1]) in (16,32,64):
                o['gb'],o['sticks'] = int(gb[1]),int(sticks[1]) if sticks else 1
                kinds['memory'].append(o)
        elif '/ssd-m2/' in path:
            size = re.search(r'(\d+) ?(tb|gb)\b',name,re.I)
            if size:
                o['gb'] = int(size[1])*(1000 if size[2].lower()=='tb' else 1)
                if 480<=o['gb']<=4000: kinds['storage'].append(o)
        elif '/stroemforsyning/enheter' in path and not re.search(r'\bsfx|\btfx|flex',both,re.I):
            watt = re.search(r'(?<!\d)([4-9]\d0|1[0-6]\d0) ?w(?:att)?\b',both,re.I) or re.search(r'(?<!\d)([5-9][05]0|1[0-6]\d0)(?!\d)',name)
            if watt and re.search(r'80 ?plus|80\+|cybenetics|gold|bronze|platinum',both,re.I):
                o['watt'] = int(watt[1])
                kinds['power supply'].append(o)
        elif re.search(r'/kabinetterbarebone/(?:midi|mini|full|big)-?tower',path) and not re.search(r'\bpsu\b|barebone|rack',both,re.I):
            o['fits'] = forms(spec)
            room = re.search(r'(?:opptil|up to|maks|max)\D{0,12}(\d{2,3}(?:[.,]\d)?) ?(cm|mm)[^,]{0,8}gpu|gpu\D{0,20}(\d{3}) ?mm',spec,re.I)
            if room:
                o['room'] = round(float(room[1].replace(',','.'))*(10 if room[2].lower()=='cm' else 1)) if room[1] else int(room[3])
            if o['fits']: kinds['case'].append(o)
        elif '/cpu-luftkjoeling/' in path and re.search(r'am ?5\b|am4/5',spec,re.I):
            kinds['cooler'].append(o)
    for rows in kinds.values():
        rows.sort(key=lambda o:o['price'])
    return kinds

def cheapest(rows,key):
    """The cheapest offer for each kind of the same thing."""
    best = {}
    for o in rows:
        best.setdefault(key(o),o)
    return list(best.values())

HAVE = dict((('graphics card',r'graphics card|gpu|video card|skjermkort'),('processor',r'processor|cpu'),('case',r'\bcase\b|cabinet'),('power supply',r'power supply|psu'),
             ('storage',r'\bssd\b|hard ?drive|storage|nvme'),('memory',r'memory|\bram\b'),('motherboard',r'motherboard'),('cooler',r'cooler')))
def owned(text):
    """Parts the user says he already has."""
    found = set()
    for part in re.split(r'[.,;]| but | and (?=i\b)',text.lower()):
        if re.search(r'\b(?:have|got|own|reuse|re-use|keep)\b',part) and not re.search(r"\b(?:no|not|don'?t|need|want)\b|n't",part):
            found |= {k for k,w in HAVE.items() if re.search(w,part)}
    return found

def options(kinds,have=(),work=False):
    """Every sensible combination that fits together: (value, total, parts)."""
    none = [None]
    boards = none if 'motherboard' in have else cheapest(kinds['motherboard'],lambda o:o['form'])
    cases = none if 'case' in have else kinds['case']
    shells = []
    for b in boards:
        c = next((c for c in cases if c is None or b is None or b['form'] in c['fits']),0)
        if c!=0: shells.append((b,c))
    shells.sort(key=lambda s:sum(o['price'] for o in s if o))
    supplies = none if 'power supply' in have else kinds['power supply']
    cooler = None if 'cooler' in have else next(iter(kinds['cooler']),0)
    memory = none if 'memory' in have else cheapest([o for o in kinds['memory'] if o['gb']<=(64 if work else 32)],lambda o:(o['gb'],min(o['sticks'],2)))
    disks = none if 'storage' in have else cheapest(kinds['storage'],lambda o:o['gb'])
    cards = none if 'graphics card' in have else cheapest(kinds['graphics card'],lambda o:(o['key'],o['gb']))
    chips = none if 'processor' in have else cheapest(kinds['processor'],lambda o:o['key'])
    found = []
    if not shells:
        return found
    board,case = shells[0]
    for gpu in cards:
        speed,watt = GPUS[gpu['key']] if gpu else (100,750)
        if gpu and gpu['gb']<8: speed *= .75
        if gpu and gpu['gb']>=16 and speed<140: speed *= 1.05
        supply = next((s for s in supplies if s is None or s['watt']>=watt),0)
        if supply==0: continue
        for cpu in chips:
            cool = None if cpu and cpu['cooler'] and not re.search('x3d',cpu['key']) else cooler
            if cool==0: continue
            chip = CPUS[cpu['key']] if cpu else 95
            if work and cpu: chip *= 1+(CORES.get(cpu['key'],8)-8)*.1
            for ram in memory:
                for disk in disks:
                    parts = dict(zip(ORDER,(cpu,board,gpu,ram,disk,supply,case,cool)))
                    value = speed**(.5 if work else .68)*chip**(.5 if work else .32)
                    if ram: value *= {16:1,32:1.07,64:1.1 if work else 1.07}[ram['gb']]*(.95 if ram['sticks']==1 else 1)
                    if disk: value *= .93 if disk['gb']<900 else 1 if disk['gb']<1900 else 1.03
                    found.append((value,sum(o['price'] for o in parts.values() if o),parts))
    return found

def choose(rows,budget,wish=''):
    """The best build within the budget. Raises RuntimeError when parts are missing in the shop."""
    kinds,have = sort(rows),owned(wish)
    empty = [k for k in ORDER if not kinds[k] and k not in have and k!='cooler']
    if empty:
        raise RuntimeError('Komplett showed no fitting '+', '.join(empty)+' in stock.')
    work = bool(re.search(r'video|edit|render|3d|cad|program|develop|stream|work|photo',re.sub(r'world of warcraft|network','',wish.lower()))) and not re.search(r'gam|racing|warcraft|simulator|play',wish.lower())
    every = options(kinds,have,work)
    if not every:
        raise RuntimeError('No combination of parts in stock fits together.')
    inside = [x for x in every if x[1]<=budget]
    best = max(inside,key=lambda x:(x[0],-x[1])) if inside else min(every,key=lambda x:x[1])
    value,total,parts = best
    # The next real step up, if it is near
    same = lambda new:all(not parts[k] or new[k]['gb']>=parts[k]['gb'] for k in ('memory','storage'))      # never a step down elsewhere
    more = [x for x in every if budget<x[1]<=budget*1.3 and x[0]>=value*1.12 and same(x[2])]
    step = min(more,key=lambda x:x[1]) if more and inside else None
    return dict(parts=parts,total=total,budget=budget,within=bool(inside),have=sorted(have),step=step and dict(total=step[1],parts=step[2]),count=sum(map(len,kinds.values())))

def checks(build):
    """What was compared, and what the shop's text does not say."""
    p,sure,look = build['parts'],[],[]
    cpu,board,gpu,ram,psu,case,cool = (p[k] for k in ('processor','motherboard','graphics card','memory','power supply','case','cooler'))
    if cpu and board: sure.append('Processor and motherboard both use socket AM5.')
    if board and ram: sure.append('AM5 boards use DDR5 memory, and the memory is DDR5 in desktop size.')
    if board and case: sure.append(f"The motherboard is {board['form']}, and the shop lists {board['form']} for the case.")
    if gpu and psu: sure.append(f"The power supply gives {psu['watt']} W. I use {GPUS[gpu['key']][1]} W as the minimum for this graphics card.")
    if cool: sure.append('The shop lists AM5 for the cooler.')
    elif cpu and cpu['cooler']: sure.append('A cooler is included with the processor.')
    if gpu and case: look.append(f"The length of the graphics card. The shop says the case has room for {case['room']} mm." if case.get('room') else 'That the graphics card is not too long for the case.')
    if cool and case: look.append('That the cooler is not too tall for the case.')
    if ram and ram['sticks']==1: look.append('The memory is one stick. Two sticks are a little faster in games.')
    if build['have']: look.append('That the parts you already have fit: '+', '.join(build['have'])+'. I only know that you have them.')
    look.append('Windows, a screen, keyboard and mouse are not included.')
    return sure,look
