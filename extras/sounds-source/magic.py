# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Magic startups. Movie marks: word appears 2.7-4.0 s, light bloom about 3.7 s, chat box arrives 6.0 s."""
from synth import *
L=9.6
def finish(dry,wet,chord,wh=.62,**k):
    place(whoosh(chord,**k),4.95,wh*1.0,2.2); return dry,wet
def glass_():
    # One wide, confident chord, both hands stretched, then a softer answer. D-flat add9, 60 bpm, almost still.
    seed(11); d,w=buf(L),buf(L); ch=[37,44,49,56,60,63,68,72,77]
    for i,n in enumerate(ch):
        t=.30+i*.028; p=(i/8*2-1)*.7
        x=glass(m(n),5,1.9-.09*i,.55,a=.012); put(d,x,t,.50-.022*i,p); put(w,x,t,.55,p)
    x=pad([m(n) for n in(37,44,53,56,60,63)],5.4,.25,3.2,2100,.07); x=lp(x,lambda t:700+2600*np.exp(-((t-.5)/.6)**2)+350*np.sin(t),o=2); put(d,x,.32,1.05); put(w,x,.32,.7)
    for i,(t,n) in enumerate([(2.72,75),(3.02,80),(3.62,84)]): 
        x=glass(m(n),3.2,1.3,.35,a=.02); put(d,x,t,.17,(-.5,.5,0)[i]); put(w,x,t,.35,(.5,-.5,0)[i])
    x=pad([m(n) for n in(42,49,56,60,65,68)],3.6,1.0,1.7,1500,.07); put(d,x,2.9,.62); put(w,x,2.9,.6)
    for k in range(9): x=glass(m([80,84,87,92][k%4]),.9,.22,.3); put(w,x,.9+k*.41+.09*rng.random(),.06,rng.uniform(-.9,.9))
    d,w=finish(d,w,[m(n) for n in(61,68,75,80)],style='glass',wh=.5); return d+rev(w,3.4,6500,.03)*.5
def bubble():
    # Friendly living-room bounce: electric piano, muted plucks, tiny pops. G major 9, 104 bpm, off-beat.
    seed(12); d,w=buf(L),buf(L); b=60/104
    t=tt(.5); drop=np.sin(PI2*np.cumsum(520*2**(1.5*(1-np.exp(-t/.05))))/SR)*np.exp(-t/.085); put(d,drop,.82,.40); put(w,drop,.82,.5)
    s=1.02
    for bt,ns,g in[(0,(43,59,62,66,69),1),(1.5,(59,62,66,69),.7),(2.5,(40,59,62,67,71),.9),(4,(45,60,64,67,71),1),(5.5,(60,64,67,71),.7),(6.5,(38,57,60,66,71),.95),(8,(43,59,62,66,74),1.)]:
        for i,n in enumerate(ns): x=rhodes(m(n),1.9 if bt<8 else 3,.55); put(d,x,s+bt*b*.5+i*.006,.20*g,(-.3,.0,.15,.3,.4)[i]); put(w,x,s+bt*b*.5,.07*g)
    for bt,n in[(1,74),(2,79),(3.5,78),(5,76),(6,79),(7,83),(8.02,86)]:
        x=pluck(m(n),.5,.35,.985)+.5*marimba(m(n),.5,.4); put(d,x,s+bt*b*.5,.20,.35*(-1)**int(bt)); put(w,x,s+bt*b*.5,.12)
    for bt in np.arange(0,8,1): x=bp(noise(.06,False),5200,.4)*np.exp(-tt(.06)/.012); put(d,x,s+(bt+.0+(.12 if bt%2 else 0))*b*.5,.22 if bt%2 else .12,.2)
    for k in range(12):
        f0=m([71,74,76,79,83][k%5]); t=tt(.12); x=np.sin(PI2*np.cumsum(f0*2**(1.1*t/.12))/SR)*np.sin(np.pi*t/.12)**1.5; put(d,x,1.3+k*.36+rng.random()*.15,.065,rng.uniform(-.9,.9)); put(w,x,1.3+k*.36,.07)
    d,w=finish(d,w,[m(n) for n in(67,71,74,81)],style='pop',wh=.5,hi=2100); return d+rev(w,1.3,5000,.01)*.42
