"""What a website shows to every visitor: what it is built with, and how its domain and connection are set up.

Passive only. One ordinary visit to the front page, the public DNS records, and the certificate that every browser gets. No port
scans, no guessing of addresses, no tries to get in, and nothing about persons. Nothing in the home network can be looked at."""
import asyncio
import json
import re
import socket
import ssl
import time
from datetime import datetime,timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote,urljoin,urlsplit
import activity
import fetching
import visual
from registry import jarvis_tool,schema

SCOPE = 'Only what the site shows to every visitor was looked at. Test further only on a website that is yours, or with written permission.'
_said = False
SITE = dict(type='string',minLength=3,maxLength=253)

class Unclear(Exception):
    pass

def domain(text):
    """The host in a text such as "https://www.Example.com/x", in the spelling of the DNS."""
    s = re.sub(r'\s*\b(?:dot|punktum)\b\s*','.',str(text).strip().lower()).strip(' .')
    host = urlsplit(s if '://' in s else 'https://'+s).hostname or ''
    try:
        host = host.encode('idna').decode('ascii')
    except UnicodeError:
        raise Unclear('That is not a domain.') from None
    if not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+(?:[a-z]{2,24}|xn--[a-z0-9-]{2,59})',host) or host.endswith(('.local','.localhost','.internal','.lan','.home','.arpa','.test','.invalid')):
        raise Unclear('I can only look at a public domain, such as example.com.')
    return host

DOUBLE = {'co.uk','org.uk','ac.uk','gov.uk','com.au','net.au','org.au','co.nz','co.jp','com.br','co.za','co.in','com.tr','com.mx','co.kr'}
def base(host):
    parts = host.split('.')
    return '.'.join(parts[-3:] if '.'.join(parts[-2:]) in DOUBLE else parts[-2:])

# ---- one ordinary visit ----

def visit(url,limit=1_500_000,seconds=12):
    """(final address, status, headers as [(name, value)], text, addresses on the way)"""
    until,way = time.monotonic()+seconds,[]
    for _ in range(6):
        r,sock = fetching.connect(url,{'Accept':'text/html,*/*;q=0.8'},until)
        try:
            heads = [(k.lower(),v) for k,v in r.getheaders()]
            way.append(url)
            to = dict(heads).get('location')
            if r.status in (301,302,303,307,308) and to:
                url = urljoin(url,to)
                continue
            data = b''
            while len(data)<limit and time.monotonic()<until:
                piece = r.read1(65536)
                if not piece:
                    break
                data += piece
            return url,r.status,heads,data.decode('utf-8',errors='replace'),way
        finally:
            sock.close()
    raise OSError('Too many redirects')

def front(host):
    """The front page, over https when that works."""
    try:
        return visit(f'https://{host}/')
    except ssl.SSLError:
        raise
    except OSError:
        return visit(f'http://{host}/')

# ---- what it is built with ----

