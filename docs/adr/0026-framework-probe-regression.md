# ADR 0026 — Share the graph checker with other NIL applications

Accepted December 28, 2026.

## Problem

Stillwater combined general debugger replay with checks for a specific
terrain walk. Other applications need the replay logic. We also need
to compare callers in three languages without requiring their entry
graphs or instruction costs to be identical.

## Decision

Use the [framework checker](https://github.com/exec-software/exec-nilf/blob/3de69ff8d284d986fbd8b6a208d921383cac47a3/docs/design/NIL-0248-probe-regression.md)
for capture, completeness checks and typed comparison. Retain the
coordinate, cursor advance, expected readings and trail edit here.
Require all upstream inputs in these straight-line graphs. Keep the
six fields in each generation and supply schema and exit code when
passing a previously saved generation to the SDK.

Use `nilprofile --regress --function phase` to check the shared fold
calculation independently of the caller. Save one Ny reference and
compare both Matrix and Hivemind against it.

## Tradeoffs

The full walk requires the pinned SDK. Old terrain references remain
usable in `tools/check_probes.py`. The general command uses a separate
single-capture format. Selecting one function reduces replay cost and
leaves other functions outside debugger coverage. The whole program
still runs and its output must match. Only `u` is restored.

## Verification

Run `python3 -I tools/test_check_probes.py -v` and the
[README example](../../readme.md#check-every-graph-probe). Expect eight
stops and 32 visible inputs per caller. Compare the full terrain walk
with an earlier detailed report at limit 11. Both generations must
match, covering 68 stops and 180 visible inputs. Limit 10 must reject
the clipped return in `fold.hvb`.
