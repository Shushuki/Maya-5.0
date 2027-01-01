"""Second part of OBS-Setup.cmd: keeps the password of the OBS WebSocket server in .env and tries the connection."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'python'))      # the program itself
import getpass
import os
import re
import sys
import places
from config import BASE

def write(password,path=None):
    path = path or places.CONFIG/'.env'
    text = path.read_text(encoding='utf-8-sig') if path.is_file() else ''
    line = 'OBS_PASSWORD='+"'"+password.replace('\\','\\\\').replace("'","\\'")+"'"
    text = re.sub(r'(?m)^OBS_PASSWORD=.*$',lambda m:line,text) if re.search(r'(?m)^OBS_PASSWORD=',text) else text.rstrip('\r\n')+'\n'+line+'\n'
    path.write_text(text.lstrip('\n'),encoding='utf-8')

def main():
    print('In OBS: Tools, WebSocket Server Settings. Tick "Enable WebSocket server", then press "Show Connect Info" and copy the password.')
    word = getpass.getpass('Paste the password here (nothing is shown) and press Enter. Leave it empty to keep the old one: ').strip()
    if word:
        write(word)
        os.environ['OBS_PASSWORD'] = word
    import registry
    registry.discover()
    obs = sys.modules['jarvis_plugin_obs_tools']
    try:
        now = obs.look()
    except obs.Problem as exc:
        print(exc)
        return 1
    print('Connected. Scenes:',obs.listed(obs.scenes) or 'none')
    return 0

if __name__=='__main__':
    sys.exit(main())
