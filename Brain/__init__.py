"""What is new in Maya 4.0. Each module can be switched off alone. Then she behaves in that part like Maya 3.1, and nothing else changes.

A module here gives advice or keeps a record. It never speaks by itself: on stage only director.py decides, and only stage.say has the mouth.
The health log is outside of all of this. It looks at every sentence first, and nothing here may wait, filter or note anything about it.
"""
import activity

NAMES = dict(natural='Natural conversation',recognition='Returning viewers',review='Repeat check',markers='Show markers',scoreboard='Read game results',events='What goes first',resources='The graphics card',memory='Her own memory',continuity='Sense of time',mood='Moods',character='Tastes and opinions',director='Her own ideas in quiet moments',interests='Unfinished interests',humour='Audience humour and callbacks')          # grows with every step that is finished
_on = {}
def on(name):
    """Is this module switched on? The stored choice is read once."""
    if name not in _on:
        try:
            _on[name] = bool(activity.preferences().get('brain_'+name,name not in ('recognition','scoreboard')))
        except Exception:
            return name not in ('recognition','scoreboard')
    return _on[name]
def switch(name,new):
    if name not in NAMES:
        raise ValueError(name)
    _on[name] = bool(new)
    activity.save('brain_'+name,_on[name])
    activity.event('brain 4',f"{NAMES[name]} / {'on' if new else 'off'}")

# Sliders: 0 to 100, and 50 is how she is made. level() turns one into a factor, 0.3 to 1.9
SLIDERS = dict(delivery='Kokoro pace',sarcasm='Sarcasm and teasing',initiative='How often she begins something by herself')
_level = {}
def slider(name):
    if name not in _level:
        try:
            import activity
            _level[name] = min(100,max(0,int(dict(activity.query('SELECT key,val FROM prefs WHERE key=?','slider_'+name)).get('slider_'+name,50))))
        except Exception:
            return 50
    return _level[name]
def set_slider(name,value):
    import activity
    if name in SLIDERS:
        _level[name] = min(100,max(0,int(value)))
        activity.save('slider_'+name,_level[name])
def level(name):
    s = slider(name)
    return round(.3+.7*s/50 if s<50 else 1+.9*(s-50)/50,2)
