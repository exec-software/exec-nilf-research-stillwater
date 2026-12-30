# ADR 0040 — Build live scene edits once

Accepted December 30, 2026.

## Problem

Every valid reload read and checked the terrain project twice. The first
compiler invocation collected dependencies. The second produced the
image. Changing the palette in both renderers also required individual
graph checks. A total frame time hides the cost of preparing an edit.

## Decision

Use the matched SDK's `production=True` for the palette driver's ramp
and scene buffers. Offer `--production` on the interactive preview and
the Djinn live verifier. Keep analysis-first behavior when the flag is
absent. Use the same VM, inputs, graph probes and frame references.

[The reload benchmark](../../tools/benchmark_reload.py) holds the SDK,
source paths, output path and centerline probe constant. It measures
initial builds separately, alternates order for repeated pairs and
compares the program, dependency digests, probe binding and packets.
It fails if the default path stops taking two compiler calls or the
production path takes more or fewer than one.

## Tradeoffs

Production compilation prunes test bodies before type checking. Run tests
separately. A rejected edit may still trigger a diagnostic pass. Graph
replacement checks remain in the editor. The POSIX benchmark uses the
pinned watcher's private packet builder to isolate preparation time.
It excludes file watching, VM execution and rendering. CPU time counts
child processes only. Host load affects wall time.

## Verification

With the pinned Djinn package selected by `NIL_SDK`, run

```sh
python3 -IB tools/benchmark_reload.py --pairs 6
python3 -IB tools/verify_live.py --djinn --production --native
python3 -IB tools/preview.py --production --headless --frames 1
work="$(mktemp -d)"
python3 -IB tools/author_palette.py --skies "$work/gallery"
```

Verify all six call directions, both inline graphs, seven generations in
one VM, a rejected Matrix edit and recovery. Check all six sky edits
and their frozen sources against the previous revision.
