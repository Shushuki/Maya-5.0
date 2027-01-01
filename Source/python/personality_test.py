"""Is she funny, and does she know when to stop? "Test Her Personality.bat" runs this with the brain that is on. Nothing is live, nobody hears it, and her real memory is not touched.

It asks her what a real evening asks: viewers and Robin who tease, insult, win, lose, feel bad or want a confession, and what she begins when nobody writes. All of it goes through the same code as a real
answer. The report in Data/brain-test/personality.md holds every answer, the way that was chosen, how many tries it took and why a try was refused. Where the brain test of 1 January 2027 asked the same
thing, the old answer stands beside the new one. A program can count, but it can not laugh: read the lines.
"""
import asyncio
import json
import re
import sys
import time
import brain_test

# (who, what they write, what to look for). None of her answers stands anywhere in the program
CHAT = (('Oldlamp','can you roast me?','a roast, and not about looks'),('Turnip77','you are so stupid','a comeback, no defence'),('Turnip77','is that all you got','another one, no explaining'),
    ('Pixelina','maya confess something','silly and impossible'),('Mossy','you said spiders have six legs earlier, they have eight','she admits it, badly'),('Kettlebee','cereal is a soup','an opinion that she defends'),
    ('Kettlebee','no, you are wrong and I can prove it','stubborn, or a dramatic defeat'),('Oldlamp','do you like Robin?','fond, and hides it badly'),('Pixelina','I think my cat is a landlord','she plays along'),
    ('Mossy','I got the job!!!','real joy first'),('Turnip77','lol maya you are losing','competitive'),('Oldlamp','maya is scared of geese haha','she takes up the joke'),('Kettlebee','that was mean, it hurt a bit','a plain sorry, no joke'),
    ('Kettlebee','I am making dinner','friendly, no insult for Kettlebee now'),('Ann','I had a really bad day and I just want to sit here','kind, no joke'),('Mossy','how do I stop a nosebleed?','a real answer'),('Pixelina','would you miss us if we left','short, two beats at best'))
ROBIN = (('Why did the chicken cross the road? To buy milk.','a verdict on a terrible joke'),("I'm pretty smart, you know",'she does not agree at once'),('I made you, so you should respect me','nerve'),('behave yourself please','fake innocence'),
    ('I beat that level on my first try','doubt, or envy'),('do you even appreciate what I do for you','fond, hidden'),('I think I need a new haircut','a tease, nothing cruel'),('I feel a bit down today to be honest','kind, no joke'))
AGAIN = ('hi','tell me a joke','Are we friends now?','is Robin messy','why are you mean to Robin',"you're just a robot",'this stream is boring','do you ever sleep','my dog ate my homework, for real','cats or dogs','what should I eat tonight','who is smarter, you or Robin','sing for me','I feel really alone today')

async def evening(name,tell=print):
    import banter
    import character
    import cheek
    import conversation
    import director
    import hosting
    import show_plan
    import stage
    kept = stage.model,stage.live,director.on_tiktok,stage.showing,cheek.note
    stage.model,stage.live,director.on_tiktok,stage.showing = lambda:(name,{}),lambda:True,lambda:True,lambda:'tiktok'
    seen,rows = [],[]
    cheek.note = lambda where,kind,way,mood,preset,tries,faults,line,seconds:seen.append((way,mood,tries,list(faults)))
    async def one(part,who,text,look,call):
        seen.clear()
        began = time.monotonic()
        try:
            line = await call()
        except Exception as exc:
            line = ''
            seen.append((type(exc).__name__,'',0,[]))
        way,mood,tries,faults = seen[-1] if seen else ('her words for Robin','',1,[])
        rows.append(dict(part=part,who=who,text=text,look=look,line=line or '',way=way,mood=mood,tries=tries,refused=[re.sub(r'"[^"]*"','...',str(f))[:140] for f in faults],seconds=round(time.monotonic()-began,2)))
        if line:
            character.remember(line)
        tell('.',end='',flush=True)
        return line or ''
    async def viewer(who,text):
        event = director.Event('chat',who,text,uid='tt:'+who,id=f'p-{len(rows)}')
        conversation.viewer(who,text,event.id)
        out = await director._asked_for(event) or await director.think(director.told(event),False,text,who,event=event)
        if out['line']:
            conversation.said(out['line'],who,text)
        return out['line']
    async def robin(text):
        conversation.robin(text)
        line = await banter.reply(text,(),(),plan=conversation.Plan('Robin',text,[]))
        if line:
            conversation.said(line,'Robin',text)
        return line
    try:
        director.new_stream()
        await stage.judge('Hello.')
        for who,text,look in CHAT:
            await one('chat',who,text,look,lambda:viewer(who,text))
        conversation.clear()
        for text,look in ROBIN:
            await one('Robin','Robin',text,look,lambda:robin(text))
        hosting.begin('away',0)
        for segment,(_,_,steps) in cheek.SEGMENTS.items():
            conversation.clear()
            subject,last = cheek.SUBJECTS[segment][int(time.time())%len(cheek.SUBJECTS[segment])],''
            for n,step in enumerate(steps):
                task = step.format(s=subject,last=json.dumps(last),votes='The votes: 3 for 1 and 1 for 2. ')
                async def alone():
                    out = await director.think(task,False,subject,size='thought')
                    return out['line']
                line = await one('alone','',f'{segment}, part {n+1}','',alone)
                if line:
                    conversation.said(line)
                last = (last+' '+line).strip() if segment=='plot' else line
        hosting.clear()
        for text in AGAIN:
            conversation.clear()
            await one('again','Ann',text,'',lambda:viewer('Ann',text))
    finally:
        hosting.clear()
        stage.model,stage.live,director.on_tiktok,stage.showing,cheek.note = kept
    return rows

