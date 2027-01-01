# ADR 0046 — Archive the native animation as addressable video frames

Accepted January 1, 2027.

## Problem

A GIF maps the scene to a shared 256-color palette. A probe on that
preview can therefore report different RGB values from the renderer.
Comparing a single Stillwater data graph with another frame also
requires keeping track of which file and tick belong together.

## Decision

Add `--archive NEW.hva` to the existing native motion check. Capture
the same 90 RGB PNG files as the GIF exporter, then read them directly
into HVD1 image graphs. Feed those graphs to the SDK's `pack_video`
at 12 frames per second. The HVA1 archive preserves an uncompressed
24-bit AVI containing all three scenes.

Reopen the staged archive with its returned root digest. Verify the
frame count and rate, then compare each reconstructed frame with its
native source using their complete canonical TGA bytes. Publish the
verified file with an exclusive link in the destination directory.
The final JSON receipt identifies the archive root, the recovered AVI
digest and the number of verified frames.

## Tradeoffs

The archive and the temporary captures each use about 40 MB. Export
makes a second pass over the PNGs to verify every frame. It needs an
LLVM-enabled SDK and a filesystem supporting hard links. Reading a pixel
later requires the SDK and the archive, without rerunning the renderer.
The existing GIF export remains available for a small preview.

## Verification

Follow [Archive the animation](../terrain.md#archive-the-animation).
Check that `verified_frames` is 90. Inspect frame 20, extract the PNG
and compare it with tick 42 of a native `motion_check --frames` run.
Decode the exported AVI to compare all frames independently. Retry with
the same archive path and verify the existing file remains unchanged.
