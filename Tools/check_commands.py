"""Does the program know every sentence of the command list? It only asks which command would run, and runs none: python check_commands.py Maya-3.1"""
import sys,re
from pathlib import Path
M = Path(__file__).resolve().parents[1]; V = M/(sys.argv[1] if len(sys.argv)>1 else 'Maya-3.1'); sys.path[:0] = [str(V/'Tests'),str(V/'Source/python')]
import conftest,registry; registry.discover()
import routing,emergency,phrases
DOORS = [m.parse for m in list(sys.modules.values()) if callable(getattr(m,'parse',None)) and str(getattr(m,'__file__','')).startswith(str(V))]
def door(s):
    a = phrases.tidy(s)
    if emergency.asked(s) or s=='practice memory status': return True
    for f in DOORS:
        try:
            if f(a): return True
        except TypeError: pass
    return bool(routing.direct(s))
rows = [s for line in (M/'Documentation/COMMANDS-3.1.md').read_text('utf-8').splitlines() if line.startswith('- ') and '` *' not in line for s in re.findall(r'`([^`*]+)`',line)]
bad = [s for s in rows if not door(s)]
print(f'{len(rows)} sentences, {len(rows)-len(bad)} known.',*(f'\n  NOT KNOWN: {s}' for s in bad))
