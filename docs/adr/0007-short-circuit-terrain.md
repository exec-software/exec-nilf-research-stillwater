# ADR 0007: Short-circuit trail and pine clearance checks

- Status: Accepted
- Date: 2026-12-27

## Context

Stillwater used strict selection to combine conditions. This evaluated
Matrix's path distance even on rows without steps and for locations where
no pine could grow. Each call follows the inline Hivemind centerline and
calls the shared distance function.

## Decision

Use `all_of` to check rows 44 through 65 before measuring distance from
the trail. For trees, test growth first. When a tree can grow, use
`any_of` to check depth before computing horizontal lookout clearance.
Only a candidate outside the lookout area needs a final trail check.

The [authoring patch](../../research/short-circuit.patch) lowers the deferred
conditions to graph v1 choices. Both desktop and mobile sources come from
the same [drawing functions](../../tools/sculpt.py). The compiler and
runtime need no new opcodes. Each generated module grows by 116 bytes.
The remaining simple comparisons keep their existing strict selection.

## Verification

With seed 37, camera 0 and scale 1, a live VM rendered a warm baseline,
accepted the regenerated desktop graph, then rendered the same scene again.
The two frames had identical TGA bytes. The centerline probe at node 6
reported 164 in both generations.

| Measurement | Original | Short-circuit |
| --- | ---: | ---: |
| Matrix path-distance calls | 17,799 | 3,124 |
| VM instructions | 119,534,140 | 117,952,014 |
| Logical allocation bytes | 90 | 90 |

The development profiler measured fewer instructions. Instrumented elapsed
time rose from 8.30 to 8.84 seconds in this run, so these measurements
do not establish a speedup. Regenerating the graphs can renumber operations
inside the two changed functions. The comparison uses whole-frame totals
and the unchanged centerline probe.

Both modified modules round-tripped through the assembler. All four
embedded tests passed on the VM and native backends. The native renderer
passed the [reference image and scaling checks](../../tools/verify_render.py).
The pinned authoring library regenerated all five modules byte for byte
with both patches applied in [build order](0008-framework-source-units.md#tradeoffs).
