#!/usr/bin/env bash
# Run in build/f4 or build/f2 after synthesis.
set -eu
src=$(cd "$(dirname "$0")" && pwd)
mkdir -p stalls
cd stalls
rtl=../tx/sol/syn/verilog
inst=$(awk '/^beam_pipeline grp_pipeline_fu_/ {sub(/\(.*/, "", $2); print $2}' "$rtl/beam.v")
test -n "$inst"
python3 - "$inst" > occupancy.svh <<'PY'
import sys
p='dut.'+sys.argv[1]+'.'
tasks=['unpack','precode','interpolate','calibrate','emit','emit']
for i,name in enumerate(['symbols','precoded','filtered','codes','records']):
    a,b=(tasks[i],tasks[i+1]) if i<4 else ('calibrate','emit')
    print(f'used[{i}]=used[{i}]+({p}{a}_U0_{name}_write && {p}{name}_full_n)-({p}{b}_U0_{name}_read && {p}{name}_empty_n);')
PY
xvlog "$rtl"/*.v
xvlog --sv "$src/rtl_tb.sv"
xelab rtl_tb -s test_sim
xsim test_sim -runall
grep -q '^PASS six maximum blocks' xsim.log
