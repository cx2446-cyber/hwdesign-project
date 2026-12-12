# Transmitter evaluation

**Decision.** Use four lanes (F=4). It meets the simulated rate and latency goals and fits the device by HLS count. It misses the preferred LUT headroom. F=2 doubles the lanes and halves the steady period but needs more LUTs than the device has. Neither design has been placed or routed.

The implementation and test sources are at [c6edc26](https://github.com/cx2446-cyber/hwdesign-project/tree/c6edc26). The [F=4 hashes](f4/sha256.txt) and [F=2 hashes](f2/sha256.txt) cover the design, testbenches, scripts and exported case file. Both builds use Vitis 2026.1, the same xc7z020clg484-1 and a 10 ns constraint. The [host contract and equations](../README.md) describe the implemented version.

## Measured results

| Metric | F=4 selected | F=2 experiment | Target |
|---|---:|---:|---|
| HLS estimated clock | 7.248 ns | 7.211 ns | ≤10 ns, both pass |
| Steady clocks per symbol vector | 16 | 8 | ≤16, both pass in RTL |
| Start to first accepted sample beat | 372 | 371 | clocks, measured |
| Start to done, 1024 symbols | 16,916 | 8,727 | ≤20,000, both pass in RTL |
| Start to next start, same settings | 16,921 | 8,732 | clocks, measured |
| DSP / 220 | 97 | 193 | both below 90% |
| BRAM_18K / 280 | 8 | 59 | both below 90% |
| FF / 106,400 | 37,472 | 47,707 | both below 90% |
| LUT / 53,200 | 48,536 (91.2%) | 74,243 (139.6%) | both miss 90%, F=2 also fails capacity |

Clock and area come from the top-level synthesis reports for [F=4](f4/beam_csynth.rpt) and [F=2](f2/beam_csynth.rpt). Clock margins relative to the requested period are 2.752 and 2.789 ns before the reported 2.70 ns uncertainty. These estimates do not establish routing feasibility. The [F=4 task breakdown](f4/pipeline_csynth.rpt) assigns 34,667 LUTs to interpolation alone. Its fully partitioned history and variable tap selection are the first places to investigate for area reduction. Compare the [F=2 task report](f2/pipeline_csynth.rpt).

Timing uses the independent [RTL driver](../hls/rtl_tb.sv), with [F=4 edge counts](f4/handshakes.txt) and [F=2 edge counts](f2/handshakes.txt). Jobs 0 and 1 run back to back with both sinks ready and no reset or coefficient reload. Subtract rising-edge indices, excluding host register programming. F=4 accepts its first and last inputs on edges 319 and 16,914, its first and last sample beats on 690 and 17,067, and its last statistic on 17,174. Start is 318 and done is 17,234. At 10 ns this is 3.72 µs to first output and 169.16 µs total. The driver issues the next start five clocks after done.

For the steady period, subtract acceptance times at output beats 512 and 7,680, corresponding to symbols 64 and 960. The measured difference is 14,336 clocks over 896 intervals for F=4, or 7,168 for F=2. At the requested 100 MHz the selected design projects 6.25 million symbol vectors/s and **12.5 MS/s per antenna**, about 0.129 MS/s per antenna per DSP. Including the measured restart interval gives 2 × 1024 × 100 MHz / 16,921 ≈ 12.10 MS/s per antenna. We do not claim a deployable rate for F=2.

The [F=4 schedule](f4/schedule.txt) and [F=2 schedule](f2/schedule.txt) show II=1 for loops A through E. Each iteration has different work. B and C each issue 16 iterations per input symbol at F=4, so their overlap explains the observed period. E only needs eight sample transfers. At F=2 all three require eight slots. The statistics loop writes three consecutive words per antenna with an achieved record II of 3. The warning about its write dependency applies after the sample loop.

## Verification

| Check | Result and evidence |
|---|---|
| Model | [Hand calculations, signed ties, impulse, maximum block](../tests/test_model.py) and [replay log](model_tests.txt). The [integer and float paths](../model/beamformer.py) use different arithmetic. |
| Intermediate arithmetic | [Host results](internal.txt) cover 38 valid blocks at F=4. [NumPy stage expectations](../model/internal.py) use int64 matrix products and direct convolution. [C++ probes](../hls/internal_tb.cpp) compare every precoded and filtered component and exercise exact rails, clipping one unit beyond, signed ties, mean division ties, power 2³¹ and 2,048 clips. |
| Integrated C and RTL | All 42 jobs matched for [F=4](f4/verification.txt) and [F=2](f2/verification.txt). [F=4 co-sim](f4/beam_cosim.rpt) and [F=2 co-sim](f2/beam_cosim.rpt) both report Verilog Pass. The three MATCH sequences are C simulation, C stimulus instrumentation and RTL post-check, not three independent datasets. |
| Errors and recovery | Four invalid starts each immediately precede a legal job. The [integrated bench](../hls/beam_tb.cpp) supplies no invalid payload and checks both flags and empty outputs. The [tag probe](../hls/probe_tb.cpp) separately queues a sentinel on rejection and confirms it remains unread. |
| External backpressure | Six 1024-symbol blocks per variant pass the separate XSim scoreboard. See [F=4](f4/handshakes.txt) and [F=2](f2/handshakes.txt). Jobs 2–4 hold each final output beat for 1, 7 and 64 clocks. Job 5 uses seeded input gaps and different random ready bits for each sink. |

A [second checker](../hls/compare.py) reads the exported C and RTL transaction files directly. The [F=4 comparisons](f4/comparison.csv) and [F=2 comparisons](f2/comparison.csv) include the model, C and RTL SHA-256 digests for every job. Each digest covers the two status bytes followed by little-endian sample and statistics payloads. Sidebands are compared separately. The checker stops on any mismatch before writing a passing table.

The [case generator](../model/cases.py) includes frozen vectors, L=1…4 crossed with N=1,2,17,1023,1024, inactive lanes with poison and zero data, impulse/reset pairs at N=1,17,18,1024, and overdrive. The checker requires N inputs consumed, 8N accepted sample beats, 48 statistics words, matching data, full byte enables and exactly positioned TLAST. It rejects missing and extra words. Clip and configuration flags are compared separately. The [F=4 job latencies](f4/transaction.txt) and [F=2 job latencies](f2/transaction.txt) follow generator order. Vitis reports maxima of 16,918 and 8,729 clocks under its own transaction boundaries. These are two clocks longer than the direct start-to-done observations above.

The independent driver checks stable outputs while stalled, early completion and a 100,000-clock timeout. PEAK lines report FIFO high-water marks in symbols, precoded, filtered, codes, records order. F=4 reaches 4,4,1,1,11 with ready sinks and 4,4,4,4,11 with randomized stalls. F=2 reaches 4,4,1,3,12 and 4,4,4,4,13. The configured depths are 4,4,4,4,16. Full data FIFOs during stalls show that backpressure propagates. All six jobs finish in each simulation.

## Array experiments

[Reproduction code](../model/array_eval.py) · [Numeric output and tap codes](array.txt) · [Beam plot](beams.svg)

These are **fixed-point model** experiments with a half-wavelength uniform linear array. The simulation uses 256 symbols per stream, seed 6463, 16-QAM, a unit-energy 33-tap root-raised-cosine filter with roll-off 0.25, and common weight scaling to maximum magnitude 0.32. The array scan uses the transpose of the steering vector, with conjugation already applied in the transmit weights.

- All four peak directions match −40°, −10°, 20° and 50° on a 0.25° grid, meeting the 1° goal. Outside a sine-space radius of 2/16, the highest sidelobes are about −13.15 dB in both models.
- With one stream active at a time, total unintended energy divided by intended energy ranges from −20.85 to −17.83 dB for matched steering and −82.61 to −82.29 dB for zero forcing. All four zero-forced streams meet the −25 dB goal in this ideal channel.
- With all streams active, RMS EVM against the floating calculation using the same quantized inputs is 0.00839%. Compensating alternating gains of 0.9 and 1.1 with phase errors of ±10° lowers RMS chain error from 0.02985 to 0.00001315.

The array study assumes known gains and ideal steering. The integrated tests establish code agreement on the separate verification suite. They do not measure radiation patterns, hardware power or RF impairments.
