# ADR 0034 — Follow a row through two completed calls

Accepted December 29, 2026.

## Problem

The [returned row](0033-returned-row.md) comes from a helper that
does its own arithmetic. If it delegates the calculation, both calls
have already returned when the debugger reaches `stroke`. The row
and column share the same inner call site. Following the last call
can select the column, and following the same argument position
through both functions can select the width.

## Decision

Add `--chain` to the [motion checker](../../tools/check_motion.py)
and the [native check](../../tools/verify_motion.py). In a private
copy of the scene, `stroke_coordinate(value, width)` now returns
`stroke_axis(width, value)`. Only the inner function computes
`(value + width) - width`. The row still comes from call 8 in
`forward_stroke` and the column from call 9.

Keep the probe on `stroke`. Set `caller_depth=2` for the suspended
`forward_stroke` and `motion` frames and `return_depth=2` for the
completed coordinate and axis calls. Check each return instruction,
the arithmetic and the argument positions against the original
graph. Require the trace to end at the edited input of call 159 in
`motion` and every stroke to match after restoration in the same VM.

## Tradeoffs

The extra calls and the deeper reference cost time and space.
Keep both opt-in. The existing `--returns` example still exercises
one completed call. A separate probe inside `stroke_axis` can check
the visit order independently on this deterministic scene. The
normal comparison needs only the stroke probe.

## Verification

Run `python3 -I tools/test_check_motion.py MotionTrace.test_row_crosses_two_completed_helpers`
and `python3 -I tools/check_motion.py --chain --details`. Expect one
change in 1,261 visits, at frame two, hit 293. The changed operand
uses slot 1 in the axis call and slot 0 in the coordinate call. See
the [SDK walkthrough](../../research/sdk.md#trace-a-chain-of-returns).

Run `python3 -I tools/verify_motion.py --chain`. Expect the fleck
to move from (378, 170) to (378, 171) with its color preserved.
Ticks 2 and 4 must match.
