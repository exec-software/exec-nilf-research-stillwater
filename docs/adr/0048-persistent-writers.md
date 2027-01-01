# ADR 0048 — Retain verified motion writers for offline pixel tracing

Accepted January 1, 2027.

## Problem

The [live watch](0047-motion-watch.md) checks two changed pixels, then
discards the captures. A later question about another pixel would
require reproducing the run. A probe hit number cannot identify its
output record because clipping can suppress or split a write. A later
command can paint over an earlier one, even with the same color.

## Decision

Add `--provenance OUTPUT.hva` to the existing motion check. Capture the
edited comparison's own visit reference in the same VM run. Check the
active source against the supplied edit after installation. Require the
usual before, edit and undo checks before publishing. Bundle only the
two observed landscape sources, visits, command streams, single-frame
images and their range mappings in a new pinned SDK capture.

Resolve every cursor in warm frame 2 of each revision against the possible
four-i32 record boundaries. Require zero at entry, record alignment and
monotonic progress through the used length. Each visit owns the half-open
range up to the next cursor. The final visit ends at the captured used
length. A repeated cursor contributes no record. For a split stroke the
emitted rows must agree. Bind the cursor and row to actual visit inputs
and check the following cursor when one exists.

Replay the horizontal writes in submission order, following
[`raster::stamp`](../../mobile/src/raster.ny). For each contiguous run
owned by one final record, verify its full BGR span against the captured
frame before linking the span to the 16-byte record. Retain overwritten
records for command queries. Leave the static background and container
headers unassigned.

## Tradeoffs

This host knows the drawing format and raster rules. The trace identifies
the last observed motion writer. It cannot identify the author of a
background color or prove a write outside the observed run. Captures
contain source and runtime evidence, so saving is explicit. Treat the
file as private and keep its root in a separately trusted location.
Ordinary watch and profile runs retain their existing behavior.

## Verification

Run [the offline trace](../terrain.md#trace-pixels-after-the-vm-exits)
directly and through `--chain`. The probe observed 413 visits, including
136 clipped visits. Of the 277 emitted commands, 273 contribute to the
1,251 final motion pixels. Reopen the capture after the process exits,
check every command and visible pixel against the last writer, and verify
that the vacated pixel has no attributed motion writer.

```sh
python3 -IB tools/test_check_motion.py WriterMap MotionTrace.test_reopen_pixel_writers -v
```
