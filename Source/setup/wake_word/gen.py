"""Makes practice sound with Microsoft's voices: 'Hey Maya' in many voices, look-alikes and ordinary speech. No personal text."""
import asyncio,edge_tts,json,random,re,sys,io,os
import numpy as np, av
from pathlib import Path
OUT=Path(sys.argv[1]);DOC=Path(sys.argv[2]);random.seed(5)
def pcm(b):
    r=av.AudioResampler(format='s16',layout='mono',rate=16000);out=[]
    with av.open(io.BytesIO(b),format='mp3') as s:
        for f in s.decode(audio=0): out+=[x.to_ndarray().ravel() for x in r.resample(f)]
        out+=[x.to_ndarray().ravel() for x in r.resample(None)]
    return np.concatenate(out)
TALK='''I think we should go to the shop and buy some bread. My mother called me this morning. Maybe I will play a game tonight. May I have a glass of water? My uncle is coming on Friday.
Hey, my back hurts. Hey man, how are you doing? Hey Mia, did you see that? Hey Maria, come here. Hey mate, wait for me. Hi there, my name is Tom. Hey Myra! Hey Siri, what time is it? Hey Jarvis, open the browser. Okay Google, set a timer. Alexa, play some music.
I ate a papaya on the way to the Himalayas. She is my ally. Hey, buy a ticket. Hey, why are you laughing? Hey, may I ask something? They may arrive late. Hey, I am here. Hey, my friend, sit down. My eye is red. It is a fire. Hire a car. Higher and higher. The mayor is here. Hey Maja. Hey Mike. Hey Amaya. Hey mom, my phone is dead.
Can you pass me the remote? That boss is impossible. I am out of ammo. Drive on the right side of the road. The truck is empty. What a day. No, I did not say that. Look at this video, it is so funny. The weather is terrible today. We need milk, eggs and coffee. He told me that he would be late again. What did the doctor say? Turn left after the bridge. I love this song. Stop it, please. That was my idea. Hey, by the way, where are my keys?'''
NB='''Hei, hvordan går det med deg? Jeg må på butikken og kjøpe melk. Maja er ute med hunden. Hei Maja, kom hit. Det er kaldt i dag. Skal vi spise middag nå? Jeg er så trøtt. Hva heter den filmen? Mai er en fin måned. Hei, mamma. Jeg vil ha kaffe. Hei, må jeg gå? Vi ses i morgen. Ha en fin dag. Kan du hjelpe meg med dette?'''
def sents(t): return [x.strip() for x in re.split(r'(?<=[.!?])\s+',t.replace('\n',' ')) if x.strip()]
prose=[]
for f in sorted(DOC.rglob('*.md')):
    for p in f.read_text('utf-8','ignore').split('\n\n'):
        p=' '.join(p.split())
        if 80<len(p)<600 and not re.search(r'[|`<>\[\]{}#*_=\\]|https?:',p): prose.append(p)
print(len(prose),'paragraphs')
async def main():
    vs=await edge_tts.list_voices();print(len(vs),'voices')
    jobs=[]
    for v in vs:
        n,l=v['ShortName'],v['Locale'];en=l.startswith('en-');near=l[:2] in ('nb','sv','da','de','nl','fi','is','pl','fr','es','it','pt','et','lv','lt','cs')
        if not (en or near or 'Multilingual' in n): continue
        # wanted: the name after a greeting, alone, and at the start of a sentence
        P=['Hey Maya.','Hey, Maya!','Maya.','Hey Maya, what time is it?','Hey Jarvis.','Hi Maya.'] if en or l.startswith('nb') or 'Multilingual' in n else ['Hey Maya.','Maya.']
        for i,p in enumerate(P):
            jobs.append((n,'pos' if 'Maya' in p else 'jar',p,random.choice(['-15%','-5%','+0%','+10%','+25%']),random.choice(['-15Hz','-5Hz','+0Hz','+10Hz','+20Hz'])))
        if en:
            t=sents(TALK);random.shuffle(t);jobs.append((n,'neg',' '.join(t),'+0%','+0Hz'))
            if prose: jobs.append((n,'neg',' '.join(random.sample(prose,min(7,len(prose)))),'+5%','+0Hz'))
        elif l.startswith('nb'):
            for _ in range(3):
                t=sents(NB);random.shuffle(t);jobs.append((n,'neg',' '.join(t),'+0%','+0Hz'))
    print(len(jobs),'jobs');sem=asyncio.Semaphore(14);done=[0,0]
    async def one(i,j):
        n,kind,text,rate,pitch=j;f=OUT/kind/f'{n}__{i:04d}.npy'
        if f.exists(): return
        async with sem:
            for k in range(3):
                try:
                    b=b''
                    async for c in edge_tts.Communicate(text,n,rate=rate,pitch=pitch).stream():
                        if c['type']=='audio': b+=c['data']
                    np.save(f,pcm(b));json.dump(dict(voice=n,text=text[:80]),open(f.with_suffix('.json'),'w'));done[0]+=1;break
                except Exception as e:
                    await asyncio.sleep(1+k*3)
            else: done[1]+=1
        if sum(done)%25==0: print(done,flush=True)
    for k in ('pos','jar','neg'): (OUT/k).mkdir(parents=True,exist_ok=True)
    await asyncio.gather(*(one(i,j) for i,j in sorted(enumerate(jobs),key=lambda r:r[1][1]=="neg")))
    print('finished',done)
asyncio.run(main())
