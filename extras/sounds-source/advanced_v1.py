# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Advanced startups. Seven short pieces, each with a build, a landing at 2.88-3.0 s, and a tail into the workspace at 6.0 s."""
from synth import *
L=9.6; X=2.9
def fin(d,w,ch,wh=.5,edge=.5,**k):
    place(whoosh(ch,d=2.3,**k),5.0,wh*.8,1.6); return d,w
def parts(b,bars,start,k=(),s=(),h=(),kg=.8,sg=.5,hg=.16,sfn=None):
    d=buf(L); kt=[]
    for q in k: t=start+q*b; kt.append(t); put(d,kick(),t,kg)
    for q in s: put(d,(sfn or snare)(),start+q*b,sg)
    for i,q in enumerate(h): put(d,hat(dec=.05 if i%4==2 else .018),start+q*b,hg*(1 if i%2 else .65),.25*(-1)**i)
    return d,kt
def glass_():
    # Anthemic electro, 125 bpm, C-sharp minor: cut-glass stabs under a wide chorus of saws.
    seed(21); d,w=buf(L),buf(L); b=60/125
    for i in range(24): 
        n=[61,68,73,76,80,76][i%6]; x=glass(m(n+12*(i>11)),.7,.16,1.1); g=.05+.014*i; put(d,x,.02+i*b/2*.5,g,.7*(-1)**i); put(w,x,.02+i*b*.25,g*.6)
    x=pad([m(n) for n in(37,49,56,61,64,68)],X,.6,.05,1000,.1); x=lp(x,lambda t:300*(5200/300)**((t/X)**1.6),q=.35); put(d,x,0,.62); put(w,riser(1.4,600,5200),X-1.4,.20)
    dr,kt=parts(b,2,X,(0,1,2,3,4,5),(1,3,5),np.arange(.5,6,.5),sfn=clap,sg=.42); du=duck(L,kt,.72,.26)
    for bt,ch,ln in((0,(37,49,56,61,64,68,76),1.5),(1.5,(45,52,57,61,64,69,76),1.5),(3,(40,52,59,64,68,71,80),1.5),(4.5,(47,54,59,63,66,71,83),2.4)):
        D=ln*b; o=buf(D)
        for n in ch: o+=supersaw(m(n),D,7,.16)*(.8 if n>50 else 1.2)
        o=lp(o/2.4,lambda t:1300+4200*np.exp(-t/.16),o=2)*adsr(D,.004,.3,.75,.05); put(d,o*du[None,int((X+bt*b)*SR):int((X+bt*b)*SR)+o.shape[1]],X+bt*b,.36); put(w,o,X+bt*b,.12)
        put(d,drive(sine(m(ch[0]),D)*adsr(D,.01,.2,.9,.05),1.8),X+bt*b,.34); put(d,glass(m(ch[-1]+12),1.6,.5,1.),X+bt*b,.16)
    d+=dr; put(d,boom(1.8,34.6),X,.4); put(w,clap(),X,.4); d,w=fin(d,w,[m(n) for n in(61,68,75,80)],style='glass'); return d+rev(w,2.4,6500)*.5
