# Testbench and evaluation plan

The [module contract](modules.md) defines every code, packet and ordering rule. Freeze expected vectors before writing HLS. The following experiments are planned. No hardware results have been collected.

## Independent references

1. In Python, generate integer input codes and a configuration from a saved seed. Use NumPy PCG64 seeds 6463, 6464 and 6465. Archive the actual vectors so library changes cannot change a replay.
2. Decode those same codes to complex128 for the mathematical reference. Apply W @ S, insert a zero after each column, convolve each antenna with all 33 taps and keep the first 2N samples. Apply g, then clamp to the asymmetric DAC range. This path checks the sign convention, gain and interpolation independently of lane scheduling.
3. For the acceptance oracle use unbounded Python integers and separate real/imaginary dot products. Round at B and C exactly as specified. Use direct zero insertion and full convolution again, without symmetric pairing. Test clip limits before DAC rounding. Derive power, means, peaks and counts from the final codes. For a right shift or division, use floor quotient and nonnegative remainder. Increment if twice the remainder exceeds the divisor, or equals it and the quotient is odd.
4. Feed the same packed words to C simulation and RTL co-simulation. A separate decoder checks counts, ordering, TLAST, byte enables, every output component, all statistics and status. Require zero differences from the integer oracle at each stage. Report the first mismatch by seed, port, beat, antenna, time, expected and actual code. A matching prefix fails if output ends early.

For ordinary unclipped traffic report RMS error, maximum component error in DAC LSBs and EVM = 100 × norm(Y_fixed − Y_float)/norm(Y_float). Target EVM ≤ 1% on the normalized multiuser cases. Report absolute error for zero reference energy. Exact integer comparisons govern code correctness even at rounding and clipping boundaries.

## Directed checks

| Case | Stimulus | Expected observation |
|---|---|---|
| Lane identity | L=1, N=2, s=[1/2,−1/4], W[0,0]=1/2, other weights zero, g=1, h[0]=h[32]=1/2 only | Antenna 0 I codes [4096,0,−2048,0], all Q and other antennas zero. Mean 5,242,880, peak 16,777,216, no clips. Catches tail emission. |
| Complex sign and phases | s=j/2, W= j/2 on one antenna, g=1, h[0]=h[32]=1/2, h[1]=h[31]=1/4 only, N=1 | Real codes −4096, −2048 in that order. Q is zero. Repeat at antennas 3, 4 and 15 to cross group boundaries. |
| FIR history | N=18 impulse, unique h[0…16] mirrored, then an all-zero block with changed W and gain | All 33 impulse samples in order, then zeros. No leakage between jobs. A center-only filter delays by 16 output times. |
| Limits and packing | Cross L={1,2,3,4} with N={1,2,17,1023,1024}. Use alternating extrema, all zero, single active lane and random QAM. Poison inactive lanes. | Identical outputs when only inactive data changes. Check N, 8N and 48 accepted beats and one final TLAST per port. |
| D boundaries | Inject exact rails, one internal unit beyond each rail, half-LSB ties of both signs, both components over range and full negative rails | Ties go to even. Exact rails do not count. Both components clipping increments once. Peak can reach 2³¹. Test 2048 clips and a mean division tie. |
| Control | L=0,5 or N=0,1025, then a valid job. Also change W between adjacent valid starts. | Invalid jobs finish with bad_config only and zero transfers. Next job uses the new snapshot and starts with empty history. |
| Flow control | Insert input gaps and independently stall each output for 1, 7 and 64 clocks, including each final beat. Follow with seeded random stalls. | The accepted sequence is invariant. Check stable payload while stalled, no duplicate final beat, no premature done and no deadlock. |

Use an RTL wrapper with independent ready/valid drivers and a handshake scoreboard for stalls. Keep the C testbench preloaded and drain both result queues after each call. Test two jobs without a global reset. Fail if a job has not completed within 100,000 cycles under the bounded stall tests. Save the last accepted indices and FIFO occupancy on timeout.

## Beamforming experiments

Use a half-wavelength ULA with a_m(θ)=exp(jπm sin θ). Generate unit-energy RRC taps at two samples/symbol, roll-off 0.25, indices −16…16, using analytic limits at singularities. Quantize once and save the taps. For 16-QAM use I,Q in {±1,±3}/8. Start with unity calibration. Normalize weights by a common scale to fit the coefficient range and avoid clipping in the nominal cases.

- Sweep one stream at −40°, −10°, 20° and 50° with W proportional to conj(a). Scan −90°…90° in 0.25° steps using mean |a(θ)^T Y|². Require the strongest grid direction within 1° of the requested angle. Report the highest sidelobe outside the first nulls (distance 2/16 in sine space) against the float reference.
- Stack the four steering rows into H. Compare conventional beams against Hᴴ(HHᴴ)⁻¹, scaled before quantization. Excite one stream at a time and compute unintended/intended received energy from H Y. Target below −25 dB for each zero-forced stream. Also run all four streams together and report EVM against the quantized-input floating reference.
- Apply alternating chain gains 0.9 and 1.1 with phase offsets ±10°. Compare unity g with the quantized reciprocal gain, applying the chain mismatch to the decoded output. Require lower RMS error with correction relative to the ideal chain. Separately overdrive the signal and check flags against the integer oracle.

## Measurement and evidence

Run L=4, N=1024 with both sinks ready and a continuously valid source. Sample only rising edges with VALID and READY. Record the first and last input, first and last sample output, last statistics word, start and done. Report edge differences in cycles and time at the target clock. Include control overhead separately from the steady-state rate.

| Proposed target | How to assess it |
|---|---|
| Clock ≤ 10 ns | Read estimated period and slack in the HLS synthesis report. Label estimates separately from any later implementation timing. |
| ≤ 16 cycles/symbol in steady state | From the first beat of time 2n, take the clock difference between n=64 and n=960 and divide by 896. Report achieved loop IIs for A–E and the limiting dependency. |
| ≤ 20,000 cycles start to done, full block | Measure the RTL transaction including configuration snapshot, fill, drain and statistics. Exclude host register writes. Also report first-output latency and start-to-start period for successive blocks. |
| Fit the chosen part | Compare DSP, LUT, FF and BRAM usage with capacities reported for the selected device. Aim below 90% each. Report achieved values even on a miss. |

Compare F=4 and F=2 at equal clock, part, vectors and stream widths. Report per-antenna samples/s as twice the clock rate divided by measured cycles/symbol. Include throughput per DSP, FIFO high-water marks and the stall-free output timeline. If a variant fails synthesis or timing, keep its diagnostic and avoid quoting an achieved rate for it.

Save the manifest, expected and observed checksums, mismatch counts, per-case status, compact handshake traces, tool versions and cited synthesis/co-simulation reports under results/ by variant. Each summary row must link to its evidence and identify the source commit. Keep generated project trees outside Git.
