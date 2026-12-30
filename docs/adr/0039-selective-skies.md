# ADR 0039 — Restore the sky and palette independently

Accepted December 30, 2026.

## Problem

A crescent moon needs a different drawing routine. A color change alone
cannot change the disc or scatter stars. The previous whole-source
restore also removed palette work that was worth keeping. The still and
animation renderers need the same declarations.

## Decision

Generate a private `atmosphere` in [sculpt.py](../../tools/sculpt.py).
Use seeded star positions, a clear patch around the moon and an offset
disc cutout. The cutout leaves the original gradient intact. Share the
sky, clouds, lake and reflection routines with daylight. Hoist loop
literals and reuse common numeric values in both graphs.

[The driver](../../tools/author_palette.py) takes its cool `blend` from
the Ny author. Submit both replacements to both renderers in one
`LiveBuffer.replace_graphs` call. Use `restore_graphs` to select each
earlier declaration independently. Keep the original three-frame
`--frames` path available for the smaller test.

| Generation | Edit | Expected scene |
| --- | --- | --- |
| 1 | Open the original source | Daylight |
| 2 | Replace atmosphere and blend together | Midnight |
| 3 | Restore blend from 1 | Twilight |
| 4 | Restore blend from 2 | Midnight again |
| 5 | Restore atmosphere from 1 | Moonlight palette and the original disc |
| 6 | Restore blend from 1 | Exact daylight frame and source |

Freeze generations 2, 3 and 5 after the final restore. One unrelated
change in a historical motion baseline used to invalidate a comparison.
Use the SDK's `--copy-graphs` command to bring only the two water
functions into a private copy of the current renderer.

## Tradeoffs

The live test requires six real renders and retained sources. The two
changed modules still require one editor analysis each, followed by the
VM's project check. Restoring a declaration keeps the running frame
counter. A changed atmosphere has new node IDs. Rebuild origin maps
and reselect any affected probes.

## Verification

Run [the gallery](../../readme.md#change-the-sky-independently) on the
pinned SDK and repeat with `--native` to compile the Ny author through
LLVM. Compile the three frozen scenes natively and compare each TGA to
its live frame. Check `python3 -IB tools/sculpt.py --check`,
`python3 -IB tools/test_motion_colors.py` and
`python3 -IB tools/verify_live.py --djinn`. The five graph sources total
34,878 bytes. All four frames at seed 37 and camera 0 must match their
reference digests.

Repeat the atmosphere measurement in [ADR 0038](0038-live-palette.md)
with the same blend and box. Share literals in the atmosphere and hoist
constants from its loops. The daylight declaration shrank from 1,659
to 1,496 bytes. The initial pass fell from 6,297,761 to 5,732,495 VM
instructions. This does not measure the warm animation loop.
