"""Draw normalized fixed-point beam cuts without an extra plotting dependency."""
from pathlib import Path
import numpy as np
from .beamformer import fixed
from .array_eval import iq, rrc, steering

def render():
    angles=[-40,-10,20,50]
    grid=np.arange(-90,90.01,.25)
    scan=steering(grid)
    s=np.random.default_rng(6463).choice([-3,-1,1,3],(1,256,2)).astype(np.int16)*4096
    lines=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 980 460">',
           '<rect width="980" height="460" fill="#fafbfc"/>',
           '<g font-family="Arial,sans-serif" fill="#213445" font-size="15">',
           '<text x="68" y="40" font-weight="bold" font-size="23">16 antennas  /  Normalized array power (dB)</text>']
    for a in range(-90,91,15):
        x=520+5*a
        lines.append(f'<path stroke="#dce2e6" d="M{x} 90v300"/><text x="{x}" y="414" text-anchor="middle">{a}°</text>')
    for db in range(0,-41,-10):
        y=90-7.5*db
        lines.append(f'<path stroke="#dce2e6" d="M70 {y}h900"/><text x="55" y="{y+5}" text-anchor="end">{db}</text>')
    for idx,(a,row,color) in enumerate(zip(angles,steering(angles),['#1457b8','#b14216','#057962','#7f409f'])):
        w=iq(row.conj()[:,None]*(.32/np.max(abs(row))),32768)
        y,_=fixed(s,w,rrc(),iq(np.ones(16),16384))
        p=np.mean(abs(scan@(y[...,0]+1j*y[...,1]))**2,axis=1)
        db=10*np.log10(np.maximum(p/p.max(),1e-4))
        pts=' '.join(f'{520+5*u:.2f},{90-7.5*v:.2f}' for u,v in zip(grid,db))
        lines.append(f'<polyline points="{pts}" stroke="{color}" fill="none" stroke-width="1.65"/>')
        lines.append(f'<text x="{520+5*a}" y="77" fill="{color}" font-weight="bold" text-anchor="middle">{a}°</text>')
    lines.append('<text x="520" y="446" text-anchor="middle">Scan angle · fixed-point reference · individual beams</text></g></svg>')
    Path('results/beams.svg').write_text('\n'.join(lines),encoding='utf-8')

if __name__=='__main__':
    render()
