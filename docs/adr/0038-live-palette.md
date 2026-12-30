# ADR 0038 — Compose the color blend and freeze a live palette

Accepted December 29, 2026.

## Problem

The terrain kernels in [ADR 0037](0037-terrain-kernels.md) each fit
one expression or a few local bindings. The sky and water share a
blend function that repeats one calculation for three channels. In the
original graph each factor was materialized separately at two divisions
and at the final multiply. Editing one occurrence left the others unchanged.
A new palette can also need more operations than a literal edit can add.

## Decision

In the [host generator](../../tools/sculpt.py) give each channel one
explicit factor handle. In the [Ny author](../../tools/author_palette.ny)
pass the factor once to a kernel helper. The compiler expands the three
calls into one graph. Add the first two channels before evaluating the
last one so that both builders agree on instruction order and IDs.
The 242-byte private graph must match the declaration in both scene files.

Save the original bytes before appending nodes. Recover the existing graph
with `hive_graph_of` and use its shared red factor. Moonlight puts half the
blue intensity in red, three quarters of green in green and red in blue.
The resulting 310-byte declaration has the same signature. The terrain,
the sun and the solid colors of the lookout keep their original inks.

The [live driver](../../tools/author_palette.py) verifies the declarations,
checks all four gradients in a small VM and optionally loads the full scene.
It replaces the graph in both modules, submits one revision, restores the
original in the same VM and freezes the accepted second generation. The
frozen sources include both the main renderer and the animation module.

## Tradeoffs

A shape change can renumber instructions inside the replacement. Rebuild
origin maps for the two modified modules and look up probes by function
again. The driver checks graph declarations and numerical output independently.
The live VM retains state on restore. The image comparison holds the seed
and camera fixed.

At seed 37, sun position 336 and a 512 by 288 buffer, the atmosphere pass
calls `blend` 2,362 times. Sharing three arguments removed six literals,
saving 18 VM instructions per call. The pass fell from 6,340,277 to
6,297,761 instructions. The two scene files each lost 24 bytes. These
figures describe the initial render. The warm motion loop uses its own
color ramps.

## Verification

Follow [Try moonlight](../../readme.md#try-moonlight) with the matched
SDK. Run `python3 -I tools/sculpt.py --check` and
`python3 -I tools/test_motion_colors.py`. The five checked-in sources
total 35,204 bytes. Expect all 213 colors at each of three generations.
The moonlight frame at seed 37 and camera 0 changes 58,206 pixels.
After restore the original TGA must match exactly. The native replay
of the frozen source must equal the live moonlight TGA.

For the instruction comparison, use `nilprofile --counts-only` with
one entry that allocates 147,456 i32 pixels and calls `atmosphere` once.
Include the same `box` and `atmosphere` graphs in both versions and toggle
only the explicit `factor = current()(factor)` binding in the host author.
Use `--read` with `--by-function` on each saved profile to isolate the
blend, which drops from 387,368 to 344,852 instructions.
