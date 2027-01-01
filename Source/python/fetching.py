"""Reads one public web page or picture for the cards on the page. Only the standard library.

Nothing on this PC or in the home network can be reached this way, also not through a redirect, and what comes back is
limited in size. Pictures are drawn again here, so the page never loads anything from a stranger.
"""
import base64
import html
import http.client
import io
import ipaddress
import re
import socket
import ssl
import time
from urllib.parse import urljoin,urlsplit

AGENT = 'JarvisLocalAssistant/10.1 (personal use)'

def public(address):
    """The first address of the outside world, else an error."""
    ip = ipaddress.ip_address(address)
    ip = getattr(ip,'ipv4_mapped',None) or ip
    return ip.is_global and not ip.is_multicast

def lookup(host,port):
    found = [row[4][0] for row in socket.getaddrinfo(host,port,type=socket.SOCK_STREAM)]
    if not found or not all(public(a) for a in found):
        raise OSError('Not a public address')
    return found[0]

def proper(url,ports=(None,80,443)):
    u = urlsplit(str(url))
    if u.scheme not in ('http','https') or not u.hostname or u.username is not None or ports and u.port not in ports or '\\' in str(url) or any(ord(c)<=32 for c in str(url)):
        raise ValueError('A public web address is needed')
    return u

def connect(url,headers,until,ports=(None,80,443)):
    """(answer, socket) of a public address."""
    u = proper(url,ports)
    port = u.port or (443 if u.scheme=='https' else 80)
    left = max(.5,until-time.monotonic())
    # Connect to the address that was checked. Looking the name up again could give another one.
    sock = socket.create_connection((lookup(u.hostname,port),port),timeout=min(6,left))
    try:
        if u.scheme=='https':
            sock = ssl.create_default_context().wrap_socket(sock,server_hostname=u.hostname)
        line = http.client.HTTPConnection(u.hostname,port)
        line.sock = sock
        line.request('GET',(u.path or '/')+('?'+u.query if u.query else ''),headers={'User-Agent':AGENT,'Accept':'*/*','Accept-Language':'en,nb;q=0.8','Accept-Encoding':'identity','Connection':'close',**(headers or {})})
        return line.getresponse(),sock
    except http.client.HTTPException as exc:
        sock.close()
        raise OSError('Unclear answer') from exc
    except BaseException:
        sock.close()
        raise

def once(url,limit,until,headers=None,ports=(None,80,443)):
    r,sock = connect(url,headers,until,ports)
    try:
        if r.status in (301,302,303,307,308) and r.getheader('Location'):
            return None,'',urljoin(url,r.getheader('Location'))
        if r.status!=200:
            raise OSError(f'The website answered {r.status}')
        data = b''
        while chunk := r.read1(65536):
            data += chunk
            if len(data)>limit:
                raise OSError('Too large')
            if time.monotonic()>until:
                raise TimeoutError('Too slow')
        return data,(r.getheader('Content-Type') or '').lower(),url
    except http.client.HTTPException as exc:
        raise OSError('Unclear answer') from exc
    finally:
        sock.close()

def fetch(url,limit=3_000_000,seconds=9,headers=None,ports=(None,80,443)):
    """(bytes, content type, final address)"""
    until = time.monotonic()+seconds
    for _ in range(4):
        data,kind,url = once(url,limit,until,headers,ports)
        if data is not None:
            return data,kind,url
    raise OSError('Too many redirects')

def flow(url,headers,stopped):
    """The pieces of something that does not end, such as a live stream."""
    for _ in range(4):
        r,sock = connect(url,headers,time.monotonic()+9,None)        # a live is often sent on to another port
        try:
            if r.status in (301,302,303,307,308) and r.getheader('Location'):
                url = urljoin(url,r.getheader('Location'))
                continue
            if r.status!=200:
                raise OSError(f'The website answered {r.status}')
            sock.settimeout(12)
            while not stopped():
                chunk = r.read1(65536)
                if not chunk:
                    return
                yield chunk
            return
        finally:
            sock.close()

def picture(url,size=(640,480)):
    """A picture as a small JPEG for the page, or '' when it cannot be used."""
    from PIL import Image
    try:
        data,_,_ = fetch(url)
        image = Image.open(io.BytesIO(data),formats=('JPEG','PNG','WEBP','GIF'))
        if image.width*image.height>40_000_000 or min(image.size)<40:
            return ''
        image = image.convert('RGBA')
        image.thumbnail(size)
        plain = Image.new('RGB',image.size,'white')
        plain.paste(image,mask=image.getchannel('A'))
        out = io.BytesIO()
        plain.save(out,'JPEG',quality=82)
        return base64.b64encode(out.getvalue()).decode('ascii')
    except (OSError,ValueError,SyntaxError,Image.DecompressionBombError):
        return ''

def facts(url):
    """What a page says about itself: title, text and picture."""
    data,kind,url = fetch(url,2_000_000)
    if 'html' not in kind:
        raise OSError('Not a web page')
    text = data.decode('utf-8',errors='replace')
    found = {}
    for tag in re.findall(r'<meta\b[^>]{0,3000}>',text[:600_000],re.I):
        at = {k.lower():html.unescape(a or b) for k,a,b in re.findall(r'([\w:-]+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\')',tag)}
        key = (at.get('property') or at.get('name') or '').lower()
        if key and at.get('content'):
            found.setdefault(key,at['content'].strip())
    title = re.search(r'<title[^>]*>([^<]{1,300})',text,re.I)
    image = found.get('og:image') or found.get('twitter:image') or ''
    return dict(title=' '.join((found.get('og:title') or (html.unescape(title[1]) if title else '')).split())[:160],
                text=' '.join((found.get('og:description') or found.get('description') or '').split())[:600],
                image=urljoin(url,image) if image else '',url=url)
