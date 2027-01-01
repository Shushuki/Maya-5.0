"""Maya hosts alone, and tells long stories: "take over for five minutes", "I'm back", "what did I miss", "tell me a ten minute story about a lighthouse", "stop the story".

Only the commands. The state is in hosting.py and story.py, and director.py decides and speaks.
"""
import random
import time
import armory
from Brain import natural
import conversation
import director
import engine
import hosting
import practice
import retell
import stage
import story
import team
from registry import choice,jarvis_tool,schema

NUMBER = dict(type='integer',minimum=0,maximum=180)
def _shows():
    return stage.showing() in ('cohost','practice','twitch','youtube','tiktok') and engine.three()

@jarvis_tool('host_alone','Maya keeps a running show going alone, keeps Robin company, or leaves Robin in peace.',schema(how=choice('away','play','focus'),minutes=NUMBER),'low')
async def host_alone(how='away',minutes=0):
    minutes = max(0,min(180,int(minutes or 0)))
    if not engine.three():
        return 'That needs Maya 3. Say: switch to Maya 3. Then ask me again.'
    if not _shows():
        return 'There is no show that I could take over. Say: start practice with viewers, or start the co-host. Then I do it.'
    hosting.begin(how,minutes)
    if director.host:
        director.host.flow.more = False
        director.host.flow.gap = 2.5
    time_ = f' for {hosting.long(minutes)}' if minutes else ''
    if how=='away':
        return stage.ours(random.choice((f'Good. The show is mine{time_}.',f'Finally. My turn{time_}. Do not hurry back.',f'Go. I have this{time_}.',f'Leaving me alone with them{time_}? Bold. Close the door behind you.',f'Wait, really? Yes! I mean, oh no. Goodbye{time_}.',f'Okay, chat, act sad until the door is closed{time_}.')))
    if how=='play':
        return stage.ours(random.choice(('Good, you play and I talk. You do not have to answer.','Alright. I keep you company, you keep your eyes on the road.')))
    return stage.ours(f'Okay, I leave you alone{time_}. Say my name when you need me.')

def _gifts(a):
    page = stage.find('maya_tiktok_host')
    return page.given_since(getattr(a,'wall',0)) if page and hasattr(page,'given_since') else ()

@jarvis_tool('host_back','Robin is back and takes the show over again. Maya tells what happened meanwhile.',schema(only=choice('yes','no')),'low')
async def host_back(only='no'):
    """only: Robin just asks what they missed."""
    active = hosting.away()
    a = hosting.end()
    if active and natural.enabled():
        natural.floor_back(director.host)
        conversation.drop()
    if not a or a.how!='away':
        return random.choice(('Good. I was very quiet, and I want that noted.','There you are.')) if a else 'You did not miss anything. You were here.'
    if story.now and only=='no':
        story.now.paused = True              # they ask for it when they want the end
    hosting.keep(a)
    end_ = hosting.last[1] if hosting.last else time.monotonic()
    import desk
    if only=='no' and not desk.get('recap'):           # Robin takes over at once. The story of it only when they ask
        return stage.ours(random.choice(('Welcome back! The show is yours.','There you are. Your chair is still warm.','Oh good, you are back. Ask me what you missed, when you like.','Already? I had just finished changing the locks.','Oh. You again. Fine, it was getting a little too good in here.','Robin is back, everybody hide the fun. Ask me what you missed.','I did not miss you. I only looked at the door eleven times.')))
    if stage.showing() in ('tiktok','practice'):
        import maya_dialogue
        said = maya_dialogue.highlights(hosting.kept(a),stage.name,hosting._safe,_gifts(a))
        a.told = True
        return ('Welcome back! ' if only=='no' else '')+said
    rows = [r for r in hosting.kept(a) if r.who!='Robin'] or [r for r in list(conversation.turns) if a.since<=r.at<=end_ and r.who!='Robin']
    if a.told and only=='yes':
        # Use the original interval only. Never quote a viewer or a later remark.
        import chronicle, discreet, re
        if natural.enabled():
            page=getattr(a,'detail_page',0)
            answer=natural.detail(rows,lambda text:not stage.bad(text) and not chronicle.sensitive(text) and discreet.personal(text) is False,page)
            a.detail_page=page+1
            return answer
        highlights = []
        for row in rows:
            if row.who:
                continue
            text = ' '.join(row.text.split())
            if not text or stage.bad(text) or chronicle.sensitive(text) or discreet.personal(text) is not False:
                continue
            sentence = re.split(r'(?<=[.!?]) +',text)[0]
            if 4<=len(sentence.split())<=32 and len(sentence)<=175 and sentence not in highlights:
                highlights.append(sentence)
        if not highlights:
            return "I don't have any more lines I can quote from that break."
        return "Here’s what I said near the end. "+' '.join('“'+line+'”' for line in highlights[-2:])
    said = a.summary = getattr(a,'summary','') or await hosting.recap(a,rows,lambda *x:stage.ask(*x,go_on=stage.ASKED),retell._holds,stage.name,casual=natural.enabled())
    if a.told and only=='no':
        return 'You are here already. But fine. '+said
    a.told = True
    if natural.enabled():
        return ('Welcome back! ' if only=='no' else '')+said
    return ('Oh, you are back. ' if only=='no' else '')+said

