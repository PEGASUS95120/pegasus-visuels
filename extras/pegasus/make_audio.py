"""Bruitages synthétiques (foule, souffles, impacts) : python3 make_audio.py sortie.wav"""
import sys, wave, numpy as np
SR=44100; DUR=13.6; n=int(SR*DUR); t=np.arange(n)/SR
rs=np.random.default_rng(3)
def lowpass(x,a):
    y=np.empty_like(x); acc=0.0
    # filtre passe-bas à un pôle (vectorisé par blocs via lfilter-like cumul)
    from itertools import accumulate
    return np.array(list(accumulate(x,lambda p,v:p+a*(v-p))))
def env(t0,att,dec):
    e=np.zeros(n); m=t>=t0; d=t[m]-t0
    e[m]=np.minimum(d/att,1)*np.exp(-np.maximum(d-att,0)/dec); return e
out=np.zeros((n,2))
# foule : bruit filtré + modulation
crowd=lowpass(rs.standard_normal(n),0.05); crowd/=np.abs(crowd).max()
level=0.10+0.05*np.sin(t*1.3)
level+=0.45*env(6.95,0.15,1.6)+0.4*env(8.45,0.2,2.2)+0.15*env(11.6,0.1,1.2)
level*=np.where((t>2.0)&(t<3.4),0.35,1)
c2=lowpass(rs.standard_normal(n),0.05); c2/=np.abs(c2).max()
out[:,0]+=crowd*level; out[:,1]+=c2*level
def whoosh(t0,d,amp,pan=0.0):
    seg=(t>=t0)&(t<t0+d); x=rs.standard_normal(seg.sum()); k=np.linspace(0,1,seg.sum())
    a=0.02+0.5*np.sin(np.pi*k)**2; y=np.zeros_like(x); p=0
    for i,v in enumerate(x): p+=a[i]*(v-p); y[i]=p
    y*=np.sin(np.pi*k)**1.5*amp/ (np.abs(y).max()+1e-9)
    l=np.clip(1-pan,0,1); r=np.clip(1+pan,0,1)
    out[seg,0]+=y*l; out[seg,1]+=y*r
def boom(t0,f0,amp,dec=0.35):
    e=env(t0,0.004,dec); ph=2*np.pi*np.cumsum(f0*(1+2*np.exp(-np.maximum(t-t0,0)*25)))/SR
    s=np.sin(ph)*e*amp; out[:,0]+=s; out[:,1]+=s
def ting(t0,f,amp,dec=0.5):
    e=env(t0,0.002,dec); s=(np.sin(2*np.pi*f*t)+0.4*np.sin(2*np.pi*f*2.01*t))*e*amp; out[:,0]+=s; out[:,1]+=s
def beep(t0,d,f,amp):
    m=(t>=t0)&(t<t0+d); out[m,0]+=amp*np.sign(np.sin(2*np.pi*f*t[m])); out[m,1]+=amp*np.sign(np.sin(2*np.pi*f*t[m]))
boom(2.12,70,0.9,0.25)                 # TAC
ting(2.72,2600,0.25,0.6)               # éclat du regard
whoosh(3.0,0.4,0.3)                    # C'est parti
whoosh(3.75,0.45,0.9,-0.6); whoosh(3.85,0.4,0.7,0.6)  # passage éclair
boom(3.85,55,0.5,0.4)
# radar qui s'emballe
m=(t>=5.2)&(t<6.15); tt=t[m]-5.2; f=300+2200*(tt/0.95)**2
out[m,0]+=0.12*np.sin(2*np.pi*np.cumsum(f)/SR); out[m,1]+=0.12*np.sin(2*np.pi*np.cumsum(f)/SR)
for i in range(4): beep(6.15+i*0.11,0.07,880,0.08)
whoosh(6.75,0.25,0.9)                  # tir
boom(6.95,48,1.0,0.6)                  # BUT
for ft in (8.45,8.75,9.1,9.45,9.8,10.2): boom(ft,90,0.25,0.12); whoosh(ft-0.25,0.25,0.12)   # feux d'artifice
ting(8.9,2200,0.18,0.9)                # coupe qui brille
ting(11.6,1800,0.2,0.8); boom(11.6,60,0.6,0.4)   # titre
fade=np.clip((DUR-t)/0.4,0,1); out*=fade[:,None]
out/=max(1.0,np.abs(out).max()/0.9)
with wave.open(sys.argv[1],'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out*32767).astype('<i2').tobytes())
print('OK')
