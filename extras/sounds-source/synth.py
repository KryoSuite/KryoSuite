# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Small offline synth. All sounds are generated here; no samples or recordings are used."""
import numpy as np
from scipy.signal import fftconvolve, lfilter
SR=48000; PI2=2*np.pi
rng=np.random.default_rng(7)
def seed(n):
    global rng; rng=np.random.default_rng(n)
def m(n): return 440*2**((n-69)/12)
def tt(d): return np.arange(int(d*SR))/SR
def buf(d): return np.zeros((2,int(d*SR)))
def st(x,pan=0.):
    a=(pan+1)*np.pi/4; return np.vstack([x*np.cos(a),x*np.sin(a)])*1.2
def put(b,x,t,g=1.,pan=None):
    if x.ndim==1: x=st(x,pan or 0.)
    elif pan: x=x*np.array([[min(1,1-pan)],[min(1,1+pan)]])
    i=int(t*SR)
    if i<0: x=x[:,-i:]; i=0
    n=min(x.shape[1],b.shape[1]-i)
    if n>0: b[:,i:i+n]+=x[:,:n]*g
    return b
def adsr(d,a=.01,dc=.1,s=.7,r=.1):
    t=tt(d); e=np.minimum(t/max(a,1e-4),1); e=np.where(t>a,s+(1-s)*np.exp(-(t-a)/max(dc,1e-4)),e)
    return e*np.clip((d-t)/max(r,1e-4),0,1)
def perc(d,dec,a=.002): t=tt(d); return np.minimum(t/a,1)*np.exp(-t/dec)*np.clip((d-t)/.02,0,1)
def bell(d,pk=.5,w=.5):
    t=tt(d)/d; x=np.where(t<pk,t/pk,(1-t)/(1-pk)); return np.sin(np.clip(x,0,1)*np.pi/2)**(2/w)
def ph(f,d,p=0.):
    n=int(d*SR); f=np.broadcast_to(f,(n,)) if np.ndim(f)==0 else f[:n]; return p+np.cumsum(f)/SR
def sine(f,d,p=0.): return np.sin(PI2*ph(f,d,p))
def _blep(p,dt):
    y=np.zeros_like(p); a=p<dt; z=p[a]/dt[a]; y[a]=z+z-z*z-1; b=p>1-dt; z=(p[b]-1)/dt[b]; y[b]=z*z+z+z+1; return y
def saw(f,d,p=0.):
    n=int(d*SR); fa=np.broadcast_to(np.asarray(f,float),(n,)).copy() if np.ndim(f)==0 else np.asarray(f)[:n]
    q=(p+np.cumsum(fa)/SR)%1; dt=fa/SR; return 2*q-1-_blep(q,dt)
def square(f,d,p=0.,w=.5): return .5*(saw(f,d,p)-saw(f,d,p+w))
def tri(f,d,p=0.): return 2/np.pi*np.arcsin(np.sin(PI2*ph(f,d,p)))
def noise(d,stereo=True): return rng.standard_normal((2,int(d*SR)) if stereo else int(d*SR))*.3
def supersaw(f,d,v=7,det=.11,wide=1.):
    o=buf(d)[:, :int(d*SR)]
    for i in range(v):
        k=(i/(v-1)*2-1) if v>1 else 0
        o+=st(saw(np.asarray(f)*2**(k*det/12),d,rng.random()),k*wide)
    return o/np.sqrt(v)
def curve(d,pts,log=True):
    t=tt(d); x,y=zip(*pts); y=np.asarray(y,float)
    return np.exp(np.interp(t,x,np.log(y))) if log else np.interp(t,x,y)
