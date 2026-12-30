# ADR 0035 — Use Hivemind spans for counted loops

Accepted December 29, 2026.

## Problem

Stillwater's generator built 28 counted loops with a private helper.
That helper duplicated the counter, exit test and increment now
available in the SDK. The TGA writer also needed three local functions
just to copy a header and walk the rows and columns.

## Decision

Import `span` from the pinned Hivemind SDK in [the generator](../../tools/sculpt.py).
Use `with span(start, stop) as i` for the three loops in `save`.
Keep 25 decorated loops, including `fleck` with its editable bound
and hoisted literals. Both forms trace a single body. The generated
graph advances the counter and stops before the upper bound.

## Tradeoffs

The builder needs an SDK that provides both forms. Inline loops
attribute work to lines in `save`. Named callbacks still give the
profiler distinct helpers to rank. Regenerate the source maps because
the Python lines moved. The same five binary sources retain their
node IDs and require no runtime changes.

## Verification

With [the pinned SDK](../../readme.md#build-the-toolchain), run
`python3 -I tools/sculpt.py --check`. All five files must match the
checked-in sources, totaling 35,252 bytes for this revision.

Run `python3 -I tools/test_profile_motion.py MotionOrigins.test_span_origins`.
The water calculation maps to `fleck`. Each of the three TGA loops maps
to its own `with` line in `save`. See the [SDK example](../../research/sdk.md#trace-a-counted-loop).
