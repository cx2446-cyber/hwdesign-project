"""Read the C and RTL output files directly, independently of the C++ checker."""
from pathlib import Path
import sys
import hashlib
import csv

variant='f'+sys.argv[1]
run=Path('build')/variant
tv=run/'tx/sol/sim/tv'


def transactions(kind,field):
    path=tv/(kind+'datafile')/(kind+'.beam.autotvout_'+field+'.dat')
    rows=[]
    for line in path.read_text().splitlines():
        if line.startswith('[[transaction]]'):
            assert int(line.split()[1])==len(rows)
            rows.append([])
        elif line.startswith('0x'):
            rows[-1].append(int(line,16))
    assert len(rows)==42
    return rows


def fields(kind):
    return {s:transactions(kind,s) for s in ['bad_config','any_clip']+
            [p+'_axis_V_'+k+'_V' for p in ('x','stat') for k in ('data','keep','strb','last')]}


def check():
    raw=[fields(k) for k in ('c','rtl')]
    lines=iter((run/'cases.txt').read_text().splitlines())
    rows=[]
    for idx in range(42):
        name,*header=next(lines).split()
        l,n,bad,clip=[int(w,16) for w in header]
        for _ in range(3+int(not bad)):
            next(lines)
        ref={'bad_config':[bad],'any_clip':[clip]}
        for port,width,count in [('x',16,8*n),('stat',4,48)]:
            count=0 if bad else count
            words=[] if bad else [int(w,16) for w in next(lines).split()]
            p=port+'_axis_V_'
            lanes=width//4
            assert len(words)==count*lanes
            ref[p+'data_V']=[sum(words[i*lanes+j]<<(32*j) for j in range(lanes)) for i in range(count)]
            for key in ('keep','strb'):
                ref[p+key+'_V']=[(1<<width)-1]*count
            ref[p+'last_V']=[int(i+1==count) for i in range(count)]
        hashes=[]
        for data in [ref]+[{k:v[idx] for k,v in d.items()} for d in raw]:
            for field,values in ref.items():
                if data[field]!=values:
                    raise ValueError((name,field,'mismatch'))
            buf=bytes([data['bad_config'][0],data['any_clip'][0]])
            for key,size in [('x',16),('stat',4)]:
                buf+=b''.join(v.to_bytes(size,'little') for v in data[key+'_axis_V_data_V'])
            hashes.append(hashlib.sha256(buf).hexdigest())
        rows.append([name,l,n,bad,clip,len(ref['x_axis_V_data_V']),len(ref['stat_axis_V_data_V']),0,*hashes])
    assert next(lines)=='END'
    return rows


rows=check()
with (Path('results')/variant/'comparison.csv').open('w',newline='') as f:
    writer=csv.writer(f,lineterminator='\n')
    writer.writerow('job L N bad clip x_beats stat_beats differences model_sha256 c_sha256 rtl_sha256'.split())
    writer.writerows(rows)
print(variant,len(rows),'jobs match including all sidebands and status')
