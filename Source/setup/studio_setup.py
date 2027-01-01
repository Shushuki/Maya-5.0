"""Second part of Studio-Setup.cmd: puts the coding model in .env and checks the new parts. Lines that are not about models stay as they are."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'python'))      # the program itself
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
NAME = 'devstral:24b'

def put(text,key,value):
    line = key+'='+value
    if re.search(rf'(?m)^{key}=',text):
        return re.sub(rf'(?m)^{key}=[^\r\n]*',lambda m:line,text)
    return text.rstrip('\r\n')+'\n'+line+'\n'

def write(path=None,talk=False):
    path = path or HERE/'.env'
    if not path.is_file():
        shutil.copyfile(HERE/'.env.example',path)
    raw = path.read_bytes().decode('utf-8-sig')
    text = raw.replace('\r\n','\n')
    text = put(text,'STUDIO_MODEL',NAME)
    text = put(text,'OLLAMA_HEAVY_MODEL',NAME)
    text = put(text,'DEFAULT_BRAIN','heavy' if talk else 'standard')
    new = path.with_name('.env.new')
    new.write_bytes((text.replace('\n','\r\n') if '\r\n' in raw else text).encode())
    new.replace(path)

def check():
    import registry
    registry.discover()
    for name in ('build_simulation_or_3d','modify_simulation_or_3d','drag_item'):
        if name not in registry.tools:
            raise SystemExit(name+' is missing. Run Update.cmd again.')
    import firefox
    try:
        firefox.executable()
    except FileNotFoundError as exc:
        print(exc)
    print('The new parts load without errors.')

if __name__=='__main__':
    if sys.argv[1:]==['check']:
        check()
    else:
        write(talk='talk' in sys.argv[1:])
        print('.env now uses',NAME,'as the heavy brain and as the builder.')