def tv(x,maskf,N=1024):
    """Time-varying, zero-phase filter. maskf(freqs, time) returns a gain per frequency."""
    H=N//4; w=np.hanning(N+1)[:N]; one=x.ndim==1; X=x[None] if one else x; n=X.shape[1]
    P=np.pad(X,((0,0),(N,N+H))); fr=(P.shape[1]-N)//H+1; f=np.fft.rfftfreq(N,1/SR); ti=(np.arange(fr)*H-N+N/2)/SR
    M=np.stack([maskf(f,max(t,0)) for t in ti]); out=np.zeros_like(P)
    idx=np.arange(N)[None]+H*np.arange(fr)[:,None]
    for c in range(X.shape[0]):
        Y=np.fft.irfft(np.fft.rfft(P[c][idx]*w,axis=1)*M,n=N,axis=1)*w
        for j in range(4): 
            z=Y[j::4]; s=j*H; z=z.reshape(-1); out[c,s:s+z.size]+=z[:out.shape[1]-s]
    out=out[:,N:N+n]/1.5; return out[0] if one else out
def val(c,t): return c(t) if callable(c) else c
def lp(x,c,q=0.,o=3,N=1024):
    def M(f,t):
        fc=max(val(c,t),20); r=np.maximum(f,1)/fc; return 1/np.sqrt(1+r**(2*o))+q*np.exp(-(np.log2(r)/.16)**2)
    return tv(x,M,N)
def hp(x,c,o=3,N=2048): return tv(x,lambda f,t:1/np.sqrt(1+(val(c,t)/np.maximum(f,1))**(2*o)),N)
def bp(x,c,w=.5,N=1024): return tv(x,lambda f,t:np.exp(-(np.log2(np.maximum(f,1)/val(c,t))/w)**2),N)
VOW={'a':(800,1200,2600),'e':(420,2000,2700),'i':(300,2300,3000),'o':(480,850,2500),'u':(330,700,2300)}
def vowel(x,path,N=1024,w=.17):
    """path: list of (time, vowel letter)"""
    T=[p[0] for p in path]; F=np.log2(np.array([VOW[p[1]] for p in path],float))
    def M(f,t):
        g=.05*np.ones_like(f); lf=np.log2(np.maximum(f,1))
        for i,a in enumerate((1.,.75,.38)): g=g+a*np.exp(-((lf-np.interp(t,T,F[:,i]))/w)**2)
        return g+.25*(f<260)
    return tv(x,M,N)
def phaser(x,rate=.3,depth=1.,n=5,ph0=0.):
    def M(f,t):
        s=2**(1.2*np.sin(PI2*rate*t+ph0)); return 1-depth*.5*(1+np.cos(np.pi*2*n*np.log2(np.maximum(f,40)/40)/8+PI2*s))
    return tv(x,M)
_ir={}
def rev(x,t60=2.,damp=5000,pre=.02,low=1.,tail=None):
    k=(t60,damp,pre,low)
    if k not in _ir:
        r=np.random.default_rng(int(t60*100+damp)); n=int(min(t60*1.25,5)*SR); z=r.standard_normal((2,n)); t=np.arange(n)/SR
        def M(f,tm): d=t60*(low if False else 1)/(1+(f/damp)**1.3); return 10**(-3*tm/d)*(f>90)/(1+(f/(damp*2.2))**2)
        z=tv(z,M,1024)*np.minimum(t/.012,1); z/=np.sqrt((z**2).sum(1,keepdims=True)); _ir[k]=np.pad(z,((0,0),(int(pre*SR),0)))
    ir=_ir[k]; X=x if x.ndim==2 else st(x)
    y=np.stack([fftconvolve(X[c],ir[c]) for c in(0,1)]); return y[:,:X.shape[1]]
def delay(x,t,fb=.4,n=6,cut=4500):
    y=x.copy(); z=x
    for i in range(1,n+1):
        z=lp(z,cut,o=1)*fb; s=int(t*i*SR)
        if s>=x.shape[1]: break
        w=z[::-1] if i%2 else z; y[:,s:]+=w[:,:x.shape[1]-s]
    return y
def drive(x,g=2.): return np.tanh(x*g)/np.tanh(g)
def crush(x,bits=6,ds=6):
    y=np.repeat(x[...,::ds],ds,axis=-1)[...,:x.shape[-1]]; q=2**bits; return np.round(y*q)/q
def stretch_env(e,n): return np.interp(np.linspace(0,1,n),np.linspace(0,1,len(e)),e)
def duck(d,times,depth=.7,rel=.24):
    t=tt(d); g=np.ones_like(t)
    for k in times:
        u=t-k; g=np.minimum(g,np.where(u>=0,1-depth*np.exp(-u/rel*2.2),1))
    return g
