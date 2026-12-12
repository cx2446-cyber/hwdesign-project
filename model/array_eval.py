"""Numerical evaluation of a half-wave ULA using the fixed-point oracle."""
import numpy as np
from .beamformer import fixed, floating


def steering(deg):
    return np.exp(1j*np.pi*np.sin(np.deg2rad(deg))[:,None]*np.arange(16))


def rrc(beta=.25):
    t=np.arange(-16,17)/2
    a=np.empty_like(t)
    for k,x in enumerate(t):
        if x==0:
            a[k]=1+beta*(4/np.pi-1)
        elif abs(4*beta*x)==1:
            p=np.pi/(4*beta)
            a[k]=beta/np.sqrt(2)*((1+2/np.pi)*np.sin(p)+(1-2/np.pi)*np.cos(p))
        else:
            a[k]=(np.sin(np.pi*x*(1-beta))+4*beta*x*np.cos(np.pi*x*(1+beta)))/(np.pi*x*(1-(4*beta*x)**2))
    return np.rint(32768*a[:17]/np.linalg.norm(a)).astype(np.int16)


def iq(x,scale):
    return np.clip(np.rint(np.stack((x.real,x.imag),-1)*scale),-32768,32767).astype(np.int16)


def main():
    angles=np.array([-40,-10,20,50])
    grid=np.arange(-90,90.01,.25)
    scan=steering(grid)
    H=steering(angles)
    taps=rrc()
    print('RRC half including center',taps.tolist())
    rng=np.random.Generator(np.random.PCG64(6463))
    s=rng.choice([-3,-1,1,3],(4,256,2)).astype(np.int16)*4096
    def run(w,g=np.ones(16),signal=s,scale=.32):
        w=iq(w*(scale/np.max(abs(w))),32768)
        g=iq(g,16384)
        y,st=fixed(signal,w,taps,g)
        assert not st[:,2].any()
        return (y[...,0]+1j*y[...,1])/32768,floating(signal,w,taps,g)
    print('angle peak fixed_SLL_dB float_SLL_dB')
    for a,row in zip(angles,H):
        y,f=run(row.conj()[:,None],signal=s[:1])
        def metrics(x):
            p=np.mean(abs(scan@x)**2,axis=1)
            mask=abs(np.sin(np.deg2rad(grid))-np.sin(np.deg2rad(a)))>=2/16
            return grid[np.argmax(p)],10*np.log10(p[mask].max()/p.max())
        peak,sl=metrics(y)
        print(a,peak,round(sl,4),round(metrics(f)[1],4))
        assert abs(peak-a)<=1
    zf=H.conj().T@np.linalg.inv(H@H.conj().T)
    for label,w in [('matched',H.conj().T),('ZF',zf)]:
        for j in range(4):
            isolated=np.zeros_like(s)
            isolated[j]=s[j]
            y,_=run(w,signal=isolated)
            power=np.sum(abs(H@y)**2,axis=1)
            leakage=10*np.log10(np.delete(power,j).sum()/power[j])
            print(label,j,'aggregate leakage dB',round(leakage,4))
            if label=='ZF':
                assert leakage < -25
    y,f=run(zf)
    print('ZF RMS EVM percent',100*np.linalg.norm(y-f)/np.linalg.norm(f))
    chain=np.tile([.9,1.1],8)*np.exp(1j*np.deg2rad(np.tile([-10,10],8)))
    corrected,_=run(zf,1/chain)
    err=[np.sqrt(np.mean(abs(chain[:,None]*v-f)**2)) for v in (y,corrected)]
    print('RMS before and after',*err)
    assert err[1]<err[0]


if __name__=='__main__':
    main()
