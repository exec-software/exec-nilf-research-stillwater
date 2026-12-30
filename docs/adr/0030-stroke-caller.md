# ADR 0030 — Trace a changed stroke to its caller

Accepted December 28, 2026.

## Problem

[The full comparison](0029-all-water-strokes.md) identifies the
changed row on stroke 293 of frame two. The water, sail and flock
all call `stroke`. A visit number alone cannot identify which
call supplied that row, and another run advances the animation.

## Decision

Add `--explain` to [the motion checker](../../tools/check_motion.py).
Enable the SDK's caller evidence for the complete visit stream.
Keep one diagnostic and count all changes. Require exactly one
changed row and a matching restored generation in the original VM.

Read the observed caller and the path from the changed parameter
to the probe. Independently compare the two in-memory sources to
find the edited call. Check that its new row producer adds the
offset to the original row and that both producer IDs agree with
the SDK's explanation. Reject missing or contradictory evidence.
Keep the sampled and ordinary full reports unchanged.

## Tradeoffs

Recording the caller adds debugger traffic. The evidence covers
the observed direct call and visible graph dependencies. It does
not establish every earlier decision that selected this stroke.
The source check is specific to this one-argument edit. A change
in the scene graph may require updating the fixture. The default
report omits guest values.

## Verification

Run `python3 -I tools/test_check_motion.py -v` with the pinned SDK.
Use `python3 -I tools/check_motion.py --explain` to inspect
`change.explanation`. Expect call 159 in `motion`, slot 4 rewired
from node 80 to addition 570, and the path from parameter 5 to
node 8 in `stroke`. The comparison still covers 1,261 visits and
restoring the source matches every visit. Add `--details` to see
the new row, 171. See [the SDK example](../../research/sdk.md#trace-the-stroke-caller).
