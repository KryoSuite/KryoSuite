# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Advanced startups, second version. Rules: no mallets, bells or glockenspiel; one signature instrument per theme; every theme leaves the movie in its own way.
Moods: cyber fast electro with some ache; prism one slowly opening lead; rubber sunny and strummed; shatter an anthem cut into glitch-step; silk violin over electro; overload dark and industrial.
All notes are our own; no samples and no melodies from elsewhere.
Undertow is not here on purpose: its startup is approved and must never be rendered again (previews/advanced-themes/audio/aripple.mp3)."""
from synth import *
from scipy.ndimage import maximum_filter1d,uniform_filter1d
L=9.6; X=2.9
def comp(x,thr=.25,ratio=3.,rel=.12):
    e=maximum_filter1d(np.abs(x).max(0),int(.008*SR)); a=np.exp(-1/(rel*SR)); e=np.maximum(e,lfilter([1-a],[1,-a],e)); g=np.where(e>thr,(thr/np.maximum(e,1e-9))**(1-1/ratio),1); return x*uniform_filter1d(g,int(.004*SR))
def width(x,w): md,s=x.mean(0),(x[0]-x[1])/2; return np.vstack([md+s*w,md-s*w])
def seg(f,x,t): # apply a curve f(length) to a stem from t on
    y=x.copy(); i=int(t*SR); y[:,i:]*=f[None,:y.shape[1]-i]; return y
def cutoff(x,t,fade=.03): n=x.shape[1]; T=np.arange(n)/SR; return x*np.clip((t-T)/fade,0,1)
def tail(y,*room,sec=3.4):
    """Reverb that is allowed to die away instead of stopping with the note."""
    if y.ndim==1: y=st(y)
    return rev(np.pad(y,((0,0),(0,int(sec*SR)))),*room)
EQ=dict(aglass=(-3.5,-1,-1,1.5,3.5,5),abubble=(-1.5,0,2.5,2.5,1.5,1),acube=(-1,-1.5,1,2.5,2.5,3),acore=(1.5,1.5,-1,-1.5,-2.5,-4),asilk=(-3,0,2.5,3,1,-1),acyber=(-1.5,.5,1.5,3,2,1.5))
def colour(k,x):
    f0=np.log2(np.array((55,140,450,1400,3800,9000.))); g=EQ[k]; return tv(x,lambda f,t:10**(np.interp(np.log2(np.maximum(f,20)),f0,g)/20),2048)
# ---- signature voices
def slead(f,d,cut,res=.5):
    """After the published recipe for this kind of lead: a triangle through a resonant filter, with a brighter saw an octave up following the beat."""
    a=lp(drive(tri(f,d),1.6),cut,q=res,o=4); b=supersaw(f*2,d,3,.05)*.35; b=lp(b,lambda t:cut*1.7*np.exp(-t/.10)+160,q=.3,o=3); return st(a)+b
def violin(notes,d,vib=5.4):
    """One bowed line: gliding pitch, late vibrato, bow noise and a wooden body. notes: (start, length, midi, loudness)."""
    n=int(d*SR); t=tt(d); f=np.zeros(n); e=np.zeros(n); last=notes[0][2]
    for s,l,k,g in notes:
        a,b=int(s*SR),min(n,int((s+l)*SR)); u=np.arange(b-a)/SR; f[a:]=k; gl=(last-k)*np.exp(-u/.028); f[a:b]+=gl; last=k
        e[a:b]=np.maximum(e[a:b],g*np.minimum(u/.05,1)*(.78+.22*np.sin(np.pi*np.clip(u/l,0,1)))*np.clip((l-u)/.05,0,1)); f[a:b]+=.16*np.sin(PI2*vib*u)*np.clip((u-.14)/.22,0,1)
    f[f==0]=notes[0][2]; hz=440*2**((f-69)/12); x=saw(hz,d)*.8+saw(hz*1.0025,d,.3)*.35
    x=x*uniform_filter1d(e,int(.006*SR)); nz=bp(noise(d,False),2600,.7)*e*.10
    B=((285,.9,.16),(470,.8,.16),(720,.55,.2),(1150,.6,.24),(2700,.55,.35))
    return tv(x+nz,lambda q,_:sum(g*np.exp(-(np.log2(np.maximum(q,1)/c)/w)**2) for c,g,w in B)+.20/(1+(q/4200)**4),2048)*1.5
def reese(f,d,cut=700,det=.18): return lp(drive(supersaw(f,d,5,det)*1.3,2.2),cut,q=.35,o=3)
def choir(fs,d,path,a=.4,r=.6):
    o=buf(d)
    for i,f in enumerate(fs):
        for k in(-1,1): o+=st(vowel(saw(f*(1+k*.0028)*(1+.003*np.sin(PI2*(4.6+.3*i)*tt(d)+i+k)),d,rng.random())+noise(d,False)*.12,path,w=.15),k*.6*((-1)**i))
    return o*adsr(d,a,1,1,r)/len(fs)**.7
def glide(p0,p1,d,shape=1.): return m(p0+(p1-p0)*(tt(d)/d)**shape)
# ---- drum kits
def kick_deep(d=.45): t=tt(d); return st(drive(sine(47+120*np.exp(-t/.022),d)*np.exp(-t/.16),1.5)*np.clip((d-t)/.05,0,1)+lp(noise(d,False),3500)*np.exp(-t/.0035)*.22)
def kick_hard(d=.36): t=tt(d); return st(drive(sine(50+230*np.exp(-t/.014)+50*np.exp(-t/.06),d)*np.exp(-t/.13),3.2)*np.clip((d-t)/.04,0,1)+bp(noise(d,False),3200,.8)*np.exp(-t/.005)*.6)
def snare_big(d=.5,f=188,tail=.13,top=1.):
    t=tt(d); b=sine(f*(1+.55*np.exp(-t/.011)),d)*np.exp(-t/.075)+.4*sine(f*1.62,d)*np.exp(-t/.04); n=bp(noise(d),3000,1.35)*np.exp(-t/tail)*1.7*top+bp(noise(d),6800,.5)*np.exp(-t/(tail*.5))*.8*top
    return drive((st(b)+n)*np.clip((d-t)/.06,0,1)*.8,1.8)
def snare_tight(d=.22): return snare_big(d,205,.05,.8)
def steam(d=.5,dec=.12): t=tt(d); return bp(noise(d),lambda s:2600*np.exp(-s/.3)+700,1.)*np.minimum(t/.004,1)*np.exp(-t/dec)*np.clip((d-t)/.05,0,1)*1.6
def hatx(dec=.03,c=8200): d=dec*6; t=tt(d); return bp(noise(d),c,.42)*np.exp(-t/dec)*np.minimum(t/.001,1)*1.3
def shaker(d=.11): t=tt(d); return bp(noise(d),6200,.5)*np.sin(np.pi*np.clip(t/d,0,1))**1.6*.8
def beat(b,hits,L_=L):
    o=buf(L_)
    for q,x,g,p in hits: put(o,x,X+q*b,g,p)
    return o
def pump(b,ks,depth=.75,rel=.30): return duck(L,[X+k*b for k in ks],depth,rel*b*2)
def bus(dr,bass,mus,lead,wet,room,wetg=.4,glue=.32):
    mix_=dr+bass+width(mus,1.25)+lead; w=hp(rev(wet,*room),220); return comp(mix_+w*wetg,glue,2.6)
# ==== Prism ====
def prism():
    seed(41); b=60/128; q=b/4; mus,wet,lead,bass=(buf(L) for _ in range(4))
    pat=[71,78,75,83,78,75,73,78, 71,78,76,83,78,76,73,75]; T0=X-24*q
    op=lambda t:np.interp(t,[0,1.6,X,X+2.2],[260,620,2100,3900])
    for i in range(24+18):
        t=T0+i*q; 
        if t<0 or t>5.15: continue
        n=pat[i%16]-(12 if t<1.2 else 0); g=.16+.20*min(1,t/X); x=slead(m(n),q*1.55,op(t),.55)*adsr(q*1.55,.002,.18,.8,.06); put(lead,x,t,g,.28*(-1)**i); put(wet,x,t,g*.55,-.28*(-1)**i)
    for n in(40,52,59,64,66,71): x=supersaw(m(n),X,5,.08); x=lp(x,lambda t:180*(2600/180)**((t/X)**1.8),q=.2)*(tt(X)/X)**1.2; put(mus,x,0,.075); put(wet,x,0,.06)
    ks=(0,1,2,3,4); du=pump(b,ks,.8)
    for bt,ln,ch in((0,2,(40,52,59,63,66,71,75)),(2,1.5,(42,54,58,61,66,71,78)),(3.5,1.9,(44,51,56,59,66,71,78))):
        D=ln*b; o=buf(D)
        for n in ch: o+=supersaw(m(n),D,7,.13)*(1 if n>45 else 1.5)
        o=lp(o,lambda t:2100+1700*np.exp(-t/.35),o=2)*adsr(D,.012,.6,.8,.09); put(mus,o,X+bt*b,.115); put(wet,o,X+bt*b,.05); x=drive(sine(m(ch[0]),D)+.35*lp(saw(m(ch[0]),D),420),1.4)*adsr(D,.01,.3,.85,.05); put(bass,x,X+bt*b,.36)
    mus=mus*du; bass=bass*du; lead=lead*(.45+.55*du)
    dr=beat(b,[(k,kick_deep(),.85,0) for k in ks]+[(k,clap(),.26,0) for k in(1,3)]+[(i*.25,shaker(),.10 if i%4!=2 else .20,.3*(-1)**i) for i in range(19)]); put(wet,dr,0,.05)
    x=cutoff(bus(dr,bass,mus,lead,wet,(3.2,6200,.025),.55),5.22,.10)
    # way out: the chord folds back into itself, a breath of nothing, then light opens
    D=.62; r=buf(D)
    for n in(59,66,71,75,78): r+=supersaw(m(n),D,5,.09)
    r=lp(r,lambda t:400+3600*(t/D)**2,o=2)*(tt(D)/D)**2.6*np.clip((D-tt(D))/.012,0,1); put(x,r,5.03,.17)
    D=2.6; r=buf(D)
    for i,n in enumerate((59,66,71,78,83)): r+=st(sine(m(n),D,rng.random())+.3*sine(m(n)*2,D),(-1)**i*.7)*adsr(D,.10+.09*i,1,1,1.5)*.5
    r+=bp(noise(D),lambda t:900+2600*np.exp(-((t-.35)/.3)**2),.6)*bell(D,.16,.6)*.55; put(x,r,5.72,.075); put(x,tail(r,3.2,6200),5.72,.055); return x
# ==== Rubber pop ====
def rub(p0,p1,d,wob=1.,snap=1.):
    """Something elastic: pitch overshoots, then settles."""
    t=tt(d); f=m(p1+(p0-p1)*np.exp(-t/.045)*np.cos(PI2*13*t*wob)); return drive(np.sin(PI2*ph(f,d)+1.7*snap*np.exp(-t/.06)*np.sin(PI2*ph(f*2,d)))*adsr(d,.004,.16,.55,.04),1.7)
def strum(ns,d=.5,up=False,g=1.):
    o=buf(d+.06)
    for i,n in enumerate(ns[::-1] if up else ns): put(o,pluck(m(n),d,.62,.990),i*.0075,.42*g,(i/len(ns)-.5)*.8)
    return o
def rubber():
    seed(42); b=60/129; q=b/4; mus,wet,lead,bass=(buf(L) for _ in range(4)); E,D_,A=(52,59,64,68,71),(50,57,62,66,69),(45,57,61,64,69)
    for t,ch,up in((X-5.5*b,E,0),(X-4.75*b,E,1),(X-4*b,D_,0),(X-3.25*b,A,1),(X-2.5*b,A,0),(X-2*b,E,0),(X-1.25*b,D_,1),(X-.5*b,A,0)):
        if t>0: x=strum(ch,.42,up); x=lp(x,900+2600*t/X,o=2); put(mus,x,t,.55); put(wet,x,t,.18)
    for i,t in enumerate((X-1.75*b,X-.75*b)): put(lead,chop(m(64+3*i),.20,'ao'[i],-5),t,.34,.3*(-1)**i)
    put(lead,st(rub(28,64,.44,.6)),X-.46,.24); ks=(0,.75,2,3.5,4,4.75); du=pump(b,ks,.6,.2)
    for bt,p in((0,40),(.75,40),(1.5,52),(2,38),(2.75,50),(3.5,45),(4,40),(4.5,52),(4.75,40)): put(bass,st(rub(p+9,p,.40*b*2)),X+bt*b,.40)
    for bt,ch,up in((0,E,0),(.75,E,1),(1.5,E,0),(2,D_,0),(2.75,D_,1),(3.25,A,1),(4,E,0),(4.75,E,1)): x=strum([n+12 for n in ch],.34,up); put(mus,x,X+bt*b,.50); put(wet,x,X+bt*b,.14)
    for ch,bt,D in((E,0,2),(D_,2,1.25),(A,3.25,.75),(E,4,1)): x=pad([m(n+12) for n in ch],D*b,.01,.05,2600,.12,7); put(mus,x*1.0,X+bt*b,.30)
    hook=[(0,76,1.5,'a'),(1.5,80,1,'e'),(3,83,1,'a'),(4,81,2,'o'),(6,80,1,'e'),(7,78,1,'i'),(8,76,2,'a'),(11,74,1,'o'),(12,78,1.5,'a'),(14,81,1,'e'),(15,80,1,'i'),(16,83,2.4,'a')]
    for i,(p,n,l,v) in enumerate(hook):
        D=l*q*.95; f=m(n-12)*2**(-2.5*np.exp(-tt(D)/.022)/12); x=square(f,D,0,.25)*.5+square(f*1.005,D,.3,.5)*.35; x=lp(x,3600,q=.2,o=2)*adsr(D,.003,.12,.7,.02); y=chop(m(n-12),D,v,-3)
        put(lead,x,X+p*q,.20,.15); put(lead,y,X+p*q,.34,-.15); put(wet,y,X+p*q,.16)
    kt=lambda: kick_hard(.26); dr=beat(b,[(k,kt(),.72,0) for k in ks]+[(k,clap(),.55,0) for k in(1,3)]+[(k,snare_tight(),.34,0) for k in(1,3)]+[(i*.5+.25,hatx(.022),.15,.3*(-1)**i) for i in range(9)]+[(3.75+i*.125,st(rub(60-3*i,52-3*i,.10)),.26,.6-.4*i) for i in range(2)])
    x=cutoff(bus(dr,bass*du,mus*(.35+.65*du),lead,wet,(1.0,6000,.01),.45),5.13,.03)
    # way out: the band is stretched and let go
    D=.50; t=tt(D); f=m(45+31*(t/D)**1.7+.9*np.sin(PI2*(9+22*t)*t)*(t/D)); z=drive(np.sin(PI2*ph(f,D)+.9*np.sin(PI2*ph(f*2,D)))*np.minimum(t/.05,1)*np.clip((D-t)/.01,0,1)*(.4+.6*t/D),1.5); put(x,near(z,np.linspace(-.6,.1,len(z))),5.12,.24)
    put(x,st(rub(76,52,.55,1.15)),5.63,.30); put(x,strum((64,68,71,76,80),1.5),5.64,.26); put(x,tail(strum((64,68,71,76,80),1.4)*.3,1.4,6000),5.64,.45)
    for i in range(5): z=rub(72+2*i,76+3*i,.10); put(x,near(z,(-.8,.7,-.4,.8,0)[i]),5.95+i*(.10+.03*i),.10-.014*i)
    return x
# ==== Shatter ====
def shatter():
    seed(43); b=60/140; q=b/4; mus,wet,lead,bass=(buf(L) for _ in range(4))
    def stem(ch,D,top):
        o=buf(D)
        for n in ch: o+=supersaw(m(n),D,7,.16)
        o+=st(square(m(ch[-1]),D,0,.5))*.5; return lp(o/2.6,top,o=2)
    P=[(38,50,57,62,66,69,74),(40,52,59,64,68,71,76),(42,54,61,66,69,73,78)]
    def cut(ch,g,rv=False,bits=0,top=3400):
        D=g; x=stem(ch,D+.02,top)[:,:int(D*SR)]; x=x[:,::-1].copy() if rv else x; x=crush(x,bits,5) if bits else x; e=np.clip(tt(D)/.002,0,1)*np.clip((D-tt(D))/.004,0,1); return x*e[None,:x.shape[1]]
    # steps climb out of the dark, each one a slice of the coming chord
    for i,(t,n) in enumerate(zip((0.05,.42,.62,1.02,1.20,1.52,1.68,1.92,2.08,2.26,2.42,2.54),(30,37,33,42,37,45,42,49,45,54,49,57))):
        g=.11+.013*i; x=cut((n,n+7,n+12,n+16 if n%12 in(6,1) else n+15),.15+.02*(i%3),i%4==3,7 if i%3==1 else 0,700+190*i); put(mus,x,t,g*1.5,.55*(-1)**i); put(wet,x,t,g*.8,-.5*(-1)**i); put(bass,sine(m(n),.2)*adsr(.2,.003,.08,.4,.03),t,.24)
    for i in range(12): put(mus,cut((66,69,73),.030,False,5,1200+260*i),X-.42+i*.035,.05+.012*i,.7*(-1)**i)
    ks=(0,.75,2.5,4,4.75); du=pump(b,ks,.55,.25)
    for bt,D,c in((0,.70,0),(.75,.25,0),(1.0,.12,0),(1.17,.12,0),(1.34,.12,0),(1.5,.42,1),(2,.45,1),(2.5,.45,1),(3.0,.20,1),(3.25,.20,2),(3.5,.42,2),(4,.92,2),(5.0,.10,2)):
        x=cut(P[c],D*b,bt in(1.34,3.25),6 if bt in(1.0,1.17,3.0) else 0); put(mus,x,X+bt*b,.44); put(wet,x,X+bt*b,.12)
    for bt,D,n in((0,.70,38),(.75,.7,38),(1.5,.45,40),(2,.45,40),(2.5,.7,40),(3.25,.7,42),(4,1.,42)): x=drive(sine(m(n-(12 if n>40 else 0)),D*b)+.5*lp(saw(m(n),D*b),700,q=.4),2.2)*adsr(D*b,.004,.2,.85,.02); put(bass,x,X+bt*b,.33)
    for p,n,l in((0,78,3),(3,76,1),(4,73,2),(6,74,2),(8,76,3),(11,78,1),(12,80,2),(14,81,1),(15,80,1),(16,85,4)):
        D=l*q; f=m(n)*(1+.005*np.sin(PI2*6*tt(D))); y=supersaw(f,D,5,.14)*.7+st(square(f,D,0,.35))*.45; gate=(np.sin(PI2*tt(D)/(q/2))>-.55)*1. if p in(4,12) else 1; gate=uniform_filter1d(np.broadcast_to(gate,(int(D*SR),)).astype(float),96); y=lp(y,3800,o=2)*gate*adsr(D,.003,.3,.8,.012); put(lead,y,X+p*q,.155); put(wet,y,X+p*q,.10)
    G=[(i*.25,hatx(.016 if i%3 else .04,7600+600*(i%3)),.13,.5*(-1)**i) for i in range(20)]+[(1.75+i/12,crush(hatx(.02),4,8),.14,.6-.4*i) for i in range(3)]+[(3.6+i/16,st(crush(sine(900-90*i,.02),4,6)),.08,-.6+.2*i) for i in range(6)]
    dr=beat(b,[(k,kick_hard(),.85,0) for k in ks]+[(2,snare_big(.6,185,.16),.80,0)]+G); put(wet,cutoff(dr,X+2.6*b),0,.05); x=bus(dr,bass*du,mus*(.3+.7*du),lead,wet,(1.8,5200,.015),.45); x=cutoff(x,5.05,.01)
    # way out: time slows to a stop, then the pieces rush back together
    S=stem(P[2],1.2,3000); n=int(.52*SR); rate=np.linspace(1,0,n)**.8; pos=np.cumsum(rate); y=np.stack([np.interp(pos,np.arange(S.shape[1]),S[c]) for c in(0,1)]); y=lp(y,lambda t:3200*(1-t/.56)**1.3+90)*np.clip((.52-tt(.52))/.05,0,1); put(x,y,5.04,.46)
    t=5.60
    for i in range(16): g=.075*(.80**i)+.012; put(x,cut((54,61,66,69,73),max(.016,g*.8),i%2==0,0,500+150*i),t,.05+.012*i,.85*(-1)**i*(1-i/16)); t+=g
    z=stem((42,54,61,66,73),1.6,1500)*adsr(1.6,.004,.5,.35,1.); put(x,z,t,.20); put(x,tail(z,2.,4200),t,.13); put(x,st(sine(m(30),.8)*perc(.8,.25,.004)),t,.30); return x
# ==== Overload ====
def overload():
    seed(45); b=60/118; q=b/4; mus,wet,lead,bass=(buf(L) for _ in range(4))
    D=X; o=supersaw(m(26),D,7,.10)+.6*supersaw(m(33),D,5,.08); o=lp(drive(o*.7,2.4),lambda t:70*(1500/70)**((t/D)**2.4),q=.55,o=4)*(.25+.75*(tt(D)/D)**1.5); put(bass,o,0,.26)
    sp=curve(D,[(0,1.4),(1.5,5),(2.9,17)]); w=bp(noise(D),lambda t:180*(5.5)**(t/D),.45)*(.55+.45*np.sin(PI2*ph(sp,D)))*(tt(D)/D)**1.6; put(mus,w,0,.75); put(wet,w,0,.25)
    c=choir([m(n) for n in(50,57,62)],2.7,[(0,'u'),(1.6,'o'),(2.7,'a')],1.3,.05); put(wet,c,.2,.34); put(mus,c,.2,.10)
    lock=lambda g=1.: (st(drive(sine(62*2**(1.1*np.exp(-tt(.5)/.02)),.5)*perc(.5,.10,.002),2.6))+bp(noise(.5),760,.8)*np.exp(-tt(.5)/.03)*1.3+lp(steam(.5,.09),3800)*.35)*g
    for t,g in((.30,.35),(1.05,.45),(1.80,.6),(2.36,.7)): put(mus,lock(),t,g*.55,.35*(-1)**int(t*4)); put(wet,lock(),t,g*.25)
    ks=(0,1,2,3,4); du=pump(b,ks,.75,.22)
    for i,n in enumerate([26,26,0,26,38,26,0,27, 26,26,0,26,38,26,36,33, 26,26,0]):
        if not n: continue
        D=q*(1.8 if i in(1,5,9) else .9); f=m(n); x=supersaw(f*2,D,5,.12)+st(square(f*1.003,D,.2)); x=drive(lp(drive(x,2.6),lambda t:420+2300*np.exp(-t/.07)*(.5+.5*((i*5)%7)/6),q=.6,o=3),2.)*adsr(D,.002,.1,.8,.012); put(bass,x,X+i*q,.27); put(bass,sine(f,D)*adsr(D,.003,.1,.9,.015),X+i*q,.30)
    for bt,ln,ch in((0,2,(50,57,62,65)),(2,1.75,(51,55,62,67)),(3.75,.75,(50,57,62,69))): c=choir([m(n) for n in ch],ln*b,[(0,'o'),(.12,'a'),(ln*b,'o')],.03,.10); put(mus,c,X+bt*b,.24); put(wet,c,X+bt*b,.26)
    dr=beat(b,[(k,kick_hard(.42),.95,0) for k in ks]+[(k,steam(.45,.085),.44,0) for k in(1,3)]+[(k,snare_big(.4,160,.09,.55),.52,0) for k in(1,3)]+[(k+.5,lock(.8),.30,.5*(-1)**k) for k in range(4)]+[(i*.25+.25,hatx(.014,5200),.10,.35*(-1)**i) for i in range(16)])
    x=cutoff(bus(drive(dr*.8,1.6),bass*(.25+.75*du),mus*(.5+.5*du),lead,wet,(2.6,3400,.03),.50),5.18,.05)
    # way out: the machine winds down and locks
    D=.95; t=tt(D); f=curve(D,[(0,146),(.95,33)]); y=supersaw(f,D,5,.05)*.6+supersaw(f*1.5,D,3,.05)*.3; am=.62+.38*np.sin(PI2*ph(curve(D,[(0,19),(.95,3)]),D)); y=lp(y,lambda s:1100*np.exp(-s/.45)+90,q=.5)*am*np.minimum(t/.04,1)*np.clip((D-t)/.1,0,1); put(x,y,5.08,.42)
    y=steam(1.1,.26); y=lp(y,3000); put(x,near(y,np.linspace(-.3,.4,y.shape[1])),5.55,.17); l=lock(); put(x,l,6.02,.50); put(x,tail(l*.5,2.6,2600),6.02,.55); c=choir([m(n) for n in(38,50,57)],1.9,[(0,'o'),(1.9,'u')],.25,1.3); put(x,c,6.03,.12); return x
# ==== Black silk ====
def silk():
    seed(46); b=60/153; q=b/4; mus,wet,lead,bass=(buf(L) for _ in range(4))
    for n,p,g in((38,0,1),(50,-.3,.8),(57,.4,.7),(65,-.5,.45)): x=strings(m(n),X,2.0,.06,900,vib=.002); put(mus,x,0,.50*g,p); put(wet,x,0,.4*g)
    v=violin([(.35,.95,74,.55),(1.28,.40,77,.7),(1.66,.42,76,.75),(2.06,.80,81,1.)],X+.1); put(lead,v,0,.36,-.08); put(wet,v,0,.42)
    x=supersaw(m(38),1.2,5,.1); x=lp(x,lambda t:90+900*(t/1.2)**2.2,q=.3)*(tt(1.2)/1.2)**2; put(bass,x,X-1.2,.26)
    ks=(0,1.5,2.5,4,5.5); du=pump(b,ks,.55,.28)
    for bt,ln,r,ch in((0,2,34,(58,62,65,70,74)),(2,2,36,(60,64,67,72,76)),(4,1.8,38,(57,62,65,69,74))):
        D=ln*b; o=buf(D)
        for n in ch: o+=supersaw(m(n),D,7,.15)
        o=lp(o/2,2500,o=2)*adsr(D,.006,.4,.75,.04); put(mus,o,X+bt*b,.26); put(wet,o,X+bt*b,.10)
        for n in ch[:3]: y=strings(m(n),D,.03,.08,2400); put(mus,y,X+bt*b,.34); put(wet,y,X+bt*b,.30)
        y=reese(m(r),D,lambda t:520+420*np.sin(PI2*t/(b*1.0)),.22)*adsr(D,.006,.3,.85,.03); put(bass,y,X+bt*b,.30); put(bass,sine(m(r),D)*adsr(D,.005,.2,.95,.03),X+bt*b,.38)
    z=lambda p:X-.03+p*q-0; v=violin([(.03,3*q,82,1.),(.03+3*q,q,81,.8),(.03+4*q,2*q,79,.9),(.03+6*q,2*q,77,.85),(.03+8*q,3*q,79,1.),(.03+11*q,q,81,.85),(.03+12*q,2*q,84,1.),(.03+14*q,2*q,83,.9),(.03+16*q,6*q,86,1.)],2.6,5.8); put(lead,v,X-.03,.40,.06); put(wet,v,X-.03,.40); y=np.concatenate([np.zeros(int(.013*SR)),v])[:v.size]; put(lead,y,X-.03,.14,-.7)
    dr=beat(b,[(k,kick_hard(.24),.75,0) for k in ks]+[(k,snare_big(.34,196,.075),.68,0) for k in(1,3,5)]+[(k,snare_tight(.14),.15,.25) for k in(1.75,2.25,3.75,4.25)]+[(i*.5,hatx(.020 if i%2 else .034,7800),.17 if i%2==0 else .11,.3*(-1)**i) for i in range(12)]); put(wet,dr,0,.05)
    x=cutoff(bus(dr,bass*(.3+.7*du),mus*(.45+.55*du),lead,wet,(3.0,4800,.03),.50),5.27,.06)
    # way out: one long bow, and cloth drawn off the strings
    v=violin([(.0,1.5,74,.8)],2.2); y=st(v,-.1); y=lp(y,2200)*adsr(2.2,.12,1,1,1.4)[None]; put(x,y,5.22,.17); put(x,tail(y,3.2,4200),5.22,.16); y=strings(m(50),2.4,.35,1.6,1100); put(x,y,5.25,.22)
    D=1.25; g=np.interp(tt(D),np.arange(0,D+.02,1/85),rng.uniform(.15,1,len(np.arange(0,D+.02,1/85)))); y=bp(noise(D,False),lambda t:1500-560*t,.5)*g*bell(D,.35,.6); put(x,near(y,np.linspace(-.95,.95,len(y))),5.12,.42); return x
# ==== Cyberpunk ====
def cyber():
    seed(47); b=60/104; q=b/4; mus,wet,lead,bass=(buf(L) for _ in range(4))
    # night: rain on glass, a far-off club through the wall, two sad chords, a machine booting
    y=bp(noise(X),2600,1.1)*.10; dn=np.zeros(int(X*SR)); dn[rng.integers(0,dn.size,150)]=rng.uniform(.2,1,150); y+=st(bp(np.convolve(dn,np.exp(-np.arange(200)/40.))[:dn.size],2300,.6))*.35; put(mus,y*np.clip((X-tt(X))/.25,0,1),0,.55)
    for t0,D,ch in((0,1.5,(41,53,60,63,67)),(1.45,1.45,(37,49,56,60,65))): x=pad([m(n) for n in ch],D,.35,.12,lambda t:700+700*(t0+t)/X,.13,7); put(mus,x,t0,.42); put(wet,x,t0,.35)
    for i in range(5): put(bass,lp(kick_deep(),150),X-(5-i)*b,.13+.045*i)
    for i,(t,n) in enumerate(((.72,77),(1.29,75),(1.87,72))): x=lp(square(m(n-12),.42,0,.25)*adsr(.42,.004,.15,.4,.1),1700); x=np.vstack([x,x]); put(lead,x,t,.17,.4*(-1)**i); put(wet,x,t,.24)
    r=[53,53,65,53,56,53,68,72]
    for i in range(16):
        t=X-16*q*.5+i*q*.5; x=crush(square(m(r[i%8]+12*(i>9)),q*.42,0,(.5,.25,.125)[i%3]),4+i//6,7-i//4)*adsr(q*.42,.001,.05,.5,.006); put(lead,x,t,.035+.010*i,.6*(-1)**i)
    put(lead,chop(m(65),.30,'a',-9),X-.31,.36)
    ks=(0,.75,1.5,2,3.25); sn=(1,3); du=pump(b,ks,.85,.20)
    # filtered-disco stabs, squeezed by the kick
    for bt,ln,ch in((0,.5,(53,60,63,67,72)),(.75,.25,(53,60,63,67,72)),(1.5,.5,(49,56,60,65,68)),(2.25,.25,(49,56,60,65,68)),(2.75,.5,(51,58,63,67,70)),(3.5,.45,(48,55,58,63,67))):
        D=ln*b; o=buf(D)
        for n in ch: o+=supersaw(m(n),D,5,.12)
        o=drive(lp(o/2,lambda t:900+520*bt+1500*np.exp(-t/.09),q=.45,o=3),1.6)*adsr(D,.002,.2,.85,.012); put(mus,o,X+bt*b,.32); put(wet,o,X+bt*b,.08)
    # the snarling lead: one voice, always sliding, cut to bits at the ends of phrases
    riff=[(0,53,2,'a',0),(2,65,.9,'i',0),(3,56,1,'e',1),(4,53,1,'o',0),(5,63,.9,'a',0),(6,60,2,'i',0),(8,53,1.5,'a',0),(10,68,.9,'e',0),(11,65,1,'a',1),(12,58,1,'o',0),(13,60,1,'e',0),(14,63,.5,'i',1),(14.5,65,.5,'a',1),(15,72,.9,'i',0)]; last=53
    for i,(p,n,l,vv,cr) in enumerate(riff):
        D=l*q*.93; t=tt(D); f=m(n+(last-n)*np.exp(-t/.016)); last=n; x=saw(f,D)+.8*square(f*1.004,D,0,.3)+.6*np.sin(PI2*ph(f,D)+2.6*np.exp(-t/.09)*np.sin(PI2*ph(f*3,D))); x=drive(x*.8,3.4); x=vowel(x,[(0,'u'),(min(.05,D/3),vv),(D,'o' if vv!='o' else 'e')],w=.30)+.22*x; x=crush(x,5,7) if cr else x
        x*=adsr(D,.002,.12,.82,.010); y=np.roll(x,int(.011*SR)); y[:int(.011*SR)]=0; put(lead,st(x),X+p*q,.40); put(lead,np.vstack([y,-y]),X+p*q,.12); put(wet,x,X+p*q,.06); put(bass,sine(m(n-24 if n>60 else n-12),D)*adsr(D,.004,.15,.9,.015),X+p*q,.24)
    for p,n,v,g in((1.5,77,'a',.26),(3.5,80,'e',.24),(5.5,84,'a',.26),(7,79,'o',.24),(9.5,77,'a',.26),(12.5,82,'e',.24),(15.5,84,'i',.24)): y=chop(m(n-12),q*.8,v,5*(-1)**int(p)); put(lead,y,X+p*q,g,.6*(-1)**int(p*2)); put(wet,y,X+p*q,.14)
    H=[(i*.5+.25,hatx(.045,7200),.20,.15) for i in range(8)]+[(i*.25,hatx(.012,8800),.09,.35*(-1)**i) for i in range(16)]
    dr=beat(b,[(k,kick_hard(.30),.95,0) for k in ks]+[(k,snare_big(.34,190,.07),.60,0) for k in sn]+[(k,clap(),.40,0) for k in sn]+H); put(wet,dr,0,.03)
    x=cutoff(comp(bus(dr,bass*(.3+.7*du),mus*du,lead,wet,(1.6,5200,.015),.45),.30,3.),5.10,.008)
    # way out: the beat is snatched away, a bike tears past, the rain comes back
    for i in range(5): put(x,crush(chop(m(65-i),.045,'ai'[i%2]),4,8),5.10+i*.052,.26*(1-i*.14),.8*(-1)**i)
    D=1.9; t=tt(D); s=(t-.62)*5.2; dop=1-.115*np.tanh(s*.9); dist=1/np.sqrt(1+s*s*1.6); f=104*dop*(1+.05*np.exp(-((t-.25)/.2)**2)); y=saw(f,D)+.7*saw(f*1.5,D)+.5*square(f*2.01,D); y=vowel(drive(y*.6,2.2),[(0,'u'),(.62,'a'),(D,'u')],w=.35)+bp(noise(D,False),lambda u:500+1300*np.exp(-((u-.62)/.25)**2),.8)*1.1; y=lp(y*dist*np.minimum(t/.25,1)*np.clip((D-t)/.6,0,1),3000); put(x,near(y,np.tanh(s*.8)*.95),5.22,.34); put(x,tail(st(y*dist*np.minimum(t/.25,1)*np.clip((D-t)/.6,0,1)),2.4,3000),5.22,.20)
    y=bp(noise(3.2),2400,1.)*adsr(3.2,1.,1,1,1.6)*.10; put(x,y,5.7,.5); p_=pad([m(n) for n in(41,53,60,67)],2.6,.7,1.5,800,.12); put(x,p_,5.75,.30); return x
ALL=dict(aglass=prism,abubble=rubber,acube=shatter,acore=overload,asilk=silk,acyber=cyber)
# beats per theme for the page, in beats after the landing
