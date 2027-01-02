# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Puts the new way-in sound into Undertow's startup. The music before it is the approved file, untouched until 4.34 s; the approved original is kept in advanced-themes-v4."""
import json,subprocess
from synth import *
P='./previews/'
x=np.frombuffer(subprocess.run(['ffmpeg','-loglevel','error','-i',P+'advanced-themes-v4/audio/aripple.mp3','-f','f32le','-ac','2','-ar',str(SR),'-'],capture_output=True).stdout,'<f4').reshape(-1,2).T.astype(float)
m_=json.load(open(P+'advanced-themes/audio/marks.json'))['aripple']['whoosh']; w=np.load('/tmp/au/aripple-ui4.npy').astype(float)[:,int(m_[0]*SR):int(sum(m_)*SR)]*10**(6/20)
t=np.arange(x.shape[1])/SR; y=x*(np.cos(np.pi/2*np.clip((t-5.36)/.30,0,1))**2)
a=int(4.34*SR); n=min(w.shape[1],y.shape[1]-a); y[:,a:a+n]+=w[:,:n]; print('peak before limit',abs(y).max(),'same until',np.array_equal(y[:,:a],x[:,:a]))
pk=abs(y[:,a:]).max()
if pk>.89: y[:,a:]=np.tanh(y[:,a:]/.89)*.89 if pk>1.2 else y[:,a:]*np.linspace(1,1,y.shape[1]-a)
write(P+'advanced-themes/audio/aripple.mp3',y,160)
for i in range(48,80): s=y[:,int(i*.1*SR):int((i+1)*.1*SR)]; print('%.1f:%d'%(i/10,20*np.log10(np.sqrt((s**2).mean())+1e-9)),end=' ')
