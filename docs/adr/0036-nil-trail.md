# ADR 0036 — Author the trail in NIL and replay its edits

Accepted December 29, 2026.

## Problem

The path through the trees comes from a private Hivemind declaration
included by Matrix. A test that regenerates the path with the same
builder could preserve a mistake in its node order or literal encoding.
A moving camera or cursor can also obscure what an edit changed.

## Decision

Keep the [host generator](../../tools/sculpt.py) and add an independent
[Ny author](../../tools/author_trail.ny) using `nil.std.hive`. Get
the graph's input label from a declared signature. Build the offset
with typed record operations and emit the private declaration with
`hive_inline`. Take a second snapshot after moving the origin by 16.
A result decorator translates the reference calculation to world
coordinates. A local closure captures the displacement for the
second reference answer.

The [test driver](../../tools/author_trail.py) requires an exact match
with both the checked-in declaration and the SDK's single-node edit.
It opens one live walk per language. After the initial step it checkpoints
the cursor, samples the next cell, applies the edit and replays from
the checkpoint. It restores the original bytes and replays once more.
The process must stay alive and the ridge height must stay unchanged.

## Tradeoffs

The author needs the [matching SDK](../../readme.md#build-the-toolchain)
and writes two temporary snapshots. The check deliberately fixes the
order of operations as well as the geometry. An equivalent expression
could change graph IDs and requires review. The ordinary renderer and
Android application continue to consume the same five graphs.

## Verification

Run `python3 -I tools/author_trail.py` and repeat with `--native` on an
LLVM build. The 65-byte declaration must match. At depth 44 the center
moves from 168 to 184. At coordinate 184, all three walks must report
distances 16, 0 and 16. Run `python3 -I tools/test_scratch.py` for
the replay checks and `python3 -I tools/sculpt.py --check` to verify all
35,252 bytes of the five generated files.
