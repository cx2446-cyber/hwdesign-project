"""Export packed testbench words from frozen fixtures and independent Python runs."""
from pathlib import Path
import sys
import numpy as np
from .vectors import ROOT, generate, expected


def cases():
    for seed,l,n in [(6465,4,1024),(6463,1,1),(6464,3,17)]:
        yield str(seed),l,n,{k:(ROOT/str(seed)/(k+'.bin')).read_bytes() for k in ('w','h','g','s','x','stat')}
    for l,n in [(0,1),(1,0),(5,1),(1,1025)]:
        yield f'invalid{l}_{n}',l,n,generate(1,1,1)
        yield f'recover{l}_{n}',1,2,generate(l+n,1,2)
    for l in range(1,5):
        for n in (1,2,17,1023,1024):
            yield f'qam{l}_{n}',l,n,generate(6463+l*1024+n,l,n)
    d=generate(77,4,1024)
    d['s']=np.full((1024,4,2),-32768,'<i2').tobytes()
    d['w']=np.full((16,4,2),-32768,'<i2').tobytes()
    d['h']=np.full(17,32767,'<i2').tobytes()
    yield 'overdrive',4,1024,d
    for n in (1,17,18,1024):
        d=generate(1,2,n)
        s=np.zeros((n,4,2),'<i2')
        s[0,0,0]=16384
        s[-1,1,1]=-32768
        d['s']=s.tobytes()
        yield f'impulse{n}',2,n,d
        yield f'clear{n}',2,n,dict(d,s=bytes(n*16))
    d=generate(42,1,17)
    yield 'poison',1,17,d
    s=np.frombuffer(d['s'],'<i2').reshape(17,4,2).copy()
    s[:,1:]=0
    yield 'clean',1,17,dict(d,s=s.tobytes())


def export(path):
    with open(path,'w') as f:
        for name,l,n,d in cases():
            bad=int(not(1<=l<=4 and 1<=n<=1024))
            if not bad and 'x' not in d:
                d=dict(d,**expected(d,l,n))
            clip=0 if bad else int(np.frombuffer(d['stat'],'<u4')[2::3].any())
            print(name,format(l,'x'),format(n,'x'),bad,clip,file=f)
            for key in (['w','h','g'] if bad else ['w','h','g','s','x','stat']):
                a=np.frombuffer(d[key],'<u2' if key=='h' else '<u4')
                print(' '.join('%08x'%x for x in a),file=f)
        print('END',file=f)


if __name__=='__main__':
    export(Path(sys.argv[1]))
