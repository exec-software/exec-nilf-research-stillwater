# ADR 0013 — Write complete motion records and compare warm ticks

Accepted December 28, 2026.

## Problem

The canvas consumes four integers per visible span. The graph kept
the width, cursor checks, stores and cursor increment in separate
expressions. Sharing the sail between two renderers also made the order
of Python helpers significant. A single profile of the scene mixed
preparing the landscape with drawing one pose.

## Decision

Use the [paired framework SDK](https://github.com/exec-software/exec-nilf/blob/c9a8ece2630bb0af76eba5751ee48529fdc423f4/docs/design/NIL-0212-live-hivemind-frames.md).
Declare the sail with `@fn(defer=True)` and an explicit void result so
both renderers can use the helper declared below it. Emit complete
records of x, y, width and packed RGB into the existing Ny array.
Preserve its element cursor and failure value of -1.

Clip the horizontal interval once. A pending visible span starts at
the left edge or just after an occluding pixel. Flush a nonempty span
at each obstruction and once at the right edge. This removes the extra
sentinel iteration and two visibility tests per pixel.

The [motion profiler](../../tools/profile_motion.py) builds a temporary
Hivemind entry point. Keep the foreground and output buffers in the
same VM across accepted edits. Use the run number as the animation
tick. Leave the first run out of each window so the same poses are
measured before and after a change. The temporary edit changes only
the unique loop bound in `motion`. The project keeps 340 flecks.

## Tradeoffs

The initial writer integration increased average VM instructions per
tick from 835,257 to 928,937. The profiler attributed the entire change
to `stroke`. With the simpler scan and the same checks the average fell
to 722,989, 13.44% below the original at the same 340 flecks. These
measurements cover ticks 2 through 121 at seed 37 and camera zero.
The mobile graph grew by 697 bytes. The desktop graph and exported
animation stayed byte-identical. The host VM measures the cost of generating motion
commands. It cannot measure native Android frame delivery. A smaller
water layer changes the scene and serves as a controlled workload.

## Verification

Run `python3 -I tools/sculpt.py --check` and `python3 -I tools/verify_motion.py`.
Compare the GIF from `python3 tools/verify_motion.py --gif /tmp/stillwater-new.gif`
with `artifacts/motion.gif`. Use a fresh output name. Follow the
[120-tick experiment](../terrain.md#profile-the-animation) and check
runs 2 through 121 in both generations. On the pinned SDK the logical
heap stayed at 1,246,432 bytes. Both windows recorded zero allocations,
collections and errors. Average instructions fell by 34.91% when the
temporary edit reduced the number of flecks to 200.