# name, group, where, what it looks like. where: html, script (address), header (name: value), cookie, generator
SIGNS = [
    ('WordPress','Website system','html',r'/wp-(?:content|includes)/'),('WordPress','Website system','generator',r'^WordPress ?([\d.]+)?'),('WooCommerce','Shop','html',r'plugins/woocommerce'),
    ('Shopify','Shop','html',r'cdn\.shopify\.com'),('Magento','Shop','html',r'(?:Magento_|mage/cookies|data-mage-init)'),('Wix','Website system','html',r'static\.(?:wixstatic|parastorage)\.com'),
    ('Squarespace','Website system','html',r'static1?\.squarespace\.com'),('Webflow','Website system','html',r'(?:data-wf-(?:page|site)|assets\.website-files\.com)'),('Drupal','Website system','generator',r'^Drupal ?(\d+)?'),
    ('Drupal','Website system','html',r'(?:/sites/default/files|data-drupal-)'),('Joomla','Website system','generator',r'^Joomla'),('Ghost','Website system','generator',r'^Ghost ?([\d.]+)?'),('Hugo','Website system','generator',r'^Hugo ?([\d.]+)?'),
    ('Next.js','Framework','html',r'(?:id="__NEXT_DATA__"|/_next/static/|self\.__next_f)'),('React','Framework','html',r'(?:data-reactroot|id="__NEXT_DATA__"|/_next/static/|react-dom(?:[@./-]([\d.]+\d))?|data-react-helmet)'),
    ('Nuxt','Framework','html',r'(?:id="__nuxt"|window\.__NUXT__|/_nuxt/)'),('Vue','Framework','html',r'(?:data-v-[0-9a-f]{8}|/_nuxt/|vue(?:\.runtime)?(?:\.global)?(?:\.prod)?(?:\.min)?\.js)'),('Vue','Framework','script',r'vue@([\d.]+\d)'),
    ('Angular','Framework','html',r'ng-version="([\d.]+)"'),('AngularJS (old)','Framework','script',r'angular(?:js)?[/@-]?(1\.[\d.]+\d)?.*angular(?:\.min)?\.js'),('Svelte','Framework','html',r'(?:class="[^"]*\bsvelte-[a-z0-9]{5,8}\b|/_app/immutable/)'),
    ('Astro','Framework','html',r'(?:<astro-island|data-astro-)'),('Gatsby','Framework','html',r'id="___gatsby"'),('Remix','Framework','html',r'window\.__remixContext'),('HTMX','Library','script',r'htmx(?:\.org)?(?:@([\d.]+\d))?'),
    ('jQuery','Library','script',r'jquery(?:[.@/-]v?(\d+\.\d+(?:\.\d+)?))?[^/]*(?:\.min)?\.js'),('Bootstrap','Library','html',r'bootstrap(?:[@/-](\d+\.\d+(?:\.\d+)?))?[^"\']{0,40}\.(?:css|js)'),('Tailwind CSS','Library','html',r'(?:cdn\.tailwindcss\.com|--tw-[a-z-]+:)'),
    ('Alpine.js','Library','script',r'alpinejs(?:@([\d.]+\d))?'),('Three.js','Library','script',r'three(?:@([\d.]+\d)|(?:\.module)?(?:\.min)?\.js)'),('GSAP','Library','script',r'gsap'),
    ('Google Analytics','Measures visitors','html',r'(?:google-analytics\.com|gtag/js\?id=G-)'),('Google Tag Manager','Measures visitors','html',r'googletagmanager\.com/gtm'),('Meta Pixel','Measures visitors','html',r'connect\.facebook\.net/[^"\']*fbevents'),
    ('Hotjar','Measures visitors','html',r'static\.hotjar\.com'),('Matomo','Measures visitors','html',r'matomo\.(?:js|php)'),('Plausible','Measures visitors','html',r'plausible\.io/js'),('TikTok Pixel','Measures visitors','html',r'analytics\.tiktok\.com'),
    ('Cookiebot','Cookie banner','html',r'consent\.cookiebot\.com'),('OneTrust','Cookie banner','html',r'(?:cdn\.cookielaw\.org|onetrust)'),('Stripe','Payments','html',r'js\.stripe\.com'),('Klarna','Payments','html',r'(?:klarna\.com|klarnaservices\.com)'),
    ('Cloudflare','Server','header',r'^(?:cf-ray: |server: cloudflare)'),('nginx','Server','header',r'^server: nginx(?:/([\d.]+))?'),('Apache','Server','header',r'^server: apache(?:/([\d.]+))?'),('Microsoft IIS','Server','header',r'^server: microsoft-iis(?:/([\d.]+))?'),
    ('LiteSpeed','Server','header',r'^server: litespeed'),('Caddy','Server','header',r'^server: caddy'),('Vercel','Server','header',r'^(?:x-vercel-id: |server: vercel)'),('Netlify','Server','header',r'^(?:x-nf-request-id: |server: netlify)'),
    ('GitHub Pages','Server','header',r'^server: github\.com'),('Amazon CloudFront','Server','header',r'^x-amz-cf-id: '),('Fastly','Server','header',r'^x-served-by: cache-'),('Varnish','Server','header',r'^(?:via|x-varnish): .*'),
    ('PHP','Language','header',r'^x-powered-by: php(?:/([\d.]+))?'),('PHP','Language','cookie',r'^PHPSESSID'),('ASP.NET','Language','header',r'^x-(?:powered-by: asp\.net|aspnet-version: ([\d.]+))'),('ASP.NET','Language','cookie',r'^(?:ASP\.NET_SessionId|\.AspNetCore)'),
    ('Express','Language','header',r'^x-powered-by: express'),('Java','Language','cookie',r'^JSESSIONID'),('Laravel','Language','cookie',r'^(?:laravel_session|XSRF-TOKEN)')]

