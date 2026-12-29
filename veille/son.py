# -*- coding: utf-8 -*-
"""Musique originale composée par le code (une graine = un morceau) et mixage par blocs."""
import os
import subprocess

import numpy as np
import soundfile as sf
from scipy.signal import butter, oaconvolve, sosfilt


def musique(T, chemin, graine):
    SR=22050; n=int(T*SR); L=np.zeros(n+SR*40,np.float32); R=L.copy(); r=np.random.default_rng(graine)
    f=lambda m:440*2**((m-69)/12)
    CH=dict(D=[38,50,57,62,66],Bm=[35,47,54,62,66],G=[43,50,55,59,66],A=[33,45,52,57,64],Em=[40,47,55,59,66],Fsm=[42,49,54,57,64],Dm9=[38,50,57,64,66],Gm=[43,50,57,59,64])
    NX=dict(D=['G','Bm','A','Gm'],Bm=['G','Em','D'],G=['D','A','Em','Bm'],A=['D','Bm','Dm9'],Em=['A','G','D'],Fsm=['G','Bm'],Dm9=['G','Bm','Fsm'],Gm=['D','A','Dm9'])
    t=0.;c=r.choice(['D','G','Bm','A']) if graine!=28 else 'D'
    while t<T:
        d=r.uniform(15,22); N=int((d+9)*SR); x=np.arange(N,dtype=np.float32)/SR; env=np.minimum(x/7,1)*np.clip((d+9-x)/9,0,1); env=env*env*(3-2*env); i=int(t*SR)
        for k,m in enumerate(CH[c]):
            a=.55 if k==0 else .42/(1+.35*k); trem=1+.22*np.sin(2*np.pi*r.uniform(.04,.11)*x+r.uniform(0,6)); pan=r.uniform(.3,.7)
            for h,g in((1,1),(2,.28),(3,.09),(4,.03)):
                fr=f(m)*h
                if fr>2600: continue
                for S,p in((L,1-pan),(R,pan)): S[i:i+N]+=(g*a*p*env*trem*np.sin(2*np.pi*fr*(1+r.normal(0,.0009))*x+r.uniform(0,6)))[:len(S)-i]
        # notes éparses, cordes pincées très douces
        u=r.uniform(3,7)
        while u<d:
            m=int(r.choice([62,64,66,69,71,74,78])); N2=int(6*SR); y=np.arange(N2,dtype=np.float32)/SR; fr=f(m); v=r.uniform(.10,.2)
            s=v*(np.sin(2*np.pi*fr*y)*np.exp(-y*.9)+.35*np.sin(4*np.pi*fr*y)*np.exp(-y*1.9)+.1*np.sin(6*np.pi*fr*y)*np.exp(-y*4))*np.minimum(y/.02,1); j=i+int(u*SR); p=r.uniform(.25,.75)
            if j+N2<len(L): L[j:j+N2]+=s*(1-p); R[j:j+N2]+=s*p
            u+=r.uniform(4.5,11)
        t+=d; c=r.choice(NX[c])
    N=int(5*SR); x=np.arange(N)/SR; out=[]
    for S in(L,R):
        ir=sosfilt(butter(2,2600,fs=SR,output='sos'),r.normal(size=N)*np.exp(-x*1.25)); ir/=np.sqrt((ir**2).sum()); w=oaconvolve(S,ir.astype(np.float32))[:n]
        ns=sosfilt(butter(2,[130,620],'band',fs=SR,output='sos'),r.normal(size=n).astype(np.float32)); k=int(n/SR/7)+4; g=np.interp(np.arange(n)/SR/7,np.arange(k),r.uniform(.25,1,k))
        ns=ns/ns.std()*g; o=.6*S[:n]+.55*w; o=o/o.std()+.16*ns; out.append(o.astype(np.float32))
    o=np.stack(out,1); o*=.12/o.std(); sf.write(chemin,o,SR,subtype='FLOAT')


def mixer(D, voix, travail):
    j=lambda f: os.path.join(travail,f)
    SR=44100; n=int(D['T']*SR); subprocess.run(['ffmpeg','-v','error','-y','-i',j('musique.wav'),'-ar','44100','-c:a','pcm_f32le',j('mu44.wav')],check=True)
    V=np.memmap(j('voix.f32'),np.float32,'w+',shape=(n+SR*5,2)); act=np.zeros(int(D['T']*20)+200,np.float32)
    hp=butter(2,70,'high',fs=SR,output='sos'); sh=butter(1,5000,'high',fs=SR,output='sos'); lo=butter(1,260,'low',fs=SR,output='sos'); r=np.random.default_rng(4); N=int(1.9*SR); x=np.arange(N)/SR; IR=[]
    for c in(0,1):
        ir=sosfilt(butter(2,[180,3800],'band',fs=SR,output='sos'),r.normal(size=N)*np.exp(-x*3.6)*(x>.018)); IR.append((ir/np.sqrt((ir**2).sum())).astype(np.float32))
    for t,i,a,b,s in D['clips']:
        w,_=sf.read(os.path.join(voix,f'{i:03d}.wav'),dtype='float32'); w=w[a:b].copy(); e=w[np.abs(w)>.02]; w*=(.085/np.sqrt((e**2).mean()))**.75; m=int(.012*SR); w[:m]*=np.linspace(0,1,m); m=int(.09*SR); w[-m:]*=np.linspace(1,0,m)
        w=sosfilt(hp,w); w=w-.3*sosfilt(sh,w)+.22*sosfilt(lo,w); w=np.tanh(w*2.2)/2.2; d=int(t*SR)
        for c in(0,1):
            q=.13*oaconvolve(w,IR[c]); q[:len(w)]+=w; V[d:d+len(q),c]+=q.astype(np.float32)[:len(V)-d]
        act[int(t*20):int((t+len(w)/SR)*20)+1]=1
    a=np.convolve(act,np.ones(60)/60,'same'); g=.25*(1-a)+.14*a; T=n/SR; pk=0; B=SR*60
    M=sf.SoundFile(j('mu44.wav')); O=sf.SoundFile(j('mix.wav'),'w',SR,2,'PCM_16')
    for p in range(0,n,B):
        q=min(B,n-p); mu=M.read(q,dtype='float32'); mu=np.pad(mu,((0,q-len(mu)),(0,0))); tt=(p+np.arange(q))/SR
        G=np.interp(tt*20,np.arange(len(g)),g)*np.clip(tt/5,0,1)*np.clip((T-1-tt)/75,0,1); o=1.45*(V[p:p+q]+mu*G[:,None]); pk=max(pk,abs(o).max()); O.write(np.clip(o,-.98,.98))
    O.close(); M.close()
    subprocess.run(['ffmpeg','-v','error','-y','-i',j('mix.wav'),'-c:a','aac','-b:a','160k',j('mix.m4a')],check=True)
    for f in('voix.f32','mu44.wav','musique.wav','mix.wav'): os.remove(j(f))
    return pk
