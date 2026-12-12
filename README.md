# Multi-stream digital transmit beamformer

ECE-GY 6463 Advanced Hardware Design · Fall 2026

Warren Xia (wx2352), Yingrui Wei (yw9286), Chuhan Xue (cx2446)

**Status — Python reference models.** Up to four complex symbol streams feed 16 antenna outputs at two samples per symbol. The models apply digital precoding, pulse shaping and per-chain calibration, then report power and clipping for each antenna.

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

Hardware implementation and measurements are pending. All performance figures in the plans are targets or estimates.
