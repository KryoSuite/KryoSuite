# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Advanced interface sounds. Every theme is made a different way, so none can be mistaken for another. No mallets, no bells.
Undertow keeps its first sounds; only 'thinking' is new and the pointer sound is softer."""
import json,subprocess
from synth import *
from touch import press,stroke,drops,work,near,loop
import advanced as A
from advanced import rub,chop,slead,violin,steam,reese,choir,strum,tail
NAMES=['hover','tap','send','think','step','done','ask','oops','open','close','keep']+[f'key{i}' for i in range(8)]+['whoosh']
OLD='./previews/advanced-themes-v1/audio/'
DUR=dict(hover=.26,tap=.42,send=1.4,think=8.,step=.34,done=2.6,ask=1.5,oops=1.4,open=.85,close=.75,keep=1.2,whoosh=3.6)
def B(d,*L):
    b=buf(d)
    for t,x,g,p in L: put(b,x,t,g,p)
    return b
def swell(d=9.,per=4.): return .5-.5*np.cos(PI2*tt(d)/per)
def dot(f,d=.05,dec=.012): return sine(f,d)*perc(d,dec,.0015)
def prism():
    """Light: narrow slices of an opening filter."""
    b=60/128; ln=lambda n,d,c=1500:lp(slead(m(n),d,c,.4),2600,o=2)*adsr(d,.003,d*.4,.5,d*.3); sl=lambda c,d=.02:bp(noise(d),c,.25)*np.exp(-tt(d)/.006)
    def bloom(ns,d,c=1700):
        o=buf(d)
        for n in ns: o+=supersaw(m(n),d,5,.07)
        return lp(o,lambda t:260+c*np.exp(-((t-.12)/.22)**2),o=2)*adsr(d,.06,.4,.5,d*.5)/len(ns)**.6
    th=buf(9.); pat=[59,66,63,71,66,63,61,66]
    for i in range(72): x=slead(m(pat[i%8]),.2,260+300*(.5-.5*np.cos(PI2*i/32)),.3)*adsr(.2,.012,.1,.5,.08); put(th,x,i*.125,.22,.5*np.sin(PI2*i/32))
    return dict(hover=B(.26,(0,sl(1900),.6,0)),tap=B(.42,(0,sl(1500,.03),.5,0),(.002,st(dot(247,.12,.03)),.5,0)),send=B(1.4,(0,ln(59,.18),.4,-.4),(.09,ln(66,.22),.4,.1),(.18,ln(71,.5,1900),.4,.5)),
     think=th+rev(th,2.6,4000)*.4,step=B(.34,(0,ln(71,.10,1200),.4,0)),done=B(2.6,(0,bloom((59,66,71,75),2.2),.5,0),(.02,ln(71,.2),.2,-.3),(.13,ln(78,.5,1500),.2,.3)),ask=B(1.5,(0,ln(66,.25),.4,-.2),(.2,ln(73,.6),.4,.2)),
     oops=B(1.4,(0,ln(59,.3,600),.5,0),(.2,ln(56,.7,480),.5,0)),open=B(.85,(0,bloom((59,66,71),.8,1500),.4,0)),close=B(.75,(0,bloom((59,66,71),.7,1500)[:,::-1]*np.exp(-tt(.7)/.4),.4,0)),keep=B(1.2,(0,sl(1500,.03),.4,0),(.03,bloom((71,78),.9,1300),.4,0))),(3.,5200)
def rubber():
    """Elastic: everything stretches, squeaks a little and springs back."""
    R=lambda a,b_,d,w=1.,s=.8: st(rub(a,b_,d,w,s)); v=lambda n,x,d,bd=-4: st(chop(m(n),d,x,bd))
    th=buf(9.)
    for i in range(5): D=1.7; t=tt(D); f=m(40+3.2*np.sin(np.pi*t/D)**2+.25*np.sin(PI2*3.1*t)); x=lp(tri(f,D),480)*np.sin(np.pi*t/D)**1.3; put(th,near(x,(1 if i%2==0 else -1)*np.linspace(-.8,.8,len(x))),i*2.+.1,.8)
    for i in range(9): put(th,near(rub(57,64,.12,.6,.3),(-.6,.5,.2,-.4)[i%4]),.95+i*1.0,.10)
    return dict(hover=B(.26,(0,R(62,66,.07,.5,.2),.4,0)),tap=B(.42,(0,R(69,57,.16),.6,0),(.07,R(54,61,.10,1,.3),.25,0)),send=B(1.4,(0,R(45,69,.30,.8),.5,-.3),(.27,R(76,64,.4),.4,.3)),think=th+rev(th,1.2,3000)*.25,
     step=B(.34,(0,R(60,64,.10,.8,.3),.5,0)),done=B(2.6,(0,strum((64,68,71,76),1.2),.5,0),(.0,v(64,'a',.16),.35,-.3),(.14,v(71,'o',.30),.35,.3),(.46,R(83,76,.5,1.1),.25,0)),ask=B(1.5,(0,v(64,'e',.18),.4,-.2),(.20,v(69,'i',.40,-6),.4,.2)),
     oops=B(1.4,(0,R(57,45,.5,.5,1.2),.6,0)),open=B(.85,(0,R(50,64,.36,.9,.4),.5,0)),close=B(.75,(0,R(64,50,.32,.9,.4),.5,0)),keep=B(1.2,(0,R(69,57,.12),.5,0),(.12,strum((64,71,76),.9),.4,0))),(1.0,5000)
def shatter():
    """Digital: slices of one chord, cut, reversed and snapped to a grid."""
    def s(ns,d,c=1800,rv=0,bits=0):
        o=buf(d)
        for n in ns: o+=supersaw(m(n),d,3,.1)
        o=lp(o/1.7,c,o=2); o=o[:,::-1].copy() if rv else o; o=crush(o,bits,6) if bits else o; return o*np.clip(tt(d)/.0015,0,1)*np.clip((d-tt(d))/.003,0,1)
    gr=lambda d=.012,f=1400: st(crush(square(f,d,0,.4),3,6))*np.exp(-tt(d)/.005); c=(54,61,66); th=buf(9.); r=np.random.default_rng(3)
    for i in range(72):
        if r.random()<.55: put(th,s((42+(0,7,12,15)[r.integers(4)],54),.035+.03*r.random(),500+500*r.random(),i%5==0),i*.125,.30,r.uniform(-.85,.85))
        if r.random()<.28: put(th,gr(.008,700+500*r.random()),i*.125+.0625,.10,r.uniform(-.9,.9))
    th+=pad([m(42),m(49)],9.,.01,.01,300,.05)*.25
    return dict(hover=B(.26,(0,gr(),.4,0)),tap=B(.42,*[(i*.034,s(c,.024,1700-420*i,0,6),.5-.13*i,.5*(-1)**i) for i in range(3)]),send=B(1.4,*[(.55*(1-.84**i),s([n+(i//3)*5 for n in c],max(.014,.07*.84**i),900+170*i,i%3==2),.4,.7*(-1)**i) for i in range(10)],(.50,s((61,66,73),.35,1900)*np.exp(-tt(.35)/.12),.4,0)),
     think=th+rev(th,1.4,3000)*.3,step=B(.34,(0,s((66,73),.03,1500),.4,-.3),(.05,s((66,73),.03,1800),.4,.3)),done=B(2.6,*[(i*.045,s((54+(0,7,12,16)[i%4],),.04,1200+200*i,i%2),.35,.7*(-1)**i) for i in range(7)],(.33,s((54,61,66,70,73),1.6,1900)*np.exp(-tt(1.6)/.5),.5,0)),
     ask=B(1.5,(0,s((61,66),.08),.4,-.3),(.09,s((61,66),.08),.4,.3),(.22,s((66,73),.4,1700)*np.exp(-tt(.4)/.15),.4,0)),oops=B(1.4,*[(i*.055,s((49-i,56-i),.05,800-90*i,0,5),.5,.4*(-1)**i) for i in range(6)]),open=B(.85,*[(i*.04,s(c,.03,500+260*i,1),.18+.05*i,.6-.2*i) for i in range(7)]),close=B(.75,*[(i*.04,s(c,.03,2000-260*i),.45-.05*i,-.6+.2*i) for i in range(7)]),
     keep=B(1.2,(0,s(c,.03),.4,0),(.06,s((66,73,78),.6,1500)*np.exp(-tt(.6)/.2),.4,0))),(1.4,3800)
def overload():
    """Machinery: relays, pressure, a servo, a low voice."""
    rl=lambda f=88,g=1.:(st(drive(sine(f*2**(.8*np.exp(-tt(.2)/.012)),.2)*perc(.2,.035,.0015),2.))+bp(noise(.2),880,.6)*np.exp(-tt(.2)/.008)*.9)*g
    def servo(a,b_,d): f=curve(d,[(0,a),(d*.75,b_),(d,b_*.97)]); x=saw(f,d)*.6+.5*sine(f*2.01,d); return st(lp(x,900,q=.4)*np.minimum(tt(d)/.03,1)*np.clip((d-tt(d))/.04,0,1))
    hs=lambda d,dec:lp(steam(d,dec),2400); th=buf(9.); x=lp(supersaw(m(26),9.,5,.05)+.5*supersaw(m(38),9.,3,.04),lambda t:110+190*(.5-.5*np.cos(PI2*t/4.)),q=.4)*(.4+.6*swell()); th+=x*.55
    th+=bp(noise(9.),lambda t:240+160*(.5-.5*np.cos(PI2*t/4.)),.6)*(.2+.8*swell())*.35
    for t,p in((1.9,.6),(3.95,-.6),(5.9,.6),(7.95,-.6)): put(th,rl(74,.5),t,.30,p)
    return dict(hover=B(.26,(0,st(dot(330,.05,.008)),.4,0),(.0,bp(noise(.02),900,.4)*np.exp(-tt(.02)/.005),.4,0)),tap=B(.42,(0,rl(),.6,0),(.055,rl(120,.4),.4,.2)),send=B(1.4,(0,servo(110,294,.42),.4,-.2),(.40,rl(73),.6,.2),(.42,hs(.5,.10),.25,.2)),think=th+rev(th,2.2,2200)*.3,
     step=B(.34,(0,rl(147,.8),.5,0)),done=B(2.6,(0,rl(73),.6,0),(.03,hs(.7,.16),.25,0),(.06,choir([m(n) for n in(38,50,57,62)],2.2,[(0,'u'),(.3,'o'),(2.2,'u')],.12,1.4),.5,0)),ask=B(1.5,(0,servo(147,147,.16),.4,-.2),(.24,servo(147,220,.40),.4,.2)),oops=B(1.4,(0,servo(82,78,.22),.6,0),(.30,servo(78,62,.45),.6,0)),
     open=B(.85,(0,rl(100,.6),.4,-.3),(.05,hs(.7,.15),.4,0)),close=B(.75,(0,hs(.4,.07),.35,0),(.22,rl(73),.5,0)),keep=B(1.2,(0,rl(),.5,-.3),(.11,rl(110),.5,.3),(.14,choir([m(50),m(57)],.9,[(0,'o'),(.9,'u')],.05,.6),.3,0))),(1.8,2800)
def silk():
    """Bow and cloth: long hair on low strings, never a struck note."""
    vl=lambda L_,d:st(lp(violin(L_,d),2200)); bow=lambda d=.03,c=1300:bp(noise(d),c,.35)*np.sin(np.pi*tt(d)/d)**1.4
    lowb=lambda n,d,a=.12:lp(strings(m(n),d,a,d*.5,900,vib=.002),1100); th=buf(9.)
    for n,g in((38,.9),(45,.6),(50,.4)): th+=strings(m(n),9.,.01,.01,620,vib=.0015)*g*.7
    th*=(.35+.65*swell(9.,8.)); 
    return dict(hover=B(.26,(0,bow(.05),.5,0)),tap=B(.42,(0,bow(.02,900),.5,0),(.003,st(sine(98,.2)*perc(.2,.04,.004)),.6,0)),send=B(1.4,(0,vl([(0,.22,62,.6),(.2,.7,69,.8)],1.1),.5,0)),think=th+rev(th,2.8,2600)*.4,step=B(.34,(0,bow(.09,1000),.6,0)),
     done=B(2.6,(0,lowb(50,2.4),.5,-.2),(.05,lowb(57,2.3,.2),.45,.3),(.15,vl([(0,1.8,66,.7)],2.2),.4,0)),ask=B(1.5,(0,vl([(0,.4,62,.6),(.38,.8,64,.7)],1.4),.5,0)),oops=B(1.4,(0,lowb(45,.5,.05),.5,0),(.32,lowb(44,.9,.06),.5,0)),open=B(.85,(0,lowb(57,.8,.2),.35,0)),close=B(.75,(0,lowb(50,.6,.05),.35,0)),keep=B(1.2,(0,bow(.02,900),.4,0),(.02,lowb(57,1.,.05),.4,-.2),(.10,lowb(62,1.,.08),.35,.3))),(2.6,3200)
def cyber():
    """Street machine: crushed blips, cut-up voices, a leaking neon sign."""
    bl=lambda n,d=.05,w=.25,bits=5:st(lp(crush(square(m(n),d,0,w)*adsr(d,.001,.03,.5,.006),bits,5),2600)); v=lambda n,x,d,bd=4:st(crush(chop(m(n),d,x,bd),6,4)); b=60/104; th=buf(9.)
    th+=bp(noise(9.),1900,1.)*.07; dn=np.zeros(9*SR); dn[rng.integers(0,dn.size,260)]=rng.uniform(.2,1,260); th+=st(bp(np.convolve(dn,np.exp(-np.arange(220)/45.))[:dn.size],1700,.6))*.22  # rain
    for i in range(18): put(th,lp(A.kick_deep(),110),i*.5,.42)  # the club next door
    for t,n in((0,29),(2,25),(4,32),(6,27),(8,29)): put(th,lp(reese(m(n+12),2.,260),220)*adsr(2.,.06,1,.9,.1),t,.35)
    hum=lp(st(saw(100,9.)),500)*(.5+.5*(np.interp(tt(9.),np.arange(0,9.1,.11),np.random.default_rng(5).uniform(0,1,len(np.arange(0,9.1,.11))))>.18)); th+=hum*.045
    return dict(hover=B(.26,(0,bl(77,.018),.35,0),(.022,bl(84,.014),.25,0)),tap=B(.42,(0,crush(bp(noise(.03),1100,.6)*np.exp(-tt(.03)/.008),4,6),.6,0),(.002,st(dot(110,.1,.025)),.6,0),(.045,bl(65,.03),.25,0)),send=B(1.4,*[(i*.045,bl(n,.04,.25),.3,.6*(-1)**i) for i,n in enumerate((53,60,65,68,72,77))],(.27,v(65,'a',.25,-7),.4,0)),
     think=th+rev(th,1.6,2600)*.25,step=B(.34,(0,bl(72,.03),.35,-.3),(.045,bl(77,.03),.35,.3)),done=B(2.6,(0,v(53,'a',.10),.4,-.4),(.11,v(60,'e',.10),.4,.4),(.22,v(65,'a',.5,-3),.45,0),(.22,A.pad([m(n) for n in(53,60,63,67)],1.8,.02,1.3,1500,.13,7),.5,0)),ask=B(1.5,(0,bl(72,.07),.4,-.3),(.12,bl(72,.07),.4,.3),(.28,v(65,'i',.35,-5),.4,0)),
     oops=B(1.4,*[(i*.06,bl(60-2*i,.055,.5,4),.4,0) for i in range(5)],(.30,v(41,'o',.35,3),.4,0)),open=B(.85,*[(i*.035,bl((53,60,65,72)[i%4],.03),.15+.03*i,.6-.2*i) for i in range(6)]),close=B(.75,*[(i*.035,bl((72,65,60,53)[i%4],.03),.32-.03*i,-.6+.2*i) for i in range(6)]),keep=B(1.2,(0,bl(65,.05),.35,0),(.07,bl(77,.08),.35,0),(.10,v(65,'o',.30),.3,0))),(1.2,3600)
def undertow_bed():
    """Deep water: slow pressure from side to side and light far above. No tune, nothing struck."""
    b=buf(9.)
    for i,(n,g) in enumerate(((34,.9),(46,.7),(53,.6),(61,.35))): x=supersaw(m(n),9.,5,.06); b+=lp(x,lambda t,i=i:170+260*(.5-.5*np.cos(PI2*(t/4.+i*.25))),q=.25)*g*.34
    x=bp(noise(9.),lambda t:260+240*(.5-.5*np.cos(PI2*t/4.)),.7); az=np.sin(PI2*tt(9.)/4.); b+=near(x.mean(0)*(.35+.65*swell()),az*.85)*.95
    y=supersaw(m(68),9.,5,.08)+supersaw(m(72),9.,5,.08)*.8; b+=lp(y,900,o=2)*(swell(9.,8.)**2)*.035; return b+rev(b,3.,2600)*.5
MAKE=dict(aglass=prism,abubble=rubber,acube=shatter,acore=overload,asilk=silk,acyber=cyber)
LEV=dict(hover=-37,tap=-30,send=-28,think=-35,step=-34,done=-26,ask=-27,oops=-29,open=-33,close=-34,keep=-28,whoosh=-30)
TL=dict(hover=-60,tap=-35,send=-37,think=-36,step=-60,done=-60,ask=-60,oops=-60,open=-37,close=-38,keep=-38)
def fit(x,n,db,top):
    x=lp(hp(x,60),top,o=2); q=int(.05*SR)
    if n=='think': x=np.concatenate([x,x[:,:int(.15*SR)]],1)
    else: x[:,-q:]*=np.linspace(1,0,q)
    w=np.abs(x).max(0)
    if w.max()<1e-6: return x*0
    act=x[:,w>w.max()*.05]; return np.tanh(x*10**((db+3)/20)/np.sqrt((act**2).mean())/.6)*.6
def make(k,startup=None):
    """Returns notes strip, touch strip and marks. startup is the finished movie track; its own exit is offered as the 'whoosh'."""
    seed(sum(map(ord,k))); und=k=='aripple'
    if und:
        raw=np.frombuffer(subprocess.run(['ffmpeg','-loglevel','error','-i',OLD+k+'-ui.mp3','-f','f32le','-ac','2','-ar',str(SR),'-'],capture_output=True).stdout,'<f4').reshape(-1,2).T.astype(float); om=json.load(open(OLD+'marks.json'))[k]
        S={n:raw[:,int(om[n][0]*SR):int(sum(om[n])*SR)].copy() for n in NAMES if n in om and n!='think'}; S['hover']=lp(S['hover'],2200)*.45; S['think']=loop(undertow_bed())
    else:
        S,room=MAKE[k](); S['think']=loop(S['think'])
        for n in S:
            if n!='think': S[n]=S[n]+rev(S[n],*room)*(.10 if n in('hover','tap','step') else .28)
        S['whoosh']=startup[:,int(5.02*SR):int(8.6*SR)].copy(); S['whoosh'][:,:480]*=np.linspace(0,1,480)
    T=lambda g=1.,p=0.:near(press(k,g,.6),p)
    def Sk(d,g,p): x=stroke(k,d,g); return near(x,np.linspace(-p,p,len(x)))
    X=dict(tap=B(.42,(0,T(1.,.15),.8,0)),send=B(1.4,(.05,Sk(1.,.9,.9),1.,0)),think=work(k),open=B(.85,(0,Sk(.62,1.,.7),1.,0)),close=B(.75,(0,Sk(.45,.9,-.7),1.,0)),keep=B(1.2,(0,T(1.,-.3),.5,0),(.12,T(.8,.3),.5,0)))
    for i in range(8): X[f'key{i}']=B(.28,(0,T(rng.uniform(.75,1.),(-.55,.35,-.2,.6,.1,-.4,.5,-.05)[i]),1.,0))
    a=[np.zeros((2,4800))]; b=[np.zeros((2,4800))]; mark={}; t=.1
    for n in NAMES:
        d=.28 if n.startswith('key') else S[n].shape[1]/SR; s0=S.get(n,buf(d))
        x=s0 if (und and n not in('think',)) else fit(s0,n,LEV.get(n,-60),4200 if n!='whoosh' else 9000)
        y=fit(X.get(n,buf(d)),n,TL.get(n,-34),3400); L_=x.shape[1]; y=np.pad(y,((0,0),(0,max(0,L_-y.shape[1]))))[:,:L_]; mark[n]=[round(t,4),round(L_/SR,4)]
        a+=[x,np.zeros((2,4800))]; b+=[y,np.zeros((2,4800))]; t+=L_/SR+.1
    from touch import intro
    y=lp(intro(k),3400,o=2); y=y/np.abs(y).max()*(0 if und else .10); y[:,int(2.8*SR):]*=0; mark['intro']=[round(t,4),9.6]; a.append(y*0); b.append(y); return np.concatenate(a,1),np.concatenate(b,1),mark