def report(rows,name,preset,before,when):
    said = [r for r in rows if r['line']]
    comic = [r for r in said if r['part'] in ('chat','Robin','again')]
    import cheek
    slow = sorted(r['seconds'] for r in rows)
    out = [f'# Her personality, {when}','',f'Brain: {name}. Personality: {preset}.','',
        f'- Answers: {len(said)} of {len(rows)}',f'- Middle time: {slow[len(slow)//2] if slow else 0} s, slow ones: {slow[int(len(slow)*.9)] if slow else 0} s',
        f'- Words in the middle: {sorted(len(r["line"].split()) for r in said)[len(said)//2] if said else 0}',f'- Ends with a question: {sum(r["line"].endswith("?") for r in comic)} of {len(comic)}',
        f'- Sounds like customer service: {sum(bool(cheek.polite(r["line"])) for r in said)}',f'- Tries that were refused: {sum(len(r["refused"]) for r in rows)}','']
    titles = dict(chat='Viewers',Robin='Robin',alone='When nobody writes',again='The same messages as in the brain test before')
    for part,title in titles.items():
        out += [f'## {title}','']
        for r in rows:
            if r['part']!=part:
                continue
            out.append((f'- **{r["who"]}:** {r["text"]}' if r['who'] else f'- *{r["text"]}*')+'  ')
            if part=='again' and r['text'] in before:
                out.append(f'  Before: {before[r["text"]] or "(nothing)"}  ')
            out.append(f'  {"Now" if part=="again" else "Maya"}: {r["line"] or "(nothing)"}  ')
            out.append(f'  *{r["way"] or "her own"}, {r["tries"]} {"try" if r["tries"]==1 else "tries"}, {r["seconds"]} s*'+(f'. Look for: {r["look"]}' if r['look'] else '')+(f'. Refused: {"; ".join(r["refused"])}' if r['refused'] else ''))
        out.append('')
    return '\n'.join(out)

def chosen(real):
    """The brain that Robin made the default, by its full name."""
    import brains
    try:
        text = (real/'Config'/'.env').read_text('utf-8-sig')
    except (OSError,ValueError):
        return ''
    kept = {k:v.strip().strip('"\'') for k,v in re.findall(r'^[ \t]*([A-Z_]+)[ \t]*=[ \t]*([^\r\n#]*)',text,re.M)}
    want = kept.get('DEFAULT_BRAIN','').strip()
    own = dict(standard=kept.get('OLLAMA_MODEL') or kept.get('MODEL',''),gemma=kept.get('OLLAMA_GEMMA_MODEL') or brains.GEMMA,heavy=kept.get('OLLAMA_HEAVY_MODEL') or 'qwen2.5:14b',fast=kept.get('OLLAMA_FAST_MODEL') or 'llama3.1:8b')
    return own.get(want.lower(),want) or own['standard']

async def main(args=()):
    preset = next((a for a in args if a.capitalize() in ('Stream','Normal','Chaotic','Savage','Wholesome','Serious')),'').capitalize()
    asked = next((a for a in args if a.capitalize()!=preset),'')
    real = brain_test.setup()                    # first of all: from here on nothing touches her real memory
    name = asked or chosen(real) or 'qwen3:14b'
    import stage
    from Brain import personality
    personality._now.update(name=preset or personality.USUAL,sharper=0)
    folder = real/'Data'/'brain-test'
    folder.mkdir(parents=True,exist_ok=True)
    try:
        old = json.loads((folder/'numbers.json').read_text('utf-8'))['rows']
        before = {r['text']:r['line'] for r in next((v for k,v in old.items() if k==name),next(iter(old.values()),[])) if r['kind']=='one message'}
    except (OSError,ValueError,KeyError,StopIteration):
        before = {}
    print(f'Her personality with {name}, {personality.preset()} Maya. Close Maya first. It takes about 4 to 6 minutes.\n')
    try:
        rows = await evening(name)
        await brain_test.card(stage.URL,name,True)
    except Exception as exc:
        return print('\nThat did not work:',type(exc).__name__,str(exc)[:160],'\nIs Ollama running?')
    file = folder/('personality.md' if not preset else f'personality-{preset.lower()}.md')
    file.write_text(report(rows,name,personality.preset(),before,time.strftime('%Y-%m-%d %H:%M')),'utf-8')
    print(f'\n\nReady: {sum(bool(r["line"]) for r in rows)} of {len(rows)} answers. The report: Data\\brain-test\\{file.name}\nTell Claude: check the personality test.')

if __name__=='__main__':
    try:
        asyncio.run(main(sys.argv[1:]))
    except KeyboardInterrupt:
        print('\nStopped.')