def bubble():
    # Bubble-metal, 129 bpm, A major pentatonic, 3+3+2 plucks that skip like island strings, pitched pops and a rubber bass.
    seed(22); d,w=buf(L),buf(L); b=60/129; q=b/4
    pat=[0,3,6,8,11,14]
    for bar in range(2):
        for j,p in enumerate(pat):
            t=X-(2-bar)*4*b+p*q
            if t<0: continue
            n=[69,76,73,81,78,76][j]+(12 if bar else 0)*(j%2); x=mix(pluck(m(n),.6,.7,.988),.6*glass(m(n+12),.4,.07,1.6)); put(d,x,t,.17+.05*bar,.6*(-1)**j); put(w,x,t,.1)
    x=chop(m(69),.9,'o',7)*np.linspace(0,1,int(.9*SR)); put(w,x[::-1]*0+x,X-.95,.26); put(d,riser(.8,900,6000),X-.8,.10)
    dr,kt=parts(b,2,X,(0,.75,2,3.5,4,4.75),(1,3,5),np.arange(0,6,.25),sg=.42,hg=.12,sfn=clap)
    for bt,n in((0,33),(.75,33),(1.5,45),(2,38),(2.75,38),(3.5,50),(4,40),(4.75,40),(5.5,52)):
        D=.62*b; t=tt(D); x=drive(np.sin(PI2*ph(m(n)*2**(.8*np.exp(-t/.03)),D)+2.4*np.exp(-t/.07)*np.sin(PI2*ph(m(n)*3,D)))*adsr(D,.003,.12,.6,.03),2.2); put(d,x,X+bt*b,.42)
    for j,(p,n) in enumerate([(0,81),(3,85),(6,88),(8,93),(11,90),(14,88),(16,86),(19,90),(22,93),(24,97)]):
        t=X+p*q; x=supersaw(m(n-12),.2,5,.2)*adsr(.2,.002,.06,.4,.03); put(d,lp(x,6500),t,.24); y=pluck(m(n),.6,.8,.988); put(d,y,t,.24,.5*(-1)**j); put(w,y,t,.14); 
        if j in(1,4,7): put(d,chop(m(n-12),.17,'aei'[j%3],5),t+q,.24,-.4); put(w,chop(m(n-12),.17,'a',5),t+q,.14)
    d+=dr; d,w=fin(d,w,[m(n) for n in(69,73,76,83)],style='pop',hi=2380); return d+rev(w,1.2,7000,.008)*.45
