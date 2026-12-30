# ADR 0029 — Compare every water stroke in a live animation

Accepted December 28, 2026.

## Problem

[The sampled check](0028-motion-trace.md) retains the first eight
strokes of each frame. An edit near the end of the water loop can
leave those inputs and the number of strokes unchanged. Collecting
the same tick again would advance the animation clock.

## Decision

Add `--all-visits` to [the motion checker](../../tools/check_motion.py).
Use the [SDK visit comparison](../../research/sdk.md#compare-every-water-stroke)
at `stroke` node eight for three consecutive warm frames. Keep a
fingerprint for each visible input and compare each candidate as it
arrives. Report only the changed input. Repeat the comparison after
restoring the original graph in the same VM.

On tick three, shift open-water fleck 321 down by one pixel. The
foreground leaves both rows visible at column 378. Zero-width
flecks skip drawing and sunlit sparkles add calls, so this is
stroke 293 of the second measured frame.

## Tradeoffs

Streaming every visit costs more debugger traffic than sampling.
The reference grows with the number of visits and cannot show the
old raw value. Keep it private. The comparison aligns strokes by
position, so an inserted stroke can change many subsequent entries.
The renderer tests still cover clipping, occlusion and final images.

## Verification

Run `python3 -I tools/test_check_motion.py -v` with the pinned SDK.
The sampled check must still find hit three. The complete check
must compare 429, 413 and 419 strokes, identify the single changed
`y` input at frame two, hit 293, and match all visits after restore.
Run `python3 -I tools/check_motion.py --all-visits --details` to see
the edited row, 171. The report omits unchanged previews.
