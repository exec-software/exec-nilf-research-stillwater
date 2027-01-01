# ADR 0047 — Follow a live stroke visit into the data it writes

Accepted January 1, 2027.

## Problem

The [caller trace](0030-stroke-caller.md) finds the change to a row
before clipping. A hidden stroke emits nothing, a split one can emit
several commands and a later command can cover the same pixel. A probe
hit alone cannot say which visible record or final RGB value changed.

## Decision

Add `--watch` to the motion check. The normal profiler and this fixture
share the Hivemind meter loop. Only the watch variant captures tick 3.
The graph stamps the actual visible commands into a copy of the original
background with the mobile Ny rasterizer. It atomically writes the BGR
raster and the used four-i32 records to a private file. Consume and
unlink that file after each generation so a later run must write it again.

Check all visits and the caller explanation as before. Find the sole
changed record independently in the output. Check the original row and
the write cursor at the changed visit against the SDK's `visit_matches`.
Check the next visit's cursor too. It must advance by exactly four i32s.
The visit comparison already requires that only the row changed. Match
the new record row against the value seen in that visit.

Use HVA1 archives to watch the row field and the two pixels. Compare
every rendered pixel independently and require the point's RGB to move
down one row. Require the entire command and raster capture to match
after restoring the source. The report preserves the roots, locations
and selected values. The private captures expire with the check.

## Tradeoffs

This measures the effect of a controlled edit across completed runs.
It does not interrupt a store or infer general provenance. The fixture
requires a following visit and one visible, one-pixel command. The extra
raster work and file writes would distort normal timing, so the default
meter retains its original bytecode.

## Verification

Run the [water fleck example](../terrain.md#watch-a-water-fleck) with
and without `--chain`. Both paths must identify record 166 and the
same two RGB changes. Run the live regression from the project root.

```sh
python3 -IB tools/test_check_motion.py -v
```