def cube():
    # Glitch-step, 140 bpm half-time, F-sharp minor: the wooden steps get sliced, stuttered and answered by a talking bass.
    seed(23); d,w=buf(L),buf(L); b=60/140
    ns=[54,61,57,66,64,69,73,78]
    for i,n in enumerate(ns): 
        t=.06+i*b*.75; x=marimba(m(n),.8,1.3); put(d,x,t,.40,.6*(-1)**i); put(w,x,t,.2)
        if i>3:
            for r in range(1,1+(i-2)): put(d,crush(marimba(m(n),.09,1.3),7,5),t+r*b/8,.26*(1-r*.1),.6*(-1)**(i+r))
    x=np.concatenate([marimba(m(78+(k//4)),b/8 if k<8 else b/16,1.2) for k in range(16)]); put(d,x,X-x.size/SR,.34); put(w,strings(m(42),1.6,1.3,.05),X-1.6,.7)
    dr,kt=parts(b,2,X,(0,.75,2.5,4,4.75),(2,6),(0,.5,1,1.25,1.5,3,3.25,3.5,4.5,5,5.33,5.66,6.5),sg=.72); 
    G=[(0,30,.9,[(0,'u'),(.2,'a'),(.4,'i')],7),(1,30,.45,[(0,'o'),(.2,'e')],9.3),(1.5,33,.45,[(0,'i'),(.2,'a')],14),(2.5,28,.7,[(0,'a'),(.3,'u')],4.7),(3.33,30,.6,[(0,'e'),(.25,'o')],14),(4,30,.9,[(0,'u'),(.2,'e'),(.4,'a')],9.3),(5,37,.4,[(0,'a'),(.15,'i')],18.6),(5.5,35,.4,[(0,'o'),(.15,'a')],14),(6,30,.8,[(0,'a'),(.35,'u')],7)]
    for bt,n,ln,p,r in G: put(d,lp(growl(m(n+12),ln*b,p,r),5200,o=2)*adsr(ln*b,.004,.1,1,.02),X+bt*b,.44)
    for bt,n in((0,66),(.75,73),(3,69),(3.75,78),(5.5,76),(6,73)): x=marimba(m(n),1.,1.2); put(d,x,X+bt*b,.34,.5); put(w,x,X+bt*b,.25,-.5)
    d+=dr; put(d,boom(1.6,46),X,.35); d,w=fin(d,w,[m(n) for n in(66,73,76,81)],style='slide'); return d+rev(w,1.6,5200)*.45
def core():
    # Industrial electro, 118 bpm, D phrygian: machinery with a pulse, heavy but controlled, metal kept at a distance.
    seed(24); d,w=buf(L),buf(L); b=60/118
    for i in range(6): put(d,kick(.4,43,.1),X-(6-i)*b,.30+.07*i); x=bp(noise(.4,False),[410,620,530,790][i%4],.05)*np.exp(-tt(.4)/.11); put(w,x,X-(6-i)*b+b/2,1.5,.7*(-1)**i)
    o=supersaw(m(26),X,5,.12)+supersaw(m(38),X,5,.12)*.7; o=lp(drive(o*.6,2),lambda t:90*(3600/90)**((t/X)**2.1),q=.6)*(tt(X)/X)**.8; put(d,o,0,.44)
    dr,kt=parts(b,2,X,(0,1,2,3,4,5),(1,3,5),np.arange(.25,6,.5),sg=.55,hg=.15); du=duck(L,kt,.6,.2)
    seq=[26,26,38,26,27,26,38,36, 26,26,38,26,31,29,27,38, 26,26,38,26,27,26,38,41]
    for i,n in enumerate(seq):
        D=b/4*.9; x=lp(drive(st(saw(m(n+12),D)+square(m(n)*1.004,D,.2)),2.8),700+2600*(.5+.5*np.sin(i*.9)),q=.7)*adsr(D,.002,.08,.6,.015); put(d,x,X+i*b/4,.34)
    for bt,n in((1.5,280),(3.5,350),(5.5,235)): x=sum(np.sin(PI2*n*r*tt(.7)+r)*np.exp(-tt(.7)/(.22/r)) for r in(1,1.59,2.31,2.92)); x=lp(x,3200); put(d,x,X+bt*b,.12,.5); put(w,x,X+bt*b,.30,-.5)
    for n,p in((50,0),(57,-.5),(62,.5),(63,0)): x=strings(m(n),3.1,.5,1.6,1900); put(w,x,X,.75,p)
    d+=dr; put(d,boom(2.6,36.7),X,.6); d,w=fin(d,w,[m(n) for n in(62,69,70,74)],style='power',lo=280,hi=1330); return drive(d*.8,1.15)+rev(w,2.8,3400,.03)*.5
def ripple():
    # Liquid drum and bass, 172 felt as 86, B-flat minor 9: fast water under slow light.
    seed(25); d,w=buf(L),buf(L); b=60/172
    x=pad([m(n) for n in(46,53,58,61,65,72)],X+3.6,1.2,1.8,2400,.09); x=lp(x,lambda t:500+2600*min(1,t/X)**1.5,o=2); put(d,x,0,.72); put(w,x,0,.35)
    k=buf(L)
    for i,n in enumerate((77,80,84,82,89,87,92,84)): put(k,kalimba(m(n),1.1),.12+i*b,.30,.6*(-1)**i)
    k=delay(k,b*1.5,.4,4); d+=k; w+=k*.4; put(w,riser(1.4,500,6000),X-1.4,.22)
    ks=[0,2.5,4,6.5,8]; ss=[1,3,5,7,3.75,7.75]; dr,kt=parts(b,2,X,ks,[],np.arange(0,8.6,.5),hg=.17,kg=.72)
    for q in ss: put(dr,snare(.22,205),X+q*b,.55 if q%1==0 else .17)
    for q in(1.75,2.25,5.75,6.25): put(dr,snare(.12,230,.6),X+q*b,.15,.3)
    d+=dr; put(w,dr,0,.05)
    for bt,n,ln in((0,34,2.4),(2.5,41,1.4),(4,30,2.4),(6.5,37,1.9)):
        D=ln*b; o=st(saw(m(n),D)*.5)+st(saw(m(n)*1.009,D,.3)*.5); o=lp(drive(phaser(o,1.1,.9,4),1.8),900,q=.3)*adsr(D,.01,.2,.85,.05); put(d,o,X+bt*b,.36); put(d,sine(m(n),D)*adsr(D,.01,.2,.9,.05),X+bt*b,.36)
    for bt,n in((0,89),(1.5,87),(3,84),(4.5,80),(6,82),(7.5,77)): x=chop(m(n-12),.4,'o',-3); put(d,x,X+bt*b,.13,-.3); put(w,x,X+bt*b,.26); y=kalimba(m(n),1.2); put(d,y,X+bt*b,.26,.4)
    d,w=fin(d,w,[m(n) for n in(65,70,77,80)],style='wave',hi=2310); return d+rev(w,2.3,6400,.015)*.5
def silk():
    # Progressive, 128 bpm, G-sharp minor: patience. One arpeggio slowly opens while strings gather behind it, then the floor arrives.
    seed(26); d,w=buf(L),buf(L); b=60/128; q=b/4; a=buf(L)
    seqs=[(56,63,68,71,75,71,68,63),(52,59,64,68,71,68,64,59),(47,59,63,66,71,66,63,59),(54,61,66,70,73,70,66,61)]
    N=int((5.6)/q)
    for i in range(N):
        n=seqs[(i//8)%4][i%8]+(12 if i%3==0 else 0); x=st(square(m(n),.24,.1,.32)+.7*saw(m(n)*1.004,.24),.45*(-1)**i)*adsr(.24,.003,.09,.35,.08); put(a,x,i*q+.02,.30*(.45+.55*min(1,i*q/X))*(1 if i*q<4.9 else .6))
    a=lp(a,lambda t:260*(5000/260)**(min(1,t/X)**1.5) if t<X else 5000*np.exp(-(t-X)/3.2),q=.45); a=delay(a,b*.75,.36,4,5000)
    kt=[X+i*b for i in range(6)]; du=duck(L,kt,.55,.24); d+=a*du; w+=a*.35
    for n,p,g in((32,0,1.),(44,-.3,.9),(51,.3,.9),(56,-.6,.8),(63,.6,.8),(71,-.4,.6),(75,.4,.5)): x=strings(m(n),X+3.,2.6,2.,2500); put(d,x*du[None,:x.shape[1]],.1,.55*g,p*.4); put(w,x,.1,.6*g)
    dr,_=parts(b,2,X,(0,1,2,3,4,5),(1,3,5),np.arange(.5,6,1),sfn=clap,sg=.34,hg=.2); d+=dr; put(w,riser(1.8,350,4200),X-1.8,.22)
    for i,n in enumerate((32,32,32,28,28,35,35)): 
        D=b*.42; x=lp(drive(st(saw(m(n+12),D)*.6+sine(m(n),D)),1.8),1100,q=.4)*adsr(D,.004,.12,.7,.03); put(d,x,X+i*b*.75+b*.5*0+.0,.40)
    put(d,boom(2.4,51.9/1.5),X,.35); d,w=fin(d,w,[m(n) for n in(63,68,75,78)],style='cloth'); return d+rev(w,3.2,5200,.03)*.55
def cyber():
    # Chrome and heartbreak, 104 bpm, F minor: arcade-machine techno, sliced voices and a snarling lead over a chord that hurts a little.
    seed(27); d,w=buf(L),buf(L); b=60/104; q=b/4
    x=pad([m(n) for n in(41,53,56,60,65,67)],X,1.4,.03,1500,.12); put(d,x,0,.62); put(w,x,0,.7)
    for t,n in((.25,72),(.95,75),(1.5,79)): y=glass(m(n),2,.6,.8); put(d,y,t,.15); put(w,y,t,.34)
    for i in range(20):
        t=X-20*q*.5+i*q*.5; f=m([65,65,77,72,68,65,80,77][i%8]); put(d,crush(square(f,q*.32,0,[.5,.25,.125][i%3])*adsr(q*.32,.002,.04,.5,.01),5,4+i%4),t,.05+.008*i,.8*(-1)**i)
    for r in range(8): put(d,chop(m(65+r//2),q*.22,'aeio'[r%4]),X-(8-r)*q*.25,.22,.5*(-1)**r)
    ks=(0,.75,1.5,2,3.25,4,4.75); dr,kt=parts(b,2,X,ks,(1,3,5),np.arange(0,5.5,.25),sg=.62,hg=.13); du=duck(L,kt,.6,.2)
    lead=[(0,65,2),(2,77,1),(3,65,1),(4,68,2),(6,72,1),(7,65,1),(8,63,2),(10,75,1),(11,63,1),(12,72,1),(13,70,1),(14,68,2),(16,65,3),(19,77,1),(20,80,2)]
    for i,(p,n,ln) in enumerate(lead):
        D=ln*q*.86; x=square(m(n-12),D,0,.3)+.8*saw(m(n-12)*2**(1.4*np.exp(-tt(D)/.02)/12),D)+.5*saw(m(n)*1.006,D); x=drive(x*.7,2.6); x=vowel(x,[(0,'a' if i%2 else 'e'),(D,'i' if i%3 else 'o')],w=.3)*adsr(D,.002,.1,.75,.012)
        if i%4==3: x=crush(x,5,6)
        X2=np.vstack([x,np.roll(x,int(.009*SR))]); put(d,X2,X+p*q,.40); put(w,X2,X+p*q,.07)
    for p,n,ln in((0,29,3),(3,29,3),(6,41,2),(8,32,3),(11,32,3),(14,36,2),(16,25,3),(19,27,3)):
        D=ln*q*.9; x=lp(drive(st(saw(m(n+12),D)+.6*square(m(n)*1.005,D)),3),1500,q=.5,o=2)*adsr(D,.003,.15,.8,.02); put(d,x*du[None,int((X+p*q)*SR):int((X+p*q)*SR)+x.shape[1]],X+p*q,.34); put(d,sine(m(n),D)*adsr(D,.005,.2,.9,.03),X+p*q,.30)
    for p,n,v in((2.5,77,'a'),(3.5,80,'e'),(6.5,84,'a'),(9.5,82,'i'),(10.5,79,'e'),(13.5,77,'o'),(17.5,84,'a'),(18.5,87,'e')): y=chop(m(n-12),q*.9,v,4*(-1)**int(p)); put(d,y,X+p*q,.32,.55*(-1)**int(p)); put(w,y,X+p*q,.2)
    for n,p in((53,-.4),(60,.4),(63,-.7),(68,.7),(72,0)): x=supersaw(m(n),3.,7,.15); x=lp(x,lambda t:1800+800*np.sin(t*2),o=2)*adsr(3.,.02,1,.7,1.)*duck(3.,[k-X for k in kt],.65,.24); put(d,x,X,.10); put(w,x,X,.18)
    t=tt(.5); put(d,sine(1800*np.exp(-t/.12)+45,.5)*np.exp(-t/.16),X,.18); d+=dr; put(d,boom(1.6,43.6),X,.4)
    for r in range(6): put(d,crush(chop(m(65),.05,'a'),4,8),5.02+r*.055,.14*(1-r*.13),.8*(-1)**r)
    d,w=fin(d,w,[m(n) for n in(65,72,75,79)],style='power',edge=1.,hi=2029); return drive(d*.8,1.2)+rev(w,2.,5600,.02)*.5
ALL=dict(aglass=glass_,abubble=bubble,acube=cube,acore=core,aripple=ripple,asilk=silk,acyber=cyber)
