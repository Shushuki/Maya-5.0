"""Per-title opt-in policy. Match process basenames only, never inspect a JVM."""
import json
import time

EXES={'minecraft.windows.exe':'Minecraft Bedrock','genshinimpact.exe':'Genshin Impact',
      'yuanshen.exe':'Genshin Impact','starrail.exe':'Honkai Star Rail',
      'zenlesszonezero.exe':'Zenless Zone Zero','wutheringwaves.exe':'Wuthering Waves',
      'wuthering waves.exe':'Wuthering Waves'}
TITLES=list(dict.fromkeys(['World of Warcraft','World of Warcraft Classic','Minecraft Java',
                           *EXES.values(),'Other game']))
DEFAULT=dict(brain='',fps='24',quality='Full',vision='Normal',work='Normal',ram='93',shared='1')
OPTIONS=dict(fps=['12','15','20','24','30'],quality=['Full','Reduced'],vision=['Normal','Pause background'],
             work=['Normal','Pause builds'],ram=['85','90','93','96'],shared=['0.5','1','2','3'])


def running(games):
    known=games.running()
    if known:
        return known
    import psutil
    for p in psutil.process_iter(['name','create_time']):
        title=EXES.get((p.info.get('name') or '').lower())
        if title:
            return title,p.info.get('create_time') or time.time()


class Profiles:
    def __init__(self,path,known):
        self.path=path
        self.edit=TITLES[0]
        self.manual=''
        self.saved={}
        try:
            data=json.loads(path.read_text('utf8'))
            for name,row in data.items():
                if isinstance(name,str) and len(name)<=60 and isinstance(row,dict):
                    self.saved[name]={k:v for k,v in row.items() if k in DEFAULT and
                        isinstance(v,str) and v!='uncensored' and v in OPTIONS.get(k,known)}
        except (OSError,ValueError,AttributeError):
            pass

    def title(self,game):
        return self.manual or (game[0] if game else '')

    def policy(self,game):
        return self.saved.get(self.title(game),{})

    def names(self,game):
        return list(dict.fromkeys(TITLES+([game[0]] if game else [])+list(self.saved)))[:39]

    def card(self,game,choices):
        names=[(n,'WoW Retail' if n==TITLES[0] else n) for n in self.names(game)]
        def choice(label,key,value,items):
            return dict(title=label,control=dict(kind='choice',act='title.'+key,value=value,choices=items))
        values={**DEFAULT,**self.saved.get(self.edit,{})}
        rows=[choice('Edit profile','edit',self.edit,names),
              choice('Manual session override','manual',self.manual,[('','Follow detection')]+names),
              choice('Preferred brain','brain',values['brain'],[('','Use mode choice')]+choices)]
        for key,title in zip(OPTIONS,['FPS cap','Animation','Vision','Workload','RAM warning %','Shared threshold GiB']):
            rows.append(choice(title,key,values[key],[(v,v) for v in OPTIONS[key]]))
        return dict(title='Per-game profiles',text='Each setting saves immediately. Select Minecraft Java manually to avoid mistaking another Java application for a game. Select Follow detection to end a manual session. Background vision never blocks a direct question.',
                    rows=rows,facts=[['Title',self.title(game) or 'None']])

    def update(self,key,value,game,known):
        if not isinstance(value,str):
            return False
        if key in ('manual','edit') and (value in self.names(game) or key=='manual' and not value):
            setattr(self,key,value)
            return True
        if key not in DEFAULT or value not in OPTIONS.get(key,known) or value=='uncensored':
            return False
        new={**self.saved,self.edit:{**self.saved.get(self.edit,{}),key:value}}
        self.path.parent.mkdir(parents=True,exist_ok=True)
        tmp=self.path.with_suffix('.tmp')
        tmp.write_text(json.dumps(new),'utf8')
        tmp.replace(self.path)
        self.saved=new
        return True
