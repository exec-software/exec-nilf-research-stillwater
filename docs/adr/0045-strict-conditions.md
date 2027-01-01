# ADR 0045 — Reuse terrain conditions while keeping the live loop stable

Accepted December 31, 2026.

## Problem

Stillwater's local `both(a, b)` helper emitted `a.select(b, False)`.
Even when both comparisons were available, the graph materialized another
false value on every visit. This adds up across the mountain columns,
reflections and elevation samples.

## Decision

Pin the SDK with Hivemind's `all_of_values` and regenerate the desktop
and mobile graphs from `tools/sculpt.py`. With two Boolean inputs the
helper selects `b` if `a` is true and reuses `a` otherwise. Keep deferred
checks where skipping work or protecting a call matters.

Preserve the active `main` declaration. A trial that rewrote its guards
saved 15 more VM instructions in a standalone render, but the live VM
rejected the changed continuation at the frame boundary. Restricting the
desktop edit to `terrain`, `reflection` and `elevation` lets a running
scene adopt the change and return to the previous snapshot.

## Tradeoffs

Strict conditions evaluate every operand. They cannot guard a failing
operation. Removing literals moves some later node IDs. Regenerate origin
maps with the new graph and compare functions and named calls across
revisions. The graph wire format and the Ny and Matrix interfaces stay
unchanged.

## Verification

Run `python3 -IB tools/sculpt.py --check` and
[replay the update](../terrain.md#replay-a-terrain-update). Check that
only the three drawing functions get cheaper, all named call counts
match and rollback restores the previous warm profile. At seed 37 the
live and standalone comparisons each saved 267,438 VM instructions.
Run the [mobile motion comparison](../terrain.md#compare-two-motion-graphs) against the previous
`landscape.hvb` to check every stroke in five complete loops.
