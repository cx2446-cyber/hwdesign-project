# Module definitions | Multi-stream digital transmit beamformer

**Design proposal, revision 1.** One start processes one independent block. For each of N symbol times the transmitter mixes L streams into 16 antennas, interpolates by two, corrects channel gains and delivers two vectors of DAC codes. The PS computes the weights, including any zero-forcing inverse. The PL applies them. This plan targets Vitis HLS 2026.1 simulation on xc7z020clg484-1 at 10 ns. No board or RF measurements are assumed.

## Block contract

For m = 0…15 and n = 0…N−1, use the supplied weights as written, without conjugating them again. With x at negative indices equal to zero,

```text
x[m,n]     = sum over l=0..L-1 of W[m,l] * S[l,n]
z[m,2n+p]  = sum over k=0..floor((32-p)/2) of h[2k+p] * x[m,n-k], p in {0,1}
v[m,t]     = g[m] * z[m,t]
Y[m,t]     = round and saturate each component of v to a signed DAC code
```

Return exactly 2N times per antenna. Discard the convolution tail and clear all delay lines and monitors on the next start. A 33-tap symmetric real impulse response uses h[i] = h[32−i]. The PS supplies indices 0…16. Arbitrary symmetric test filters are legal.

## PS transaction and wire format

Use one AXI4-Lite control bundle with 32-bit registers and HLS start/done/idle/ready control, auto-restart disabled. The generated register map will supply byte offsets. The host uses these logical fields.

| Field | Access | Meaning |
|---|---|---|
| n_streams, block_len | RW | Unsigned 32-bit L in 1…4 and N in 1…1024. Validate before narrowing. |
| W[4m+l], g[m] | RW | 64 and 16 packed complex words. I in bits 15…0, Q in 31…16. |
| h[i] | RW | 17 real tap codes in bits 15…0, upper bits written zero. |
| bad_config, any_clip | RO | One bit each, valid at done. Clear on start. Invalid L or N sets bad_config and returns with no stream transfers. |

Write coefficients and sizes while idle and hold through done. Snapshot them into partitioned local storage before launching dataflow. The host validates sizes before arming DMA. Arm both receive channels, start the IP, then send input. Drain the two outputs independently and wait for both completions and IP done before reprogramming. On a rejected job cancel any armed receives. Use separate input and output buffers.

| AXI4-Stream port | TDATA and order | Accepted beats | Maximum bytes |
|---|---|---:|---:|
| s_axis, MM2S | 128 bits, symbol n, lane l in bits 32l through 32l+31. Ignore l ≥ L. | N | 16,384 |
| x_axis, S2MM | 128 bits, beat 4t+b carries antennas 4b…4b+3 for time t, lowest antenna first | 8N | 131,072 |
| stat_axis, S2MM | 32 bits, ascending m, words 3m through 3m+2 carry mean power, peak power, clip count | 48 | 192 |

All complex stream lanes follow the register I/Q order. TKEEP and TSTRB are all ones. TLAST is high only on the last beat of each packet. A transfer requires TVALID and TREADY together. Hold data and sidebands stable until accepted. N controls reads. Input length, full byte enables and correct TLAST are host preconditions checked by the testbench. There is no hardware frame recovery. A missing beat can block the job and requires a host reset of the IP and stream paths.

## Numeric contract

Use signed two's-complement raw integers. Q notation below gives total bits and fractional bits. Symbols, W and h use (16,15), g uses (16,14) so unity and gain above unity are representable. Stored x uses (24,18), filtered z uses (32,22). Each narrowing rounds to nearest, ties to even, with saturation. Do not round individual products.

| Operation | Working precision per real component | Range argument |
|---|---|---|
| B complex dot | signed 36 bits, 30 fractional | At most eight signed real products, magnitude ≤ 8 |
| C phase sum | signed 46 bits, 33 fractional | At most 17 terms of magnitude ≤ 8 each. Widen paired x to 25 bits before addition. |
| D gain | signed 49 bits, 36 fractional | Two products of a filtered component and a gain component, magnitude ≤ 544 combined |
| D DAC | signed 16 bits, 15 fractional | Clamp rounded integer to [−32768,32767]. Flag if either unrounded component is outside [−1,32767/32768]. Count once per complex sample. |

