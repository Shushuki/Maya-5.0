"""Builds the window of Maya 5.0: python build.py -> ../../interface/maya4/index.html, style.css, app.js. No library, nothing inline, so the strict page rules of the program can stay.
The parts were copied from Interface-Preview on 30 December 2026. This copy belongs to the program: changes for the program are made here and never in Interface-Preview."""
import re
from pathlib import Path
S = Path(__file__).resolve().parent; O = S.parents[1]/'interface'/'maya4'; O.mkdir(exist_ok=True)
ORDER = ['aura/gl.js','aura/aura.js','ui/kit.js','pages/rules.js','pages/host.js','pages/voice.js','pages/highlights.js','pages/performance.js','pages/desk.js','pages/hub.js','pages/requests.js','pages/playground.js','pages/discord.js','pages/center.js','pages/sections.js','live/live-link.js','live/care.js','live/control.js','live/live-app.js']
EXT = sorted(f'pages/ext/{p.name}' for p in (S/'pages'/'ext').glob('*.js'))          # pages of other developers, see pages/sections.js
ORDER[ORDER.index('live/live-link.js'):ORDER.index('live/live-link.js')] = EXT
IMP = re.compile(r"^import \{([^}]+)\} from '(?:\.{1,2}/)+(?:\w+/)*([\w-]+\.js)'\s*$",re.M)
def build():
    texts = {p.split('/')[-1]:(S/p).read_text('utf-8') for p in ORDER}; wanted = {n:set() for n in texts}
    for t in texts.values():
        for names,f in IMP.findall(t): wanted[f] |= {n.strip() for n in names.split(',')}
    out = ["// Built by Source/interface-src/maya4/build.py. Do not edit here.\n'use strict';const M={};"]
    for n,t in texts.items():
        t = IMP.sub(lambda m:f"const {{{m[1]}}}=M['{m[2]}'];",t)
        t = re.sub(r'^((?:/\*\*?[^\n]*\*/\s*)?.*?)\bexport (const|function|class|async function)\b',r'\1\2',t,flags=re.M)
        assert not re.search(r'^\s*(import|export)\b',t,re.M),n
        out.append(f"M['{n}']=(()=>{{\n{t}\nreturn{{{','.join(sorted(wanted[n]|({'boot'} if n=='live-app.js' else set())))}}}}})();")
    js = '\n'.join(out)+"\nM['live-app.js'].boot();\n"
    js = 'if(document.body){\n'+(S/'live/cards.js').read_text('utf-8')+'\n}\n'+js            # the card for followers and goals, used in the picture for OBS only
    js = js.replace("const KEY='maya4-preview'","const KEY='maya4'"); assert "KEY='maya4'" in js
    return {'app.js':js,'style.css':(S/'ui/style.css').read_text('utf-8')+'\n'+(S/'live/live.css').read_text('utf-8')+'\n'+(S/'live/cards.css').read_text('utf-8')+'\n'+(S/'pages/pages.css').read_text('utf-8')+'\n'+(S/'pages/seven.css').read_text('utf-8'),
        'index.html':'<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Maya 5.0</title><link rel="icon" href="data:,"><link rel="stylesheet" href="style.css"></head>\n<body><div id="app"></div><script src="app.js" defer></script></body></html>\n'}
if __name__=='__main__':
    for name,text in build().items(): (O/name).write_text(text,'utf-8',newline='\n'); print(name,len(text))