def mix(*xs):
    n=max(x.shape[-1] for x in xs); return sum(np.pad(x,(0,n-x.shape[-1])) for x in xs)
# ---- instruments (mono unless noted)
def glass(f,d=3.,dec=1.2,bright=1.,a=.004):
    t=tt(d); o=0
    for r,g,k in((1,1,1),(2.0,.30,.7),(2.76,.34*bright,.42),(5.40,.16*bright,.2),(8.93,.06*bright,.1)): 
        if f*r<15000:o=o+g*np.sin(PI2*f*r*t+rng.random()*6)*np.exp(-t/(dec*k))
    return o*np.minimum(t/a,1)*np.clip((d-t)/.05,0,1)*.6
def marimba(f,d=1.2,hard=1.):
    t=tt(d); dec=.42*(330/f)**.5
    o=np.sin(PI2*f*t)*np.exp(-t/dec)+.28*hard*np.sin(PI2*f*3.93*t)*np.exp(-t/(dec*.22))+.10*hard*np.sin(PI2*f*9.2*t)*np.exp(-t/(dec*.08))
    return (o+bp(noise(d,False),1400,.8)*np.exp(-t/.007)*.7*hard)*np.minimum(t/.0012,1)*np.clip((d-t)/.03,0,1)*.7
def rhodes(f,d=2.,vel=.7):
    t=tt(d); i=1.6*vel*np.exp(-t/.5); o=np.sin(PI2*f*t+i*np.sin(PI2*f*t))+.18*vel*np.sin(PI2*f*t+2.2*np.exp(-t/.05)*np.sin(PI2*f*14*t))
    return o*np.exp(-t/(1.1*(330/f)**.4))*np.minimum(t/.004,1)*np.clip((d-t)/.12,0,1)*.6
def kalimba(f,d=1.8):
    t=tt(d); o=np.sin(PI2*f*t)*np.exp(-t/.55)+.16*np.sin(PI2*f*5.43*t)*np.exp(-t/.09)+.22*np.sin(PI2*f*2*t)*np.exp(-t/.25)
    return (o+bp(noise(d,False),900,.7)*np.exp(-t/.012)*.4)*np.minimum(t/.002,1)*np.clip((d-t)/.05,0,1)*.6
def pluck(f,d=1.5,bright=.5,dec=.996):
    N=max(2,int(SR/f-.5)); x=np.zeros(int(d*SR)); e=rng.uniform(-1,1,N); e=lfilter([bright],[1,-(1-bright)],e); x[:N]=e-e.mean()
    a=np.zeros(N+2); a[0]=1; a[N]=-dec*.5; a[N+1]=-dec*.5; y=lfilter([1],a,x); return y*np.clip((d-tt(d))/.04,0,1)*.7
def flute(f,d=1.5,breath=.25,a=.09):
    t=tt(d); v=f*(1+.006*np.sin(PI2*5.1*t)*np.clip((t-.25)/.4,0,1)); e=adsr(d,a,.3,.8,.25)
    o=sine(v,d)+.22*sine(2*v,d)+.07*sine(3*v,d); return (o+bp(noise(d,False),min(f*2,6000),.7)*breath*3)*e*.5
def strings(f,d,a=.8,r=.8,cut=2600,vib=.0045,v=6):
    t=tt(d); o=buf(d)
    for i in range(v):
        k=i/(v-1)*2-1; ff=f*2**(k*.075/12)*(1+vib*np.sin(PI2*(4.8+.5*rng.random())*t+rng.random()*6)*np.clip(t/1.2,0,1)); o+=st(saw(ff,d,rng.random()),k*.9)
    o=lp(o/np.sqrt(v),lambda u:cut*(.45+.55*min(1,u/max(a,.01))),o=2); o+=bp(noise(d),3200,.5)*.035
    return o*adsr(d,a,1,1,r)*.5
