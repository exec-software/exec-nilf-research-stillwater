# ADR 0044 — Capture a data graph at each completed frame

Accepted December 31, 2026.

## Problem

A rerun overwrites the live TGA. A client following a pixel across edits
needs to recover earlier bytes, distinguish code generations from input
changes and inspect the actual scaled output. Reopening the shared path
later can associate a new image with an old event.

## Decision

Add `--data-graphs NEW_DIR` to the headless preview. At each successful
waiting boundary, use the same validated bytes as the frame digest.
Pass the full raster after the 18-byte TGA header to the SDK's BGR24
data graph builder. Save `g<generation>-r<run>.hvd` exclusively before
emitting its receipt or requesting another seed. Preserve every physical
row as a span, including repeated rows at 2× and 3×.

Include the wire digest and graph summary in the frame event. Retain one
previous graph for row diffs, report up to 16 changed span IDs and expose
one optional physical pixel with `--pixel X Y`. Advance the comparison
baseline only after a successful save.

## Tradeoffs

Capture adds encoding and disk I/O to the opt-in preview. Files accumulate
until the client removes them. The graph stores the image, omitting the
application-specific header. A trusted receipt can identify a substituted
file. A log editable alongside its graphs gives no assurance of authorship.
The renderer, desktop UI and existing logical-grid comparison stay unchanged.

## Verification

Run `python3 -IB tools/test_preview_ui.py` with a matched SDK, then follow
the [two-frame walkthrough](../terrain.md#trace-a-pixel-across-live-frames).
Check the first PNG after the second run. The tests compare all raster
bytes, change the last physical pixel of a repeated row and verify both
offsets. They also check truncation, rejected and partial frames, a
duplicate destination and a new generation whose run counter resets.
