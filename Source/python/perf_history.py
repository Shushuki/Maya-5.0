"""A bounded session trace. Only allow-listed numbers can reach the export."""
from collections import deque
import json
import math
import sys
import time

LABELS={'gpu':'GPU %','vram':'Dedicated GiB','gpu_shared':'Shared GiB','headroom':'Free VRAM GiB',
        'cpu':'CPU %','ram':'System RAM %','temp':'GPU °C','speed':'Tokens/s','load':'Load s',
        'speech_ms':'Playback to mouth ACK ms','fps':'Avatar FPS','drawing':'Outputs drawing'}
events={}


def generation(part):
    if not isinstance(part,dict):
        return
    count=part.get('eval_count',part.get('tokens'))
    seconds=part.get('eval_duration')
    if type(seconds) in (int,float):
        seconds/=1e9
    else:
        timing=part.get('seconds')
        seconds=timing.get('eval') if isinstance(timing,dict) else None
    if type(count) in (int,float) and type(seconds) in (int,float) and seconds>0:
        events['speed']=count/seconds
    if type(part.get('load_duration')) in (int,float):
        events['load']=part['load_duration']/1e9


class History:
    def __init__(self):
        self.rows=deque(maxlen=3600)
        self.begin=None

    def add(self,info,now):
        if self.begin is None:
            self.begin=now
        data={**info,**events}
        events.clear()
        module=sys.modules.get('avatar_output')
        if module and module.output.runner:
            outputs=[o for o in (module.output,module.output.secondary) if o]
            data['drawing']=sum(o in module.DRAWING for o in outputs)
            rates=[]
            for out in outputs:
                frames=list(out.frames)
                if len(frames)>1 and frames[-1]>frames[0] and now-frames[-1]<2:
                    rates.append((len(frames)-1)/(frames[-1]-frames[0]))
            if rates:
                data['fps']=min(rates)
        if data.get('vram_total') and data.get('vram') is not None:
            data['headroom']=max(0,data['vram_total']-data['vram'])
        self.rows.append(dict(seconds=round(now-self.begin,2),**{
            k:round(v,3) for k,v in data.items() if k in LABELS and type(v) in (float,int) and math.isfinite(v)}))

    def card(self):
        history=self.rows.copy()
        rows=list(history)[-48:]
        lines=[]
        for key,title in LABELS.items():
            values=[r[key] for r in rows if key in r]
            if not values:
                continue
            top=100 if '%' in title else max(1,max(values))
            chart=''.join(' ' if key not in r else '▁▂▃▄▅▆▇█'[max(0,min(7,round(7*r[key]/top)))] for r in rows)
            lines.append(f'{title} · last {values[-1]:g} · scale 0–{top:g}\n{chart}')
        return dict(title='Session history',text='Latest 48 samples, oldest first. Gaps mean no measurement. FPS uses the slower drawing output. The export keeps up to 3,600 samples.',
                    log=lines,buttons=[dict(text='Export diagnostics',act='diagnostics',off=not history)])

    def export(self,path):
        path.parent.mkdir(exist_ok=True,parents=True)
        path.write_text(json.dumps(dict(units=LABELS,samples=list(self.rows.copy())),indent=1),'utf8')
