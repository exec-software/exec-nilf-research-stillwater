# ADR 0019 — Separate sunlight, open water and single-pixel strokes

Accepted December 28, 2026.

## Problem

Every visible water fleck computed two positions before choosing one.
Open water also paid for the reflection width and sparkle tests. A single
pixel went through the same clipping and scan loop as a long stroke.
Function averages could hide a tradeoff between short and long runs.

## Decision

Use the [NIL-0228 SDK](https://github.com/exec-software/exec-nilf/blob/4eac3d105db2d151d6197e689e1fafd97d4cffa5/docs/design/NIL-0228-hivemind-paired-groups.md).
Compare matched runs by line and helper, ranking work added and saved
separately. Keep one editable loop bound. Bind the three seed-dependent
row offsets before the loop and factor the scatter polynomial after the
remainder bounds its input. Branch on the fleck index. Only the first
135 compute the reflection width, and only a bright crest checks for
extra sparkles. Preserve command order and signed color interpolation.

For a single pixel on a power-of-two canvas, check both horizontal edges
with one mask operation, validate the writer and read one foreground
pixel. A hidden point still validates its cursor. Validate color only
when emitting. Use two probes per iteration for other runs, checking
the clipped end after each one. Preserve the general clipping path for
other canvas widths.

## Tradeoffs

A trial with separate water loops saved more VM work than a branch
alone, but duplicated the sampling graph and took longer in the native
trial. Three mask probes saved more instructions than two in another
trial, with a smaller native benefit. The chosen landscape graph shrank
from 20,039 to 19,736 bytes. The shared contours graph shrank by five.
Old and new landscapes use this checkout's terrain dependencies when
compared together.

The mask scan illustrates the need for the two rankings. It added 21,162
instructions on 53 ticks, saved 36,156 on 65 and stayed level on two.
The largest increase was 682 on run 45. Moving a line can inflate the
origin totals in both directions. Combine by helper before interpreting
those changes.

## Verification

Follow [Measure the water loop](../terrain.md#measure-the-water-loop)
against `07ea29a`. At seed 37 and camera zero, ticks 2 through 121
averaged 307,184 VM instructions, down from 338,918. All 120 saved
between 27,737 and 35,600 instructions. The live heap stayed at
1,246,432 bytes with no warm allocations, collections or errors.
On a Linux x86-64 host, median paired wall time dropped 8.76% over
16 unprofiled interpreter pairs and 15.22% over 80 native pairs.
The new graph won 14 and 80 pairs respectively. Native thread CPU time
fell 15.25%. The 20-pair native same-graph control differed by 0.24%.
These measurements exclude setup, rasterization, display and Android.

Compare five complete loops at 0, 134, 135, 136, 339 and the default
340 flecks. All 57,158,346 ordered strokes matched across 285,150 frames.
The normal export remained byte-identical. Run `tools/test_motion_edits.py`
to check an off-tree baseline and the boundary with no foreground.
On seed 37 at tick 14, the first open-water sample reaches full strength
and is divisible by five. It must emit one stroke without extra sparkles.
Run `tools/test_stroke.py` for 112 clipping, mask, cursor and buffer cases.
The factored polynomial also matched the prior expression for all 8,185
signed remainders in strict text and binary VMs and native execution.
