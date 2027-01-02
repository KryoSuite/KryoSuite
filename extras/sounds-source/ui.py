# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Magic interface sounds. Two strips per theme with the same layout: the notes, and the close-up touch layer that has its own switch.
Rules from the research and from the maker's notes: rounded starts, little energy at 2.5-5.5 kHz, no fast beating between notes, and quiet enough to forget."""
from synth import *
from touch import press,stroke,drops,work,near,intro,loop
NAMES=['hover','tap','send','think','step','done','ask','oops','open','close','keep']+[f'key{i}' for i in range(8)]
warm=lambda f,d:lp(marimba(f,d,.30),1700,o=2)+.30*pluck(f,d,.25,.992)
wurli=lambda f,d:rhodes(f,d,.55)+.40*mix(pluck(f*2,d,.35,.985),0*tt(d))
low=lambda f,d:neon(f,d,min(.30,d*.35),1300,.008)
silkv=lambda f,d:mix(.55*tick(f*2 if f<900 else f,min(d,.2)),.40*sine(f/2,d)*perc(d,d*.30,.03),.16*pluck(f/2,d,.2,.996))
#            voice  root  notes for (first, second, third, last)  room
V={'glass':(lambda f,d:glass(f,d,d*.32,.3,.010),73,(0,7,14,12),2.2),'bubble':(wurli,67,(0,4,11,12),.9),'cube':(warm,64,(0,7,4,12),1.4),
   'core':(low,62,(0,7,12,10),2.0),'ripple':(kalimba,82,(0,4,9,12),1.6),'silk':(silkv,74,(0,7,4,12),2.4)}
def core_set():
    """Inside a big machine: a hum, far-off voices, heavy catches and air locks. Nothing here is struck like an instrument."""
    from magic import clunk,radio,blob
    B=lambda d,*L_:sum((put(buf(d),x,t,g,p) for t,x,g,p in L_),buf(d)); hiss=lambda d,a,b_:bp(noise(d),lambda t:a*(b_/a)**(t/d),.7)*np.sin(np.pi*tt(d)/d)**.8
    def surge(a,b_,d,top=1100): f=curve(d,[(0,m(a)),(d,m(b_))]); x=supersaw(f,d,5,.07)+.6*st(square(f/2,d)); return lp(x,lambda t:140+top*np.sin(np.pi*min(1,t/d))**1.3,q=.6,o=3)*np.sin(np.pi*np.clip(tt(d)/d,0,1))**.6
    def hold(ns,d):
        o=buf(d)
        for n in ns: o+=supersaw(m(n),d,5,.08)
        return lp(phaser(o,.35,.5,4),lambda t:230+1050*np.exp(-t/.35),q=.25,o=2)*adsr(d,.03,.5,.5,d*.6)/len(ns)**.6
    slide=st(lp(sine(m(50)*2**(.45*tt(.10)/.10),.10)+.4*tri(m(38),.10),620)*np.sin(np.pi*tt(.10)/.10)**1.2)
    b=buf(9.); y=.5-.5*np.cos(PI2*tt(9.)/4.); b+=st(sine(m(26),9.)+.45*sine(m(38),9.)+.35*lp(saw(m(26),9.),210))*(.62+.38*y)*.42; b+=bp(noise(9.),lambda t:210+90*(.5-.5*np.cos(PI2*t/4.)),.7)*(.3+.7*y)*.35
    for t,D,p,s in((1.1,1.5,-.8,3),(4.7,1.25,.8,8)): x=radio(D,s); put(b,near(x,p),t,.10)
    put(b,near(blob(1.8,58,1.4,2.6,7.),.4)*np.sin(np.pi*tt(1.8)/1.8),3.0,.16); put(b,near(blob(1.8,52,1.2,2.2,7.),-.5)*np.sin(np.pi*tt(1.8)/1.8),6.4,.16)
    S=dict(hover=B(.26,(0,slide,.5,0)),tap=B(.42,(0,clunk(96,1.,.36),.6,0)),send=B(1.4,(0,clunk(84,.7),.5,-.2),(.04,surge(38,50,.75,1500),.35,.2)),think=loop(b+rev(b,3.4,2200)*.45),step=B(.34,(0,clunk(128,.6,.28),.5,.2)),
     done=B(2.6,(0,clunk(74,1.,.6),.5,0),(.02,hold((38,45,50,57,65),2.4),.6,0),(.0,surge(26,38,.35),.25,0)),ask=B(1.5,(0,hold((50,),.35),.45,-.3),(.24,hold((57,),.9),.45,.3)),oops=B(1.4,(0,surge(43,31,.75,520),.5,0),(.55,clunk(62,.7),.5,0)),
     open=B(.85,(0,hiss(.62,320,1150),.40,0),(.0,surge(31,43,.6,620),.22,0)),close=B(.75,(0,hiss(.36,1050,320),.35,0),(.27,clunk(80,.8,.4),.5,0)),keep=B(1.2,(0,clunk(110,.8,.35),.5,-.3),(.13,clunk(78,1.,.5),.55,.3)))
    for n in S:
        if n!='think': S[n]=S[n]+rev(S[n],2.6,2400,.02)*(.16 if n in('hover','tap','step') else .38)
    return S
