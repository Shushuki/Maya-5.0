"""Bounded envelope on the public, post-effects playback clock."""
import math
import speech_gate

CONTROLS = {
    'gain':('Sensitivity',100,10,300,'%'),
    'floor':('Noise threshold',2,0,50,'%'),
    'attack':('Opening time',35,0,200,'ms'),
    'release':('Closing time',75,0,300,'ms'),
    'maximum':('Maximum opening',100,10,100,'%'),
}


def defaults():
    return {k:v[1] for k,v in CONTROLS.items()}


def card(settings):
    return dict(title='Lip calibration',text='Adjust during public playback in an off-air preview. Delay compensates for speaker buffering. Session only.',
                rows=[dict(title=label,control=dict(kind='slider',act='lip.'+key,value=settings[key],
                      low=low,high=high,step=1,unit=unit)) for key,(label,_,low,high,unit) in CONTROLS.items()])


def level(speech,playback):
    # Use only the 40 ms currently being played. Reject a concurrent line change.
    if playback is None or 'position' not in speech:
        return speech['level']
    if playback is not speech_gate.now:
        return 0
    samples,rate,_=playback
    at=int(speech['position']*rate)
    window=samples[at:at+max(1,int(.04*rate))]
    if not len(window):
        return 0
    return min(1.,4*math.sqrt(sum(float(v)**2 for v in window)/len(window)))


class Envelope:
    def __init__(self):
        self.reset()

    def reset(self):
        self.line=self.last=None
        self.value=0.

    def sample(self,line,amount,now,settings):
        target=0 if amount<settings['floor']/100 else min(settings['maximum']/100,amount*settings['gain']/100)
        ms=settings['attack' if target>self.value else 'release']
        if self.line!=line or not ms:
            self.value=target
        else:
            self.value+=(target-self.value)*(-math.expm1(-1000*max(0,now-self.last)/ms))
        self.last,self.line=now,line
        self.value=min(self.value,settings['maximum']/100)
        return 0 if self.value<.005 else self.value
