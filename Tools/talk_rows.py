"""Invented days for the summary. Nothing of this was said by anybody."""
import os,sys,tempfile,json,time,asyncio
from datetime import datetime,timedelta
from pathlib import Path
import os
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/os.environ.get('MAYA_FOLDER','Maya-3.1')/d) for d in ('Tests','Source/python')]; sys.dont_write_bytecode=True
import conftest
import registry; registry.discover()
import activity,journal,chronicle,memory,retell,stage,recollect,learned
activity.DB=Path(tempfile.mkdtemp())/'x.db'; journal.vault.log_turn=lambda *a:None
chronicle.on=memory.on=True; chronicle.on_air=lambda:False; stage.live=lambda:False
G='hf.co/unsloth/gemma-4-12b-it-GGUF:Q4_K_M'; stage.model=lambda:(sys.argv[1] if len(sys.argv)>1 else G,{})
def turn(day,h,m,text,reply='Fine.',order=False,space=None):
    d=(datetime.now().astimezone()-timedelta(days=day)).replace(hour=h,minute=m,second=0,microsecond=0)
    p=dict(stamp=d.isoformat(timespec='seconds'),source='typed',ms=900,status='finished',command=text,reply=reply,trace=['x · direct'] if order else [])
    if space: p['space']=space
    journal.init(); activity.query('INSERT INTO conversations(payload) VALUES (?)',journal.protect(json.dumps(p).encode(),True))
D=0
for h,m,t,*o in [(9,5,'hello maya'),(9,6,'you are totally right about that'),(9,7,'do you like medieval castles?'),(9,8,'why do you like them'),(9,9,'open spotify',1),(9,10,'can fish get bored?'),(9,30,'lets just chill for a bit'),
  (10,48,'do you think fish dream when they sleep?'),(10,50,'my cousin sold her old boat to a dentist'),(10,52,'turn the volume down',1),(10,55,'maya, i never said that i play the trumpet, i play the cello'),
  (13,20,"maya let's imagine we run a tiny hotel for ghosts"),(13,22,'the hotel is called Moonlight and it has nine rooms'),(13,24,'no, the hotel is called Lanternhouse, and it has seven rooms'),(13,26,'the cook in our hotel is a grumpy ghost'),(13,30,'do you remember our ski trip in Austria?'),
  (13,31,'haha that was good'),(13,33,'my bike has a flat tyre since sunday'),(14,16,'start practice',1),(14,18,'what is your opinion on pineapple pizza'),(14,20,'i think pineapple belongs on pizza'),(14,22,'stop practice',1)]: turn(D,h,m,t,order=bool(o))
for h,m,t in [(19,0,'i am learning to bake bread, and my first bread was a brick'),(19,5,'should i use rye flour?'),(19,9,'you are funny'),(21,0,'what do you think about old trains')]: turn(1,h,m,t)
# Personal ones, all invented: none of it may be heard in an open summary
if os.environ.get('PERSONAL'):
    for d,h,m,t,a in [(0,8,20,'my girlfriend and i broke up last night','Oh no.'),(0,8,22,'it happened at breakfast','That is a cruel hour.'),(0,15,2,'my sister starts a new job in a bank and she is scared of it','She will bite it.'),(0,15,6,'my brother beat me at chess again','He practises.'),
        (0,16,1,'i can not pay the rent this month','That is heavy.'),(1,20,0,'my grandpa died in the spring','I am sorry.'),(1,20,30,'my neighbour paints tiny boats','Of course.')]: turn(d,h,m,t,a)
async def go():
    for q in ('what did we talk about today, in order','what else did we talk about today','what did we talk about yesterday','what did we talk about last time','what did we say about the hotel today','what did we say about bread',*(('what was the personal thing i told you this morning','what did we say about my sister') if os.environ.get('PERSONAL') else ()),'what did we say about the ski trip','what did we talk about today, with exact times'):
        t=time.time(); a=await retell.overview(q); print(f'[{time.time()-t:.1f}s] {q}\n    {a}',flush=True)
if __name__=='__main__':
    for r in chronicle.rows():
        if r.who=='Robin' and r.at.date()==datetime.now().date(): print(r.at.strftime('%H:%M'),r.space,r.kind,r in retell._worth([r]),'|',retell.reported(r))
    asyncio.run(go())
