# ADR 0017 — Pair matching ticks and move fixed work out of the water loop

Accepted December 28, 2026.

## Problem

Each of 340 flecks evaluated a general triangular wave even though its
phase was already in one period. The selected gradient repeatedly unpacked
the same two RGB endpoints. The VM also executed literal bindings inside
each iteration. A lower mean instruction count could mask slower ticks,
and the native compiler can optimize different work from the interpreter.

## Decision

Use the [NIL-0218 SDK](https://github.com/exec-software/exec-nilf/blob/a04b5133900560f02fedba4fd3cd808f6b883b6e/docs/design/NIL-0218-hivemind-paired-frames.md).
Request paired frame statistics for a baseline replay or a temporary
fleck edit. Preserve the independently editable count. Opt only the
fleck loop into `hoist_literals`. Derive channel differences at trace
time and bind slopes before the loop. Keep signed division in NIL so
descending channels truncate toward zero. Fold the phase in 0 through
47 directly around 24. Keep the general wave and blend for other uses.

Measure native motion separately with a Ny driver and two Linux clocks.
Require unchanged graph code outside `motion` and `stroke`. Check the
ordered output during warmup, alternate which version runs first, and
exchange module positions in a second build. Retain all samples.

## Tradeoffs

The graph grows from 19,966 to 20,131 bytes. A skipped branch may now
pay for unused bindings. The specialized wave depends on the bounded
phase, and the ramp assumes fixed endpoints. Keep the general helpers
for other domains. Matching run numbers requires the driver to replay
the same inputs and state. The Linux timings exclude setup, rendering
and display. Measure Android separately before drawing device conclusions.

## Verification

Follow [Measure the water loop](../terrain.md#measure-the-water-loop)
against `8cb26e4`. For seed 37, camera zero and ticks 2 through 121,
mean VM instructions fell from 469,679 to 393,227 after the color and
wave changes, then to 367,459 with loop hoisting. Every tick saved
between 97,917 and 105,406 instructions. Mean calls fell from 1,780.5
to 458.4. Both windows held 1,246,432 live bytes, with zero allocations,
collections or errors. Across five full loops all 12,202,229 strokes
matched in 47,525 frames. The exported GIF matched byte for byte.

On one pinned x86-64 Linux CPU, an initial harness measured a median
paired wall time reduction of 12.17% over 80 pairs. The checked-in
driver measured 13.51% for wall time and 13.49% for thread CPU time
over another 80 pairs of 120 calls per version. The new graph was faster
in 79 of 80 pairs on both clocks. A 20-pair current-versus-current
control measured a 0.70% increase in wall time. These are observations
on this host, with no timing threshold in CI.
