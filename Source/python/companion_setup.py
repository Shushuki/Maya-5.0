"""Setup Maya Phone.bat: gives Maya one address of her own in Robin's Tailscale. companion_setup.py undo takes exactly that one away again.

It looks first, says what it will do, and asks. It never uses Funnel, so nothing is ever open to the internet, and it does not touch any other address."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

PORT = 8768
def tool():
    found = shutil.which('tailscale') or r'C:\Program Files\Tailscale\tailscale.exe'
    return found if Path(found).is_file() else ''
def run(*args,seconds=25):
    """(worked, text). Tailscale may wait for a click on its web page, so there is an end to it."""
    try:
        got = subprocess.run([tool(),*args],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=seconds,stdin=subprocess.DEVNULL)
        return got.returncode==0,(got.stdout+got.stderr).strip()
    except subprocess.TimeoutExpired as exc:
        return False,' '.join((x.decode('utf-8','replace') if isinstance(x,bytes) else x or '') for x in (exc.stdout,exc.stderr)).strip()
def parsed(text):
    try:
        return json.loads(text) if text.strip() else {}
    except ValueError:
        return None
def taken(serve,name,port=PORT):
    """Who has this port in Tailscale? '' nobody, 'maya' it is hers already, 'other' somebody else's."""
    web = (serve.get('Web') or {}).get(f'{name}:{port}') or {}
    if not web and str(port) not in (serve.get('TCP') or {}):
        return ''
    to = [(h or {}).get('Proxy') for h in (web.get('Handlers') or {}).values()]
    return 'maya' if to==[f'http://127.0.0.1:{port}'] else 'other'
def main(undo=False,ask=input):
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    if not tool():
        print('Tailscale is not on this PC.')
        return 1
    good,text = run('status','--json')
    state = parsed(text) if good else None
    if not state or state.get('BackendState')!='Running':
        print('Tailscale is not connected. Open Tailscale, switch it on, and start this again.')
        return 1
    name = str((state.get('Self') or {}).get('DNSName') or '').strip('.')
    if not name:
        print('This PC has no name in Tailscale. Switch on MagicDNS in the Tailscale admin page (DNS), and start this again.')
        return 1
    good,text = run('serve','status','--json')
    serve = parsed(text) if good else None
    if serve is None:
        print('I can not read which addresses Tailscale has already, so I change nothing. It said:\n'+text[:400])
        return 1
    others = [k for k in (serve.get('Web') or {}) if not k.endswith(f':{PORT}')]
    print(f'Your other Tailscale addresses on this PC: {len(others)}. They stay as they are.')
    mine = taken(serve,name)
    if mine=='other':
        print(f'Number {PORT} is used by something else in Tailscale. I change nothing. Tell Claude.')
        return 1
    if undo:
        if mine!='maya':
            print('Maya has no address there. Nothing to take away.')
            return 0
        good,text = run('serve',f'--https={PORT}','off')
        print('Her address is gone.' if good else 'That did not work:\n'+text[:400])
        return 0 if good else 1
    print(f'\nMaya gets this address, only for your own devices:\n\n   https://{name}:{PORT}\n\nIt is not on the internet. "Remove Maya Phone.bat" takes it away again.')
    if mine!='maya':
        if ask('\nType YES and press Enter: ').strip().upper()!='YES':
            print('Nothing was changed.')
            return 1
        good,text = run('serve','--bg',f'--https={PORT}',f'http://127.0.0.1:{PORT}')
        if not good:
            print('\nTailscale did not do it. When there is a link below, open it, allow HTTPS, and start this again:\n\n'+text[:600])
            return 1
        good,text = run('serve','status','--json')
        if taken((parsed(text) if good else None) or {},name)!='maya' or [k for k in others if k not in ((parsed(text) or {}).get('Web') or {})]:
            print('The result is not what I expected. Tell Claude:\n'+text[:600])
            return 1
    import companion
    companion.store()['host'] = f'{name}:{PORT}'
    companion.save()
    print('\nReady. Start Maya, open "Mobile Companion" in her menu, and switch it on.')
    return 0
if __name__=='__main__':
    raise SystemExit(main('undo' in sys.argv[1:]))
