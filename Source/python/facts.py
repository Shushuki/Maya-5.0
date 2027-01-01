"""Check a report against the text its author really read. No model is involved."""
import re

URLS = re.compile(r'(?:https?://|www\.)[^\s<>()\[\]"]+',re.I)
NUMBER = re.compile(r'\d+(?:[ \u00a0\u202f,.]\d{3})+(?![\d])(?:\.\d+)?|\d+(?:[.,]\d+)?')
FACTORS = (3.28084,0.621371,2.20462,0.3937)     # metres, kilometres, kilograms, centimetres
BEST = re.compile(r'\b(?:tallest|highest|biggest|largest|longest|deepest|oldest|fastest|smallest|best|most|heaviest|widest)\b',re.I)

def numbers(text):
    found = {}
    for m in NUMBER.finditer(URLS.sub(' ',text)):
        raw = m[0]
        plain = re.sub(r'[ \u00a0\u202f,.](?=\d{3}(?!\d))','',raw).replace(',','.')
        try:
            found[raw] = float(plain)
        except ValueError:
            continue
    return found

def address(url):
    return re.sub(r'^(?:https?://)?(?:www\.)?','',url.lower()).rstrip('/.,;:')

def unsupported(report,sources):
    """Numbers and web addresses in the report that no source contains. Unit conversions are fine."""
    known = list(numbers(sources).values())
    def supported(n):
        if n<10 or n in known:
            return True
        near = [k*f for k in known for f in FACTORS]+[k/f for k in known for f in FACTORS]
        return any(abs(n-v)<=max(1,.01*v) for v in near) or any(k%1 and round(k)==n for k in known)
    missing = [raw for raw,n in numbers(report).items() if not supported(n)]
    flat = re.sub(r'\s*›\s*','/',sources.lower())
    return missing+[u.rstrip('.,;:') for u in URLS.findall(report) if address(u) not in flat]

def hint(task):
    if not BEST.search(task):
        return ''
    return ('\nThis asks for a record. Search for a ranked list, for example "list of ... by height", and check in the results '
            'whether different ways of measuring give different winners. Name each winner and how it was measured.')