Compute P = I² + Q² on the **output codes**. It can equal 2³¹, so widen before addition. Use unsigned 32-bit peak, 48-bit sum (maximum 2⁴²) and 12-bit count (maximum 2048). Emit peak and round-to-nearest-even sum/(2N) as unsigned 32-bit codes with 30 fractional bits. Zero-extend count to 32 bits. OR the nonzero counts for any_clip.

## Concurrent tasks and schedule

```text
PS registers ---> validate / snapshot ---> stable parameters for A through E
s_axis -> A unpack -> B precoder -> C polyphase -> D gain + monitor -> E pack -> x_axis
                                                      |                  |
                                                      +-- final stats -->+--> stat_axis
```

Propose HLS DATAFLOW over a single block. Start with depth 4 on each internal FIFO and depth 16 on the statistics FIFO. Blocking reads and writes propagate backpressure to A. Each edge has one producer and one consumer. Counts below are per valid activation. All tasks know N. Loop indices determine lane, phase and last, so internal packets need no extra tags.

| Task | Input and output | Schedule and storage |
|---|---|---|
| A unpack | N input beats → N × 128-bit symbol vectors | Read when space exists, zero inactive lanes, then forward. Target II 1 when B is ready. |
| B precoder | One symbol vector → four 192-bit groups of four complex x values | Hold the vector for groups b=0…3. Four antenna lanes each accumulate one complex product per cycle for four stream slots, zeroing unused terms. Target 16 clocks/symbol. Partition W by antenna lane, with four independent reads per clock. |
| C interpolator | 4N groups → 8N × 256-bit groups of four complex z values | Update four independent 17-entry histories per group. Store all four even groups followed by all four odd groups in time order on the outgoing FIFO. Use the schedule below. |
| D gain and monitor | 8N groups → 8N × 128-bit DAC groups and 16 final 92-bit records (sum, peak, count) | Unroll four lanes, select g by group, pipeline for group II ≤ 2. Bank the 16 monitor states by lane. Emit all data before scanning final records in antenna order. |
| E pack | 8N data groups then 16 records → two AXI packets | Write one data beat per group. After all data, use one shared integer divider with remainder for means, emit three words per record and set any_clip. |

C holds 16 × 17 × 48 = 13,056 bits of history in partitioned registers. Shift only on a new x group. For each symbol, process even groups 0…3 then odd groups 0…3 using the same updated history. Each even phase has eight symmetric pairs plus a center, each odd phase eight pairs. Use five real coefficient multipliers per I or Q lane over two consecutive issue slots per group, padding unused terms with zero. Reduce the partial sums in a pipelined tree, align group metadata through the pipeline and combine the two partials before rounding. Read all operands before shifting that antenna again. Target 8 groups × 2 slots = 16 clocks/symbol. Check the schedule for loop drain bubbles, read multiplexers and B's accumulator feedback.

At steady state B can work on symbol n+1 while C filters n and D/E drain earlier groups. Four x groups fit in the B→C FIFO during C's odd phase. D's statistics path cannot block the final data transfer because D publishes statistics only after its last data write and E drains data first. Expect at least 8 clocks/symbol on the output bus and 16 in B/C. At 100 MHz, a 16-cycle period would give 6.25 M symbol vectors/s and 12.5 MS/s per antenna. These are design estimates for a simulation prototype. Setup, drain and the statistics divider add block overhead.

## Choices relative to the initial plan

- A fully parallel 16-antenna precoder alone needs 256 real product operations per symbol with four-multiply complex arithmetic. Grouping antennas keeps four lanes active and makes bandwidth explicit. The baseline uses folding factor F=4. Compare F=2 with the same 128-bit external layout by splitting each eight-antenna group into two beats. Stop replication if the output bus or DSP budget dominates.
- A sequential block-buffered design would store 16 × 1024 × 48 bits for x alone. The chosen stream design retains only history and short FIFOs. A 512-bit output and double-buffered W are deferred because the baseline already has output bandwidth headroom and changes weights only between jobs.
- The initial accumulator estimates did not cover worst-case complex products. The wider formats above bound the intermediates. A wide product may consume multiple DSPs. Check actual mapping before committing to more lanes.

See [verification](testbench.md) for acceptance criteria and [milestones](milestones.md) for the integration order.
