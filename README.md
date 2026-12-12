# Multi-stream digital transmit beamformer

ECE-GY 6463 Advanced Hardware Design · Fall 2026

Warren Xia (wx2352), Yingrui Wei (yw9286), Chuhan Xue (cx2446)

**Status — Python references and interface C simulation.** Up to four complex symbol streams feed 16 antenna outputs at two samples per symbol. The models apply digital precoding, pulse shaping and per-chain calibration, then report power and clipping for each antenna.

| Design document | What to look for |
|---|---|
| [Initial plan](plans/initial_plan.md) | Historical proposal and floating-point algorithm |
| [Module definitions](plans/modules.md) | Current interface, arithmetic, folding schedule and storage decisions |
| [Testbench](plans/testbench.md) | Independent references, directed tests, beam experiments and measurement targets |
| [Development milestones](plans/milestones.md) | Integration order, exit tests and planned automation |

## Replay the reference tests

Run from the repository root with Python and NumPy (tested locally with NumPy 2.3.5).

```sh
python -m unittest discover -s tests -v
python -m model.vectors
```

The [tests](tests/test_model.py) cover signed ties, saturation, hand calculations, packing, filter history and a maximum block. The second command checks the [archived vectors](vectors/manifest.json) and prints seed, input beats, output beats and statistics words. Each seed folder stores little-endian payloads. Files s, x and stat follow the stream order in the module definitions. Files w and g contain packed complex register values, and h contains 17 signed 16-bit tap codes. Only use `python -m model.vectors --generate` to replace these fixtures deliberately.

## Milestone 3 — control and sample packing

Run from the repository root with Vitis HLS 2026.1 on the path. The script resets only the probe project in the working directory.

```sh
mkdir -p build/probe
cd build/probe
vitis-run --mode hls --tcl ../../hls/probe.tcl
```

The [probe](hls/lane_probe.cpp) masks inactive lanes and XORs the phase and antenna index into each lane's high byte. The [testbench](hls/probe_tb.cpp) independently checks each beat, byte enables, packet end, status and rejection without transfers. The [terminal excerpt](results/m3/csim_excerpt.txt) transcribes the last ten matching lines of the C simulation at revision `a9f57b2` on ecs03. All 20 valid blocks and 8 rejected starts passed.

The probe substitutes tags for the beamforming calculations. Statistics, RTL backpressure, synthesis and timing remain untested. All performance figures in the plans are targets or estimates.
