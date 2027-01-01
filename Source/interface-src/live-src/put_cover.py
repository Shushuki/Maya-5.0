"""Puts cover.js and cover.css into the window and into both looks. Can run again: an older copy is taken out first."""
import sys
from pathlib import Path
src = Path(__file__).resolve().parent
hud = Path(sys.argv[1]) if len(sys.argv)>1 else src.parents[1]/'interface/hud'
def put(file,first,piece):
    raw = file.read_bytes()
    assert b'\r\n' not in raw,file
    text = raw.decode('utf-8')
    if first in text:
        text = text[:text.index(first)]
    file.write_bytes((text.rstrip('\n')+'\n'+piece.replace('\r\n','\n').strip('\n')+'\n').encode('utf-8'))
for name in ('cover.js','cover.css'):
    piece = (src/name).read_text('utf-8').strip('\n')
    for folder in (hud,hud/'looks/noctilux',hud/'looks/star'):
        put(folder/('hud.js' if name.endswith('js') else 'style.css'),piece.split('\n')[0],piece)
