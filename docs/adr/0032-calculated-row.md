# ADR 0032 — Trace a changed row through arithmetic

Accepted December 28, 2026.

## Problem

The [forwarding fixture](0031-forwarded-stroke.md) passes the row
directly to `stroke`. A helper that calculates its argument can
retain the same expression while one input changes. Following
every input statically would include unchanged values.

## Decision

Add `--arithmetic` to [the motion checker](../../tools/check_motion.py).
In the temporary helper, compute `(y + width) - width`. This keeps
the original row for every stroke while exercising two operations
and a second parameter shared by both. Use the same outer edit,
three measured ticks and restoration sequence as `--nested`.

Ask the SDK to observe arithmetic in the intermediate caller.
Verify the operands and operators from the graph, require the
helper to remain unchanged in both revisions and match the
single changed operand to the edit at call 159 in `motion`.

Use a separate native check to compare the command buffers after
clipping and the final stamped pixels. Compile both temporary graphs
into one program. Stage each independently and use the mobile
rasterizer to test what changes on screen.

## Tradeoffs

The temporary helper costs two additional graph operations per
stroke and the debugger retains extra evidence. The native check
adds a separate compile and requires the fixed seed and camera.
The shipping renderer keeps its original graph. This fixture checks
one integer expression over bounded coordinates. It cannot establish
how another expression behaves on overflow or with missing values.

## Verification

Run `python3 -I tools/test_check_motion.py -v` with the pinned SDK.
Run `python3 -I tools/check_motion.py --arithmetic --details` and
inspect frame two, visit 293. Expect row 171 at `stroke`, one path
through nodes 5, 8 and 9 of `forward_stroke` and the rewire from
80 to 570 in `motion`. Parameter 6, the width, must be absent from
the changed operands. The same VM must match all 1,261 visits after
restoration.

Run `python3 -I tools/verify_motion.py --arithmetic`. Expect only
one changed visible command at tick 3 and a single pixel of the same
color moving down one row at x=378. Compare ticks 2 and 4 as controls.
See [the SDK example](../../research/sdk.md#trace-a-calculated-row).
