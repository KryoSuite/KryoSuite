# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Black silk startup, second half. The opening stays; the upbeat part is replaced, so that it all flows.
The approved opening is kept as heard; from 2.62 s it melts into one long, slow bloom in the same key with no drums and no beat.
1:16 AM: the handover was abrupt (air vanished, level dipped, sub jumped 12 dB in 0.2 s). The opening's own sound is now held and thinned out over three seconds while the bloom grows underneath."""
import json,subprocess
from synth import *
from advanced import violin,tail
P='./previews/'; dec=lambda f:np.frombuffer(subprocess.run(['ffmpeg','-loglevel','error','-i',f,'-f','f32le','-ac','2','-ar',str(SR),'-'],capture_output=True).stdout,'<f4').reshape(-1,2).T.astype(float)
old=dec(P+'advanced-themes-v5/audio/asilk.mp3'); N=old.shape[1]; L=N/SR; seed(47)
d,w=buf(L)[:,:N],buf(L)[:,:N]; T=2.9
def put2(x,t,g,p=0.,r=.4): put(d,x,t,g,p); put(w,x,t,g*r,p)
soft=lambda n,D,a,r,c:strings(m(n),D,a,r,c,vib=.002)
# the held strings of the opening simply keep going, then open like a breath out
for n,p,g in((38,0,1.),(50,-.35,.8),(57,.4,.7),(65,-.55,.45)): put2(soft(n,4.0,1.3,1.8,1300),1.9,.42*g,p)
def cloud(ns,D,a,r,top,g,t,pk=.35):
    o=buf(D)
    for i,n in enumerate(ns): o+=st(supersaw(m(n),D,7,.10).mean(0),.7*(-1)**i*(i/len(ns)))
    o=lp(phaser(o,.14,.45,4),lambda s:240+top*np.sin(np.pi/2*np.clip(s/(D*pk),0,1))**2*np.clip((D-s)/(D*(1-pk)),0,1)**.8,q=.2,o=2)*adsr(D,a,1.,1,r)/len(ns)**.6; put2(o,t,g,0,.7)
# D minor 9, then the light shifts to B flat major 7 over the same D, then home: shared notes all the way, so nothing steps
cloud((50,57,62,65,69,76),4.0,1.7,1.6,2300,.62,1.85,.45)
cloud((50,58,62,65,69,77),2.9,.80,1.5,1700,.50,4.00,.42)
cloud((38,50,57,62,69,76),4.4,1.0,3.0,1250,.46,5.20,.30)
for n,t,D,a,r,g in((26,2.1,4.0,2.1,1.6,.26),(38,2.1,4.0,1.9,1.6,.20),(34,4.0,2.1,.9,1.0,.13),(26,4.9,3.9,1.3,2.4,.24)): x=sine(m(n),D)*adsr(D,a,1.,1,r); put(d,st(x),t,g)
# the violin's last high note is caught and carried down in long, joined bows
v=violin([(0,1.05,81,.62),(1.0,.80,79,.60),(1.75,.75,77,.58),(2.45,1.7,76,.62)],4.4,4.8); v=lp(v,2600)*adsr(4.4,.9,1.,1,1.3)[None if v.ndim==2 else slice(None)]; put(d,v,2.35,.20,-.08); put(w,v,2.35,.44)
v=violin([(0,1.9,69,.5),(1.85,2.0,74,.5)],4.2,4.6); v=lp(v,1900)*adsr(4.2,.6,1.,1,1.6); put(d,v,3.5,.13,.35); put(w,v,3.5,.30,.35)
# cloth: one slow sweep as the name opens, one as it is drawn away
def cloth(D,lo,hi,a,b_,pk,g,t):
    u=tt(D)/D; e=np.sin(np.pi*u**(np.log(.5)/np.log(pk)))**1.6; k=np.arange(0,D+.02,1/60); gr=np.interp(tt(D),k,rng.uniform(.55,1,len(k)))
    x=bp(noise(D,False),lambda s:lo+(hi-lo)*np.sin(np.pi*np.clip(s/D,0,1)),.6)*e*gr; put2(near(x,np.linspace(a,b_,len(x))),t,g,0,.35)
