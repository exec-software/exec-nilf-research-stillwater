# ADR 0033 — Follow a row through a completed coordinate call

Accepted December 28, 2026.

## Problem

The [calculated row](0032-calculated-row.md) remains visible in a
suspended caller. Moving the calculation into a function removes its
locals from the stack before `stroke` reads the result. The last call
to that function might have computed a different coordinate.

## Decision

Use `--returns` in [the motion checker](../../tools/check_motion.py)
to add a temporary `stroke_coordinate(value, width)` function. It
returns `(value + width) - width`. The wrapper calls it first for
the row, then for the column, and passes both results to `stroke`.
Both calls share the same return instruction. Their order is the
reverse of their positions in the drawing call.

Ask the live SDK for completed calls and arithmetic at caller depth
two. Check the observed result against the two call sites, the return
instruction and its expression in the original graph. Only the row
parameter may lead back to the changed fifth argument of call 159
in `motion`. Require the same helpers in both generations and the same
VM after restoring the original graph.

Use the same temporary graphs in [the native check](../../tools/verify_motion.py)
to compare the visible stroke commands and the final raster. Keep the
shipping landscape unchanged.

## Tradeoffs

The fixture adds two function calls per stroke. Recording return
evidence adds debugger work and reference space. A separate probe
can verify the ordering on this deterministic three-frame sequence.
The live explanation must work without that second probe.

## Verification

Run `python3 -I tools/test_check_motion.py MotionTrace.test_earlier_coordinate_call_supplies_the_row`.
Run `python3 -I tools/check_motion.py --returns --details`. Expect
only frame two, visit 293 to change. The row comes from call 8,
the column from call 9. Only parameter 1 of `stroke_coordinate`
changes in the earlier call. All 1,261 strokes must match again
after restoration.

Run `python3 -I tools/verify_motion.py --returns`. The native check
must find the same fleck at x=378 moving from row 170 to 171 with
its color preserved. Ticks 2 and 4 must match. See the
[SDK walkthrough](../../research/sdk.md#trace-a-returned-row).
