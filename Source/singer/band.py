"""The band and the mixing desk for the songs that Maya writes. Only numpy: every sound is made here, so no sample or recording of anybody else is in it."""
import numpy as np

RATE = 24000
TAIL = 2.5                       # seconds after the last bar

def hz(m):
    return 440*2**((m-69)/12)

def band(x,low,high):
    f = np.fft.rfftfreq(len(x),1/RATE)
    return np.fft.irfft(np.fft.rfft(x)/(1+(low/np.maximum(f,1))**4)/(1+(f/high)**8),len(x))

def reverb(x,seconds,seed=1,damp=5.5):
    """x in a room, in stereo."""
    rng,m = np.random.default_rng(seed),int(seconds*RATE)
    room = rng.normal(size=(m,2))*np.exp(-damp*np.arange(m)/m)[:,None]
    room[:int(.025*RATE)] = 0
    room /= np.sqrt((room**2).sum(0))
    size = 1<<int(np.ceil(np.log2(len(x)+m)))
    f = np.fft.rfft(x,size)
    return np.stack([np.fft.irfft(f*np.fft.rfft(room[:,k],size),size)[:len(x)] for k in (0,1)],1)

class Band:
    def __init__(self,sheet):
        self.beat = 60/sheet['bpm']
        self.n = int((sheet['bars']*4*self.beat+TAIL)*RATE)
        self.out,self.room = np.zeros((self.n,2)),np.zeros(self.n)
        self.rng = np.random.default_rng(sheet['seed'])
        self.swing = dict(lofi=.16,bounce=.2).get(sheet['style'],0)
        self.noise = np.diff(self.rng.normal(size=RATE*8+1))
    def time(self,bar,eighth):
        """The second of an eighth. In a swinging style the off-beats come later."""
        return (bar*8+eighth+(2*self.swing if int(eighth)%2 else 0))*self.beat/2
    def put(self,x,at,left=1.,right=1.,room=0.):
        a = int(at*RATE)
        if a<0 or a>=self.n:
            return
        x = x[:self.n-a]
        self.out[a:a+len(x),0] += x*left
        self.out[a:a+len(x),1] += x*right
        if room:
            self.room[a:a+len(x)] += x*room
    # -- instruments: each gives a mono sound --
    def saw(self,m,t,bright=5000,most=14):
        f = hz(m)
        return sum(np.sin(2*np.pi*f*k*t+k)/k for k in range(1,1+int(max(1,min(most,bright/f)))))
    def pad(self,m,seconds,bright=5000):
        t = np.arange(int(seconds*RATE))/RATE
        return self.saw(m,t,bright)*np.minimum(1,t/.08)*np.clip((t[-1]-t)/.15,0,1)
    def pluck(self,m,seconds=.5,decay=8):
        t = np.arange(int(seconds*RATE))/RATE
        return (np.sin(2*np.pi*hz(m)*t)+.4*np.sin(4*np.pi*hz(m)*t)*np.exp(-t*12))*np.exp(-t*decay)*np.minimum(1,t/.003)
    def piano(self,m,seconds=2.2):
        t,f = np.arange(int(seconds*RATE))/RATE,hz(m)
        x = sum(np.sin(2*np.pi*f*k*(1+.0004*k*k)*t+k*.7)*np.exp(-t*(1.3+.9*k))/k**1.25 for k in range(1,9) if f*k<9000)
        return x*np.minimum(1,t/.004)*np.clip((t[-1]-t)/.1,0,1)
    def bell(self,m,seconds=1.4):
        t,f = np.arange(int(seconds*RATE))/RATE,hz(m)
        return np.sin(2*np.pi*f*t+1.6*np.exp(-t*7)*np.sin(2*np.pi*f*3.0*t))*np.exp(-t*3.2)*np.minimum(1,t/.004)
    def lead(self,m,seconds):
        t = np.arange(int(seconds*RATE))/RATE
        wave = .006*np.sin(2*np.pi*5.2*t)*np.clip((t-.2)/.2,0,1)
        f = hz(m)
        x = sum(np.sin(2*np.pi*f*k*(t+wave/12)+k)/k for k in range(1,8,1+(self.swing>0)) if f*k<7000)
        return x*np.minimum(1,t/.015)*np.clip((t[-1]-t)/.06,0,1)
    def bass(self,m,seconds,hard=1.):
        t,f = np.arange(int(seconds*RATE))/RATE,hz(m)
        x = np.sin(2*np.pi*f*t)+.38*np.sin(4*np.pi*f*t)+.16*hard*np.sin(6*np.pi*f*t)+.08*hard*np.sin(8*np.pi*f*t)
        return x*np.exp(-t*2.)*np.minimum(1,t/.005)*np.clip((t[-1]-t)/.02,0,1)
    def power(self,m,seconds):
        """An electric guitar: two strings through a loud amplifier."""
        t = np.arange(int(seconds*RATE))/RATE
        x = self.saw(m,t,3500)+self.saw(m+7.02,t,3500)+.7*self.saw(m+12.03,t,3500)
        return band(np.tanh(x*2.2),90,3300)*np.minimum(1,t/.004)*np.clip((t[-1]-t)/.03,0,1)
    def kick(self,deep=48):
        t = np.arange(int(.3*RATE))/RATE
        return np.sin(2*np.pi*(deep*t+9*(1-np.exp(-t*28))))*np.exp(-t*13)
    def hiss(self,seconds,decay):
        a = self.rng.integers(0,len(self.noise)-int(seconds*RATE))
        return self.noise[a:a+int(seconds*RATE)]*np.exp(-np.arange(int(seconds*RATE))/RATE*decay)
    def snare(self,tone=190):
        t = np.arange(int(.22*RATE))/RATE
        return self.hiss(.22,20)[:len(t)]*.42+np.sin(2*np.pi*tone*t)*np.exp(-t*24)*.4
    def clap(self):
        x = self.hiss(.2,24)*.5
        for d in (.011,.022):
            a = int(d*RATE)
            x[a:] += self.hiss(.2,24)[:len(x)-a]*.4
        return x

