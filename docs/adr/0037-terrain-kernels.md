# ADR 0037 — Generate and execute terrain graphs from scalar functions

Accepted December 29, 2026.

## Problem

The [first NIL trail author](0036-nil-trail.md) could drift from its
scalar reference. It repeated the offset expression in a second set of
graph operations and applied a decorator on only one side. Comparing
a single point would miss most changes to the fold or scatter formulas.

## Decision

Put the four [scalar functions](../../tools/terrain_kernels.ny) in one
module. Annotate each with `@kernel` to derive an editable graph builder.
The [snapshot writer](../../tools/author_trail.ny) emits `trail.hvb`
and `fold.hvb` as private declarations and `contours.hvb` as one public
module containing distance and scatter. The shared intermediate in
scatter and the order of arithmetic in centerline preserve the graph
structure used by the existing editor. Look up the unique origin literal
and edit it between snapshots.

The [driver](../../tools/author_trail.py) works in a temporary directory.
It verifies exact bytes, then compiles a [NIL client](../../tools/compare_kernels.ny)
beside the newly written files. The client compares all four functions
over the inclusive range from −320 to 320. Each live walk gets those
same bytes in its opening buffer. Checkpoint the cursor, move the trail
and restore it, checking the process ID and ridge height on each replay.

## Tradeoffs

The scalar and derived functions now share a source. Retain the independent
[host generator](../../tools/sculpt.py) and its checked-in fixtures to
detect changes in operator order, literal sharing and wire encoding.
The sweep exercises negative, zero and positive coordinates. It is a
sample of the input domain. The two larger drawing graphs use operations
outside the integer subset and continue to use the host builder.

## Cost of ordinary calls

The [profile script](../../tools/profile_kernels.sh) keeps the signature
accessor, source paths and input range fixed. It varies the writer import
and kernel annotations separately. Each executable sums the four scalar
results at each coordinate. No builder runs in this measurement.

The writer originally imported whole I/O and text packages. Loading only
the codec and string utilities reduced the annotated sweep from 614,839
to 417,450 bytes of binary NIL. With the smaller writer the results on
x86-64 Linux were

| Sweep | Binary NIL bytes | VM instructions |
| --- | ---: | ---: |
| Scalar functions | 4,991 | 76,297 |
| Writer imported | 408,298 | 76,311 |
| Four builders available | 417,450 | 76,311 |

The import has a measurable startup and image-size cost. Keep the writer
in tooling so the scene loads the three generated files directly. The
script checks equal results and equal counters for the latter two runs.
Sizes and absolute counts can change with the SDK.

## Verification

With the [matching SDK](../../readme.md#build-the-toolchain), run

```sh
python3 -I tools/sculpt.py --check
python3 -I tools/author_trail.py
python3 -I tools/author_trail.py --native
python3 -I tools/test_scratch.py
sh tools/profile_kernels.sh
```

Expect 65 trail bytes, 73 fold bytes and 218 contour bytes. Each route
must pass 2,564 scalar comparisons. The eastern distance should read
16, 0 and 16 in each of the three language sessions.
