# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Advanced, third review. Only some sounds are replaced, spliced into the approved strips; everything else stays sample for sample.
Undertow: every interface sound rebuilt from the water of its 'thinking' sound, plus a new way in. Overload: send, press, typing. Cyberpunk and Black silk: press and typing.
Prism, Rubber pop and Shatter are locked. No startup file is written here."""
import json,sys
from synth import *
from ui_advanced import B,fit,LEV,swell,near
import advanced as A
P='./previews/advanced-themes/'; S_=lambda x:slice(int(round(x[0]*SR)),int(round(sum(x)*SR)))
def water():
    """The same deep chord as 'thinking' (B flat minor), heard through water that opens and closes. Pressure, never a struck note, no slides."""
    CH=((34,.9),(46,.7),(53,.6),(61,.35))
    def body(ns,d,lo,hi,peak=.3,w=.08):
        u=tt(d)/d; o=buf(d); e=np.where(u<peak,np.sin(np.pi/2*np.clip(u/peak,0,1))**1.5,np.cos(np.pi/2*np.clip((u-peak)/(1-peak),0,1))**1.6)
        for n,g in ns: o+=supersaw(m(n),d,5,w)*g
        return lp(o,lambda t:lo+(hi-lo)*np.where(t/d<peak,np.sin(np.pi/2*np.clip(t/d/peak,0,1))**2,np.cos(np.pi/2*np.clip((t/d-peak)/(1-peak),0,1))**2),q=.25)*e
    def wash(d,lo,hi,a,b_,peak=.4):
        u=tt(d)/d; x=bp(noise(d),lambda t:lo+(hi-lo)*np.sin(np.pi*np.clip(t/d,0,1))**1.5,.7).mean(0)*np.sin(np.pi*u**(np.log(.5)/np.log(peak)))**1.5; return near(x,a+(b_-a)*u)
    thud=lambda f=58,d=.30,g=1.:st(sine(f*(1+.25*np.exp(-tt(d)/.02)),d)*np.minimum(tt(d)/.006,1)*np.exp(-tt(d)/.07))*g
    def drop(i,d=.24): # a small pocket of air under the surface, low and round
        r=np.random.default_rng(40+i); f=r.uniform(210,330); t=tt(d); x=sine(f*(1+.10*np.minimum(t/.03,1)),d)*np.minimum(t/.004,1)*np.exp(-t/r.uniform(.016,.026)); return near(x*.8+lp(noise(d),620).mean(0)*np.exp(-t/.018)*np.minimum(t/.003,1)*.7,r.uniform(-.5,.5))
    S=dict(hover=B(.26,(0,wash(.22,200,430,-.3,.3),.7,0),(0,body(((46,1),(53,.5)),.22,150,420,.4),.4,0)),
     tap=B(.42,(0,thud(58),.9,0),(0,wash(.20,260,520,.2,-.2,.2),.55,0)),
     send=B(1.4,(0,thud(52,.35),.6,-.2),(0,body(((34,.8),(46,.8),(53,.7),(61,.5)),1.25,150,1150,.30),.7,0),(.03,wash(1.1,240,900,-.8,.8,.32),.75,0)),
     step=B(.34,(0,body(((53,.9),(61,.6)),.32,170,640,.25),.7,0),(0,drop(9),.35,0)),
     done=B(2.6,(0,thud(58,.4),.5,0),(0,body(((34,.7),(46,.8),(53,.7),(61,.7),(65,.6),(68,.45)),2.5,160,1700,.20,.09),.8,0),(.05,wash(1.8,260,1000,.7,-.7,.25),.55,0)),
     ask=B(1.5,(0,body(((46,.8),(53,.8)),.62,160,820,.3),.65,-.25),(.40,body(((46,.6),(53,.6),(60,.8)),1.05,180,1200,.25),.7,.25)),
     oops=B(1.4,(0,body(((41,1),(46,.6)),.55,140,520,.25),.8,0),(.40,body(((34,1.),(40,.7)),.95,120,380,.2),.9,0),(.40,thud(46,.4),.6,0)),
     open=B(.85,(0,wash(.80,220,760,-.7,.5,.5),.7,0),(0,body(((46,.7),(53,.6),(61,.4)),.82,140,900,.6),.55,0)),
     close=B(.75,(0,wash(.70,220,700,.5,-.7,.25),.7,0),(0,body(((46,.7),(53,.6)),.70,130,760,.15),.55,0),(.42,thud(50,.3),.35,0)),
     keep=B(1.2,(0,thud(58),.7,-.2),(.02,body(((46,.8),(53,.7),(61,.5)),.45,170,900,.2),.5,-.2),(.20,body(((53,.7),(61,.7),(65,.5)),.95,180,1300,.18),.6,.25)))
    # The way in: pressure gathers, one great swell rolls past from left to right, then you are inside and it is calm.
    d=3.6; w=B(d,(0,body(((22,.8),(34,1.),(46,.8),(53,.7)),1.15,90,620,.82),.8,0),(.0,wash(1.25,160,620,-.2,-.9,.85),.7,0),(.86,thud(41,.9),1.1,0),(.55,wash(1.9,240,1500,-.95,.95,.30),1.3,0),
      (.84,body(((34,.9),(46,.8),(53,.7),(61,.7),(65,.6),(68,.5)),2.7,150,1900,.12,.09),1.0,0),(1.5,wash(2.0,200,520,.8,-.3,.4),.5,0))
    for i,t in enumerate((1.02,1.17,1.29,1.47,1.72,2.05)): put(w,drop(20+i),t,.16-.015*i,(-.6,.3,.7,-.2,.5,-.7)[i])
    S['whoosh']=w
    for n in S: S[n]=S[n]+rev(S[n],3.,2400)*(.18 if n in('hover','tap','step') else .5)
    for i in range(8): S[f'key{i}']=B(.28,(0,drop(i),.9,0))
    return S
def overload():
    """A big power switch: the contacts close, the load comes on, pressure lets go. Nothing slides in pitch."""
    r=np.random.default_rng(7)
    def latch(f=84,d=.26,g=1.): t=tt(d); return (st(drive(sine(f*2**(.7*np.exp(-t/.010)),d)*np.exp(-t/.040)*np.minimum(t/.0015,1),2.2))+bp(noise(d),760,.7)*np.exp(-t/.010)*.9)*g
    def load(d=1.1): t=tt(d); x=sum(supersaw(m(n),d,5,.05)*g for n,g in((26,1.),(38,.8),(45,.5),(50,.4))); return lp(drive(x*.6,1.5),lambda t:120+1250*np.exp(-t/.13)+160*np.exp(-t/.5),q=.4)*np.minimum(t/.008,1)*np.exp(-t/.26)*np.clip((d-t)/.1,0,1)
    puff=lambda d,k:lp(bp(noise(d),900,.6),1900)*np.minimum(tt(d)/.02,1)*np.exp(-tt(d)/k)
    S=dict(send=B(1.4,(0,latch(110,.2,.6),.5,-.35),(.085,latch(70,.34),.9,.1),(.087,load(),.85,0),(.13,puff(.9,.16),.35,.3)),tap=B(.42,(0,latch(96,.2,.55),.55,-.12),(.042,latch(70),.9,.1)))
    S['send']+=rev(S['send'],1.8,2400)*.22; S['tap']+=rev(S['tap'],1.2,2000)*.08
    for i in range(8): S[f'key{i}']=B(.28,(0,latch(r.uniform(118,170),.12,1.),.6,r.uniform(-.5,.5)),(.028+.006*r.random(),latch(r.uniform(190,250),.08,.5),.35,r.uniform(-.5,.5)))
    return S
def cyber():
    """Street kit: a spray cap, a sampler pad and a flick of vinyl. Typing is a cheap deck keyboard run through an old sampler."""
    r=np.random.default_rng(11); cr=lambda x,b=6,k=4:crush(x,b,k)
    def pad(d=.20): t=tt(d); return st(cr(drive(sine(92*2**(1.3*np.exp(-t/.011)),d)*np.exp(-t/.045)*np.minimum(t/.001,1),2.4),6,4))
    def spray(d,k): t=tt(d); return bp(noise(d),2300,.7)*np.minimum(t/.006,1)*np.exp(-t/k)
    def flick(d=.075,up=1): # a hand on a record: the needle speeds up and stops
        t=tt(d); u=t/d; sp=np.sin(np.pi*u)**1.2; x=saw(150+(520 if up else 330)*sp,d)*.5+noise(d,False)*.45*sp; return st(cr(bp(x,1100,.6)*np.sin(np.pi*u)**.7,6,3))
    S=dict(tap=B(.42,(0,pad(),.95,0),(0,spray(.03,.008),.55,.1),(.052,flick(.07,1),.60,-.3),(.128,flick(.055,0),.42,.3),(.165,spray(.16,.035),.28,.35)))
    S['tap']+=rev(S['tap'],.8,3000)*.07
    for i in range(8):
        f=r.uniform(150,215); d=.10; t=tt(d); k=st(cr(sine(f,d)*np.exp(-t/.013)+bp(noise(d,False),r.uniform(1150,1700),.5)*np.exp(-t/.006)*1.5,6,4)); up=st(cr(bp(noise(.03,False),r.uniform(1700,2100),.6)*np.exp(-tt(.03)/.004),5,4))
        S[f'key{i}']=B(.28,(0,k,.8,r.uniform(-.5,.5)),(.050+.012*r.random(),up,.35,r.uniform(-.5,.5)))
        if i in(2,6): S[f'key{i}']+=B(.28,(.004,st(lp(cr(square(m((65,72)[i//4]),.035,0,.25),5,5),1900))*np.exp(-tt(.035)/.014),.22,0))
    return S
def silk():
    """Needle and cloth: a soft push through heavy silk and the thread drawn after it."""
    r=np.random.default_rng(5); cl=lambda c,d,q=.5:bp(noise(d),c,q)*np.sin(np.pi*tt(d)/d)**1.6
    def push(f=92,d=.18): t=tt(d); return st(sine(f,d)*np.minimum(t/.005,1)*np.exp(-t/.035))+lp(noise(d),700)*np.exp(-t/.014)*np.minimum(t/.003,1)*.8
    S=dict(tap=B(.42,(0,push(),.9,0),(.035,near(cl(1300,.17).mean(0),np.linspace(-.5,.5,int(.17*SR))),.50,0)))
    S['tap']+=rev(S['tap'],1.6,2400)*.10
    for i in range(8): S[f'key{i}']=B(.28,(0,push(r.uniform(120,165),.10),.6,r.uniform(-.4,.4)),(.012,cl(r.uniform(950,1500),r.uniform(.045,.07)),.55,r.uniform(-.5,.5)))
    return S
NEW=dict(aripple=water,acore=overload,acyber=cyber,asilk=silk)
def job(k):
    seed(sum(map(ord,k))+3); mk=json.load(open(P+'audio/marks.json'))[k]; old=np.load(f'/tmp/au/{k}-ui3.npy').astype(float); y=old.copy(); S=NEW[k](); und=k=='aripple'
    if und: # the old way in was shorter; it is the last sound on the strip
        t0=mk['whoosh'][0]; assert t0==max(v[0] for v in mk.values()); mk['whoosh']=[t0,3.6]; n=int((t0+3.7)*SR); y=np.pad(y[:,:int(t0*SR)],((0,0),(0,n-int(t0*SR))))
    for n,x in S.items():
        q=S_(mk[n]); L_=q.stop-q.start; x=np.pad(x,((0,0),(0,max(0,L_-x.shape[1]))))[:,:L_]; key=n.startswith('key')
        y[:,q]=fit(x,'x',-34 if key else LEV[n]+({'tap':2,'send':1}.get(n,0)),(3800 if k=='acyber' else 2600 if und else 3200) if n!='whoosh' else 3600)
    np.save(f'/tmp/au/{k}-ui4.npy',y.astype('f4')); write(P+f'audio/{k}-ui.mp3',y,128)
    m0=min(old.shape[1],y.shape[1]); keep=[n for n in mk if n not in S]; return k,mk,all(np.array_equal(old[:,S_(mk[n])],y[:,S_(mk[n])]) for n in keep),keep
if __name__=='__main__':
    from multiprocessing import Pool
    with Pool(4) as p: R=p.map(job,sys.argv[1:] or list(NEW))
    o=json.load(open(P+'audio/marks.json')); o.update({k:m_ for k,m_,_,_ in R}); json.dump(o,open(P+'audio/marks.json','w')); [print(k,'kept exactly:',ok,keep) for k,_,ok,keep in R]
    for k,m_,_,_ in R:
        y=np.load(f'/tmp/au/{k}-ui4.npy').astype(float); print(k,end=' ')
        for n in ('hover','tap','send','think','step','done','ask','oops','open','close','keep','key0','key2','key5','whoosh'):
            s=y[:,S_(m_[n])]; f=np.fft.rfftfreq(s.shape[1],1/SR); W=(abs(np.fft.rfft(s))**2).sum(0); print('%s %.0f/%dHz/%.1f%%'%(n,20*np.log10(abs(s).max()+1e-9),(f*W).sum()/W.sum(),100*W[(f>2000)&(f<5000)].sum()/W.sum()),end='  ')
        print()
