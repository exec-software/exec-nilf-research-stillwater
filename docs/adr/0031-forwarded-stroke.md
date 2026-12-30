# ADR 0031 — Follow a row through a forwarding function

Accepted December 28, 2026.

## Problem

The [direct caller check](0030-stroke-caller.md) works because
`motion` calls `stroke` itself. If all 40 drawing calls share a
helper, the immediate call and its row argument can stay unchanged
while a single pixel moves. Looking up every user of that helper
does not tell us which one executed on the changed visit.

## Decision

Add `--nested` to [the motion checker](../../tools/check_motion.py).
Append `forward_stroke` to a private copy of the landscape. Retarget
the existing calls in `motion` as a checked group before launching
the VM. The helper passes all seven parameters to the original
`stroke` and returns its cursor. Perform the same live open-water
edit and restore as the direct check.

Record two caller levels and verify the retained explanation
against both graph snapshots. The helper must remain unchanged
and forward the row from parameter 5. The outer call must supply
the addition introduced by the edit. Require one changed input
and a complete match on restoration in the same VM.

## Tradeoffs

The test incurs an extra call per stroke and retains more caller
evidence. The shipping renderer and existing checker modes keep
their original graphs. This fixture tests direct parameter
forwarding. A helper that computed a different row would need
other evidence to explain its inputs.

## Verification

Run `python3 -I tools/test_check_motion.py -v` with the pinned SDK.
Use `python3 -I tools/check_motion.py --nested --details` to see
row 171 at frame two, visit 293. Expect call 8 in `forward_stroke`
and one upstream entry for call 159 in `motion`, slot 4 rewired
from node 80 to addition 570. All 1,261 visits must match after
restore and the source on disk must remain unchanged.
See [the SDK example](../../research/sdk.md#follow-a-forwarded-row).