def tags(text):
    """(title, generator, addresses of scripts)"""
    try:
        from bs4 import BeautifulSoup
        page = BeautifulSoup(text,'html.parser')
        maker = page.find('meta',attrs={'name':re.compile('^generator$',re.I)})
        return visual.cut(page.title.get_text() if page.title else '',120),str(maker.get('content') or '') if maker else '',[str(s['src']) for s in page.find_all('script',src=True)]
    except ImportError:
        title = re.search(r'<title[^>]*>([^<]{1,300})',text,re.I)
        maker = re.search(r'<meta\b(?=[^>]*\bname=["\']generator["\'])[^>]*\bcontent=["\']([^"\']{1,200})',text,re.I)
        return visual.cut(title[1] if title else '',120),maker[1] if maker else '',re.findall(r'<script\b[^>]*\bsrc=["\']([^"\']{1,1000})',text,re.I)

def stack(heads,text,scripts,maker):
    """{group: [names, with the version when the page shows one]}"""
    cookies = [v.split('=',1)[0].strip() for k,v in heads if k=='set-cookie']
    fields = [f'{k}: {v}' for k,v in heads]
    found = {}
    for name,group,where,sign in SIGNS:
        rows = dict(html=[text],script=scripts,header=fields,cookie=cookies,generator=[maker])[where]
        hit = next((m for m in (re.search(sign,r,re.I) for r in rows) if m),None)
        if hit:
            version = next((g for g in hit.groups() if g),'')
            old = found.setdefault(group,{})
            old[name] = old.get(name) or version
    return {g:[n+(' '+v if v else '') for n,v in rows.items()] for g,rows in found.items()}

GROUPS = ('Website system','Shop','Framework','Library','Language','Server','Payments','Measures visitors','Cookie banner')
def remind():
    """The reminder is on every card, and is said once."""
    global _said
    first,_said = not _said,True
    return ' '+SCOPE if first else ''

async def failed(number,exc,host):
    activity.event('website check','failed / '+type(exc).__name__)
    await visual.close(number)
    if isinstance(exc,ssl.SSLError):
        return f'{host} has a certificate that is not in order: {why(exc)}.'
    if isinstance(exc,socket.gaierror):
        return f'{host} does not exist, or is not on the internet.'
    return f'I could not reach {host}.'

def why(exc):
    text = getattr(exc,'verify_message','') or getattr(exc,'reason','') or type(exc).__name__
    return visual.cut(str(text).lower(),90)

@jarvis_tool('inspect_website_stack','See what a public website is built with: framework, libraries, server and trackers. One ordinary visit to its front page.',schema(['site'],site=SITE),'low')
async def inspect_website_stack(site):
    try:
        host = domain(site)
    except Unclear as exc:
        return str(exc)
    number = await visual.show('brief',host,text='Looking at the front page…',loading=True)
    try:
        url,status,heads,text,_ = await asyncio.to_thread(front,host)
    except (OSError,ValueError) as exc:
        return await failed(number,exc,host)
    title,maker,scripts = await asyncio.to_thread(tags,text)
    found = stack(heads,text,scripts,maker)
    home = base(urlsplit(url).hostname)
    others = sorted({base(h) for h in (urlsplit(urljoin(url,s)).hostname for s in scripts) if h and '.' in h and base(h)!=home})
    rows = [f"{g}: {', '.join(found[g])}" for g in GROUPS if g in found]
    if others:
        rows.append(f"Scripts from {len(others)} other websites: {', '.join(others[:8])}"+(' and more' if len(others)>8 else ''))
    note = '' if status==200 else f'The front page answered {status}, so this can be incomplete. '
    if not rows:
        rows = ['Nothing that I recognise. It can be made by hand, or hide it well.']
    activity.event('website check',f'stack / {len(rows)}')
    where = urlsplit(url).hostname
    document = f'# What {where} is built with\n\n{url}\n\n'+'\n'.join('- '+r for r in rows)+f'\n\n{len(scripts)} scripts with an address of their own. {note}{SCOPE}\n'
    await visual.show('brief',f'{where}: built with',[visual.item(title or where,text=title,url=url)],rows,note+SCOPE,url=url,document=document,keep=number)
    main = [x for g in GROUPS[:6] for x in found.get(g,[])]
    trackers = found.get('Measures visitors',[])
    said = f"{where} shows {', '.join(main[:5])}." if main else f'{where} does not show what it is built with.'
    return said+(f" It measures visitors with {' and '.join(trackers[:3])}." if trackers else '')+remind()

