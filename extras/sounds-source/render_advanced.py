# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Advanced sounds. Undertow's approved startup file is never written here."""
import sys,json,os; from multiprocessing import Pool
P='./previews/advanced-themes/audio'
def job(k):
    import synth,advanced,ui_advanced as U,numpy as np; x=None
    if k!='aripple':
        x=synth.master(advanced.colour(k,synth.tone(advanced.ALL[k](),'hard',.35)),-16,-1.5); np.save(f'/tmp/au/{k}.npy',x.astype('f4')); synth.write(f'{P}/{k}.mp3',x,192)
    y,w,mk=U.make(k,x)
    for n,q in(('ui',y),('touch',w)): np.save(f'/tmp/au/{k}-{n}.npy',q.astype('f4')); synth.write(f'{P}/{k}-{n}.mp3',q,128)
    return k,mk
if __name__=='__main__':
    ks=sys.argv[1:] or 'aglass abubble acube acore aripple asilk acyber'.split()
    with Pool(4) as p: r=dict(p.imap_unordered(job,ks))
    f=P+'/marks.json'; o=json.load(open(f)); o={k:v for k,v in o.items() if k in 'aglass abubble acube acore aripple asilk acyber'.split()}; o.update(r); json.dump(o,open(f,'w')); print(len(r),'done')
