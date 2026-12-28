# ADR 0016 — Measure individual graph operations and share repeated operands

Accepted December 28, 2026.

## Problem

The span writer was the hottest generator line. Source order gave us
the first few IDs, including operations behind a foreground mask that
could be skipped. We needed to see which instructions accounted for the
measured cost. The graph also rebuilt the same constants for every field
check and advanced a mutable cursor for every mask pixel.

## Decision

Use the [NIL-0217 SDK](https://github.com/exec-software/exec-nilf/blob/2016e07854215c8b132d7fba36b398795f64c60d/docs/design/NIL-0217-hivemind-measured-nodes.md).
Record only the active generation's warm frames in `NodeCosts`. Show the
three costliest contributing operations per hot line and the total cost
of all remaining operations. Retain `example_ids` for existing readers.
Use helper and line comparisons across reloads because node IDs can move.

Enable `share_literals` on `stroke` and `motion`. Keep the water loop
count independently editable with `current()(340)`. Preserve the checked
writer, including all capacity, alignment and color checks. Walk the mask
by absolute pixel index and convert to a column only on a visible write.
Trace four probes per loop, checking the clipped end after each one.
Guard empty intervals before the first read.

## Tradeoffs

Shared IDs have multiple consumers. The four probes duplicate code in
the graph and trade space for fewer cursor loads and stores. Compared
with the original 20,158 bytes, sharing alone took 18,779 bytes and
the final landscape takes 19,966. Collecting per-node costs adds host
work. These VM counts measure work per tick. Android frame timing
requires a separate measurement.

## Verification

Follow the [generator profile](../terrain.md#trace-a-hot-line-to-the-generator)
with baseline `3e2c9ad`. Across the same 120 warm ticks at seed 37 and
camera zero, mean instructions fell from 570,300 to 515,160 with
literal sharing alone and to 469,679 with the revised scan. Both final
comparison windows held 1,246,432 live bytes with no allocations,
collections or errors. The five full loops matched all 12,202,229
strokes across 47,525 frames. The exported GIF matched byte for byte.

Run `python3 -I tools/test_profile_motion.py` to exercise measured
rankings across a reload. Run `python3 -I tools/test_stroke.py` for
19 strict-bounds cases, including the last pixel of the mask, clipped
edges, runs behind the foreground and partial output buffers.
