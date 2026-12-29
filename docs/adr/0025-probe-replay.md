# ADR 0025 — Replay each graph stop against a saved reference

Accepted December 28, 2026.

## Problem

A compiler optimization can preserve a rendered image while changing
what a debugger sees. The scratchpad prints only three numbers. At the
default live probe bound, two operations in `fold.hvb` had incomplete
upstream graphs. Comparing those clipped records could miss a change.

## Decision

Use [NIL-0247](https://github.com/exec-software/exec-nilf/blob/516a3c1c3df30ba719ae6ef1d17f09f59809d9a5/docs/design/NIL-0247-live-probe-limit.md)
in `tools/check_probes.py`. Checkpoint `u` at 176, collect one full
profile and replay the same input for each executed graph site.
Move the inline trail in memory and repeat in the original VM. Use
32 nodes and 32 edges per slice. Reject missing stops, clipped graphs,
clipped locals and unexpected readings. For these straight-line graphs,
all producers must be visible when the debugger reaches the root.

Print a compact summary by default. Save graph digests, source locations,
operations and typed debugger values with `--details`. Compare each
generation to its corresponding reference using `--against`. Allow the
process ID, temporary path, program counter, replay sequence and
instruction cost to vary. Keep cost totals available for separate review.

## Tradeoffs

This makes one extra VM run per graph site. Shared producers appear in
more than one trace. A count of visible values includes those repeats.
The reference records intermediate values and should be stored with
the same care as the input. Rebuild it intentionally when changing the
graph itself. Programs with branches can have out-of-scope producers
and need their own visibility checks.

## Verification

Run `python3 -I tools/test_check_probes.py -v`. Save a detailed report,
then compare at `--probe-limit 11`. At 8, the checker stops at
`fold.hvb/phase/9`. At 10, it stops at `fold.hvb/phase/10` because the
return has eleven edges. At 11 and 32, both generations match the
earlier SDK's complete traces. Each has 34 probes, 90 visible values
and 902 instructions in its unprobed sample. Confirm that a changed
value fails comparison, including a change from integer 1 to Boolean
true. Run the three Djinn entries and the ordinary renderer checks.