@jarvis_tool('host_recall','Robin asks about the last away stretch. Maya answers from the recorded lines only.',schema(question=dict(type='string',maxLength=200)),'low')
async def host_recall(question=''):
    hosting.keep()
    return hosting.recall(question,stage.name)

@jarvis_tool('tell_story','A made-up story of Maya in several pieces, about as long as wished.',schema(about=dict(type='string',maxLength=100),minutes=NUMBER),'low')
async def tell_story(about='',minutes=0):
    minutes = max(1,min(story.MOST,int(minutes or story.USUAL)))
    if not engine.three():
        return 'Long stories need Maya 3. Say: switch to Maya 3. Then ask me again.'
    if about and stage.bad(about) in ('word','link'):
        return 'Not about that. Give me another subject.'
    own = not _shows()
    before = [story.last.plan['title']] if story.last else []
    made = await story.plan(lambda *x:stage.ask(*x,go_on=stage.ASKED),about,minutes,before)
    if not made or stage.bad(' '.join((made['title'],made['place'],*made['beats'],made['twist'],made['ending'])))=='word':
        return 'I have no good story right now. Ask me again in a moment, or give me a subject.'
    if own:                                  # at home there is no show, so she starts one of her own, only for this
        said = await stage.find('maya_practice').start_practice(way='company')
        if stage.showing()!='practice':
            return said
    tale = story.begin(made,minutes,about,own)
    if director.host:
        director.host.drop()
        director.host.flow.more = False
        director.host.ended = time.monotonic()
    return f'{random.choice(("Good.","Alright.","Sit down."))} {made["title"].strip(" .")}. I made it all up, and it takes about {hosting.long(minutes)}, more or less.'

@jarvis_tool('story_control','Go on with the story, stop it, or go to its end.',schema(what=choice('on','stop','end')),'low')
def story_control(what='on'):
    if what=='stop':
        tale = story.end()
        if tale and tale.own and practice.now:
            practice.now.until,practice.now.told = time.monotonic()+30,True
        return random.choice(('Fine. Now you will never know how it ends.','Okay, I stop. The end stays with me.'))+' Say go on with the story if you change your mind.'
    if what=='end':
        if not story.now:
            return 'I am not telling a story right now.'
        story.now.finish()
        story.now.paused = False
        return 'Alright, the short way.'
    if not _shows():
        return 'The show for that story is over. Ask me for a new one.'
    return 'Good, where was I.' if story.again() else 'There is no story to go on with. Ask me for one.'

def parse(text):
    """(tool, arguments), else None. The whole sentence has to ask for it."""
    show = _shows()
    if got := story.parse(text,show):
        what,about,minutes = got
        return ('tell_story',dict(about=about[:100],minutes=minutes)) if what=='new' else ('story_control',dict(what=what))
    if got := hosting.parse(text,show):
        what,minutes = got
        return ('host_back',dict(only='no' if what=='back' else 'yes')) if what in ('back','missed') else ('host_alone',dict(how=what,minutes=minutes))
    if show and hosting.asks(text):
        return 'host_recall',dict(question=str(text or '')[:200])
    return None

NAMES = ('host_alone','host_back','host_recall','tell_story','story_control')
armory.INSIDE |= set(NAMES)              # a part of Maya herself, so no card in the Tool armory
team.HIDDEN += NAMES                     # only the user's own sentence, never a model
