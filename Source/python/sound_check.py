"""Is she really heard? It reads the level meter of Windows for the sound of this program. No recording, and never the microphone."""
import os
import time

HEARD = .004                     # peak. A quiet line of hers reaches about .1

def _meters(pids):
    """(peak of the sound of these programs, their volume, device name, its volume, muted) at this moment, on the output device in use."""
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities,IAudioEndpointVolume,IAudioMeterInformation
    device = AudioUtilities.GetSpeakers()
    raw = getattr(device,'_dev',device)
    end = raw.Activate(IAudioEndpointVolume._iid_,CLSCTX_ALL,None).QueryInterface(IAudioEndpointVolume)
    peak = own = 0.
    for s in AudioUtilities.GetAllSessions():
        if s.ProcessId in pids:
            peak = max(peak,s._ctl.QueryInterface(IAudioMeterInformation).GetPeakValue())
            volume = s.SimpleAudioVolume
            own = max(own,0. if volume.GetMute() else volume.GetMasterVolume())
    name = getattr(device,'FriendlyName','') or next((d.FriendlyName for d in AudioUtilities.GetAllDevices() if d.id==raw.GetId()),'')
    return peak,own,name,end.GetMasterVolumeLevelScalar(),bool(end.GetMute())

def measure(going,seconds=6,pids=None,read=_meters):
    """Look for as long as going() is true. dict(peak, own, device, volume, muted, heard, looks), or None when Windows does not tell."""
    try:
        import comtypes
        comtypes.CoInitialize()
    except (ImportError,OSError):
        return None
    try:
        pids,peak,row,looks,began = pids or {os.getpid()},0.,None,0,time.monotonic()
        while going() and time.monotonic()-began<seconds:
            row = read(pids)
            peak,looks = max(peak,row[0]),looks+1
            if peak>HEARD and looks>=8:
                break
            time.sleep(.06)
        if not row or looks<4:
            return None
        _,own,name,volume,muted = row
        return dict(peak=round(peak,4),own=round(own,2),device=name,volume=round(volume,2),muted=muted,heard=peak>HEARD and own>.01 and volume>.01 and not muted,looks=looks)
    except Exception:                    # no sound card, or another version of the library
        return None
    finally:
        comtypes.CoUninitialize()

def tell(row):
    """In words for Robin, or '' when all is well."""
    if not row or row['heard']:
        return ''
    why = ('it is muted in Windows' if row['muted'] else 'its volume is at zero' if row['volume']<=.01 else 'Windows has turned this program down in the volume mixer' if row['own']<=.01 else
        'no sound arrives there')
    return f'I am speaking, but you probably cannot hear me. The sound goes to {row["device"] or "the standard device"}, and {why}.'
