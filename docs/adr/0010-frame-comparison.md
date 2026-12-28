# ADR 0010 — Pin one completed frame for comparison

Accepted December 28, 2026.

## Problem

The VM replaces the output file on every successful run. A digest can
detect an edit, but a four-pixel sail change is difficult to locate by eye.
A second process would lose the live state being tested.

## Decision

Keep one immutable reference in the inspector. Pin the displayed image
and its completed run metadata, or load a validated TGA before launching
the VM. Compare it with each completed frame on the logical 512 × 288
grid. A draggable split and an amber change map share the same counts
as headless `--compare`. Keep the pin when edits fail. Releasing it
discards the reference and comparison buffers.

## Tradeoffs

One pin bounds memory and requires choosing a reference. Differencing
takes one pass over the grid when a new frame arrives. Comparing repeated
output at different scales samples each square once. The independent
renderer test checks every repeated pixel for scaling mistakes.

## Verification

Follow [Compare two frames](../terrain.md#compare-two-frames) and check
the count and half-open bounds. Run `python3 -I tools/test_preview_ui.py`
with a display for resizing, keyboard controls, dragging, failed edits
and the pin's lifetime. Run the live verifier to compare each new image
with the previous one, including the final sail change.
