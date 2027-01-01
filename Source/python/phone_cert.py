"""Jarvis' own certificate, so the connection between the phone and this PC is encrypted. Made on this PC, and the key never leaves it."""
import base64
import hashlib
import ipaddress
import secrets
from datetime import datetime,timedelta,timezone

def _der(tag,body):
    n = len(body)
    size = bytes([n]) if n<128 else (lambda b:bytes([0x80|len(b)])+b)(n.to_bytes((n.bit_length()+7)//8,'big'))
    return bytes([tag])+size+body
def _int(n): return _der(2,n.to_bytes(n.bit_length()//8+1,'big'))
def _seq(*parts): return _der(0x30,b''.join(parts))
def _oid(text):
    a,b,*rest = map(int,text.split('.'))
    out = bytes([a*40+b])
    for n in rest:
        part = [n&127]
        while n:=n>>7: part.append(n&127|128)
        out += bytes(reversed(part))
    return _der(6,out)
def _time(t): return _der(0x17,t.strftime('%y%m%d%H%M%SZ').encode())

SMALL = [p for p in range(3,2000) if all(p%q for q in range(2,int(p**.5)+1))]
def _prime(bits):
    while True:
        n = secrets.randbits(bits)|(3<<(bits-2))|1
        if any(n%p==0 for p in SMALL):
            continue
        d,s = n-1,0
        while d%2==0: d,s = d//2,s+1
        for _ in range(40):
            x = pow(secrets.randbelow(n-3)+2,d,n)
            if x in (1,n-1): continue
            for _ in range(s-1):
                x = x*x%n
                if x==n-1: break
            else: break
        else:
            return n

def _pem(kind,der):
    return f'-----BEGIN {kind}-----\n'+'\n'.join(base64.b64encode(der).decode()[i:i+64] for i in range(0,len(base64.b64encode(der)),64))+f'\n-----END {kind}-----\n'

def make(address,days=800):
    """(certificate, private key, fingerprint) for one address in the home network."""
    e = 65537
    while True:
        p,q = _prime(1024),_prime(1024)
        phi = (p-1)*(q-1)
        if abs(p-q).bit_length()>1000 and phi%e: break
    n,d = p*q,pow(e,-1,phi)
    rsa = _seq(_oid('1.2.840.113549.1.1.1'),_der(5,b''))
    public = _seq(rsa,_der(3,b'\0'+_seq(_int(n),_int(e))))
    sign = _seq(_oid('1.2.840.113549.1.1.11'),_der(5,b''))
    name = _seq(_der(0x31,_seq(_oid('2.5.4.3'),_der(0x0c,b'Maya at home'))))
    now = datetime.now(timezone.utc)
    ext = lambda oid,body,critical=False:_seq(_oid(oid),*([_der(1,b'\xff')] if critical else []),_der(4,body))
    more = _der(0xa3,_seq(ext('2.5.29.19',_seq(),True),ext('2.5.29.15',_der(3,b'\x05\xa0'),True),ext('2.5.29.37',_seq(_oid('1.3.6.1.5.5.7.3.1'))),
        ext('2.5.29.17',_seq(_der(0x87,ipaddress.ip_address(address).packed)))))
    body = _seq(_der(0xa0,_int(2)),_int(secrets.randbits(120)|1),sign,name,_seq(_time(now-timedelta(days=1)),_time(now+timedelta(days=days))),name,public,more)
    mark = bytes.fromhex('3031300d060960864801650304020105000420')+hashlib.sha256(body).digest()
    padded = b'\0\1'+b'\xff'*(256-3-len(mark))+b'\0'+mark
    signature = pow(int.from_bytes(padded,'big'),d,n).to_bytes(256,'big')
    cert = _seq(body,sign,_der(3,b'\0'+signature))
    key = _seq(_int(0),*map(_int,(n,e,d,p,q,d%(p-1),d%(q-1),pow(q,-1,p))))
    return _pem('CERTIFICATE',cert),_pem('RSA PRIVATE KEY',key),hashlib.sha256(cert).hexdigest().upper()