def fit(chord,low):
    """The chord with its lowest note at or above low."""
    return sorted(m+12*int(np.ceil((low-m)/12)) for m in chord)

def backing(sheet):
    b = Band(sheet)
    beat,style = b.beat,sheet['style']
    bar_time = 4*beat
    count = 0
    for sec in sheet['sections']:
        name = sec['name']
        if name=='chorus':
            count += 1
        big,late = name=='chorus',count>1 and name=='chorus'
        for k in range(sec['bars']):
            bar = sec['start']+k
            chord,t0 = sheet['chords'][bar],bar*bar_time
            root = chord[0]
            low = root-12*int(np.ceil((root-47)/12))         # the bass plays between about B1 and B2
            soft = name=='intro' or name=='outro' or name=='verse' and k<2
            drums = not (name=='intro' or name=='outro' or name=='verse' and k<2 and style!='rock')
            fill = drums and k==sec['bars']-1
            pump = 1-.5*np.exp(-((np.arange(int(bar_time*1.05*RATE))/RATE%beat)/.13)) if big and style in ('dance','pop') else 1
            # chords
            if style in ('pop','dance','lofi','bounce','ballad'):
                gain = dict(pop=.024,dance=.028,lofi=.02,bounce=.013,ballad=.017)[style]*(1.35 if big else 1)
                for i,m in enumerate(fit(chord,52)):
                    x = b.pad(m+(12 if big and i and style!='lofi' else 0),bar_time*1.05,dict(lofi=1800,ballad=2600).get(style,5000 if big else 3000))*pump*gain
                    b.put(x,t0,1-.5*(i%2),.5+.5*(i%2),.25)
            if style=='pop':
                a = fit(chord,62)
                for s,m in enumerate([a[0],a[1],a[2],a[1]+12 if big else a[1]]*2):
                    b.put(b.pluck(m)*.075,b.time(bar,s),.4+.6*(s%2),1-.6*(s%2),.5)
            elif style=='dance':
                a = fit(chord,60)
                for s in range(8):
                    if big or s in (0,3,6):
                        for i,m in enumerate(a):
                            t = np.arange(int(.2*RATE))/RATE
                            b.put(b.saw(m,t,6000)*np.exp(-t*(10 if big else 16))*(.034 if s in (0,3,6) else .017),b.time(bar,s),1-.4*(i%2),.6+.4*(i%2),.35)
            elif style in ('ballad','lofi'):
                a = fit(chord,55)
                way = [0,1,2,1]*2 if style=='ballad' else [0,None,1,2,None,1,2,None]
                for s,i in enumerate(way):
                    if i is not None:
                        b.put(b.piano(a[i]+(12 if big and s%4==2 else 0))*(.085 if s else .1),b.time(bar,s),.75+.2*(i%2),.95-.2*(i%2),.4)
                b.put(b.piano(low+12)*.09,t0,1,1,.2)
            elif style=='bounce':
                a = fit(chord,58)
                for s in (1,3,5,7):
                    for i,m in enumerate(a):
                        b.put(b.piano(m,.3)*.06,b.time(bar,s),.6+.4*(i%2),1-.4*(i%2),.3)
                if big:
                    b.put(b.bell(a[k%3]+12)*.05,b.time(bar,(0,4,6,2)[k%4]),.5,1,.6)
            elif style=='rock':
                for s in range(8):
                    hold = beat*(.46 if big else .24)
                    if big or s in (0,1,3,4,6,7) or not soft:
                        g = (.075 if big else .055)*(1 if s in (0,4) else .8)
                        b.put(b.power(low+12,hold)*g,b.time(bar,s),1,.25,.1)
                        b.put(b.power(low+12.06,hold)*g,b.time(bar,s)+.012,.25,1,.1)
            # bass
            if name!='intro' and not (soft and style in ('ballad','lofi')):
                if style in ('pop','rock'):
                    for s in range(8):
                        b.put(b.bass(low,beat*.46)*.2*(.7 if s%2==0 and big and style=='pop' else 1),b.time(bar,s))
                elif style=='dance':
                    for s in (1,3,5,7) if big else (0,3,6):
                        b.put(b.bass(low,beat*.45,1.5)*.22,b.time(bar,s))
                elif style=='bounce':
                    for s,m in ((0,low),(4,low+7 if low+7<=50 else low-5)):
                        b.put(b.bass(m,beat*.7)*.24,b.time(bar,s))
                elif style=='lofi':
                    for s,d in ((0,1.4),(3,.45),(4,1.2),(7,.4)):
                        b.put(b.bass(low,beat*d,.5)*.22,b.time(bar,s))
                else:
                    for s,d in ((0,1.9),(4,1.4),(7,.45)):
                        b.put(b.bass(low,beat*d,.4)*.18,b.time(bar,s))
            # drums
            if drums:
                kicks = dict(pop=(0,2,4,6) if big else (0,3,4),dance=(0,2,4,6),ballad=(0,5),lofi=(0,3,5),bounce=(0,4),rock=(0,3,4) if not big else (0,1,4,5))[style]
                loud = dict(pop=.46,dance=.52,ballad=.34,lofi=.42,bounce=.4,rock=.48)[style]
                for s in kicks:
                    b.put(b.kick()*loud,b.time(bar,s))
                for s in (2,6):
                    hit = b.clap()*.3 if style=='dance' else b.snare(170 if style=='rock' else 200)*dict(pop=.3,ballad=.2,lofi=.2,bounce=.24,rock=.4)[style]
                    b.put(hit,b.time(bar,s),1,1,.35 if style in ('ballad','dance') else .15)
                for s in range(8):
                    if style=='ballad' and s%2 or style=='bounce' and s%2==0:
                        continue
                    b.put(b.hiss(.06,70)*.05*(1 if s%2 else .55),b.time(bar,s),.8,1)
                if big and style in ('dance','pop','rock'):
                    for s in (1,3,5,7):
                        b.put(b.hiss(.16,22)*.035,b.time(bar,s),1,.8)
                if fill and name!='verse' or fill and style=='rock':
                    for q in range(4):
                        b.put(b.snare(200-15*q)*(.16+.05*q),t0+(3+q/4)*beat)
            if big and not k and style!='lofi':                  # a splash on the first beat of the chorus
                b.put(b.hiss(1.6,3)*.05,t0,1,.8,.3)
            if name in ('verse','second') and k==sec['bars']-1 and style!='lofi':
                m = int(bar_time*RATE)
                b.put(b.noise[:m]*(np.arange(m)/m)**2*.05,t0)
        # the tune of the chorus opens and closes the song, and answers in the last chorus
        if name in ('intro','outro') or late:
            for at,size,p in sheet['hook']:
                if at<0 or name=='outro' and at>=8:
                    continue
                where,sound = b.time(sec['start'],0)+at*beat/2,None
                if style in ('lofi','ballad'):
                    sound = b.piano(p+(12 if style=='lofi' else 0),max(.6,size*beat/2+.4))*.15
                elif style in ('bounce','pop'):
                    sound = b.bell(p+12,max(.5,size*beat/2+.4))*.11
                else:
                    sound = b.lead(p+(12 if style=='dance' else 0),size*beat/2)*.06
                b.put(sound*(.35 if late else 1),where,.9,.8,.6)
    if style=='rock':
        b.put(b.power(sheet['chords'][-1][0]-12*int(np.ceil((sheet['chords'][-1][0]-47)/12))+12,2.2)*np.exp(-np.arange(int(2.2*RATE))/RATE*1.6)*.1,sheet['bars']*bar_time,1,1,.2)
    else:
        for i,m in enumerate(fit(sheet['chords'][-1],55)):
            b.put(b.piano(m,2.4)*.1,sheet['bars']*bar_time,1,1,.4)
    out = b.out+reverb(b.room,2. if style in ('ballad','lofi','dance') else 1.2)*.3
    if style=='lofi':
        out = np.stack([band(out[:,k],50,4800) for k in (0,1)],1)
        crackle = (b.rng.random(b.n)>.99985)*b.rng.normal(size=b.n)*.05
        out += crackle[:,None]
    return out

