# ADR 0021 — Walk the trail from three scratchpads

Accepted December 28, 2026.

## Problem

Looking up a single point through both terrain languages and an inline
graph used to require a new entry function or a full render. A literal
edit could appear to work if the program silently restarted at a new
coordinate. We need to observe both the position and the changed trail.

## Decision

Use [NIL-0240](https://github.com/exec-software/exec-nilf/blob/568f39394ded802939e19c5826c8371b767832e1/docs/design/NIL-0240-scratchpad-entries.md)
for three small executable inputs. Start at `u = 168`, depth 44, seed
37. Read the raw ridge height from Ny and two trail distances from
Matrix. Move the stored coordinate eight units east between the two
distance samples. Keep `main` and the Djinn project entry unchanged
for the real renderer.

[The walk tool](../../tools/walk.py) streams one JSON record per step
from a single live VM. On request it moves the inline Hivemind centerline
by 16 units just before the third step. Only the in-memory copy changes.

## Tradeoffs

The probes measure terrain inputs without drawing a frame. They complement
the renderer and motion checks. Live stepping requires a POSIX host.
The probes share a deliberately small set of imports and fixtures. A
change to the path formula or grid spacing needs a new measurement.

## Verification

Run `python3 -I tools/test_scratch.py -v` against the pinned SDK.
On a strict cold VM, all three programs must print 8, 0 and 8. The next
run prints 10, 8 and 16. After moving the trail, the third prints
10, 0 and 8. Verify one PID with generation and run pairs (1, 1),
(1, 2) and (2, 1). Without the edit, distance increases to 16.

For a Djinn check, use a disposable copy of the project. Select each
probe in `nil.project.nildata` in turn. For Hivemind, write the
builder's `source` bytes to `tools/scratch/step.hvb` first. Run
`.execute/djinn.an run` in the copy and check the three cold values.
Run the normal project CI separately to check the app entry.
