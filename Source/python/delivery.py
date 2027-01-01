"""How a line shall sound and look, as plain data next to it: never a part of the text, so it can not be spoken.

The present voice reads nothing of this but the face and the gesture, as before. A later voice can use the rest (stage.say hands it to voice.deliver, when there is one).
What is wrong or unknown is left out. Whoever makes a mistake here gets a normal line, never an error.
"""
NUMBERS = dict(intensity=(0.,1.),energy=(0.,1.),speed=(.8,1.2),pause=(0.,1.5))
REACTIONS = ('laugh','chuckle','sigh','gasp','')
def fit(data):
    """Only what is known, and inside its limits."""
    import stage
    out = {}
    if not isinstance(data,dict):
        return out
    for key,(low,high) in NUMBERS.items():
        value = data.get(key)
        if isinstance(value,(int,float)) and not isinstance(value,bool) and value==value:
            out[key] = round(min(high,max(low,float(value))),2)
    for key,known in (('emotion',stage.MOODS),('gesture',stage.GESTURES),('reaction',REACTIONS)):
        if isinstance(data.get(key),str) and data[key] and data[key] in known:
            out[key] = data[key]
    return out
LOUD = dict(laughing=.8,shocked=.85,angry=.75,smug=.5,happy=.55,blush=.4,thinking=.3,sad=.2)
def of(mood,gesture='',size='',soft=False):
    """A first guess in code from the face. The brain is not asked for it: every extra field makes its lines worse."""
    level = LOUD.get(mood,.5)*(.5 if soft else 1)
    return fit(dict(emotion=mood,gesture=gesture,intensity=level,energy=level,speed=.95 if soft or mood in ('sad','thinking') else 1.05 if level>.7 else 1.,pause=.5 if soft or size=='story' else .2,
        reaction='' if soft else dict(laughing='laugh',angry='sigh',shocked='gasp').get(mood,'')))