def rms(x):
    return float(np.sqrt((x**2).mean())) if len(x) else 0.

def level(v):
    """A voice that is even: loud words come down a little, quiet ones stay in front."""
    v = band(v,110,11500)
    size = 720
    power = np.cumsum(np.concatenate([np.zeros(size//2),v**2,np.zeros(size-size//2)]))
    now = np.sqrt(np.maximum(0,power[size:]-power[:-size])/size)[:len(v)]+1e-4
    normal = np.sqrt((v[now>now.max()*.1]**2).mean())
    v = v*np.minimum(1,normal*1.1/now)**.6*np.minimum(2,np.maximum(1,normal*.6/np.maximum(now,normal*.2)))**.5
    return v/max(1e-6,np.abs(v).max())

def notes(part):
    """[(start, seconds, pitch)] of a part, in seconds of its sound. A pitch of 0 is a rest."""
    out,at = [],0.
    for d,p in zip(part['score']['duration'].split(),part['score']['note_pitch'].split()):
        out.append((at,float(d),int(p)))
        at += float(d)
    return out

def quality(part,x):
    """How well a take is sung, 0 to 1: the notes that are heard at the right pitch, less what sounds in the rests."""
    x = np.asarray(x,'float64')
    good,count,loud,rest = 0,0,[],[]
    for at,d,p in notes(part):
        a,z = int((at+min(.08,d*.3))*RATE),int((at+d-min(.05,d*.2))*RATE)
        y = x[a:z]
        if not p:
            if d>.4:
                rest.append(rms(x[int((at+.2)*RATE):int((at+d-.1)*RATE)]))
            continue
        loud.append(rms(y))
        count += 1
        size = 2048
        best = []
        for k in range(0,max(1,len(y)-1200),600):
            w = y[k:k+size]
            if len(w)<1200:
                continue
            w = (w-w.mean())*np.hanning(len(w))
            f = np.fft.rfft(w,4096)
            c = np.fft.irfft(f*np.conj(f))[:200]/np.fft.irfft(np.abs(np.fft.rfft(np.hanning(len(w)),4096))**2)[:200]
            low,high = int(RATE/900),int(RATE/150)
            top = c[low:high].max()
            if top<.45*c[0]:
                continue             # a consonant has no pitch
            lag = next((low+i for i in range(high-low) if c[low+i]>.88*top and c[low+i]>=c[low+i-1] and c[low+i]>=c[low+i+1]),None)
            if lag is None:
                continue
            l,m,n_ = c[lag-1],c[lag],c[lag+1]
            best.append(69+12*np.log2(RATE/(lag+.5*(l-n_)/(l-2*m+n_-1e-12))/440))
        good += bool(best) and abs((np.median(best)-p+6)%12-6)<.6      # an octave off is a mistake of this measuring
    if not count or not np.isfinite(x).all():
        return 0.
    noise = np.mean(rest)/max(1e-6,np.mean(loud)) if rest else 0
    return round(float(good/count-min(.15,noise*.3)),3)      # gate() takes most of that noise away

def gate(part,x):
    """Quiet between the lines: the singer sometimes hums or hisses where there is no word."""
    marks,values = [0],[0]
    rows = notes(part)
    for n,(at,d,p) in enumerate(rows):
        if p:
            marks += [at-.04,at]
            values += [values[-1],1]
        elif d>.3 and n:
            marks += [at+.1,at+.22]
            values += [1,.06]
    t = np.arange(len(x))/RATE
    order = np.maximum.accumulate(marks)
    return x*np.interp(t,order,values)

def lay(sheet,sung):
    """Every part of the singing at its place. The two choruses are the same take."""
    n = int((sheet['bars']*240/sheet['bpm']+TAIL)*RATE)
    voice = np.zeros(n)
    for part in sheet['parts']:
        x = gate(part,np.asarray(sung[part['name']],'float64'))
        t = np.arange(len(x))/RATE+part['offset']            # seconds from the first bar of the part
        x = x*np.clip((t-(part['first']-.12))/.05,0,1)*np.clip((part['last']+.3-t)/.15,0,1)
        for start in part['starts']:
            a = int(round((start+part['offset'])*RATE))
            cutoff = max(0,-a)
            y = x[cutoff:][:n-max(0,a)]
            voice[max(0,a):max(0,a)+len(y)] += y
    return voice

FRONT = dict(verse=5.5,second=5.,chorus=3.)                  # how far the voice stands before the band, in dB
def mix(sheet,sung):
    """(song in stereo, only the voice)"""
    v = level(lay(sheet,sung))
    back = backing(sheet)
    n,beat = len(v),60/sheet['bpm']
    wet = reverb(band(v,350,6500),1.8)
    echo,e = np.zeros(n),int(.75*beat*RATE)
    echo[e:] = band(v,400,4000)[:-e]
    lead = v[:,None]*.75+wet*(.16 if sheet['style'] in ('ballad','dance','lofi') else .11)+echo[:,None]*.07
    marks,gains = [],[]
    for sec in sheet['sections']:
        a,z = int(sec['start']*4*beat*RATE),int((sec['start']+sec['bars'])*4*beat*RATE)
        sings = np.abs(v[a:z])>.03
        if sec['name'] in FRONT and sings.any():
            g = rms(lead[a:z][sings])/max(1e-6,rms(back[a:z]))/10**(FRONT[sec['name']]/20)
        else:
            g = None
        marks.append((a/RATE,z/RATE))
        gains.append(g)
    known = [g for g in gains if g]
    gains = [g or .9*np.mean(known) for g in gains]
    x,y = [],[]
    for (a,z),g in zip(marks,gains):
        x += [a+.05,z-.35]
        y += [g,g]
    curve = np.interp(np.arange(n)/RATE,x,y)
    song = lead+back*curve[:,None]
    song *= .3/rms(song[np.abs(v)>.03])
    song = np.tanh(song*.95)
    t = np.arange(n)/RATE
    fade = np.clip((t[-1]-t)/1.2,0,1)
    song *= fade[:,None]
    return (song/np.abs(song).max()*.9).astype('float32'),(v*.85).astype('float32')