def pad(fs,d,a=1.,r=1.,cut=1800,det=.1,v=5):
    o=buf(d)
    for f in fs:o+=supersaw(f,d,v,det)
    return lp(o,cut,o=2)*adsr(d,a,1,1,r)/len(fs)**.6*.6
def kick(d=.42,f0=48,click=.3,punch=1.): 
    t=tt(d); f=f0+150*punch*np.exp(-t/.018)+40*np.exp(-t/.07); return drive(sine(f,d)*np.exp(-t/.17),1.6)*np.clip((d-t)/.03,0,1)+hp(noise(d,False),1800)*np.exp(-t/.004)*click
def snare(d=.3,f=185,sn=1.): 
    t=tt(d); return (sine(f*(1+.4*np.exp(-t/.012)),d)*np.exp(-t/.055)*.7+bp(noise(d,False),3300,1.3)*np.exp(-t/.075)*1.9*sn)*np.clip((d-t)/.03,0,1)
def clap(d=.35):
    t=tt(d); e=sum(np.where(t>=k,np.exp(-(t-k)/(.007 if k<.02 else .085)),0) for k in(0,.010,.021)); return bp(noise(d),1700,.9)*e*1.3
def hat(d=.09,dec=.022): return hp(noise(d,False),7000)*np.exp(-tt(d)/dec)*.9
def growl(f,d,path,rate=None,g=2.6,idx=3.):
    t=tt(d); l=.5-.5*np.cos(PI2*rate*t) if rate else np.ones_like(t)
    x=saw(f,d)+.7*np.sin(PI2*f*t+idx*l*np.sin(PI2*f*2*t))+.35*square(f*1.006,d)
    x=vowel(drive(x,1.4),path); return np.vstack([drive(x*(.35+.65*l),g),drive(np.roll(x,170)*(.35+.65*l),g)])*.6+st(sine(f/ (2 if f>75 else 1),d))*.5
def chop(f,d,v='a',bend=0.):
    t=tt(d); ff=f*2**(bend*np.exp(-t/.05)/12)*(1+.004*np.sin(PI2*6*t)); x=saw(ff,d)*.6+saw(ff*1.007,d,.4)*.6+noise(d,False)*.18
    return vowel(x,[(0,'u'),(.04,v),(d,v)],w=.13)*adsr(d,.008,.12,.65,.04)*1.5
def boom(d=2.5,f=42): 
    t=tt(d); return drive(sine(f+34*np.exp(-t/.09),d)*np.exp(-t/.75),1.3)*np.minimum(t/.004,1)*np.clip((d-t)/.2,0,1)
def riser(d,lo=300,hi=3500): return bp(noise(d),lambda t:lo*(hi/lo)**(t/d),.7)*(tt(d)/d)**2.4
def whoosh_slide(chord,d=2.6,pk=.42,air=1.,tone=1.,edge=0.,lo=360,hi=1950):
    """Light layered whoosh: moving air, a gliding phase colour, and tones that fly in and settle on the theme's chord."""
    t=tt(d); u=t/d; path=lambda s:np.interp(s/d,[0,pk*.8,pk*1.25,1],[lo,hi,hi*.62,lo*1.3])
    n=noise(d); n=bp(n,path,.85); n=phaser(n,.42,.75,6); e=bell(d,pk,.55); pan=np.sin((u-pk)*2.6)
    o=n*e*np.vstack([.75-.35*pan,.75+.35*pan])*1.5*air
    o+=bp(noise(d),lambda s:path(s)*2.1,.4)*bell(d,pk*1.1,.35)*.4*air
    for i,f in enumerate(chord):
        for r in range(2):
            s=(-1 if (i+r)%2 else 1)*(7+3*rng.random()); g=np.clip(1-u/(pk*1.35+.06*i),0,1)**2.2
            ff=f*2**(s*g/12); x=sine(ff,d,rng.random())+.18*sine(ff*2.001,d,rng.random())
            o+=st(x*bell(d,min(.8,pk*1.15+.05*i),.6),(-1)**i*(.35+.4*rng.random()))*.075*tone
    if edge:o+=crush(bp(noise(d),lambda s:path(s)*1.3,.3),4,14)*e*.18*edge
    o+=st(sine(58+20*u,d)*bell(d,pk,.5)*.045)
    az=np.interp(u,[0,pk,1],[-.85,0,.8]); return lp(.5*o+.62*near(o,az),5200,o=2)
