# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Close, quiet touch sounds: fingertips, brushes, drops, cloth. Dark, narrow, near the ear and moving between ears.
Research used: Barratt, Spence and Davis 2017 (lower pitch, handled objects, few triggers at once, no music over them)
and Koumura and others 2021 (dark, compact sound and left-right movement; the feeling follows about two seconds later)."""
from synth import *
# body tones in Hz, ring time, brush centre, bristle rate, wetness, press-release gap
MAT={'glass':((310,905),.050,1250,34,0,.0),'bubble':((230,520),.030,820,22,.35,.0),'cube':((265,690,1120),.034,1000,46,0,.0),'core':((150,410),.060,640,26,0,.0),'ripple':((290,640),.040,900,18,1.,.0),'silk':((190,470),.030,1100,60,0,.0),
 'aglass':((260,840,1310),.030,1150,48,0,.052),'abubble':((205,560),.028,860,30,.5,.060),'acube':((235,610,990),.026,950,58,0,.046),'acore':((120,330,760),.042,620,36,0,.064),'aripple':((250,590),.036,820,26,.9,.055),'asilk':((170,430),.028,1050,74,0,.050),'acyber':((210,560,1180),.024,900,66,0,.042)}
def press(k,v=1.,soft=1.):
    """One fingertip meeting the material."""
    bod,ring,_,_,wet,gap=MAT[k]; d=.26; t=tt(d); det=1+rng.uniform(-.035,.035)
    x=np.sin(PI2*(105*det)*t+1.8*np.exp(-t/.012))*np.exp(-t/.026)*.75
    for i,f in enumerate(bod): x+=np.sin(PI2*f*det*t+rng.random()*6)*np.exp(-t/(ring/(1+.55*i)))*(.42/(1+i))
    x+=bp(noise(d,False),bod[-1]*1.25,.7)*np.exp(-t/.007)*.75*soft
    if wet: f=420*det; x+=wet*.55*np.sin(PI2*np.cumsum(f*2**(1.15*np.clip(t/.05,0,1)))/SR)*np.exp(-t/.030)*np.minimum(t/.004,1)
    if gap:
        g=int((gap+rng.uniform(-.008,.008))*SR); y=np.sin(PI2*bod[1]*1.32*det*t)*np.exp(-t/.014)*.24+bp(noise(d,False),bod[-1]*1.6,.5)*np.exp(-t/.005)*.30; x[g:]+=y[:len(x)-g]
    return x*np.minimum(t/.0022,1)*np.clip((d-t)/.04,0,1)*v
def stroke(k,d=1.4,v=1.):
    """One slow brush stroke, with the fine grain of single bristles."""
    _,_,c,rate,wet,_=MAT[k]; n=int(d*SR); t=tt(d); u=t/d
    g=np.interp(t,np.arange(0,d+.05,1/rate),rng.uniform(.25,1,len(np.arange(0,d+.05,1/rate)))); x=bp(noise(d,False),lambda s:c*(.72+.5*np.sin(np.pi*min(1,s/d))),.55)*(.45+.55*g)
    q=np.zeros(n); q[rng.integers(0,n,int(rate*1.6*d))]=rng.uniform(.3,1,int(rate*1.6*d)); q=bp(np.convolve(q,np.exp(-np.arange(160)/38.))[:n],c*1.25,.45)
    return (x*1.5+q*.75)*np.sin(np.pi*u**.8)**1.5*v
def drops(k,d,n,v=1.):
    b=buf(d)
    for i in range(n): put(b,near(press(k,rng.uniform(.35,.8),.6),rng.uniform(-.95,.95)),rng.uniform(0,d-.3),v)
    return b
def work(k):
    """While something is being made: four slow strokes, two seconds each, ear to ear. The page moves its light on the same clock."""
    d=9.; b=buf(d)
    for i in range(5): x=stroke(k,2.15); put(b,near(x,(1 if i%2==0 else -1)*np.linspace(-.92,.92,len(x))),i*2.)
    for i in range(9):
        q=.55+i*1.; put(b,near(press(k,rng.uniform(.45,.75),.6),-.92*np.cos(np.pi*((q/2)%2 if (q/2)%2<1 else 2-(q/2)%2))),q+rng.uniform(-.06,.06),.26)
    return loop(b)
def loop(b,sec=8):
    f=SR; w=np.linspace(0,np.pi/2,f); L=int(sec*SR); o=b[:,:L].copy(); o[:,:f]=o[:,:f]*np.sin(w)+b[:,L:L+f]*np.cos(w); return o
def intro(k):
    """Two strokes across the opening, light touches, and a last few as the chat box arrives."""
    b=buf(9.6)
    for t,s in((.0,1),(1.35,-1)): x=stroke(k,1.5); put(b,near(x,s*np.linspace(-.95,.95,len(x))),t)
    for i in range(6): put(b,near(press(k,.7,.6),.9*(-1)**i),.45+i*.42,.40)
    put(b,drops(k,1.8,7),6.3,.30); return b
