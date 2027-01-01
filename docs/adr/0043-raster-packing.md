# ADR 0043 — Pack the TGA payload into the existing output buffer

Accepted December 30, 2026.

## Problem

The rectangle pass left the image writer as the largest graph. It
performed three conversions and three indexed writes for every output
pixel. A 3× export dispatched the inner loop nine times as often as a
normal frame. The app already owns one reusable output array per scale.

## Decision

Import `nil.std.image.raster` in the desktop entry. Keep the 18-byte
header loop, file path, atomic write and error handling in Hivemind.
Call `nil::std::image::try_pack_bgr24` with the unscaled dimensions,
scale, existing byte buffer and offset 18. Check success before publishing.
The mobile and animation module does not need the raster import.

Retain the original 577-byte writer declaration in the generator as a
reference traced on demand. The [profiler](../../tools/profile_fills.py)
can replace just `save` in a private source. The [live test](../../tools/verify_live.py)
repeats the swap in the same VM, requires a freshly written image at each
generation and checks that restoring the graph restores the source bytes.

## Tradeoffs

The desktop SDK must include the new operation. The shipping graph
shrinks to 404 bytes. A debugger can stop at the pack call or switch
to the reference graph to inspect individual pixel writes. The profiler
counts a single pack operation even though runtime work still grows
with the number of bytes. Use separate timing samples for CPU costs.

## Verification

```sh
python3 -IB tools/sculpt.py --check
.execute/djinn.an ci
python3 -IB tools/verify_render.py --bundle .execute/djinn-void/stillwater/stillwater
python3 -IB tools/verify_live.py --writer --djinn --production --native
python3 -IB tools/profile_fills.py --writer --pairs 4
python3 -IB tools/profile_fills.py --writer --scale 2
python3 -IB tools/profile_fills.py --writer --scale 3
python3 -IB tools/test_profile_motion.py
```

Check every repeated pixel against the unscaled frame. Verify the source
maps for the packed call, header loop and three reference loops. The
[measured frames](../terrain.md#profile-the-image-writer) must agree byte
for byte at every scale. At seed 37 and scale 1, the 31,774,798 VM
instructions outside `save` were identical for both writers.
