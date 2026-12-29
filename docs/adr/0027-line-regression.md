# ADR 0027 — Check the shared terrain calculations on source lines

Accepted December 28, 2026.

## Problem

The higher ridge determines the sampled height. A change in the lower
ridge can leave the printed readings and the walker's final coordinate
unchanged. Both heights are Ny locals. The centerline calculation also
uses a Matrix local that we can check at the point of use.

## Decision

Use [the SDK line checker](https://github.com/exec-software/exec-nilf/blob/25d91d25f3004f1ebb92e6d725706752119e95f3/docs/design/NIL-0249-line-regression.md).
Checkpoint `u` after warmup. Probe the return of `ridges` in `relief.ny`
and the distance calculation in `erosion.matrix`. Locate each statement
by its unique prefix in tests. Compare one Ny reference with the
Matrix and Hivemind callers. Keep graph checks separate.

In a live Hivemind walk, increment the lower eastern ridge by one,
compare against the original checkpoint and restore the source. Require
the debugger to identify the changed `east` local and match again in
generation three. No on-disk guest files change.

## Tradeoffs

The two selected stops cover eight first-hit local previews. An edit
that moves a statement may require new coordinates for saved references.
Only `u` resets during replay. Different callers can spend different
instruction counts reaching the same values.

## Verification

Run `python3 -I tools/test_check_probes.py -v` and the
[two-caller example](../../readme.md#catch-a-change-that-leaves-the-landscape-unchanged).
All three callers should move from 176 to 184 and print 10, 8 and 16.
The hidden edit changes `east` from −38 to −37 and leaves `west` at 10.
The comparison should identify `relief.ny:20` and `east`.