def bed(k):
    """The quiet musical part of 'working on it'. Eight seconds, loops."""
    b=buf(9.)
    if k=='glass':
        for i,n in enumerate((61,68,75,68,73,80,75,68)): x=glass(m(n),2.6,.9,.25,.02); put(b,x,i*1.,.20,(-.5,.4,-.2,.5)[i%4])
        put(b,glass(m(61),2.,.9,.25,.02),8.,.20,-.5); return loop(b+rev(b,2.6,4500)*.5)
    if k=='bubble':  # the intro's own chords, slowed to a lazy off-beat, with its pops
        for t,ns in((0,(55,62,66)),(1.5,(59,66,69)),(3,(52,62,67)),(4,(57,64,67)),(5.5,(60,67,71)),(7,(50,60,66)),(8,(55,62,66))):
            for j,n in enumerate(ns): put(b,rhodes(m(n),1.8,.4),t+j*.012,.17,(-.3,.1,.4)[j])
        for i,n in enumerate((79,83,86,79,81,88,86)): z=tt(.12); put(b,near(np.sin(PI2*np.cumsum(m(n)*.5*2**(.8*z/.12))/SR)*np.sin(np.pi*z/.12)**1.5,(-1)**i*.7),.75+i*1.07,.10)
        return loop(b+rev(b,1.1,4200)*.35)
    if k=='cube':  # the staircase from the intro, walking slowly
        for i,n in enumerate((52,59,64,61,68,64,59,66,52,59)): put(b,warm(m(n),1.6),i*.94+(.10 if i%2 else 0),.30,.5*(-1)**i)
        return loop(b+rev(b,1.6,3600)*.45)
    if k=='core':  # a machine breathing: low pulse, slow opening, now and then a relay
        x=supersaw(m(26),9.,5,.05)+.6*supersaw(m(33),9.,3,.04); x=lp(x,lambda t:120+210*(.5-.5*np.cos(PI2*t/4.)),q=.35)*(.55+.45*(.5-.5*np.cos(PI2*tt(9.)/4.))); b+=x*.42
        for t in(0,.38,4,4.38,8,8.38): put(b,sine(44+20*np.exp(-tt(.5)/.05),.5)*perc(.5,.12,.008),t+.02,.30)
        for t,n in((1.9,62),(5.9,57)): put(b,neon(m(n),1.8,.5,620,.05),t,.16,.5*(1 if n>60 else -1))
        return loop(b+rev(b,2.2,2600)*.35)
    if k=='ripple':  # tide in, tide out, one drop. No tune.
        x=bp(noise(9.),lambda t:330+300*(.5-.5*np.cos(PI2*t/4.)),.9)*(.30+.70*(.5-.5*np.cos(PI2*tt(9.)/4.))); b+=x*.42
        b+=pad([m(46),m(53),m(58)],9.,.01,.01,520,.04)*.22
        for t,f,p in((1.7,760,-.6),(5.75,680,.6)): z=tt(.3); y=np.sin(PI2*np.cumsum(f*2**(.55*np.clip(z/.07,0,1)))/SR)*np.exp(-z/.045)*np.minimum(z/.006,1); put(b,near(y,p),t,.26)
        return loop(b+rev(b,2.4,3600)*.4)
    x=strings(m(50),9.,.02,.02,620,vib=.0015)+strings(m(57),9.,.02,.02,620,vib=.0015)*.7; b+=x*(.35+.65*(.5-.5*np.cos(PI2*tt(9.)/8.)))*.30
    for i,t in enumerate((1.98,3.98,5.98,7.98)): put(b,near(tick(1240*[1,1.125,1,.89][i]),.8*(-1)**i),t,.11)
    return loop(b+rev(b,2.6,3400)*.4)