# ---- the public DNS ----

def ask_dns(name,kind):
    """The records as texts. dnspython asks the DNS server of this PC. Without it, or when it gets no answer, the public one of Cloudflare."""
    try:
        import dns.exception
        import dns.resolver
        try:
            found = dns.resolver.resolve(name,kind,lifetime=5)
            return [b''.join(r.strings).decode('utf-8','replace') if kind=='TXT' else r.to_text().strip('"') for r in found]
        except (dns.resolver.NXDOMAIN,dns.resolver.NoAnswer):
            return []
        except dns.exception.DNSException:
            pass
    except ImportError:
        pass
    data = json.loads(fetching.fetch(f'https://cloudflare-dns.com/dns-query?name={quote(name)}&type={kind}',200_000,6,{'Accept':'application/dns-json'})[0])
    if data.get('Status') not in (0,3):
        raise OSError('No answer from the DNS')
    number = dict(A=1,NS=2,MX=15,TXT=16,AAAA=28,DS=43,CAA=257)[kind]
    return [re.sub(r'"\s*"','',str(a['data'])).strip('"') for a in data.get('Answer',[]) if a.get('type')==number]

def records(host):
    """What the DNS says, with None where it gave no answer."""
    home = base(host)
    def get(name,kind):
        try:
            return ask_dns(name,kind)
        except (OSError,ValueError,KeyError):
            return None
    txt = get(home,'TXT')
    marks = get('_dmarc.'+home,'TXT')
    return dict(home=home,mx=get(home,'MX'),ns=get(home,'NS'),caa=get(home,'CAA'),ds=get(home,'DS'),v6=get(host,'AAAA'),
        spf=None if txt is None else [t for t in txt if t.lower().startswith('v=spf1')],dmarc=None if marks is None else [t for t in marks if t.lower().startswith('v=dmarc1')])

def certificate(host):
    """What every browser gets when it connects."""
    address = fetching.lookup(host,443)
    with socket.create_connection((address,443),timeout=7) as raw,ssl.create_default_context().wrap_socket(raw,server_hostname=host) as s:
        c = s.getpeercert()
        maker = dict(x[0] for x in c.get('issuer',()))
        ends = datetime.fromtimestamp(ssl.cert_time_to_seconds(c['notAfter']),timezone.utc)
        return dict(version=s.version(),maker=maker.get('organizationName') or maker.get('commonName','unknown'),days=(ends-datetime.now(timezone.utc)).days)

