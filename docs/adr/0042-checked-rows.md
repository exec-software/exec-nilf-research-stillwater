# ADR 0042 — Fill whole rectangles and replay the portable loop live

Accepted December 30, 2026.

## Problem

After switching to checked row fills, the rectangle graph still accounted
for 27,156,312 of 65,279,583 instructions. Tall, narrow mountain columns
made the VM dispatch an entire loop for each pixel. A short framebuffer
could also leave the first rows changed before a later row failed.

## Decision

Keep clipping in Hivemind. The desktop graph skips empty rectangles and
passes the first visible pixel, width, height, stride and color to
`nil::std::collections::try_fill_rows`. The stride is the framebuffer
width in elements. The Matrix declaration returns false before writing
any pixels if the last row would exceed the buffer. Check that result.

The mobile kit supplies its own older library and runtime, so keep the
original row loop in `landscape.hvb`. Both graph declarations share one
clipping helper and the same signature. Their callers stay identical.

Use the portable graph as the default [profile baseline](../../tools/profile_fills.py).
Replace only the rectangle body in a private desktop source copy. Also
exercise that edit and its reversal through the [live test](../../tools/verify_live.py).
Remove the private output before each edit so an unchanged image proves
a fresh write. Compare every frame and check the restored source bytes,
VM identity, frame counter and inline Matrix probe.

## Tradeoffs

Keeping two implementations adds a parity check. The mobile graph stays
byte-identical and continues to work with its paired runtime. Desktop
measurements say nothing about phone speed. The profiler counts a single
operation per rectangle while the runtime still writes every visible pixel.

## Verification

```sh
python3 -IB tools/sculpt.py --check
.execute/djinn.an ci
python3 -IB tools/profile_fills.py --pairs 4
python3 -IB tools/verify_live.py --fills --djinn --production --native
python3 -IB tools/verify_render.py --bundle .execute/djinn-void/stillwater/stillwater
python3 -IB tools/build_mobile.py --abi arm64-v8a
```

With the paired Linux SDK, seed 37, camera 0 and scale 1, the frame fell
to 48,016,137 VM instructions. The rectangle graph alone dropped to
9,892,866. The other 38,123,271 instructions remained unchanged. Every
TGA matched byte for byte. The clipping test checks a multi-row rectangle,
the gaps between its spans and vertically invisible boxes.