def cube():
    # Tumbling wooden steps that stagger upward as the blocks fly in, then one soft orchestral landing. E lydian, loose time.
    seed(13); d,w=buf(L),buf(L)
    ns=[52,59,56,61,59,66,64,71,68,73,71,78,76]; ts=np.array([0,.34,.52,.93,1.08,1.40,1.54,1.80,1.98,2.18,2.40,2.56,2.74])+.55
    for i,(n,t) in enumerate(zip(ns,ts)):
        g=.34+.02*i; p=.75*np.sin(i*2.1); x=marimba(m(n),1.3,.62); put(d,x,t,g,p); y=strings(m(n),1.5,.12,1.1,1300); put(w,y,t,.30,p*.4); put(w,x,t,g*.55,p)
        if i%3==1: x=marimba(m(n+12),.8,.6); put(d,x,t+.075,g*.35,-p)
        if i>6: x=pluck(m(n-12),.5,.4,.98); put(d,x,t,.18,-p)
    T=3.72
    for n,p in((40,-.2),(47,.2),(52,-.5),(59,.5),(64,-.7),(68,.7),(73,0),(78,.3)):
        x=strings(m(n),2.9,.06,2.3,2300); put(d,x,T,.62,p*.3); put(w,x,T,.95)
        x=pluck(m(n),1.4,.35,.994); put(d,x,T+.01,.20,p); put(w,x,T,.15,p)
    put(d,boom(1.8,41),T,.26); put(d,glass(m(88),2.4,.8,.4),T+.02,.10,.4); put(w,glass(m(95),2.4,.8,.4),T+.16,.14,-.4)
    x=riser(.5,500,2600); put(w,x,T-.5,.14)
    d,w=finish(d,w,[m(n) for n in(64,71,78,80)],style='slide',wh=.5); return d+rev(w,2.2,4800,.025)*.55
def clunk(f=92,g=1.,d=.5):
    """A heavy door catch: weight first, then dull steel. Low, uneven partials that stop quickly, so it never rings like a bell."""
    t=tt(d); x=drive(sine(f*2**(1.1*np.exp(-t/.014)),d)*np.exp(-t/.075),2.2)
    for r,k,q in((1.73,.36,.055),(2.91,.34,.042),(4.37,.27,.032),(6.9,.17,.020)): x+=k*np.sin(PI2*f*r*t+r)*np.exp(-t/q)
    return st((x+bp(noise(d,False),820,.9)*np.exp(-t/.014)*1.8)*np.clip((d-t)/.05,0,1)*np.minimum(t/.0015,1))*g*.8
def radio(d,s=1,pitch=118):
    """A voice from very far away that never says anything: random vowels and gaps through a narrow, fluttering channel. Made from scratch, no recording."""
    r=np.random.default_rng(s); t=tt(d); n=int(d*7)+2; f=pitch*2**(np.interp(t,np.linspace(0,d,n),r.uniform(-3,3,n))/12); syl=np.interp(t,np.linspace(0,d,n*2),r.choice([0,.3,1,1],n*2)); V='aeiou'
    x=vowel(saw(f,d)+noise(d,False)*.35,[(k,V[r.integers(5)]) for k in np.linspace(0,d,n)],w=.2)*syl; x=np.tanh(x*3)
    fl=.65+.35*np.interp(t,np.linspace(0,d,int(d*11)+2),r.uniform(0,1,int(d*11)+2)); x=bp(x*fl+noise(d,False)*.16,lambda u:980+240*np.sin(u*1.7+s),.42); return x*np.sin(np.pi*np.clip(t/d,0,1))**.7
def blob(d,f=70,r0=2.,r1=7.,dep=9.):
    """Liquid energy: a low triangle with a deep, slow wobble in pitch."""
    p=PI2*ph(curve(d,[(0,r0),(d,r1)]),d); return lp(tri(f*2**(dep*np.sin(p)/12),d),lambda t:340+160*np.sin(t*5),q=.3)
def core():
    # Something enormous waking inside a machine: hum, far voices, three straining surges, then it breaks loose. D minor, no beat, no bells.
    seed(14); d,w=buf(L),buf(L); T=3.62
    h=st(sine(m(26),7.)+.5*sine(m(38)*1.002,7.)+.22*lp(saw(m(26),7.),260))*adsr(7.,.8,1,1,2.6)*(1+.16*np.sin(PI2*.9*tt(7.))); put(d,h,0,.13)
    for t,D,p,s in((.10,1.15,-.75,3),(1.45,.95,.75,8),(4.75,1.7,-.5,5)): x=radio(D,s); put(d,near(x,p),t,.13); put(w,x,t,.20,-p)
    for t,D,top,g in((.22,.95,420,.45),(1.15,1.05,820,.65),(2.18,1.42,2300,1.)):
        o=buf(D); u=tt(D)/D
        for n,k in((26,1.),(38,.9),(45,.5),(50,.45)): o+=supersaw(m(n)*2**(.12*np.sin(PI2*2.2*tt(D))/12),D,5,.07)*k
        o=lp(drive(o*.7,1.5),lambda t,D=D,top=top:80*(top/80)**np.sin(np.pi*min(1,(t/D)*(.62 if top<2000 else .5)))**1.6,q=.75,o=4)*(u**1.1)*(np.clip((1-u)/.22,0,1) if top<2000 else np.clip((1-u)/.012,0,1)); put(d,o,t,.36*g); put(w,o,t,.16*g)
        put(d,near(blob(D,62,2.5,8.),.6*(-1)**int(t*2))*(u**.8)*np.clip((1-u)/.1,0,1),t,.24*g)
    for t,g in((.20,.30),(1.13,.42),(2.16,.55)): c=clunk(84); put(d,c,t,g); put(w,c,t,g*.6)
    x=boom(3.6,34); put(d,x,T,.80); c=clunk(66,1.,.8); put(d,c,T,.75); put(w,c,T,.8)
    q=noise(3.4); r_=np.interp(tt(3.4),np.arange(0,3.5,.07),rng.uniform(.25,1,len(np.arange(0,3.5,.07)))); q=lp(q,lambda t:190+1250*np.exp(-t/.22))*np.exp(-tt(3.4)/.95)*r_; put(d,q,T,.85); put(w,q,T,.55)  # rolling thunder
    for n,p,g in((38,0,1),(45,-.5,.8),(50,.5,.8),(57,-.7,.55),(62,.7,.45),(65,0,.32)): x=supersaw(m(n),4.4,5,.08); x=phaser(x,.22,.6,4); x=lp(x,lambda t:260+1500*np.exp(-t/.7)+180*np.sin(t*1.5),q=.25,o=2)*adsr(4.4,.012,1.,.5,2.6); put(d,x,T,.26*g); put(w,x,T,.24*g)
    put(d,near(blob(2.2,55,7.,1.5,11.),-.4)*np.exp(-tt(2.2)/.8),T+.12,.30)
    d,w=finish(d,w,[m(n) for n in(50,57,62,65)],style='power',wh=.55,lo=260,hi=1100); return d+rev(w,4.2,2600,.05)*.60
