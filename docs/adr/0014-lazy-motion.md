# ADR 0014 — Evaluate only the selected color and verify every motion tick

Accepted December 28, 2026.

## Problem

The motion graph blended two colors for each of 340 flecks. Only one
color reached the stroke buffer. The pose at tick zero also computed
wave values it discarded. A short GIF comparison could miss a change
between exported frames or at another camera position.

## Decision

Use the [Hivemind choices and profiler SDK](https://github.com/exec-software/exec-nilf/blob/dc31182d51efd3361fb7bb0d31ff3cd38d137d8f/docs/design/NIL-0215-hivemind-choice-costs.md).
Trace color blending and wing and sail motion inside `choose` callbacks.
Skip location and color calculations for zero-width flecks. The sparkle
threshold is above 20 and the minimum width multiplier is four, so any
sparkle already has a positive width. Keep all 340 candidates per tick.

The profiler loads a trusted baseline before applying the current graph.
Compare the exact snapshots outside `motion` and `stroke` before reusing
the prepared foreground. Rebuilding the identical foreground during
reload added two heap blocks and 32 logical bytes to the experiment.
Keep the original buffers alive across both windows. Rank calls by
caller and target so regenerating graph IDs does not break the comparison.

The native verifier runs both modules with the current dependencies.
It checks the complete background, foreground mask and ordered commands
for each pose in five views. It reports the first mismatch per view.

## Tradeoffs

Lazy evaluation changes which effects and faults can happen. The guarded
helpers here are pure. The profiler accepts only compatible motion edits.
The full native comparison costs more than the short check and requires
a trusted older graph with local self-calls. VM timings include profiler
overhead and cannot establish Android presentation speed.

## Verification

Follow [the two-graph comparison](../terrain.md#compare-two-motion-graphs)
with revision `e20e746` as the baseline. The query count in `motion` fell
from eight to zero. Across 120 warm ticks at seed 37, average blend calls
fell from 680 to 302.09 and VM instructions from 722,989 to 620,627.
Both windows held 1,246,432 logical heap bytes with zero allocations,
collections or errors. The five native views matched all 12,202,229
strokes over 47,525 frames, including the initial still at tick zero.
