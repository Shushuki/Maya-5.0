"""The singer: turns a song that Maya wrote into sound. It runs in a Python of its own (the folder Singer), never inside Maya's program.

python sing.py FOLDER [--home FOLDER_OF_THE_SINGER] [--device auto|cpu|cuda] [--steps 12] [--takes 1] [--threads 0]
FOLDER has sheet.json, written by python/songwriter.py. Each part that is sung is kept as part-NAME.wav, so a song that was stopped,
for example because a game started, goes on where it was. At the end there are song.wav and vocals.wav.
The voice model is SoulX-Singer (Apache 2.0). Every line that this prints is JSON, so that the program that started it can follow along.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent/'python'))
import places

ROOM = 5e9                       # bytes of free graphics memory. The singer takes about four

def tell(**row):
    print(json.dumps(row),flush=True)

def polite():
    """Games, the voice and the brain go first."""
    try:
        if os.name=='nt':
            import ctypes
            k = ctypes.windll.kernel32
            k.GetCurrentProcess.restype = ctypes.c_void_p
            k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()),0x4000)     # below normal
        else:
            os.nice(5)
    except Exception:
        pass

def main():
    p = argparse.ArgumentParser()
    p.add_argument('folder')
    p.add_argument('--home',default=str(places.MEDIA/'Singer'))
    p.add_argument('--device',default='auto')
    p.add_argument('--steps',type=int,default=12)
    p.add_argument('--cfg',type=float,default=3)
    p.add_argument('--takes',type=int,default=1,help='sing each part this often and keep the best')
    p.add_argument('--threads',type=int,default=0)
    a = p.parse_args()
    polite()
    import numpy as np
    import soundfile as sf
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import band
    folder,here,start = Path(a.folder),Path(__file__).resolve().parent,time.time()
    sheet = json.loads((folder/'sheet.json').read_text('utf-8'))
    files = {part['name']:folder/f'part-{part["name"]}.wav' for part in sheet['parts']}
    todo = [part for part in sheet['parts'] if not files[part['name']].is_file()]
    if todo:
        home = Path(a.home)
        source = next(x for x in sorted(home.glob('SoulX-Singer*')) if (x/'soulxsinger').is_dir())
        sys.path.insert(0,str(source))
        import torch
        from soulxsinger.models.soulxsinger import SoulXSinger
        from soulxsinger.utils.data_processor import DataProcessor
        from soulxsinger.utils.file_utils import load_config
        card = a.device=='cuda' or a.device=='auto' and torch.cuda.is_available()
        device = 'cuda' if card else 'cpu'
        if card and torch.cuda.mem_get_info()[0]<ROOM:
            raise MemoryError('The graphics card has no room now.')
        torch.set_num_threads(a.threads or max(2,(os.cpu_count() or 4)//2))
        model = SoulXSinger(load_config(str(source/'soulxsinger/config/soulxsinger.yaml'))).eval()
        model.load_state_dict(torch.load(home/'model.pt',weights_only=True,map_location='cpu',mmap=True)['state_dict'],strict=True)
        model.to(device)
        tell(step='loaded',device=torch.cuda.get_device_name(0) if card else 'cpu',threads=torch.get_num_threads(),seconds=round(time.time()-start,1))
        data = DataProcessor(hop_size=480,sample_rate=24000,phoneset_path=str(source/'soulxsinger/utils/phoneme/phone_set.json'),device=device)
        wav,_ = sf.read(str(here/'voice.wav'),dtype='float32')
        for n,part in enumerate(sheet['parts']):
            if part not in todo:
                continue
            voice = data.process(json.loads((here/'voice.json').read_text('utf-8'))[0])
            voice['waveform'] = torch.from_numpy(wav)[None][:,:voice['mel2note'].shape[1]*480].to(device)
            begin,best,mark = time.time(),None,-9
            for take in range(max(1,a.takes)):
                torch.manual_seed(sheet['seed']%100000+n*100+take)
                with torch.no_grad():
                    x = model.infer(dict(prompt=voice,target=data.process(dict(part['score']))),n_steps=a.steps,cfg=a.cfg,control='score')
                x = x.squeeze().float().cpu().numpy()
                if np.isfinite(x).all() and np.abs(x).max()>.02 and (good := band.quality(part,x))>mark:
                    best,mark = x,good
                if mark>.93:
                    break
            if best is None:
                raise RuntimeError('This part came out silent.')
            x = best
            half = files[part['name']].with_suffix('.tmp')
            sf.write(half,x,24000,format='WAV',subtype='FLOAT')
            half.replace(files[part['name']])
            tell(step='part',name=part['name'],done=n+1,of=len(sheet['parts']),sound=round(len(x)/24000,1),good=mark,takes=take+1,seconds=round(time.time()-begin,1),
                 memory=round(torch.cuda.max_memory_allocated()/1e9,1) if card else 0)
    sung = {name:sf.read(str(file),dtype='float32')[0] for name,file in files.items()}
    song,voice = band.mix(sheet,sung)
    sf.write(folder/'song.wav',song,24000)
    sf.write(folder/'vocals.wav',voice,24000)
    tell(step='ready',length=round(len(song)/24000,1),seconds=round(time.time()-start,1))

if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        tell(step='error',what=type(exc).__name__+': '+str(exc)[:400])
        sys.exit(1)
