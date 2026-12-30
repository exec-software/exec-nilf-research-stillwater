# ADR 0041 — Draw clipped rows with the shared checked fill

Accepted December 30, 2026.

## Problem

At seed 37 the rectangle graph used 53,834,330 of the frame's
95,497,697 VM instructions. Five hand-expanded widths kept row writes
cheap for common columns. Every other width still ran a pixel loop.
The sky used another loop and animation cleared its mask element by
element.

## Decision

Call the generic Matrix function `nil::std::collections::try_fill_range`
from Hivemind. Clip the rectangle once, skip empty widths and fill one
complete row per iteration. Fill sky rows and clear the animation mask
through the same helper. Check every result. A short buffer is an error,
and a rejected row cannot spill into a partial write.

The [comparison tool](../../tools/profile_fills.py) replaces only
`box` and `atmosphere` with the earlier graph bodies. The old and new
programs use the same SDK, file paths, input and remaining functions.
The desktop profile excludes the separate animation mask clear.

## Tradeoffs

The updated SDK runs a single typed operation per fill. The cost of the
stores is still proportional to row length. The profiler can identify a
row call but has no graph node per pixel. Use the optional POSIX timing
run for independent process measurements. Earlier mobile kits can still
compile these sources against their Matrix implementation. They retain
the loop cost and their own paired native runtime.

## Verification

```sh
work="$(mktemp -d)"
git show 75369ceccf6c75ddae359d3676b3458f94da0d0e:code/terrain/main.hvb > "$work/main.hvb"
python3 -IB tools/profile_fills.py --baseline "$work/main.hvb" --pairs 4
python3 -IB tools/sculpt.py --check
.execute/djinn.an ci
python3 -IB tools/verify_render.py --bundle .execute/djinn-void/stillwater/stillwater
python3 -IB tools/verify_live.py --djinn --production --native
```

The original and updated frames must be byte-identical. On the matched
Linux SDK the scene dropped to 65,279,583 instructions. The total outside
both selected functions stayed at 37,845,952. The clipping test covers
both horizontal edges, the next row, zero width and invisible rectangles.
