# Multi-stream digital transmit beamformer

ECE-GY 6463 Advanced Hardware Design · Fall 2026

Warren Xia (wx2352), Yingrui Wei (yw9286), Chuhan Xue (cx2446)

**Selected design · F=4, four parallel antenna lanes.** A single Vitis HLS IP turns one to four complex symbol streams into 16 calibrated transmit chains. It delivers two samples per symbol per antenna and reports power and clipping. On the largest block the generated RTL took **16,916 clocks** from start to done with ready sinks. The faster eight-lane design exceeded the target FPGA's LUT capacity. These are simulation and synthesis results. No routed bitstream, physical array or board measurements are claimed.

[Measured results and tradeoffs](results/README.md) · [HLS implementation](hls/beam.cpp) · [Reference models](model/beamformer.py) · [Testbench](hls/beam_tb.cpp) · [Independent RTL driver](hls/rtl_tb.sv)

![Four single-stream beam scans from the fixed-point model](results/beams.svg)

## Computation

For antenna m, input symbol n and phase p in {0,1}, the IP computes

```text
x[m,n]    = Q24.18(Σ_l W[m,l] S[l,n])
z[m,2n+p] = Q32.22(Σ_k h[2k+p] x[m,n-k])   for 0 ≤ 2k+p ≤ 32
Y[m,t]    = Q16.15(g[m] z[m,t])
```

Q notation gives **total** bits then fractional bits, separately for I and Q. Inputs, weights and real taps are signed (16,15). Calibration uses (16,14), so unity is exactly 16384. The host supplies W as used, including any conjugation or matrix inversion. Each job starts with zero history, uses h[i]=h[32−i], and discards the tail. Each Q operation rounds to nearest with ties to even and saturates. The working widths before narrowing are 36, 46 and 49 signed bits. The [integer oracle](model/beamformer.py) uses direct convolution after inserting zeros. The hardware uses symmetric tap pairs.

For every antenna the monitor computes unsigned power I²+Q² from the final integer codes. The peak can reach 2³¹. A 48-bit sum feeds one shared rounded division by 2N. The mean and peak have 30 fractional bits. Before DAC rounding, a component outside [−1, 32767/32768] increments the clip count once per complex sample, even if both components exceed the limits.

## Driving the IP

Use the [generated AXI-Lite offsets](results/f4/registers.txt) with 32-bit accesses. Write settings while idle and hold them through completion. Each complex word stores signed I in bits 15…0, Q in bits 31…16. Disable auto-restart.

| Byte address | Content |
|---|---|
| 0x000 | Standard start, done, idle and ready control |
| 0x010, 0x018 | Unsigned L=1…4 and N=1…1024, checked at full width |
| 0x020, 0x030 | bad_config and any_clip, read after done |
| 0x040 + 4m | Complex gain for antenna m |
| 0x080 + 4i | Real h[0…16] in the low half. Write zero in upper half |
| 0x100 + 4(4m+l) | Complex weight for antenna m and stream l |

Arm both output receivers before starting, then send symbols. Drain both outputs independently and wait for both transfers and done before reprogramming. Invalid L or N returns bad_config=1, any_clip=0, without stream traffic. Cancel any armed receives for that job. A valid job sets any_clip if any count is nonzero.

| AXI4-Stream | Width | Transfers for a valid start |
|---|---:|---|
| s_axis | 128 | N beats. Lane l at bits 32l…32l+31. Lanes ≥ L are masked |
| x_axis | 128 | 8N beats. Beat 4t+b carries antennas 4b…4b+3, lowest first |
| stat_axis | 32 | 48 beats. Three per antenna in ascending order, mean, peak, clip count |

Use all byte enables and assert TLAST on the final beat of each packet only. The receiver counts N, with input framing a host precondition. Malformed framing has no recovery protocol. A short input can block the design until reset.

## Architecture and overlap

```text
AXI-Lite → validate and snapshot W, h, g
s_axis → A unpack → B complex dot → C two-phase FIR → D gain + monitor → E pack → x_axis
                                                      └── 16 records ─────┘  └→ stat_axis
```

The [DATAFLOW region](hls/beam.cpp) overlaps work **within** one job. Blocking FIFOs between stages hold four groups each, and the record FIFO holds 16. No complete symbol block is buffered. The next start waits for completion so it can load new coefficients and clear state. At F=4 the first output transfers while most input symbols are still outstanding, as shown in the [RTL trace](results/f4/handshakes.txt).

- A reads once per symbol. B retains the vector and processes one stream slot per cycle for each of four antenna groups. Partitioned weight banks support K=16/F simultaneous lanes. The inner lane loops are fully unrolled.
- C shifts only during the first slot of an even group. Each antenna owns 17 complex history entries. Two issue slots cover eight pairs and the optional center. Five products per real component per slot keep the multiplier count below full unrolling. All even groups precede the odd groups. B and C each need 4F slots per symbol.
- D multiplies by the selected gain and updates partitioned per-antenna state. E splits each internal group into K/4 external beats. It drains all samples before emitting statistics. The sample bus needs eight clocks per symbol at best. The separate statistics loop has II=3 and contributes to drain time.

## Reproduce

Use Linux, GNU Make, g++, Python 3.12 with NumPy 2.5.3, and Vitis HLS plus Vivado XSim 2026.1. The [Tcl flow](hls/run.tcl) targets xc7z020clg484-1 at 10 ns. With the course Python environment active and Xilinx tools on PATH, run from the repository root.

```sh
make model          # Python tests, frozen fixture replay, array evaluation and test generation
make check          # F=4, including intermediate checks, C sim, synthesis, RTL co-sim and stalls
make check FOLD=2   # separate experimental build
python -m model.plot
```

The [Makefile](Makefile) rebuilds each requested flow and overwrites the corresponding generated evidence. Run the two variants sequentially because they share Python inputs. Override HLS_INC if the Vitis headers are outside the installation's include directory. Check for a successful make exit before using reports. The [collector](hls/collect.py) checks job sequences and tool verdicts. The [stall test](hls/stalls.sh) uses the generated 2026.1 Verilog signal names. Other versions may require hierarchy or register-map changes.

The [frozen fixtures](vectors/manifest.json) store little-endian s, x and stat packets, complex w and g register words, and 17 signed 16-bit taps. Only run `python -m model.vectors --generate` to replace them deliberately. The remaining cases regenerate from [fixed seeds](model/cases.py).

## Design history

[Initial proposal](plans/initial_plan.md) · [Module design](plans/modules.md) · [Verification plan](plans/testbench.md) · [Milestones](plans/milestones.md)

The initial 512-bit output and live updates were replaced by a 128-bit port and per-job snapshot. The [early tag probe](hls/lane_probe.cpp) and its [C simulation extract](results/m3/probe_summary.txt) document interface bring-up. The integrated top is `beam`.