GOOD,WARN,INFO = 'ok','look','info'
def judge(dns,cert,heads,url,way,plain_goes):
    """[(state, sentence)] in plain words, from what was found. Nothing is judged that gave no answer."""
    rows = []
    def row(state,text): rows.append((state,text))
    if isinstance(cert,str):
        row(WARN,'Certificate not in order: '+cert)
    elif cert:
        row(GOOD if cert['days']>14 else WARN,f"Certificate from {cert['maker']}, good for {cert['days']} more days")
        row(GOOD if cert['version'] in ('TLSv1.3','TLSv1.2') else WARN,f"Encryption: {cert['version'].replace('TLSv','TLS ')}")
    if plain_goes is not None:
        row(GOOD if plain_goes else WARN,'Goes to https by itself' if plain_goes else 'Can be read without encryption: http does not go on to https')
    h = {}
    for k,v in heads or []:
        h.setdefault(k,v)
    if heads:
        age = re.search(r'max-age=(\d+)',h.get('strict-transport-security',''))
        row(GOOD if age and int(age[1])>=15552000 else WARN,'HSTS: browsers always use https' if age and int(age[1])>=15552000 else 'HSTS is short' if age else 'No HSTS, so the first visit can go without encryption')
        policy = h.get('content-security-policy','')
        row(GOOD if policy else WARN,'Has a content security policy'+(', but it allows inline scripts' if re.search(r"script-src[^;]*'unsafe-inline'",policy) and "'nonce-" not in policy else '') if policy else 'No content security policy against foreign scripts')
        framed = 'frame-ancestors' in policy or h.get('x-frame-options')
        row(GOOD if framed else WARN,'Cannot be shown inside another website' if framed else 'Can be shown inside another website (clickjacking)')
        row(GOOD if h.get('x-content-type-options','').lower()=='nosniff' else WARN,'Files are not guessed at (nosniff)' if h.get('x-content-type-options','').lower()=='nosniff' else 'No nosniff')
        row(GOOD if h.get('referrer-policy') else INFO,'Referrer policy: '+visual.cut(h['referrer-policy'],50) if h.get('referrer-policy') else 'No referrer policy')
        loose = sorted({v.split('=',1)[0].strip()[:40] for k,v in heads if k=='set-cookie' and 'secure' not in [p.strip().lower() for p in v.split(';')[1:]]})
        if loose and url.startswith('https:'):
            row(WARN,'Cookies without the Secure mark: '+', '.join(loose[:4]))
        if re.search(r'/\d',h.get('server','')) or h.get('x-powered-by'):
            row(INFO,'Shows the version of its software: '+visual.cut(' '.join(x for x in (h.get('server',''),h.get('x-powered-by','')) if x),70))
    if dns['mx']==[] and dns['spf']==[]:
        row(INFO,'No mail at this domain')
    if dns['spf'] is not None:
        spf = dns['spf']
        strict = len(spf)==1 and re.search(r'[-~]all\b|\bredirect=',spf[0])
        row(GOOD if strict else WARN,'SPF says who may send mail' if strict else 'More than one SPF record, so none counts' if len(spf)>1 else 'SPF lets everybody send mail' if spf else 'No SPF, so others can more easily send mail in its name')
    if dns['dmarc'] is not None:
        mark = re.search(r'\bp=(\w+)',dns['dmarc'][0]) if dns['dmarc'] else None
        rule = mark[1].lower() if mark else ''
        row(GOOD if rule in ('reject','quarantine') else WARN,f'DMARC: false mail is {"refused" if rule=="reject" else "set apart"}' if rule in ('reject','quarantine') else 'DMARC only watches, it stops nothing' if rule else 'No DMARC against false mail')
    if dns['ds'] is not None:
        row(GOOD if dns['ds'] else INFO,'DNSSEC is on' if dns['ds'] else 'No DNSSEC')
    if dns['caa'] is not None:
        row(GOOD if dns['caa'] else INFO,'CAA says who may make certificates' if dns['caa'] else 'No CAA record')
    if dns['ns']:
        row(INFO,'Name servers: '+', '.join(sorted({base(n.strip('.').lower()) for n in dns['ns'] if '.' in n})))
    return rows

@jarvis_tool('check_domain_dns_security','Check how a public domain is set up: certificate, https, security headers, SPF, DMARC, DNSSEC. Only public information, no scanning.',schema(['site'],site=SITE),'low')
async def check_domain_dns_security(site):
    try:
        host = domain(site)
    except Unclear as exc:
        return str(exc)
    number = await visual.show('brief',host,text='Reading the public records…',loading=True)
    async def quiet(fn,*args):
        try:
            return await asyncio.to_thread(fn,*args)
        except (OSError,ValueError,KeyError) as exc:
            return exc
    dns,cert,page,plain = await asyncio.gather(quiet(records,host),quiet(certificate,host),quiet(visit,f'https://{host}/',300_000),quiet(visit,f'http://{host}/',1000))
    if isinstance(cert,OSError) and isinstance(page,Exception) and isinstance(plain,Exception) and not isinstance(cert,ssl.SSLError):
        return await failed(number,cert,host)
    if isinstance(dns,Exception):
        dns = dict(home=base(host),mx=None,ns=None,caa=None,ds=None,v6=None,spf=None,dmarc=None)
    good = page if not isinstance(page,Exception) else plain if not isinstance(plain,Exception) else None
    url,_,heads,_,way = good or (f'https://{host}/',0,None,'',[])
    rows = judge(dns,why(cert) if isinstance(cert,ssl.SSLError) else None if isinstance(cert,Exception) else cert,heads,url,way,None if isinstance(plain,Exception) else plain[0].startswith('https:'))
    bad,fine = [t for s,t in rows if s==WARN],[t for s,t in rows if s==GOOD]
    activity.event('website check',f'security / {len(fine)} ok / {len(bad)} to look at')
    marks = {GOOD:'✓',WARN:'!',INFO:'·'}
    order = [f'{marks[s]} {t}' for want in (WARN,GOOD,INFO) for s,t in rows if s==want]
    document = f'# {host}: public security check\n\n{datetime.now():%d.%m.%Y %H:%M}\n\n'+'\n'.join('- '+r for r in order)+f'\n\n{SCOPE}\n'
    # The card has room for eight lines. What is in order goes together in one.
    points = [f'! {t}' for t in bad[:6]]+(['✓ '+'. '.join(fine)] if fine else [])
    await visual.show('brief',f'{host}: {len(fine)} of {len(fine)+len(bad)} in order',points=points,text=SCOPE,url=url,document=document,keep=number)
    said = f'{host}: {len(fine)} of {len(fine)+len(bad)} checks are in order.'
    return said+(f" To look at: {'. '.join(bad[:3])}." if bad else ' I found nothing wrong.')+(f' And {len(bad)-3} more on the card.' if len(bad)>3 else '')+remind()

