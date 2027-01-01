"""Only the local console accepts API keys. Store them under the Windows user's DPAPI."""
import ctypes as c
from ctypes import wintypes as wt
from getpass import getpass
from pathlib import Path
import os
from config import env,DATA

KEY_PATH = DATA/'.fish.dpapi'

class Blob(c.Structure):
    _fields_ = [('size',wt.DWORD),('data',c.c_void_p)]

def protect(raw,encrypt):
    buffer = c.create_string_buffer(raw)
    src = Blob(len(raw),c.cast(buffer,c.c_void_p))
    dst = Blob()
    api = c.WinDLL('crypt32',use_last_error=True)
    call = api.CryptProtectData if encrypt else api.CryptUnprotectData
    if not call(c.byref(src),None,None,None,None,1,c.byref(dst)):
        raise c.WinError(c.get_last_error())
    try:
        return c.string_at(dst.data,dst.size)
    finally:
        c.windll.kernel32.LocalFree(c.c_void_p(dst.data))

def wrong_provider(key):
    return key.strip().lower().removeprefix('bearer ').strip().startswith('gsk_')

def read_key():
    key=_configured()
    return '' if wrong_provider(key) else key

def _configured():
    if KEY_PATH.is_file():
        try:
            return protect(KEY_PATH.read_bytes(),False).decode('utf-8')
        except (OSError,ValueError):
            return ''
    return (env('FISH_API_KEY') or env('FISH_AUDIO_API_KEY') or '').strip()

def save_key(key):
    if wrong_provider(key):
        raise ValueError('This is a Groq key. Fish Audio needs its own API key. No request was sent.')
    if not key.isascii() or not key.isprintable() or any(k.isspace() for k in key) or len(key)<12:
        raise ValueError('Paste just the API key without Bearer or spaces.')
    encrypted=protect(key.encode(),True)
    if protect(encrypted,False)!=key.encode():
        raise OSError('Could not verify local credential storage.')
    temp=KEY_PATH.with_suffix('.tmp')
    temp.write_bytes(encrypted)
    os.replace(temp,KEY_PATH)

def configure():
    import activity
    print('Fish Audio | Maya voice')
    if wrong_provider(_configured()):
        print('Blocked a Groq key in the Fish slot. Revoke it in Groq if previously used here.')
        print('Type REMOVE for local Piper, or paste a Fish Audio key to replace it.')
    print('Fish mode sends spoken reply text to Fish Audio and may use paid credits.')
    print('Use Piper for private replies. Your microphone stays local.')
    print('Get your own API key at https://fish.ai/app/api-keys/')
    print('Enter to skip, or type REMOVE to clear the saved key and select Piper.')
    key=getpass('Paste API key to enable Fish (hidden): ').strip()
    if key=='REMOVE':
        KEY_PATH.unlink(missing_ok=True)
        activity.save('fish',False)
        print('Local Piper selected. Environment keys, if any, are unchanged.')
    elif key:
        if key=='14129c3e320149449d6bada6862f7338':
            raise ValueError('That is the voice ID. Enter your account API key instead.')
        save_key(key)
        activity.save('fish',True)
        activity.save('output',True)
        print('Saved locally for this Windows user. Restart Maya and click Test voice.')
    else:
        print('No changes made.')

if __name__=='__main__':
    try:
        configure()
    except (OSError,ValueError,EOFError) as exc:
        print('Fish setup failed:',exc)
        raise SystemExit(1)
