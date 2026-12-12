# Multi-stream digital transmit beamformer

ECE-GY 6463 Advanced Hardware Design · Fall 2026

Warren Xia (wx2352), Yingrui Wei (yw9286), Chuhan Xue (cx2446)

**Status — detailed design, pre-implementation.** We plan to convert up to four complex symbol streams into 16 antenna outputs at two samples per symbol. The FPGA will apply digital precoding, pulse shaping and per-chain calibration, then report power and clipping for each antenna.

| Design document | What to look for |
|---|---|
| [Initial plan](plans/initial_plan.md) | Historical proposal and floating-point algorithm |
| [Module definitions](plans/modules.md) | Current interface, arithmetic, folding schedule and storage decisions |
| [Testbench](plans/testbench.md) | Independent references, directed tests, beam experiments and measurement targets |
| [Development milestones](plans/milestones.md) | Integration order, exit tests and planned automation |

The proposed baseline shares four processing lanes across 16 antennas and uses a 128-bit sample output. The initial plan's wider bus and live weight updates remain alternatives. All performance figures in the plans are targets or estimates. Implementation files and measured results will follow.
