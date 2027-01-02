"""Intentional secondary movement. Explicit face and gesture cues win."""
import random


class Director:
    def __init__(self):
        self.listening=False
        self.public_line=None
        self.until=self.next_blink=self.next_look=0
        self.focus=0
        self.priority=0
        self.last=''
        self.face=self.move=''

    def event(self,kind,data,now):
        if kind=='microphone':
            self.listening=bool(data.get('on'))
            return
        if kind in ('mute','emergency'):
            self.until=self.focus=0
            return
        if kind=='game':
            kind=data.get('result','')
        if kind=="speech.start":
            self.public_line=data.get("line") if data.get("public") else None
        if kind=="speech.end":
            if self.public_line is None or data.get("line")!=self.public_line:
                return
            self.public_line=None
        if kind.startswith('speech.') and (kind=='speech.start' and not data.get('public') or data.get('stopped')):
            return
        cues={
            'viewer':(1,1.4,'',('','tilt'),-.32),
            'speech.start':(2,.55,'',('nod',''),.08),
            'speech.end':(2,.8,'',('','nod'),.18),
            'gift':(4,2.2,'happy',('bounce','gasp','nod'),-.26),
            'win':(3,2,'laughing',('bounce','nod'),-.12),
            'loss':(3,1.8,'sad',('shake','tilt'),.24)}
        if kind not in cues or now<self.until and self.priority>=cues[kind][0]:
            return
        self.priority,duration,self.face,options,self.focus=cues[kind]
        self.move=random.choice([m for m in options if m!=self.last] or options)
        self.last=self.move
        self.until=now+duration

    def frame(self,now,face,move):
        if now>=self.next_look:
            self.next_look=now+random.uniform(3,7)
            self.idle=random.choice((0,0,-.09,.09))
        if now>=self.next_blink:
            self.next_blink=now+random.uniform(2.7,6.2)
        active=now<self.until
        face=face or (self.face if active else '')
        move=move or (self.move if active else '')
        gaze=self.focus if active else .22 if self.listening else self.idle
        if face=='blush':
            gaze=.4
        elif face=='thinking':
            gaze=-.18
        return dict(face=face,move=move,gaze=gaze,blink=self.next_blink-now<.13)
