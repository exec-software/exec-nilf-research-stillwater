# ADR 0022 — Compare terrain readings at each live boundary

Accepted December 28, 2026.

## Problem

The probe had to keep two file handles in sync to read three numbers.
Comparing the languages required separate invocations and matching the
right generation and run by hand. A partial line could be misleading
when a probe starts printing more information.

## Decision

Use [NIL-0242](https://github.com/exec-software/exec-nilf/blob/c21e977eb9b771332fb188208c7d9c7e66672aa5/docs/design/NIL-0242-live-stdout.md)
with `stdout_limit=256`. Check the exit status, total byte count and
truncation flag before accepting three signed decimal readings. Request
`all` to run one [scratchpad](0021-terrain-scratchpads.md) per language
and compare generation, run, height and both distances before emitting
one JSON record. Stop on a process change or unequal result and close
all three sessions. Keep the existing single-language output format.

## Tradeoffs

Three live VMs use more memory than a single probe. Stepping them in
order makes divergence easy to locate. Use the motion benchmarks for
timing. The bounded capture is enough for the three integer
values. A new output format requires a corresponding decoder change.

## Verification

Run `python3 -I tools/test_scratch.py -v`. Exercise malformed, truncated
and missing data and a deliberate disagreement on step two. Run
`python3 -I tools/walk.py all --steps 64`, then repeat with `--move-trail`.
Each walk keeps three distinct, stable PIDs. On the original path, distance
is eight times the zero-based step. From step three onward, the edited
path is 16 units closer. The ridge heights must agree between walks.
Check the standalone Djinn entries and regenerate the five application
graphs with `python3 -I tools/sculpt.py --check`.
