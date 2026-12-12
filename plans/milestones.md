# Development milestones

The team can split work across reference and stimulus generation, HLS arithmetic, and interface and RTL verification. Agree on [the module contract](modules.md) first. Use the [testbench plan](testbench.md) as the acceptance checklist. Each row is a proposed one- or two-day work package. Independent rows can run in parallel.

| Step | Build and dependencies | Exit test and evidence |
|---|---|---|
| 1 | Implement the Python rounding, packing and monitor primitives. | Check both signed ties, the negative rail squared twice and the hand-derived four-sample power example. Save a small table of inputs and expected codes. |
| 2 | Build both Python references and the seeded manifest from step 1. | Reproduce both hand examples, compare isolated impulse responses and verify exact lengths. Freeze the vectors and reference hashes before HLS integration. |
| 3 | Build control, A and the sample-packing part of E with a lane-tag generator. | C simulation reconstructs lane tags across groups 3→0. Verify invalid starts consume nothing and final TLAST lands on beat 8N−1, indexed from zero. |
| 4 | Implement B independently, then connect A→B using step 2 vectors. | Compare every precoded I/Q code before filtering. Exercise imaginary weights, poisoned lanes, extrema and all stream counts. Save mismatches by antenna. |
| 5 | Implement one C lane, then share it over four antenna groups. Integrate A→B→C. | Compare both phases with direct convolution at N=1,17,18,1024. Impulses on adjacent antennas must have independent histories. Test a second zero block. |
| 6 | In parallel with steps 4–5, build D and E using injected filtered data. | Check ties, clip counts, means and peaks against the integer reference. Verify full-scale power and the 48-word packet, including the last antenna. |
| 7 | Connect A–E with DATAFLOW and the configuration snapshot. | Run the full C suite. Require exact sample and statistic counts, matching status and zero code mismatches. Check successive jobs with different weights. |
| 8 | Synthesize F=4, run RTL co-simulation, then apply the independent stall drivers. | Compare accepted transfers against the same manifest. Save stall assertions, completion times, achieved IIs and utilization. Inspect any FIFO blockage before changing depths. |
| 9 | Evaluate F=2 and the array-level tests after F=4 is correct. | Compare rates and area under identical conditions. Save beam scans, EVM and interference tables. Select the fastest correct design that fits and meets clock, or document the limiting stage if neither meets target. |
| 10 | Reproduce from a clean checkout and prepare the final repository. | A teammate follows the README without private paths. Check all evidence links, archive deviations from the plan and remove uncited build products from the submission. |

## Planned reproduction path

At implementation time, provide a root Makefile with targets for vectors, unit tests, C simulation, synthesis, RTL co-simulation, stall tests and report generation. A single check target should run these in dependency order with F=4 by default. Keep F=2 in a separate build directory. Key cached results by source, vector, tool and configuration hashes. An unsuccessful step must prevent a cached PASS.

Pin Python dependencies, record the Vitis version and include the part and clock in the Tcl script. Publish exact commands only once they have been tested. In the final README, distinguish the selected implementation from experimental variants, link each claim to code and evidence, and label any superseded design notes as historical.