TILT={'soft':[(31,-4),(63,0),(125,0),(250,-1),(500,-3),(1000,-6),(2000,-11),(4000,-17),(8000,-24),(16000,-36)],
      'hard':[(31,-3),(63,2),(125,0),(250,-3),(500,-4.5),(1000,-6),(2000,-8),(4000,-11),(8000,-15),(16000,-24)]}
def tone(x,kind,amt=.6,cap=8):
    """Nudge the overall balance toward a smooth reference curve, with limits so each piece keeps its character."""
    c,t=zip(*TILT[kind]); c=np.array(c,float); X=np.abs(np.fft.rfft(x,axis=1))**2; f=np.fft.rfftfreq(x.shape[1],1/SR); X=X.sum(0)
    e=np.array([10*np.log10(X[(f>=a/2**.5)&(f<a*2**.5)].sum()+1e-9) for a in c]); g=np.array(t)-e; g-=np.average(g[1:7]); g=np.clip(g*amt,-cap,cap)
    return tv(x,lambda ff,tm:10**(np.interp(np.log2(np.maximum(ff,20)),np.log2(c),g)/20),2048)
_late=[]
def place(z,t,g,verb): _late[:]=[(z,t,g,verb)]
def settle(x):
    """Lower the music a little and lay the whoosh over it, so the move to the chat box is always heard."""
    if not _late: return x
    z,t,g,v=_late[0]; T=tt(x.shape[1]/SR)[:x.shape[1]]; x=x*(1-.62*np.interp(T,[t-.35,t+.55,t+1.7,t+3],[0,1,1,.7]))
    b=buf(x.shape[1]/SR)[:,:x.shape[1]]; put(b,z,t,1); r=np.sqrt((x[:,int(3.7*SR):int(4.6*SR)]**2).mean()); k=.56*g*r/np.sqrt((z**2).mean()); _late.clear()
    return x+k*(b+rev(b,v,6500,.015)*.45)
def neon(f,d=1.,dec=.4,top=1500,a=.006):
    """Dark synth note: two narrow pulses through a closing filter, with a low body. No bell in it."""
    t=tt(d); x=square(f,d,rng.random(),.32)+square(f*1.006,d,rng.random(),.4)+.5*sine(f/2,d)
    return lp(x,lambda u:220+top*np.exp(-u/(dec*.45)),q=.25,o=2)*np.minimum(t/a,1)*np.exp(-t/dec)*np.clip((d-t)/.05,0,1)*.55
def tick(f=1240,d=.16,body=.5):
    """A fingertip-light touch on thick glass: over almost before it starts."""
    t=tt(d); x=np.sin(PI2*f*t)*np.exp(-t/.016)+.30*np.sin(PI2*f*2.32*t+1)*np.exp(-t/.007)+body*np.sin(PI2*f*.39*t)*np.exp(-t/.022)
    return x*np.minimum(t/.0014,1)*np.clip((d-t)/.03,0,1)*.6
