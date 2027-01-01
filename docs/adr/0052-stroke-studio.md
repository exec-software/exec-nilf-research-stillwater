# ADR 0052 — Move a stroke and inspect its pixels and tracks together

Accepted January 1, 2027.

## Problem

The [track session](0051-track-sessions.md) previews text and sound.
The visible position of an edited command can change, exposing an old
stroke or background pixel and covering another stroke. A saved final
frame lacks the hidden background. The writer can change even if two
commands have identical colors.

## Decision

Add `--with-background` to the capture tool. Require a provenance
destination and run the incremental checks, including equality of the
original, edited and restored backgrounds. Add one raw top-down BGR24
background to the pinned recording. Leave ordinary captures unchanged.

On explicit pixel preview, repaint both recorded frames independently
from the background and validated commands before accepting edits.
Use a Hivemind terminal projection on the same source slot as text and
sound. Redraw only the union of old and new stroke footprints, including
all overlapping commands in submission order. Sweep row endpoints to
resolve the last visible command for each span. Refresh the complete
map even when no color changed. Map background pixels to no command.
A manually edited command buffer has no observed writer. Keep the
source record number available for inspection.

Both the JSON lines driver and the Tk editor use the same session.
A successful edit updates the frame, cue, samples and attribution in
one revision. Freeze includes a new `preview-frame` and keeps both
recorded frames and the unpainted background intact. The destination
is chosen by the host. Files are never replaced.

## Tradeoffs

The opt-in background adds 442,368 logical bytes. The visibility pass
still considers all command endpoints. The editor displays one captured
tick and two diagnostic sample traces. It does not regenerate the scene,
animate time or run code from a recording. A peer that only needs the
tracks can continue using the smaller input. Treat captures as private,
including their source and observations.

## Verification

Follow [the editor walkthrough](../terrain.md#edit-a-stroke-and-inspect-the-pixels).
Run the pixel session, visibility and Studio tests with a display or
Xvfb. Exercise same-color occlusion, window edges, undo, stale edits,
a mismatched background, direct and forwarded calls and reopened output.
Compare the visibility sweep with a dense last-writer map. For a recorded
binding compare the full preview AVI root with the independent VM frame.