def ripple():
    # A held breath and a run of thumb-piano drops skipping across water. B-flat pentatonic, 92 bpm, dotted echoes.
    seed(15); d,w=buf(L),buf(L); b=60/92
    x=bp(noise(3.4),lambda t:380+900*(t/3.4)**1.4,.6)*bell(3.4,.72,.8); put(d,x,.05,.42); put(w,x,.05,.4)
    x=pad([m(n) for n in(46,53,58,62,65,72)],6.4,2.4,2.6,1700,.06); put(d,x,.1,.75); put(w,x,.1,.6)
    k=buf(L)
    for i,(bt,n) in enumerate([(0,77),(.75,74),(1.5,82),(2.25,79),(3.,86),(3.25,84),(3.75,89)]): put(k,kalimba(m(n),2.2),1.1+bt*b,.40,(-.6,.5,-.3,.7,0,-.7,.4)[i])
    k=delay(k,b*.75,.42,5,3600); d+=k; w+=k*.6
    for i,n in enumerate((58,65,70,74,77,84)): x=pluck(m(n),2.4,.28,.9965); put(d,x,3.70+i*.045,.24,(i/5*2-1)*.6); put(w,x,3.7+i*.045,.2)
    x=flute(m(82),2.2,.4,.35); put(d,x,3.75,.12,.2); put(w,x,3.75,.32); put(d,sine(m(34),3)*adsr(3,.2,1,.5,1.6),3.7,.24)
    d,w=finish(d,w,[m(n) for n in(70,77,82,79)],style='wave',wh=.55,hi=2240); return d+rev(w,2.4,6200,.02)*.45
def silk():
    # Strings bloom in place, very softly, with light touches on glass; the chord opens as the ribbons meet. Nothing slides. D major, no beat.
    seed(16); d,w=buf(L),buf(L)
    put(d,sine(m(50),4.6)*adsr(4.6,1.6,1,1,1.4),.05,.12)
    for n,t,p,g in((62,.05,-.4,.8),(69,.7,.4,.65),(74,1.4,-.2,.5),(81,2.1,.3,.25)):
        D=5.0-t; x=strings(m(n),D,1.7,1.1,1150,vib=.002); put(d,x,t,.34*g,p*.4); put(w,x,t,.75*g)
    for i,t in enumerate((.35,.95,1.5,2.0,2.45,2.85)): x=tick(1240*[1,1.125,1,1.335,1.125,1.5][i]); put(d,near(x,.7*(-1)**i),t,.10); put(w,x,t,.12)
    for i in range(6): x=pluck(m((57,64,62,69,74,76)[i]),1,.3,.99); put(w,x,1.0+i*.37+.12*rng.random(),.10,rng.uniform(-.8,.8))
    T=4.12
    for n,p,g in((38,0,1),(50,.3,.9),(57,-.6,.7),(66,-.2,.75),(69,.2,.5),(74,-.7,.55),(81,.7,.35)): x=strings(m(n),4.2,.95,2.6,1700,vib=.003); put(d,x,T-.35,.40*g,p*.4); put(w,x,T-.35,.85*g)
    for i,n in enumerate((62,69,74,78,81,86,90)): x=pluck(m(n),2.2,.45,.997); put(d,x,T+.02+i*.055,.17,(i/6*2-1)*.8); put(w,x,T+.02+i*.055,.22)
    put(d,sine(m(26),3.6)*adsr(3.6,.7,1,.7,2),T,.17)
    d,w=finish(d,w,[m(n) for n in(62,69,74,78)],style='cloth',wh=.46,hi=1680); return d+rev(w,3.6,4600,.035)*.6
ALL=dict(glass=glass_,bubble=bubble,cube=cube,core=core,ripple=ripple,silk=silk)
