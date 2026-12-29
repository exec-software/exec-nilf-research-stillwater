# ADR 0023 — Compare the same terrain coordinates across a live edit

Accepted December 28, 2026.

## Problem

The walk advances east on every invocation. Hot reload also advances it.
Consecutive outputs can differ because of movement alone. Starting a
second VM would lose the live state and split the profiler history.

## Decision

Use [NIL-0244](https://github.com/exec-software/exec-nilf/blob/8eaeb8208cade903e8d1ffb7bd6fe25d86f8ea30/docs/design/NIL-0244-live-checkpoints.md)
in `tools/walk.py all --compare-trail`. Capture the mutable global `u`
after startup in each VM. Measure up to 64 points, edit the inline
Hivemind centerline and validate the automatic reload run. Replay the
saved position once, then advance normally. Pair runs 2 onward between
generations 1 and 2. At each boundary check the actual cursor, PID, run,
generation and raw ridge height. Compare both distances across all
three frontends. Report the counts-only profiler's instruction totals
separately for each language.

The first profile attributed 63 of 960 VM instructions to Hivemind's
entry. The Ny and Matrix entries each used 24 of 921. Reuse the current
coordinate and its eastern neighbor in [the graph](../../tools/scratch/step.py)
and share the repeated depth literal. The terrain callees cannot modify
the walker's private coordinate. The graph shrank from 207 to 183 bytes.
The entry now takes 48 instructions and the full probe takes 945.

## Tradeoffs

Paired mode retains the baseline and reads one global per measurement.
The first record arrives after the original walk. Only the cursor is
restored. If future probes depend on additional changing inputs, capture
them as well. Instruction counts describe VM work on this SDK and do
not measure elapsed time. The original and moving walks keep their
existing output format and leave profiling off.

## Verification

Run `python3 -I tools/test_scratch.py -v` and
`python3 -I tools/walk.py all --compare-trail --steps 64` with the pinned
SDK. For position `u` compare `abs(u - 168)` with `abs(u - 184)`. Apply the
same formulas at `u + 8` for the eastern neighbor. Verify all 128 samples
per language. At `u = 184` the trail distance drops from 16 to zero.
Repeat with the prior Hivemind builder to check 15 fewer instructions
per run and identical terrain readings. Include the cursor drift and
disagreement tests, three Djinn entry runs and the normal renderer CI.
