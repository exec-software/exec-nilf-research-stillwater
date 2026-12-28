# ADR 0018 — Group operation costs and stop checking at the first invalid field

Accepted December 28, 2026.

## Problem

Three individual IDs explained only about 11% of the busiest line in
the generator. Grouping all contributing IDs showed that 50 selections
in record validation used 22,901 VM instructions per tick. Another four
selections in cursor setup cost 13,209. Even valid records paid to
combine every predicate. Fewer VM instructions alone could not tell us
whether the animation ran faster.

## Decision

Use the [NIL-0227 SDK](https://github.com/exec-software/exec-nilf/blob/db879653d46f5bf6a0872f07b73df6b028e7962e/docs/design/NIL-0227-hivemind-operation-costs.md).
Keep the three most expensive IDs and add a separate ranking of the
three most expensive operation groups at each hotspot. Reconcile each
ranking independently. Opt the span writer into `short_circuit=True`.
Retain alignment, capacity, exact signed field and packed color checks.
Only a complete record updates the cursor on success. Keep the existing
foreground scan, palette, motion and all 340 flecks.

Add `--vm` to the paired benchmark. The same Ny driver checks output
before timing and alternates the execution order. A second build swaps
module positions. Read the interpreter's monotonic millisecond clock
around each batch without live profiling. Report its unit and omit
thread CPU time, which only the native driver measures.

## Tradeoffs

The writer changes node IDs and control flow. Regenerate origin maps.
Repeated guards dominate the new line in aggregate even though different
IDs lead the individual ranking. Profiling and other activity can affect
wall time. In the first live run, 83 of 120 instrumented ticks took
longer despite the lower instruction count. Compare each backend in
alternating batches before using wall time to make a decision.
The benchmark excludes staging, rasterization, presentation and Android.

## Verification

Follow [Measure the water loop](../terrain.md#measure-the-water-loop)
with baseline `f4afb38`. At seed 37 and camera zero, mean instructions
fell from 367,459 to 338,918 over warm ticks 2 through 121. Every tick
saved between 27,160 and 29,689 instructions. Both windows kept
1,246,432 live bytes with no allocations, collections or errors. The
graph shrank from 20,131 to 20,039 bytes. All 12,202,229 ordered strokes
matched across 47,525 frames and the exported GIF was byte-identical.

On one pinned x86-64 Linux CPU, the unprofiled interpreter used 10.05%
less wall time by median paired reduction, winning 14 of 16 pairs.
Native motion used 45.68% less wall time and 45.68% less thread CPU time
over 80 pairs. The current graph won every native pair. A 20-pair
current-versus-current wall control measured 1.18%. A second native
run on another CPU measured 45.27% less wall time over 40 pairs.
Each batch used 120 calls. These are observations, with no CI timing
threshold.

Run `python3 -I tools/test_stroke.py` for all 16 four-pixel patterns at
four offsets, clipped and hidden runs, sticky failures, malformed starts,
color limits and partial buffers. Run `python3 -I tools/test_profile_motion.py`
for both cost rankings, timing units and recovery of batch order.
