"""Independent int64 stage boundaries, time-major and antenna-minor."""
import sys
import numpy as np
from .cases import cases


def export(path):
    def rnd(x,shift,bits):
        lim=1<<(bits-1)
        return np.clip(np.rint(x/(1<<shift)),-lim,lim-1).astype(np.int64)
    with open(path,'w') as f:
        for name,l,n,d in cases():
            if not 1<=l<=4 or not 1<=n<=1024:
                continue
            def val(k):
                return np.frombuffer(d[k],'<i2').astype(np.int64)
            print(l,n,file=f)
            for k in ('w','h','s'):
                print(*np.frombuffer(d[k],'<i2' if k=='h' else '<u4'),file=f)
            w=val('w').reshape(16,4,2)[:,:l]
            s=val('s').reshape(n,4,2)[:,:l]
            h=val('h')
            i,q=s[:,:,0],s[:,:,1]
            a,b=w[:,:,0].T,w[:,:,1].T
            x=rnd(np.stack((i@a-q@b,q@a+i@b),-1),12,24)
            u=np.zeros((2*n,16,2),np.int64)
            u[::2]=x
            z=np.apply_along_axis(lambda v:np.convolve(v,np.r_[h,h[-2::-1]])[:2*n],0,u)
            for data in (x,rnd(z,11,32)):
                np.savetxt(f,data.reshape(-1,32),fmt='%d')
        print('0 0',file=f)


if __name__=='__main__':
    export(sys.argv[1])