@jarvis_tool('osint_scope','Say what kind of website checks are done, and which are not.',schema(),'low')
async def osint_scope():
    return 'I do not do that. I only look at what a website shows to every visitor: what it is built with, its certificate, its headers and its public DNS records. For a website of your own, say: check the security of, and then the domain.'

# ---- sentences ----

HOST = r'(?P<site>(?:https?://)?(?:[\w-]+(?:\.| dot ))+[a-z]{2,24}/?)'
STACK = re.compile(rf"(?:(?:what|which) (?:is |are |does |do |did |tech(?:nology|nologies)? (?:stack )?(?:is|does|are) |framework (?:is|does) |stack (?:is|does) )?{HOST}(?: (?:is|was))? (?:built|made|running|run|use|uses|using|written)(?: (?:with|on|in|for))?(?: .{{0,30}})?|(?:inspect|analy[sz]e|check|show(?: me)?|look at|what(?:'s| is)) (?:the )?(?:tech(?:nology)?(?: stack)?|stack|frameworks?|frontend|front end|scripts) (?:of|on|behind|used by|used on) (?:the (?:website|site) )?{HOST.replace('site','site2')}|inspect (?:the )?(?:website|site) {HOST.replace('site','site3')})",re.I)
SAFE = re.compile(rf"(?:(?:check|audit|inspect|analy[sz]e|test|review|look at)(?: the)? (?:dns|ssl|tls|https?|security|certificate|cert|headers|security headers|domain|dns security|dns and ssl|email security|mail security)(?:(?:,| and|/| or) (?:the )?(?:dns|ssl|tls|security|certificate|headers|security headers))*(?: (?:records|settings|setup|security|headers))?(?: (?:of|on|for))?(?: (?:my|the))?(?: (?:website|site|domain))? {HOST}|(?:is|how (?:safe|secure) is) {HOST.replace('site','site2')}(?: (?:safe|secure|set up (?:well|right|safely)))?|audit {HOST.replace('site','site3')})",re.I)
MORE = re.compile(rf"\b(?:port ?scan|scan .{{0,30}}\bports?\b|nmap|sqlmap|pen ?test|penetration test|brute ?force|hack(?: into)?|exploit|ddos|find (?:hidden|secret) (?:pages|files|folders)|open ports|vulnerabilit(?:y|ies))\b",re.I)
def parse(s):
    s = re.sub(r'\s+',' ',s).strip(' .?!')
    if MORE.search(s) and re.search(HOST,s,re.I) and re.match(r'(?:can you |could you |please |maya,? )*(?:run|do|start|perform|scan|port|nmap|sqlmap|pen|brute|hack|exploit|ddos|find|use|try)',s,re.I):
        return 'osint_scope',{}
    for tool,wording in (('inspect_website_stack',STACK),('check_domain_dns_security',SAFE)):
        m = wording.fullmatch(s)
        if m:
            return tool,dict(site=(m['site'] or m['site2'] or m['site3'])[:253])
    return None