cloth(2.4,420,1500,-.8,.8,.5,.17,1.95); cloth(2.0,380,1350,-.95,.95,.38,.50,4.75)
y=d+hp(rev(w,4.2,3600,.03)[:,:N],180)*.62; y=np.pad(y,((0,0),(0,max(0,N-y.shape[1]))))[:,:N]
rms=lambda x,a,b:np.sqrt((x[:,int(a*SR):int(b*SR)]**2).mean()); k=rms(old,1.8,2.5)*1.12/rms(y,3.4,4.2); y=lp(y,8500,o=1)*k
t=np.arange(N)/SR
# hold: the opening's last second (1.55 to 2.6 s) frozen into a steady, breathing version of itself, both channels alike in size and free in phase
def hold(x,a,b,D,W=16384):
    H=W//4; win=np.hanning(W); src=x[:,int(a*SR):int(b*SR)]; M_=src.shape[1]-W; o=np.zeros((2,int(D*SR)+W)); n=int(D*SR)//H
    for i in range(n):
        p=int(M_*(.5-.5*np.cos(i*H/SR*2*np.pi/2.6))); X=np.fft.rfft(src[:,p:p+W]*win); ph=np.exp(2j*np.pi*rng.random(X.shape[1])); o[:,i*H:i*H+W]+=np.fft.irfft(X*ph,W)*win
    return o[:,:int(D*SR)]
h=hold(old,1.55,2.62,5.0); h*=rms(old,1.8,2.5)/np.sqrt((h[:,SR:3*SR]**2).mean()); H_=np.zeros_like(old); i0=int(2.0*SR); H_[:,i0:i0+h.shape[1]]=h[:,:N-i0]
ramp=lambda a,b:np.sin(np.pi/2*np.clip((t-a)/(b-a),0,1))**2
of=np.sqrt(1-ramp(2.15,2.80)); hf=np.sqrt(ramp(2.15,2.80))*np.sqrt(1-ramp(2.9,5.9)); yf=np.sqrt(ramp(2.0,4.0))
# line the low notes up, so the layers add instead of cancelling where they overlap
lo_=lambda x:lp(x,130,o=2)[:,int(2.15*SR):int(2.75*SR)]
H_*=np.sign((lo_(old*of)*lo_(H_*hf)).sum()); y*=np.sign((lo_(old*of+H_*hf)*lo_(y*yf)).sum())
out=old*of+H_*hf+y*yf
# level: one unbroken curve, a slow swell that peaks as the name is fully open
c=np.concatenate([[0],np.cumsum((np.pad(out,((0,0),(SR//4,SR//4)))**2).mean(0))]); w_=SR//2; e=np.sqrt(np.maximum((c[w_:]-c[:-w_])/w_,1e-9))[:N]
want=np.interp(t,[0,2.2,3.0,3.9,5.0,6.0,7.5,9.6],[-20.8,-20.8,-20.0,-18.6,-20.2,-21.5,-27,-45]); gain=np.clip(want-20*np.log10(e),-9,9)*np.interp(t,[1.9,2.3,6.0,7.5],[0,1,1,0]); out=out*10**(gain/20)
pk=abs(out).max(); print('peak',pk)
if pk>.84: q=np.where(t<2.5,1,1); out=np.where(abs(out)>.7,np.sign(out)*(.7+.14*np.tanh((abs(out)-.7)/.14)),out)
out[:,-int(.6*SR):]*=np.linspace(1,0,int(.6*SR))**1.5; write(P+'advanced-themes/audio/asilk.mp3',out,192); np.save('/tmp/au/asilk5.npy',out.astype('f4'))
# the 'way into the workspace' button plays the same ending the startup has
M=json.load(open(P+'advanced-themes/audio/marks.json'))['asilk']['whoosh']; s=np.load('/tmp/au/asilk-ui4.npy').astype(float); i=int(round(M[0]*SR)); n=int(M[1]*SR); z=out[:,int(4.75*SR):int(4.75*SR)+n].copy(); n=z.shape[1]; z[:,:4800]*=np.linspace(0,1,4800); z[:,-24000:]*=np.linspace(1,0,24000); z*=.16/np.sqrt((z**2).mean())*.36; print('ui',abs(z).max()); s[:,i:i+n]=z; write(P+'advanced-themes/audio/asilk-ui.mp3',s,128); np.save('/tmp/au/asilk-ui5.npy',s.astype('f4'))
def env(x): return ' '.join('%d'%(20*np.log10(rms(x,a/5,a/5+.2)+1e-6)) for a in range(8,42))
print('old',env(old)); print('new',env(out)); o=lambda x:np.maximum(0,np.diff(np.array([np.log(rms(x,a/50,a/50+.02)+1e-6) for a in range(150,260)]))).max(); print('sharpest jump after 3 s  old %.2f new %.2f'%(o(old),o(out)))
W=(abs(np.fft.rfft(out))**2).sum(0); f=np.fft.rfftfreq(N,1/SR); print('2-5k share %.2f%%'%(100*W[(f>2000)&(f<5000)].sum()/W.sum()))
