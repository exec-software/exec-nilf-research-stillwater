# ADR 0028 — Check a later water stroke in a live animation

Accepted December 28, 2026.

## Problem

Stillwater draws hundreds of strokes each tick. A one-pixel change
can leave the first stroke, final cursor and number of calls intact.
Replaying a separate run per hit would advance the animation clock.

## Decision

Use [the framework trace API](https://github.com/exec-software/exec-nilf/blob/4bad8d5a048a060d3a39681948e8375a0ec197a7/docs/design/NIL-0251-frame-traces.md)
on the animation profiler's cooperative loop. Observe `stroke` node
eight for three consecutive warm frames. Keep the first eight previews
per frame and count visits throughout each frame.

Splice a change into the sunlit water loop for tick three and fleck
index two. Reuse the staged scene and collect the same warm ticks.
Restore the original source through the live buffer. Check that all
three revisions share one VM and the restored trace matches.

## Tradeoffs

The debugger observes the input of a drawing operation. The renderer
checks still cover final images. Retaining eight hits bounds preview
cost and can miss changes confined to later values. Preparing the scene
costs more than a small loop test, so the motion check runs separately.
Detailed reports include guest data.

## Verification

Run `python3 -I tools/test_check_motion.py -v` with the pinned SDK.
The three measured frames should visit the operation 429, 413 and 419
times. The edit changes only the third retained stroke of frame two,
moving `y` from 179 to 180. Verify all 24 original observations and the
visit totals again after the restore.
