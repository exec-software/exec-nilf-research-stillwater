# ADR 0020 — Scan visible runs and inspect a single tick across edits

Accepted December 28, 2026.

## Problem

The foreground scan checked whether to flush a stroke at every hidden
pixel. Most such checks found an empty run. The graph contained three
copies of the checked writer for wide strokes. Paired profiles could
identify a tick with unusually high cost, but another one-frame query
would always select the last tick.

## Decision

Skip hidden pixels, then measure a visible run and emit it once.
The first clear pixel is known when the visible loop starts. A hidden
pixel at the end of that loop is already consumed. Check the clipped
edge before each further read and keep two probes per loop iteration.
Retain the single-pixel path, complete record checks and sticky failure
cursor. No new mask representation or cached state is needed.

Use [NIL-0229](https://github.com/exec-software/exec-nilf/blob/6a579e69ffdfa8ee10a43d03f39f016b6d4781db/docs/design/NIL-0229-hivemind-frame-endpoints.md)
to read one pair from the retained history. Choose a warm tick with
`--focus-run N` or the largest signed change with `--focus-run peak`.
The latter identifies the smallest saving when all ticks improve.
Combine lines within each helper for origin comparisons. This makes
the result less sensitive to moved lines, though a renamed helper will
still appear as removed and added work.

## Tradeoffs

The two loops add control flow when visibility alternates frequently.
Four probes per loop saved more instructions in a short trial but had
a smaller native speedup and a larger graph. The chosen graph shrank
from 19,736 to 19,254 bytes. The focused view ranks ten changes at most.
Use `changed_groups` to detect omitted groups. Querying history does
not reconstruct a previous frame's raw graph sites or pixels.

## Verification

Follow [Measure the water loop](../terrain.md#measure-the-water-loop)
with baseline `276aef4`. At seed 37, camera zero, warm runs 2 through
121 averaged 298,889 VM instructions, down 2.70% from 307,184.
Every tick saved between 6,919 and 9,537 instructions. At run 39 the
focused result fell from 296,043 to 289,124. The seven helper changes
and the change in unattributed work reconcile to the same saving.
Live heap usage stayed at 1,246,432 bytes with no warm allocations,
collections or errors.

On a pinned Linux x86-64 CPU the unprofiled interpreter used 2.96% less
wall time by median paired reduction, winning 13 of 16 pairs. Native
motion used 12.40% less wall time and 12.44% less thread CPU time,
winning all 80 pairs. A 20-pair native same-graph control measured a
0.05% difference. The timings exclude setup, rendering, display and
Android. They are observations without a timing threshold.

Run `python3 -I tools/test_stroke.py` for 632 cases including all 256
eight-pixel visibility patterns. Compare five complete loops at 0, 134,
135, 136, 339 and 340 flecks. All 57,158,346 ordered strokes matched
across 285,150 frames, and the default GIF stayed byte-identical.
The live check kept a single VM through seven generations and retained
the last good image after an invalid Matrix edit.
