"""Extract tool records only after checking both verdicts and all job names."""
from pathlib import Path
from shutil import copyfile
import hashlib
import sys

root=Path(__file__).resolve().parents[1]
fold=sys.argv[1]
run=root/'build'/('f'+fold)
sol=run/'tx/sol'
out=root/'results'/('f'+fold)
out.mkdir(exist_ok=True,parents=True)
log=(run/'run.txt').read_text().splitlines()
stalls=(run/'stalls.txt').read_text().splitlines()
matches=[s for s in log if s.startswith('MATCH ')]
expected=[s.split()[0] for s in (run/'cases.txt').read_text().splitlines() if len(s.split())==5]
assert len(expected)==42 and [s.split()[1] for s in matches]==expected*3
assert matches[:42]==matches[-42:]
assert 'PASS six maximum blocks' in stalls and sum(s.startswith('JOB ') for s in stalls)==6
assert any('co-simulation finished: PASS' in s for s in log)
assert any('CSim done with 0 errors' in s for s in log)
def save(name,lines):
    (out/name).write_text(''.join(s+'\n' for s in lines))
save('verification.txt',[s for s in log if s.startswith(('MATCH ','PASS jobs','****** vitis-run'))
    or any(t in s for t in ['CSIM start','CSim done','Starting C post','Generating C post',
        'Instrumenting C test','co-simulation finished','RTL Simulation : 42 / 42'])])
save('handshakes.txt',[s for s in stalls if s.startswith(('JOB ','PEAK ','PASS '))])
save('schedule.txt',[s for s in log if 'Final II' in s or 'II Violation' in s])
save('registers.txt',[s for s in (sol/'syn/verilog/beam_control_s_axi.v').read_text().splitlines() if s.startswith('// 0x')])
for name in ('beam','pipeline'):
    file=sol/'syn/report'/(name+'_csynth.rpt')
    copyfile(file,out/file.name)
copyfile(sol/'sim/report/beam_cosim.rpt',out/'beam_cosim.rpt')
copyfile(sol/'sim/verilog/beam.performance.result.transaction.xml',out/'transaction.txt')
files=[root/'hls'/s for s in ('beam.cpp','beam.hpp','interface.hpp','beam_tb.cpp','run.tcl','rtl_tb.sv','stalls.sh')]
files+=[run/'cases.txt']
save('sha256.txt',[hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(root)) for p in files])
