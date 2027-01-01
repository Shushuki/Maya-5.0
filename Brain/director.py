"""What she could begin by herself in a quiet moment, and which of it is best now.

python/director.py stays the one that decides on a show when somebody has to speak, and stage.say stays the only mouth. This file answers one question for them, and for small talk at home:
"nobody needs you, what is on your mind?" The modules hand in what they have, this picks one or none.
- Order: what Robin wanted to come back to, then an old joke that fits, then her own interests. How much she feels like it now decides whether anything comes at all.
- Not two of the same sort in a row, and a while between two of them, so her other subjects have room.
- Nothing of it happens while somebody waits for an answer, while something serious was said, or while Robin wants to concentrate. A practice uses nothing up.
"""
import random
import time
import places
import Brain
from Brain import continuity,interests,memory,mood

APART = (240,480)                # seconds between two things of her own on a show
_last,_next,_sort = 0.,0.,''
def clear():
    """A show begins: she says hello and settles first."""
    global _next,_sort
    _next,_sort = time.monotonic()+random.uniform(100,220)/drive(),''
def drive():
    """How much she takes the lead by herself, 0.5 to 1.8. The slider, and her mood."""
    m = mood.now()
    felt = dict(bored=1.25,excited=1.15,curious=1.15,playful=1.1,relaxed=.85,thoughtful=.95,serious=.4).get(m.strong(),1.) if m else 1.
    return max(.4,min(1.8,Brain.level('initiative')*felt))

class Offer:
    """One thing she could begin. row: the entry behind it. holds(line): does her line stay with it? said(line): it was heard."""
    def __init__(self,sort,task,about,row,holds,said,failed=lambda:None):
        self.sort,self.task,self.about,self.row,self.holds,self._said,self.failed = sort,task,about,row,holds,said,failed
    def said(self,line):
        import practice
        if practice.now and (not practice.now.keep or self.row.get('space')!=memory.PRACTICE):
            return               # a practice uses nothing up
        self._said(line)
def offers(pair=False,only=None):
    """What there is now, the most important first."""
    out = []
    if (row := continuity.follow()) and (pair or row['space']==memory.PUBLIC):
        out.append(Offer('follow',continuity.follow_task(row),row['about'],row,lambda line,r=row:continuity.fits(line,r),lambda line,r=row:memory.used(r)))
    if Brain.on('humour'):
        from Brain import humour
        if joke := humour.due():
            out.append(Offer('joke',humour.task(joke),joke['text'],joke,lambda line,r=joke:humour.holds(r,line),lambda line,r=joke:humour.told(r,line)))
    if row := interests.due(pair):
        out.append(Offer('interest',interests.task(row,pair),row['text'],row,lambda line,r=row:interests.holds(r,line),lambda line,r=row:interests.moved(r,line),lambda r=row:interests.failed(r)))
    return [o for o in out if not only or o.sort in only]
def pick(pair=False):
    """One of them or None. What Robin wanted to come back to always goes first."""
    rows = offers(pair)
    rows = [o for o in rows if o.sort=='follow'] or [o for o in rows if o.sort!=_sort] or rows
    if not rows:
        return None
    return rows[0] if rows[0].sort=='follow' else random.choices(rows,[dict(joke=1.2,interest=2.).get(o.sort,1.) for o in rows])[0]
def begun(offer):
    global _last,_next,_sort
    _last,_sort = time.monotonic(),offer.sort
    _next = _last+random.uniform(*APART)/drive()

class Supplier:
    """The hook of python/conversation.py during a show, the same small interface as show_plan.py."""
    def next(self,turns,now):
        import conversation
        import hosting
        if not Brain.on('director') or time.monotonic()<_next or hosting.quiet() or conversation.about_hard():
            return None
        offer = pick(bool(conversation.pair))
        if not offer:
            return None
        import activities
        tries = [0]
        def check(line):
            ok = offer.holds(line)
            tries[0] += not ok
            if tries[0]==2:
                import practice
                if not practice.now:
                    offer.failed()
                begun(offer)     # not the same thing again right away
            return ok
        def said(line='',at=0.):
            begun(offer)
            offer.said(line)
            _look(offer)
        segment = 'story' if offer.sort=='interest' and offer.row['sort']=='story' else 'own'
        return activities.Item('talk',offer.task,offer.about,segment,said,check)
def _look(offer):
    """She said that she wants to know something, so she looks it up, when that is allowed now."""
    if offer.sort!='interest' or offer.row['sort']!='question' or offer.row.get('fact'):
        return
    import director
    import practice
    if not practice.now and offer.row.get('space')==memory.PUBLIC and director.host and director.host.may_look():
        director.host.look_for(offer.row['text'])
supplier = Supplier()

def status():
    """Local diagnostic, without reading aloud any names, topics or viewer text."""
    import practice, stage
    def flag(name):
        return 'on' if Brain.on(name) else 'off'
    mode = 'practice' if practice.now else 'show' if stage.showing() else 'desktop'
    text = (f'Maya {places.VERSION}, Natural Personality {flag("natural")}. Mode {mode}. Director {flag("director")}. '
            f'Interests {flag("interests")}. Audience humour {flag("humour")}.')
    if practice.now:
        return text+' Practice reactions do not count.'
    if not stage.live():
        text += f' {len(interests.rows())} open interests.'
    return text
