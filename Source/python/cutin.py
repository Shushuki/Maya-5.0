"""Notices that Robin talks while she speaks, so that she can stop. It knows the sound that she makes and learns how much of it comes back into the microphone.

With a headset nearly nothing comes back, and then every real word counts. With loudspeakers Robin has to be clearly louder than what comes back of her: when that is
not so, she finishes her line, and typing, the talk key and "Hey Maya" stop her as always. A cough or a door is too short for it.
"""
import time
import speech_gate
from realtime import Echo

NEED = 12                        # pieces of 20 ms: about a quarter of a second of real speech
class CutIn:
    def __init__(self,echo=None):
        self.echo = echo or Echo()           # it keeps what it learned from one line to the next
        self.row,self.fed,self.many = None,0,0.
        self.since = None                    # when this voice began
    def __call__(self,loud,speech):
        """One piece of the microphone while she speaks. True at the moment when Robin really talks into her line."""
        import numpy as np
        row,now = speech_gate.now,time.monotonic()
        if not row:
            self.row,self.many,self.since = None,0.,None
            return False
        if row is not self.row:
            self.row,self.fed,self.many,self.since = row,0,0.,None
        samples,rate,since = row
        size = int(rate*.02)
        while since+self.fed*.02<now+.1 and (self.fed+1)*size<=len(samples):
            part = samples[self.fed*size:(self.fed+1)*size]
            self.echo.out(float(np.abs(part).mean())*32767,since+self.fed*.02)
            self.fed += 1
        if self.echo.user(loud,now) and speech:
            self.since = self.since if self.many else now
            self.many += 1
        else:
            self.many = max(0.,self.many-.7)
        if self.many<NEED:
            return False
        self.many = 0.
        return True