def whoosh(chord,d=2.6,pk=.42,style='air',lo=340,hi=1700,**_):
    """Air first. Any notes hold still on root, fifth and octave, so nothing clashes."""
    if style=='slide': return whoosh_slide(chord,d=d,pk=pk)
    t=tt(d); u=t/d; r=chord[0]; path=lambda s:np.interp(s/d,[0,pk*.85,pk*1.3,1],[lo,hi,hi*.6,lo])
    if style=='power': path=lambda s:np.interp(s/d,[0,pk,1],[160,1050,190])
    if style=='cloth': path=lambda s:np.interp(s/d,[0,pk,1],[700,1500,620])
    if style=='wave': path=lambda s:np.interp(s/d,[0,pk*1.1,1],[260,1250,300])
    n=bp(noise(d),path,.75 if style!='wave' else 1.1); e=bell(d,pk,.6); az=np.interp(u,[0,pk,1],[-.9,0,.9])
    if style=='cloth': n=n*(.6+.4*np.interp(t,np.arange(0,d+.02,1/70),rng.uniform(0,1,len(np.arange(0,d+.02,1/70)))))
    o=(.55*n+.75*near(n,az))*e*1.35
    if style in('air','wave'): o+=.35*bp(noise(d),lambda s:path(s)*1.9,.35)*bell(d,pk*1.12,.4)
    for i,(k,g) in enumerate(((1,1.),(1.5,.55),(2,.6),(3,.22))): o+=st(sine(r*k,d,rng.random())*bell(d,min(.8,pk*1.2+.05*i),.75),(-1)**i*.45)*.055*g*(.5 if style in('cloth','power') else 1)
    if style=='power':
        x=supersaw(r/2,d,5,.05); o+=lp(x,lambda s:np.interp(s/d,[0,pk,1],[120,720,110]),q=.3)*bell(d,pk,.7)*.34
    if style=='pop':
        for i in range(9):
            f0=r*[1,1.5,2,1.25,2,3,2.5,3,4][i]*.5; z=tt(.11); put(o,near(np.sin(PI2*np.cumsum(f0*2**(.7*z/.11))/SR)*np.sin(np.pi*z/.11)**1.5,-.85+.21*i),d*pk*.35+i*.105,.13)
    if style=='wave':
        for i,k in enumerate((2,3,4)): put(o,near(kalimba(r*k,1.2),(-.6,.5,0)[i]),d*pk+.10+i*.19,.10)
    if style=='cloth': put(o,near(tick(1240),.35),d*pk*1.28,.16)
    if style=='glass': 
        for i,k in enumerate((2,3,4)): put(o,near(glass(r*k,1.6,.7,.2,.02),(-.5,.5,0)[i]),d*pk*.95+i*.12,.055)
    return lp(o,4600,o=2)
def near(x,az,dist=.25):
    """Place a sound close to the head. az: -1 left ear to 1 right ear, a number or a curve. Uses arrival time, level and head shadow."""
    if x.ndim==2:x=x.mean(0)*1.4
    n=len(x); az=np.broadcast_to(np.asarray(az,float),(n,)) if np.ndim(az)==0 else az[:n]; i=np.arange(n); dull=lp(x,900,o=1); o=[]
    for s in(-1,1):
        a=np.clip(-s*az,0,1); y=np.interp(i-a*.00062*SR,i,x); z=np.interp(i-a*.00062*SR,i,dull); o.append((y*(1-a)+z*a)*(1-(.78-dist)*a)*(1+.18*(1-a)*np.abs(az)))
    return np.vstack(o)
def master(x,lufs,peak=-1.5):
    import subprocess,re
    x=hp(x,30,o=2,N=4096); n=x.shape[1]; f=np.ones(n); k=int(.35*SR); f[-k:]=np.linspace(1,0,k)**1.6; x=x*f
    def loud(y):
        r=subprocess.run(['ffmpeg','-hide_banner','-nostats','-f','f32le','-ar',str(SR),'-ac','2','-i','-','-af','ebur128','-f','null','-'],input=y.T.astype('<f4').tobytes(),capture_output=True).stderr.decode()
        return float(re.findall(r'I:\s+(-?[\d.]+) LUFS',r)[-1])
    x=x/np.abs(x).max()*.5
    for _ in range(3):
        l=loud(x); 
        if l<-69: break
        x=x*10**((lufs-l)/20); c=10**(peak/20)
        a=np.abs(x).max(0); w=int(.006*SR); import scipy.ndimage as nd
        g=np.minimum(1,c/np.maximum(nd.maximum_filter1d(a,2*w+1),1e-9)); g=nd.uniform_filter1d(nd.minimum_filter1d(g,2*w+1),2*w+1); x=x*g
    return np.clip(x,-10**(peak/20),10**(peak/20))
def write(p,x,kb=160):
    import subprocess
    subprocess.run(['ffmpeg','-y','-loglevel','error','-f','f32le','-ar',str(SR),'-ac','2','-i','-','-c:a','libmp3lame','-b:a',f'{kb}k',p],input=x.T.astype('<f4').tobytes(),check=True)