def make(k):
    v,r,ch,room=V[k]; seed(sum(map(ord,k))); f=lambda i:m(r+i); a,c,e,o_=ch; S={}; X={}
    T=lambda g=1.,p=0.:near(press(k,g,.6),p)
    def St(d,g,p0,p1): x=stroke(k,d,g); return near(x,np.linspace(p0,p1,len(x)))
    def put_(d,*L):
        b=buf(d)
        for t,x,g in L: put(b,x,t,g)
        return b
    def mk(n,d,ev,touch=(),wet=.3):
        b=buf(d)
        for t,i,ln,g,p in ev: put(b,v(f(i),ln),t,g,p)
        S[n]=b+rev(b,room,3600,.01)*wet; X[n]=put_(d,*touch)
    mk('hover',.26,[(0,c,.12,.4,0)],[(0,St(.22,.5,-.4,.4),1.)],.1)
    mk('tap',.42,[(0,a,.24,.5,0)],[(0,T(1.,.15),.8)],.15)
    mk('send',1.4,[(.0,a,.4,.4,-.4),(.11,c,.7,.4,.4)],[(0,T(1.,-.5),.5),(.05,St(1.0,.9,-.9,.9),1.)],.4)
    mk('step',.34,[(0,c,.16,.4,.2)],[(0,T(.8,-.6),.6),(.09,T(.6,.6),.5)],.1)
    mk('done',2.6,[(.0,a,1.,.36,-.4),(.14,c,1.1,.34,.3),(.28,e,1.2,.28,-.1),(.46,o_,1.8,.34,.1)],[(0,St(1.2,.5,.8,-.8),1.),(.9,drops(k,1.4,6),.25)],.5)
    mk('ask',1.4,[(0,a,.6,.4,-.3),(.20,c,1.,.4,.3)],[(0,T(.8,-.5),.5),(.20,T(.8,.5),.5)],.4)
    mk('oops',1.3,[(0,c-12,.6,.4,.15),(.20,a-12,1.,.4,-.15)],[(0,T(.9,0),.5)],.3)
    mk('open',.85,[(.10,c,.4,.25,0)],[(0,St(.62,1.,-.7,.7),1.)],.3); mk('close',.75,[(.0,a,.4,.25,0)],[(0,St(.45,.9,.7,-.7),1.),(.30,T(.7),.4)],.25)
    mk('keep',1.1,[(0,a,.3,.35,0),(.12,o_,.8,.3,0)],[(0,T(1.,-.3),.5),(.12,T(.8,.3),.5)],.35)
    if k=='silk':  # moving between options: one touch on glass
        S['hover']=put_(.26,(0,st(tick(1240)),1.)); S['tap']=put_(.42,(0,st(tick(930,.2,.8)),1.)); S['tap']+=rev(S['tap'],1.6,3000)*.12
    if k=='core': S['hover']=put_(.26,(0,st(lp(square(m(62)*2**(-.5*tt(.12)/.12),.12,0,.35)*perc(.12,.024,.004),1100)),1.))
    if k=='bubble':
        z=tt(.10); S['hover']=put_(.26,(0,st(np.sin(PI2*np.cumsum(m(74)*.5*2**(.8*z/.1))/SR)*np.sin(np.pi*z/.1)**1.5),1.))
    if k=='bubble':  # settles on the intro's own open chord; the old last step rubbed a half tone
        mk('done',2.6,[(.0,0,1.,.34,-.35),(.15,4,1.1,.32,.25),(.30,7,1.2,.30,-.1),(.48,12,1.9,.30,.1)],(),.5); z=tt(.12); put(S['done'],near(np.sin(PI2*np.cumsum(m(79)*.5*2**(.8*z/.12))/SR)*np.sin(np.pi*z/.12)**1.5,.4),.74,.10)
    S['think']=buf(8.) if k=='core' else bed(k); X['think']=work(k)
    if k=='core': S.update(core_set())
    for i in range(8): X[f'key{i}']=put_(.28,(0,T(rng.uniform(.75,1.),(-.55,.35,-.2,.6,.1,-.4,.5,-.05)[i]),1.)); S[f'key{i}']=buf(.28)
    lev=dict(hover=-37,tap=-30,send=-29,think=-37,step=-34,done=-27,ask=-28,oops=-30,open=-34,close=-35,keep=-29)
    tl=dict(hover=-40,tap=-32,send=-34,think=-36,step=-36,done=-37,ask=-35,oops=-36,open=-35,close=-36,keep=-34)
    def fit(x,n,db):
        x=lp(hp(x,70),3400,o=2); q=int(.05*SR)
        if n=='think': x=np.concatenate([x,x[:,:int(.15*SR)]],1)
        else: x[:,-q:]*=np.linspace(1,0,q)
        w=np.abs(x).max(0)
        if w.max()<1e-6: return x
        act=x[:,w>w.max()*.05]; return np.tanh(x*10**((db+3)/20)/np.sqrt((act**2).mean())/.5)*.5
    A=[np.zeros((2,4800))]; B=[np.zeros((2,4800))]; mark={}; t=.1
    for n in NAMES:
        x=fit(S[n],n,lev.get(n,-60)); y=fit(X[n],n,tl.get(n,-34)); y=np.pad(y,((0,0),(0,max(0,x.shape[1]-y.shape[1]))))[:,:x.shape[1]]; mark[n]=[round(t,4),round(x.shape[1]/SR,4)]
        for L,z in((A,x),(B,y)): L+=[z,np.zeros((2,4800))]
        t+=x.shape[1]/SR+.1
    y=intro(k); mark['intro']=[round(t,4),9.6]; q=y/np.abs(y).max()*.085; A.append(np.zeros_like(y)); B.append(lp(q,3400,o=2)); return np.concatenate(A,1),np.concatenate(B,1),mark
