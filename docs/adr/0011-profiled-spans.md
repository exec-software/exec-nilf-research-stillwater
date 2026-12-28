# ADR 0011 — Specialize eleven-pixel rows and measure regenerated graphs

Accepted December 28, 2026.

## Problem

The lake silhouettes repeatedly draw rectangles eleven pixels wide.
The generic inner loop accounted for much of the work in `box`. Regenerating
the graph to improve that loop reassigns node IDs. The old verifier also
rescanned a function for every potential integer match when editing a graph.

## Decision

Use the [framework SDK with typed queries and function profiles](https://github.com/exec-software/exec-nilf/blob/e31b950786ccdedd4245b3e7da3cc8d375116ee5/docs/design/NIL-0211-regenerated-graphs.md).
Route literal edits through `Source.edit_literal` and compare costs by
function. Extend the existing fixed-width writes to eleven samples after
clipping. Keep the generic loop for other widths. Regenerate desktop and
Android from the same drawing functions.

## Tradeoffs

The Android graph grows by 334 bytes. The desktop graph grows by 484 bytes
including the additional clipping assertions. At seed 37, camera 0 and
scale 1, the frame used 103,348,543 VM instructions, down from 117,952,193.
Both captures recorded 363,742 calls and 1,066,284 logical allocated bytes.
This single scene does not establish a wall-clock speedup or the savings
at every seed and camera position.

## Verification

Follow [Profile the drawing loop](../terrain.md#profile-the-drawing-loop).
Check that the frames match byte for byte and that `box` accounts for the
entire instruction delta. Run Djinn CI, regenerate with `--check`, and run
the VM and native tests to check clipping on both ends of the specialized
row. Repeat the [Android build](../../mobile/readme.md#build-a-test-apk).
Use the live verifier to check all six language directions and both
inline graphs after editing literals in the regenerated scene.
