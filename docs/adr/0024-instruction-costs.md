# ADR 0024 — Account for each file in a live walk

Accepted December 28, 2026.

## Problem

The three walkers agreed on every reading but Hivemind took 24 more
instructions per sample. Moving the path changed its distance without
changing the work. A list of cost differences could not explain the gap.

## Decision

Use [NIL-0246](https://github.com/exec-software/exec-nilf/blob/a8473b4d44161105daadca38d22910988a903b2f/docs/design/NIL-0246-window-totals.md)
to report `--by-file` on ordinary, moving and replayed walks. Request
the matching run in each generation. Reject partial rankings and verify
that the files plus `<vm>` add up to the exact instruction count.
Compare the readings across languages while keeping the costs separate.

| Warm sample | Prior SDK | Pinned SDK | Entry | Terrain | No file |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ny | 921 | 878 | 23 | 591 | 264 |
| Matrix | 921 | 878 | 23 | 591 | 264 |
| Hivemind | 945 | 902 | 47 | 591 | 264 |

The shared compiler skips redundant integer conversions. Each entry
saves one instruction. The other 42 come from `relief.ny` (13),
`contours.hvb` (12), `fold.hvb` (10), `trail.hvb` (6) and
`erosion.matrix` (1). The remaining difference is in the entry code.
Keep the graph bindings so the debugger can still inspect their values.

## Tradeoffs

Asking for a breakdown enables counters and one query per sample.
Ordinary and moving walks leave profiling off by default. Counts depend
on the compiler revision and say nothing about elapsed time. Work with
no source location stays separate from the files.

## Verification

Run `python3 -I tools/test_scratch.py -v` and
`python3 -I tools/walk.py all --compare-trail --steps 64 --by-file`.
Compare each run against the SDK in ADR 0023. All 384 samples kept
their readings and saved 43 instructions each. The Hivemind entry's
34 probe readings matched in each generation, including source positions.

Run `python3 -I tools/profile_motion.py --counts-only --frames 120` on
both SDKs with the same landscape. The total fell from 35,866,627 to
32,835,092 instructions. Verify the renderer and compare the 90 exported
animation PNGs across three seeds. Every pair matched byte for byte.
