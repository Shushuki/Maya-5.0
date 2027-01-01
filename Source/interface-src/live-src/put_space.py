"""put_space.py <project>: puts space.js and space.css of this folder at the end of both looks and of the look in use. Run it again after a change."""
import sys
from pathlib import Path
here,hud = Path(__file__).resolve().parent,Path(sys.argv[1])/'interface'/'hud'
JS,CSS = '// ---- Real 3D for what she looks up ----','/* ---- Real 3D for what she looks up (space.js) ---- */'
EXTRA = '@media(min-width:900px){.holo.intel:not(.small):not(.fullscreen) .holoPic{height:min(360px,40vh)}}\n'       # Noctilux alone
read = lambda f:f.read_text('utf-8').replace('\r\n','\n')
def look(folder):
    return 'noctilux' if 'content="noctilux"' in read(folder/'index.html') else 'star'
for folder in (hud/'looks'/'star',hud/'looks'/'noctilux',hud):
    for name,mark in (('hud.js',JS),('style.css',CSS)):
        old = read(folder/name)
        more = read(here/('space.js' if name=='hud.js' else 'space.css')).lstrip('\n')
        assert more.startswith(mark) and old.count(mark)<2
        text = old.split(mark)[0].rstrip()+'\n'+('\n' if name=='style.css' else '')+more
        if name=='style.css' and look(folder)=='noctilux':
            text += EXTRA
        (folder/name).write_text(text,'utf-8',newline='\n')
        print(look(folder),folder.name,name,len(text))
