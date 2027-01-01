# Hivemind

For Stillwater, start with the [pinned framework build](../readme.md#build-the-toolchain).
The [Hivemind unit](https://github.com/exec-software/exec-nilf-hive/tree/eb9ccd020a9d1a30b0e31cab15922594bb95c796)
contains the authoring and live profiling APIs. The two patches in this
directory document the [earlier toolchain](../docs/adr/0008-framework-source-units.md).

The [full-color motion archive](../docs/terrain.md#archive-the-animation)
uses `hive.views.pack_video` with a stream of image graphs. Keep an
`AssetView` open on the pinned archive to query `pixel(frame, x, y)`.
Each selection reports the original bytes and every graph page it touches.
For an edit, `replace` returns the new archive root. Pass the selection
from the new view to the original selection's `replay` method to check the
change, stale-pin refusal and restoration inside one live VM.

The [water fleck watch](../docs/terrain.md#watch-a-water-fleck) uses
`visit_matches` to check the observed row and write cursor. Then
`Selection.watch` verifies the drawing record and final displayed
pixels. The debugger counts visits from one. Asset coordinates and
record indexes start at zero.

The [offline writer trace](../docs/terrain.md#trace-pixels-after-the-vm-exits)
uses `compare_visits(..., retain=True)` to keep the edited reference in
the same run. `hive.provenance` reopens the saved pixels and commands.
It lists observed writes and reports gaps when no writer was recorded.

[Offline media tracks](../docs/terrain.md#follow-a-stroke-across-text-sound-and-pixels)
use `Provenance.fork()` to add a cue sheet and a stereo diagnostic track
to a new capture. `book.related` follows a selection to all of its
writers' recorded effects. Specify a coordinate format for any output
you want to navigate. `AssetView.at` identifies the scalar containing
a byte and returns `None` for headers, padding and line breaks.

[Incremental motion checks](../docs/terrain.md#rebuild-only-the-affected-ranges)
use `hive.incremental.recompute` for fixed cue and PCM ranges.
`DataArchive.replace_many` batches the actual repaint after the host
accounts for both the old and new stroke positions. The SDK planner
can preview fixed-layout dependencies offline.

The [interactive track preview](../docs/terrain.md#preview-stroke-edits-in-one-session)
keeps a `hive.data_session.DataSession` open over the original tracks.
Use `bind` for recorded inputs and `patch` for unobserved scratch edits.
After an edit, select the new cue from the current view before tracing it.

The [stroke editor](../docs/terrain.md#edit-a-stroke-and-inspect-the-pixels)
passes a terminal projection to `DataSession`. A callback supplies the
frame edits and the current map of visible strokes. Capturing with
`--with-background` keeps the bytes needed to restore exposed pixels.
The Tk editor and the JSON lines driver share the same requests.

The [native comparison](../docs/adr/0053-native-graph-queries.md)
uses the same SDK's `hivepick` and `hive.zip`. The framework command
`./djinn package --workload ai` also packages both files with a VM
build and the freestanding span function. Use that extracted directory
for the checker's `--sdk` argument. Recording a fresh capture still
requires the full SDK.

The [production preview](../docs/adr/0040-production-reload.md) passes
`production=True` to `LiveSession` through Djinn. The [palette driver](../tools/author_palette.py)
does the same for `LiveBuffer`. Both require a compiler that emits
`nil.dependencies.v1` and an SDK host that confirms the mode on startup.
Keep the default for edits that should also check test bodies.

The [live motion experiment](../docs/terrain.md#profile-the-animation)
uses `vm.profile(frames=120, group="function", paired=True)` to compare the same
animation ticks across an in-memory graph edit. See
[the generator](../tools/sculpt.py) for the deferred sail helper and
checked `writer` used to emit four-element drawing records.

The [graph comparison](../docs/terrain.md#compare-two-motion-graphs) pairs
`Source.eager_calls("motion")` with `vm.profile(group="target")` to
locate strict selections and count actual calls before and after an edit.
`bright.choose(lambda: warm(), lambda: cool())` runs only one color
calculation in the VM. `bright.select(warm(), cool())` runs both.

In [the terrain update](../docs/terrain.md#replay-a-terrain-update),
`all_of_values(depth < 83, alt > 0)` combines two comparisons that are
safe to run every time. Each comparison runs once. Use `all_of` with
a deferred second check when the first condition protects a lookup,
a division or a call. The same distinction applies to `any_of_values`
and `any_of`.

The [generator profile](../docs/terrain.md#trace-a-hot-line-to-the-generator)
uses `trace_origins` to associate graph operations with helpers. Follow a
node with `--origins MAP` or find IDs with `OriginMap.find`. Compare
`vm.profile(group="origin")` with `vm.profile(group="helper")` when an
edit moves lines. A map describes the builder at the time it ran.

With `paired=True`, read `report["paired"]["groups"]` to rank work added
and saved on individual runs, including shifts that cancel in the mean.
In an origin comparison the driver also queries `group="helper"` and
exposes that second ranking in `paired.helpers`. The
[water experiment](../docs/adr/0019-water-paths.md) shows how the mask
scan can cost more on some ticks while the full scene costs less on all.

Keep the completed receipt and follow a group's `max_run` back to the
same tick on each side of a reload. Use
`receipt(frames=1, end_run=n, paired=True, group="helper")` or
increase `frames` for context leading up to that tick. The query
reads the retained summaries without rerunning the app. An evicted
endpoint fails explicitly. Check the returned frame count for a short
prefix. The [visible run experiment](../docs/adr/0020-visible-runs.md)
uses the same API for `--focus-run peak`.

`NodeCosts` collects actual work by node over one generation. Feed it
the receipt after each measured rerun and call `costs.at(hotspot)` on
the matching line report. The [motion driver](../tools/profile_motion.py)
keeps only the active revision's node totals. Use `costs.operations(hotspot)`
to rank repeated operations across the entire line. The separate
`remainder` from each query reconciles its own ranking. This exposed
repeated selections in the checked span writer. The generator now uses
`writer(out, STROKE, start=at, short_circuit=True)` to stop validation
at the first failure. Its arguments have already been evaluated.

Use `@fn(share_literals=True)` to reuse visible integer and Boolean operands.
When one number needs a separate edit, give it its own ID with
`current()(value)`, as the water loop does for its 340 flecks.
The water loop also opts into `@loop(hoist_literals=True)` through
`span`. Implicit integer and Boolean operands are bound once before
iteration. The [paired experiment](../docs/terrain.md#measure-the-water-loop)
checks instruction deltas at each tick and times native motion separately.

Hivemind is a binary source frontend for NIL. A module is a stream of
declarations in a `.hvb` file. A function can contain a graph of numbered
operations or a tree of source constructs. Both use the same checker,
import resolver, VM, debugger and native backend as Ny and Matrix.

The useful unit of work for an agent is often one value, call or diagnostic.
The graph preserves those identities. A client can ask who uses a value,
read a compact slice of a live frame, or insert a computation on one
input without reconstructing the surrounding source. The on-disk file
contains data and operations. The Python API is one optional producer.

## Try a scratchpad

Keep an explicit entry for the renderer. For a probe, put operations at
file scope in [Ny](../tools/scratch/step.ny) or [Matrix](../tools/scratch/step.matrix).
The [Hivemind probe](../tools/scratch/step.py) passes imports and named
state to `scratchpad`. Use `bytes(pad)` for a file or give the completed
pad directly to `LiveBuffer`. The wire graph has an ordinary `main`.

```python
from hive import scratchpad, show, state

u = state("u", "i32", 168)
with scratchpad(u) as pad:
    show(u.v)
    u.v = u.v + 8
```

In one live buffer, `live.wait()` completes the run that prints 168.
`live.vm.rerun()` prints 176. A compatible edit preserves `u`. Freezing
the source and starting a new VM starts the walk at 168 again. Try
`python3 -I tools/walk.py hive --move-trail` from the Stillwater root
to see the measured terrain change on the third step.

Pass `stdout_limit=256` to `LiveBuffer` or `LiveSession` to capture
the guest's first 256 stdout bytes at every live boundary. A completed
`frame = live.wait()` or `frame = live.vm.rerun()` includes `stdout`
as bytes, `stdout_bytes` as the full count and `stdout_truncated` as a
flag. [The walk](../tools/walk.py) rejects truncated output and requires
three integer lines. `python3 -I tools/walk.py all --move-trail` compares
the same step in each language before printing it. Use `stdout=` instead
when the application needs an uninterrupted stream.

## Replay the same input

With a live walk paused after its first run, `u` holds the **next**
coordinate. Save it before measuring. Applying an edit runs the guest
once automatically. The following compares run 2 in both revisions.

```python
from nil_paths import sdk_root
from walk import open_walk, shift

with open_walk(sdk_root(), "step.hvb", profile="counts") as live:
    live.wait()
    vm = live.vm
    mark = vm.checkpoint("u")
    assert mark["u"] == 176
    before = vm.rerun()
    shift(live)
    after = vm.replay(mark)
    assert before["stdout"] == b"10\n8\n16\n"
    assert after["stdout"] == b"10\n8\n0\n"
    costs = vm.profile_frames(frames=1, end_run=after["run"], paired=True)
```

Run the example with `tools` and the pinned `hive.zip` on the import path.
For a longer walk, `python3 -I tools/walk.py all --compare-trail --steps 64`
checks the actual cursor after each sample. It queries one pair at a time
by run number and reports instruction counts by language. See [ADR 0023](../docs/adr/0023-replay-trail.md).

Add `group="file"` to the `profile_frames` call or pass `--by-file` to
the walk. The SDK ranks `costs` and `costs["previous"]` independently.
For either window, sum each entry's `total` in `hotspots`, then add
`remainder` and `unattributed` to recover the exact window `total`.
`remainder` covers groups below the ranking limit. `unattributed` covers
work without a group. The walk labels this last value `<vm>` and rejects
a truncated ranking so every file appears. A file with unchanged cost
can appear on both sides even when it is absent from `changes`.
See [ADR 0024](../docs/adr/0024-instruction-costs.md).

Checkpoints are local to a running session. Store only the mutable
globals you need. Other state keeps advancing, and the program's I/O
will occur again. A frozen project contains source bytes only.

## Inspect every input to a graph operation

Use `probe_limit` on a `LiveBuffer` or `LiveSession` to bound both
the upstream nodes and their edges. The default is eight of each.
For the next example use the same import path as the replay example.

```python
from nil_paths import sdk_root
from walk import open_walk

with open_walk(sdk_root(), "step.hvb", profile="counts", probe_limit=32) as live:
    live.wait()
    vm = live.vm
    mark = vm.checkpoint("u")
    vm.replay(mark, source=live.source("fold.hvb").path, probe=("phase", 10))
    hit = vm.probe
    assert hit and not hit["truncated"] and not hit.get("locals_truncated")
    assert (len(hit["nodes"]), len(hit["edges"]), len(hit["values"])) == (10, 11, 9)
```

The debugger stops before the root executes, so only the nine producers
have values. `truncated` means the slice exceeded its node or edge
limit. `locals_truncated` means the VM clipped the locals. The first
can be addressed by opening the session with a larger bound, up to 128.
Neither setting changes the profile query's ranking limit.

Run [the full comparison](../tools/check_probes.py) to repeat the check
for all executed sites. `--details` records the graph digests, source
locations, values and file costs. Keep these reports private when
working with sensitive data. `--against` names the first differing
generation, field and site where available. See [ADR 0025](../docs/adr/0025-probe-replay.md).

The [shared checker](../docs/adr/0026-framework-probe-regression.md)
also works on a single parked session. Use `capture_probes(live.vm, mark,
function="phase", require_all=True)` to select the eight stops in the
fold graph. Compare this record with `compare_probes(current, saved)`.
A `ProbeMismatch` identifies the generation, field and optional site.
Each call to `capture_probes` executes one discovery run and one replay
per site. Save the same inputs before each replay and use a workload
whose external effects can safely repeat. The last probe stays selected.

The [command-line example](../readme.md#check-every-graph-probe)
uses `nilprofile --regress`. Its single-run reference includes the
schema and exit status. The application wrapper retains its own
two-generation envelope for previously saved terrain checks.

### Replay Ny and Matrix locals

Use `capture_lines` with a parked VM to inspect both languages from
one Hivemind entry. From the Stillwater root with `NIL_SDK` and
`PYTHONPATH` set, run the following in Python.

```python
from hive import capture_lines, compare_probes
from tools.walk import open_walk, sdk_root

with open_walk(sdk_root(), "step.hvb", profile="counts") as live:
    live.wait()
    mark = live.vm.checkpoint("u")
    stops = [("relief.ny", 20), ("erosion.matrix", 17)]
    before = capture_lines(live.vm, mark, lines=stops)
    assert before["matching_probes"]["relief.ny:20"]["locals"]["east"] == -38
    assert before["state"]["u"]["after"] == 184
    compare_probes(capture_lines(live.vm, mark, lines=stops), before)
```

`open_walk` keeps all sources next to the entry in a private buffer.
The [file-based commands](../readme.md#catch-a-change-that-leaves-the-landscape-unchanged)
use paths relative to `tools/scratch`. A `ProbeMismatch` can identify
a differing `local` as well as the site. The debugger samples the first
hit per line and bounds aggregate previews. Checkpoint text uses hex
bytes. Treat detailed line references as private guest data.

### Trace a water stroke

[The motion checker](../tools/check_motion.py) uses the same cooperative
loop as the animation profiler. It starts a `LiveBuffer` with
`profile="counts"`, `stdout_limit=256` and `probe_hits=8`. After the
first boundary, the essential call is

```python
from hive import capture_trace

trace = capture_trace(live.vm, source="landscape.hvb", probe=("stroke", 8),
                      frames=3, timeout=120)
second = trace["frames"][1]
assert second["probe_count"] == 413
assert second["hits"][2]["values"]["5"] == 179
```

The trace takes exactly three warm runs. The checker splices a change
into the caller, waits for the new revision's first boundary and
records the same three ticks. `compare_probes(edited, before)` raises
`ProbeMismatch` with `frame=2`, `hit=3` and `local="5"`. The graph
input is the `y` parameter. Restoring the first snapshot produces
generation three in the same VM.

The debugger counts repeated visits to the first matching instruction
per run. The first eight previews cannot show a change confined to
later stroke values. A change in the total visit count is still visible.

### Compare every water stroke

Run `python3 -I tools/check_motion.py --all-visits` to move a single
open-water fleck in memory. Set `probe_stream=True` in place of
`probe_hits=8` when opening the buffer. After the warmup, use the
following calls with the scene and `move_fleck` helper from
[the checker](../tools/check_motion.py).

```python
from hive import capture_visits, compare_visits

reference = capture_visits(live.vm, source="landscape.hvb", probe=("stroke", 8),
                           frames=3, timeout=120)
live.push("landscape.hvb", move_fleck(scene, all_visits=True), timeout=360)
edited = compare_visits(live.vm, reference, max_differences=1, details=True, timeout=120)
assert edited["counts"] == [429, 413, 419]
assert edited["difference_count"] == 1
change, = edited["differences"]
assert (change["frame"], change["hit"], change["actual"]) == (2, 293, {"5": 171})
live.restore(reference["generation"], timeout=360)
assert compare_visits(live.vm, reference, timeout=120)["matched"]
```

The reference holds fingerprints of visible inputs. Keep it private.
The SDK compares each new visit by frame and position. With
`max_differences=1` it counts every difference and keeps only the
first. `details=True` includes current values for changed inputs,
so the checker can show the new row without retaining the other
1,260 observations.

### Trace the stroke caller

Run `python3 -I tools/check_motion.py --explain`. To ask for the
same evidence in Python, add `probe_caller=True` alongside
`probe_stream=True` when opening the buffer in the example above.
After comparing the edited scene, inspect the retained difference.

```python
trace = edited["differences"][0]["explanation"]
assert trace["status"] == "traced"
assert trace["caller"] == {"file": "landscape.hvb", "function": "motion", "id": 159}
origin, = trace["origins"]
assert origin["path"] == [5, 8]
argument = origin["argument"]
assert (argument["slot"], argument["before"], argument["after"]) == (4, 80, 570)
assert argument["kind"] == "rewired" and argument["operator"] == "+"
```

The VM identifies the caller on that visit. Node IDs belong to
their own functions. In `motion`, call 159 reads the new addition
at node 570 in place of the row at node 80. Argument slots start
at zero, so slot 4 feeds parameter 5 in `stroke`. That parameter
flows directly into node 8. The [checker](../tools/check_motion.py)
compares this evidence with `scene.diff(candidate)` after restoring
the original scene. It needs no extra animation tick. The numbers
in `before` and `after` identify producers. Use `--details` to
include the changed value.

On seed 37 the three frames reach 40 different call sites. A
native check of the same edit gives a useful distinction. The
293rd `stroke` invocation in frame two writes drawing command
167 of 277. Clipping and the foreground mask can discard a stroke
or split it into several visible spans. The final raster moves
one pixel from `(378, 170)` to `(378, 171)`.

### Follow a forwarded row

Run `python3 -I tools/check_motion.py --nested --details`. The checker
adds a forwarding function to a temporary copy of `landscape.hvb`
and uses `Source.edit` to redirect all 40 calls in `motion` to it.
The existing `stroke` implementation and its probe stay in place.
For this comparison, open the buffer with `probe_stream=True`,
`probe_caller=True` and `caller_depth=2`. Inspect the same retained
difference after the live edit.

```python
trace = edited["differences"][0]["explanation"]
assert trace["caller"] == {"file": "landscape.hvb", "function": "forward_stroke", "id": 8}
origin, = trace["origins"]
assert origin["argument"] == {"slot": 4, "before": 5, "after": 5,
                              "kind": "same_source", "op": "param"}
outer, = origin["upstream"]
assert outer["caller"] == {"file": "landscape.hvb", "function": "motion", "id": 159}
assert outer["argument"] == {"slot": 4, "before": 80, "after": 570,
                             "kind": "rewired", "op": "binary", "operator": "+"}
```

The value changed even though the helper still forwarded parameter
5. The next caller explains where the new value came from. The two
nodes numbered 8 have distinct roles. One calls `stroke` inside
`forward_stroke`, the other reads the row inside `stroke`. Keep the
function name with each ID. The checker verifies both connections
against the source snapshots without advancing another tick.

### Trace a calculated row

Run `python3 -I tools/check_motion.py --arithmetic --details`.
This variation uses the same 40 outer calls. In the private helper,
the fifth argument to `stroke` now comes from `(y + width) - width`.
Enable `probe_arithmetic=True` along with `caller_depth=2`,
`probe_caller=True` and `probe_stream=True` for both revisions.

```python
trace = edited["differences"][0]["explanation"]
assert trace["caller"] == {"file": "landscape.hvb", "function": "forward_stroke", "id": 10}
origin, = trace["origins"]
assert origin["argument"] == {"slot": 4, "before": 9, "after": 9,
                              "kind": "same_source", "op": "binary", "operator": "-"}
operand, = origin["operands"]
assert operand["kind"] == "value_changed" and operand["path"] == [5, 8, 9]
outer, = operand["upstream"]
assert outer["caller"]["function"] == "motion" and outer["caller"]["id"] == 159
assert (outer["argument"]["before"], outer["argument"]["after"]) == (80, 570)
```

Parameter 5 feeds addition 8 and subtraction 9 in `forward_stroke`.
Parameter 6 feeds both operations too. A separate probe at the
subtraction found 18 distinct widths across the three frames.
On visit 293 of frame two the width stayed at 1, the row went from
170 to 171 and the sum went from 171 to 172. Only the row belongs
in `operands`. The checker verifies the expression directly against
the helper graph and requires the same helper in both revisions.

To check what reaches the screen, run
`python3 -I tools/verify_motion.py --arithmetic`. It compiles the
original and edited graphs into one native program and gives each
its own stage, mask and drawing buffer. At tick 3 the drawing change
is command 167 of 277. The live probe counted 413 visits including
strokes rejected before drawing, which explains the different
ordinal. The [pixel check](../tools/motion_pixel.ny) stamps both
buffers with the mobile rasterizer. It requires the same color to
move from `(378, 170)` to `(378, 171)`, every other pixel to match
and identical stroke lists on ticks 2 and 4.

### Trace a returned row

Run `python3 -I tools/check_motion.py --returns --details`. This adds
`probe_returns=True` to the arithmetic session above. The wrapper now
calls `stroke_coordinate(value, width)` once for the row and once
for the column. Each call returns `(value + width) - width`. At
`stroke` both calls have finished. The same return instruction
produced both results.

```python
trace = edited["differences"][0]["explanation"]
origin, = trace["origins"]
assert origin["argument"] == {"slot": 4, "before": 8, "after": 8,
                              "op": "call", "kind": "same_source"}
returned = origin["returned"]
assert returned["site"] == {"file": "landscape.hvb", "function": "stroke_coordinate", "id": 5}
assert returned["root"] == 4
operand, = returned["operands"]
assert operand["path"] == [1, 3, 4]
assert operand["argument"] == {"slot": 0, "before": 5, "after": 5,
                               "op": "param", "kind": "same_source"}
outer, = operand["upstream"]
assert outer["caller"]["function"] == "motion" and outer["caller"]["id"] == 159
assert (outer["argument"]["before"], outer["argument"]["after"]) == (80, 570)
```

The `stroke` call takes its fifth argument from call 8 in
`forward_stroke`. Inside `stroke_coordinate`, parameter 1 reaches
addition 3 and subtraction 4, which supplies return 5. Its first
argument came from parameter 5 in `forward_stroke`. The later call
9 supplies the column.

A separate probe at subtraction 4 observed 858, 826 and 838 visits.
In frame two, stroke 293 corresponds to coordinate visits 585 and 586.
On visit 585 the row changed from 170 to 171. On visit 586 the
column stayed at 378. The width stayed at 1 for both calls.
Restoring the graph matched all 2,522 coordinate visits. The live
checker needs only the original stroke probe. Run
`python3 -I tools/verify_motion.py --returns` for the native pixel
comparison.

### Trace a chain of returns

Run `python3 -I tools/check_motion.py --chain --details`. On this
temporary graph `stroke_coordinate(value, width)` returns
`stroke_axis(width, value)`. Both invocations of `stroke_coordinate`
use the same call node 3. The outer call site distinguishes the row
from the column.

Keep the live buffer options from the returned row example and
add `return_depth=2`. The two depth settings count different things.
`caller_depth=2` covers `forward_stroke` and `motion` on the live
stack. `return_depth=2` covers `stroke_coordinate` and `stroke_axis`
after both have finished. With only one return level on this graph,
the SDK reports `partial` and stops at `unsupported_operation`.

The checker places the SDK explanation at `change.explanation` in
its JSON output. In the result of `compare_visits`, read it from
the first difference.

```python
trace = edited["differences"][0]["explanation"]
assert trace["status"] == "traced"
origin, = trace["origins"]
assert origin["argument"]["after"] == 8
coordinate = origin["returned"]
assert coordinate["site"]["function"] == "stroke_coordinate"
call, = coordinate["operands"]
assert call["op"] == "call" and call["path"] == [3]
axis = call["returned"]
assert axis["site"]["function"] == "stroke_axis"
operand, = axis["operands"]
assert operand["path"] == [2, 3, 4] and operand["argument"]["slot"] == 1
forward, motion = operand["upstream"]
assert forward["caller"]["id"] == 8 and forward["argument"]["slot"] == 0
assert motion["caller"]["id"] == 159
assert (motion["argument"]["before"], motion["argument"]["after"]) == (80, 570)
```

A separate probe at subtraction 4 in `stroke_axis` observed 858,
826 and 838 visits. In frame two, visit 585 carried the row from
170 to 171 and visit 586 kept the column at 378. Width stayed at 1
in both calls. All 2,522 visits matched after restoration. The live
checker gets its explanation from the single probe at `stroke`.
Run `python3 -I tools/verify_motion.py --chain` to check the pixels.

## Author a function

From Stillwater, follow the [Djinn build](../readme.md#build-the-toolchain)
and set `PYTHONPATH="$NIL_SDK/hive.zip"`. The archive contains
the Python API and the compiler's wire table. Python is optional when
compiling existing binary source.

```python
from pathlib import Path
from hive import fn, show, unit

@fn
def polynomial(x):
    return (7*x+3)*x+1

@fn
def main():
    show(polynomial(5))
    return 0

Path("demo.hvb").write_bytes(unit(polynomial, main))
```

With the SDK tools on PATH, the following commands print 191, then inspect
the coefficient and its consumer. The last command checks the edit and
creates a sibling file. Compiling that file gives 241.

```sh
nilcompiler --no-bundle demo.hvb -o demo.nil
nilinterpreter demo.nil
python3 -m hive demo.hvb polynomial 2
python3 -m hive demo.hvb polynomial 2 --int 9 -o changed.hvb
```

A decorated body executes once, at construction time, with symbolic
arguments. Subsequent calls emit NIL calls. Python runs the trusted
builder. NIL runs the resulting program. No Python interpreter, text source
or Python bytecode goes into the application. Unannotated arguments and
value-returning functions default to i32. A missing result defaults to void.
Write a NIL type as a string annotation, for example `x: "i64"` and
`-> "i64"`. Use `@fn(public=True)` for module exports.

Operations on host literals alone fold in Python. Use `current()(6) * 7`
to keep both literals independently editable. Runtime branch and loop
bodies are callbacks to `branch(test, yes, no)` and `loop(body)`.
A symbolic value cannot be a Python condition. `select` takes two already
computed values. Use `choose(test, yes_fn, no_fn)` for lazy evaluation.
Both callbacks are traced, then NIL evaluates only the selected arm.
Use `ret(value)` for an early return in a statement branch. Each arm of
a choice must yield one result. Its local IDs stay inside that arm.

```python
from hive import alloc, cell, fn, free, ref, show, unit

@fn
def swap(a: ref, b: ref):
    a.v, b.v = b.v, a.v

@fn
def main():
    a, b = cell(3), cell(8)
    swap(a, b)
    p = alloc("i32", 2)
    p[0], p[1] = a.v, b.v
    show(p[0]*10+p[1])
    free(p)
    return 0

program = unit(swap, main)
```

Each `.v` access is a distinct read or write. Passing a cell forwards the
reference. `Graph` exposes the same primitives with explicit handles and
regions. Use `call` for a returned value and `invoke` to discard a result.
The checker rejects a binding of a void call before code generation.

### Trace a counted loop

In [`save`](../tools/sculpt.py), the SDK traces one copy of the
following body. NIL copies the 18 header bytes at runtime. The next
two spans nest to write the rows and columns at the requested scale.

```python
with span(0, 18) as i:
    out[i] = header[i]
```

Import `span` from `hive` and use it inside an `@fn` body. The stop
bound is exclusive and can be a graph value such as the image width.
Use the decorator form when the loop deserves its own name in a
profile. In `motion`, `@span(0, current()(340), hoist_literals=True)`
on `def fleck(i)` keeps the iteration limit editable and attributes
the body to `fleck`. Regenerate source maps after editing the builder
even when all graph bytes match. See [ADR 0035](../docs/adr/0035-sdk-spans.md).

## Structured values and tests

```python
from hive import array, check, choose, fn, record, struct, test, tuple_, unit

@fn
def area(i):
    rows = array(tuple_(3, 4), tuple_(6, 8))

    def product():
        a, b = rows[i].unpack(2)
        point = struct("Point", x=a, y=b)
        return point.field("x") * point.field("y")

    return choose(i == 1, product, lambda: 0)

@test("bounds")
def bounds():
    check(area(1) == 48)
    check(area(20) == 0)

source = unit(record("Point", x="i32", y="i32"), area, bounds)
```

Use `array(kind="i32")` to give an empty array an element type.
`format_text("x=", x, " y=", y)` combines raw spans with runtime values.
The compiler never scans a graph text field for interpolation delimiters.
Call a function by keyword, for example `delta(b=3, a=8)`, or pass type
arguments with `identity.of("i64")(x)` for a function declared with
`@fn(generics=["T"])`. See the points example in `samples/generate.py`.

Each `@test` has an independent ID space and is discoverable by `niltest`.
In the editor, the name of the test above is `test:bounds`. Duplicate
descriptions require disambiguation in source. Normal compilation skips
running tests. Use `niltest run --target all program.hvb` to exercise both
the VM and native routes with a native-capable SDK.

## Memory, faults and native code

```python
from hive import borrow, fn, move, owned, scope, show

@fn
def main():
    p = owned("i32", 1)
    p[0] = 40

    def update():
        view = borrow(p, mutable=True)
        view[0] = view[0] + 2

    scope(update)
    final = move(p)
    show(final[0])
    return 0
```

An owner releases its buffer at scope exit. The checker rejects use of
`p` after the move, reads of `p` during the exclusive borrow, or explicit
`free(final)`. Use `borrow(p)` for a shared read-only view. NIL currently
supports local owned buffers of i32, i64 and u8 elements. Raw pointers
from `alloc` still need `free`.

Use `attempt(body, [("Fault", handle), (None, fallback)], cleanup=finish)`.
The two handlers each receive one value. The catch-all binding is opaque.
`raise_(struct("Fault", code=19))` raises a typed fault, and `rethrow()`
forwards the innermost handled fault. Cleanup also runs across returns.
Use `asm(target, template, *inputs, output=cell_ref)` for the native-only
bounded inline assembly subset. Inputs and the output cell hold i64.
The NIL checker validates the target and instruction template.

## Bytes, markup and structured data

Pass bytes directly, for example `show(Path("message.txt").read_bytes())`.
An embedded quote, backslash or newline needs no source-language escape.
The wire preserves arbitrary bytes, including NUL. Native NIL text still
has a NUL restriction. For binary I/O use the standard library's byte APIs.

The `hive.hvb` module constructs binary syntax trees. For example,
`markup("<p>", ref("message"), "</p>")` uses that module's identifier
constructor. NIL derives text, attribute and URL escaping from the document
structure. The source format stores literal spans separately from holes.
Tree constructors also include `fn`, `named`, `query`, `tuple_`, `unpack`,
`interpolate`, `asm`, `annotation`, and `ensures`. A single `unit` can
contain both tree and graph declarations. See `samples/generate.py` for
a typed fault with a handler and cleanup, and a complete grid traversal.

## Interoperate

A source import uses the standard NIL module path. For example,
`unit(module("client"), link("geometry"), main)` can call a public function
with `call("geometry::area", width, height)`. Ny and Matrix can import public
functions from Hivemind the same way. The `samples/interop` chain tests all
six directions through independently loaded modules.

For handwritten NIL, `step = nil_import("step", [("x", "i64")], "i64")`
declares a typed callable. Include the declaration in the unit. Supply its
definition at link time. A handwritten consumer imports the graph function
with a bare `@nil_import` and a matching empty signature. From a checkout,
with the tools on PATH, run the two-way example as follows.

```sh
nilcompiler --no-stdlib --no-bundle hive/samples/nil_interop/bridge.hvb -o bridge.nil
nillinker --bind-nil bridge.nil hive/samples/nil_interop/driver.nil.in -o driver.nil
nilinterpreter driver.nil
```

Expected output is 50 and 30000000008 on separate lines. The binder
accepts text or binary executable NIL. Use `--emit-binary-nil` for binary
output. Pass a bound module to `nilassembler` and the ordinary native
linker for native execution. Declare each cross-module call explicitly.
Only the first input can own schemas and test metadata. This is a typed
binding step. It does not promise machine-code inlining. An unbound
import cannot execute on the VM or pass native lowering. The binder verifies
declared signatures. Runtime-selected calls and the types of arbitrary raw
stack values remain backend checks.

## Inspect and change a program

```python
from hive import Binary, Call, Rejected, Source
from hive.debug import probe

src = Source("demo.hvb")
assert src.literal_ids("polynomial", 7) == (2,)
coefficient = src.node("polynomial", 2)
callers = src.users("polynomial", 2)
snapshot = probe("demo.hvb", "polynomial", 3)
try:
    candidate = src.edit_literal("polynomial", 7, 9)
except Rejected as error:
    print(error.diagnostics)
else:
    candidate.save("variant.hvb")
```

For a regenerated scene, try
`python3 -m hive code/terrain/trail.hvb centerline --find-int 164`.
The result contains the current IDs in wire order. The Python lookup
matches encoded types, so true, integer one and real one are distinct.
A checked literal edit requires exactly one match. Use an explicit
`src.edit(function, {node_id: value})` if the constant occurs twice.
When a whole function changes, [compare costs by function](../docs/terrain.md#profile-the-drawing-loop).

`Source` indexes the actual bytes using `nilassembler --hvb-dump`.
A change set supports scalars, `Binary("+", left_id, right_id)` and
`Call("other_target")`. Replacements retain the node ID and may change
encoded length. Checking uses the compiler's raw stdin route and the original
import path. A failed check leaves the file untouched. Saving in place checks
the original snapshot and uses atomic replacement. This is not a lock against
a concurrent writer between the final check and rename. A new sibling name
is created exclusively. The CLI previews changes unless given `-o` or
`--apply`. Use `--raw FILE` for uninterpreted literal data.

`probe` compiles a fresh debug artifact and reads the VM immediately before
the selected instruction. Probe a consumer to see a producer's result.
The same API accepts `source="imported.ny", line=12` or a Matrix path.
A probe runs the program up to the stop, so its earlier side effects happen.
Source mapping uses one-based byte positions for HVB and one-based lines
for Ny and Matrix. Diagnostics instead use zero-based byte offsets.

## Ask for the smallest useful context

With the SDK on PATH and `PYTHONPATH` set, run these from the example root.

```sh
python3 -m hive hive/samples/05-points.hvb main 36 --slice up --limit 8
python3 -m hive hive/samples/05-points.hvb main 9 --slice down --effects
python3 -m hive.debug hive/samples/05-points.hvb --function main --node 36 --slice 8
python3 -m hive hive/samples/04-multiply.hvb main 3 --rewire 1 1
```

The first query traces the operands of the final print. The second follows
consumers of the selected tuple. The third shows the visible live values,
including 48 for node 35. The final command previews a change from 6 × 7
to 6 × 6 by rewiring only the second input of the multiply.

A slice returns `[id, op, optional_detail]` rows and `[from, to, slot]`
edges. Numeric slots index the encoded, nonzero data operands from zero.
Only these slots are editable. The edges `y0` and `y1` connect both arm
yields to a choice. With effects enabled, `e` marks the previous effect.
The label `rN` connects region N's last direct effect to the enclosing
control. Region numbering starts at zero in wire order. Empty regions
reserve an index. The node limit also caps the number of edges separately.
Check `truncated` before assuming a path is complete.

`probe(path, function, key, slice_limit=8, effects=True)` returns this
static neighborhood plus only values visible at the VM stop. Values of
out-of-scope branches can be absent. The probe omits individual values
whose compact escaped JSON exceeds 256 bytes and reports sizes in
`omitted`. This reduces the reply to the caller. The VM still supplies its
frame to the probe. Full debugging remains available without a slice.

For a runtime error at HVB position N, run
`python3 -m hive FILE --line N --slice up --limit 8`. Use `--offset N` for
a zero-based compiler offset. `Source.locate(offset)` returns the innermost
graph instruction, or None for non-graph bytes. The location must refer
to the same source revision.

### Insert code without replacing a function

```python
from hive import Source, format_text

src = Source("hive/samples/04-multiply.hvb")
patched = src.splice("main", 4, 0, lambda x: format_text("value=", x + 1))
patched.save("hive/samples/labelled.hvb")
```

This inserts a computed label before print 4, which now prints `value=43`.
The callback receives the old producer, then any extra IDs supplied after
the callback as symbolic values. `splice` allocates fresh IDs above the
existing maximum. It rebuilds the affected effect links, including nested
region entries. The ordinary decoder and type checker verify the result.
All earlier IDs survive. To redirect an existing edge without inserting
operations, use `src.rewire("main", 3, 1, 1)`.
The Stillwater experiment in `samples/island.py` uses the renderer's
existing distance function to change a single edge shared by terrain
and reflections.

## Wire contract

The authoritative opcode list is `nilcompiler/src/hive_opcodes.def` in
the checkout and `hive/hive_opcodes.def` in the SDK archive. IDs are stable.
The root is a sequence of declarations. A short field has tag 01, one byte
of length and the payload. Tag 04 uses a little-endian u32 length. Composite
tree nodes end in 00. Leaves end at the end of their payload. Nested blocks
always have their own opcode. An attempt contains its body, zero or more
distinct handler nodes and an optional cleanup block.

Graph bodies start with 43 01. Each instruction has an opcode, a nonzero
function-local u32 ID and fixed or counted operands. Integers use canonical
unsigned LEB128, with ZigZag for signed i64 constants. F64 is little-endian.
Arguments take IDs 1 through N. Effect 0 denotes entry. Every effectful
operation names its immediate predecessor. A child region receives the
incoming effect and the enclosing control node becomes the next effect.
Sibling regions cannot use each other's locals. Mutable cells explicitly
carry values across iterations. Each computation lowers to a single binding.
IDs survive checked edits. Rebuilding a function from scratch can renumber it.
Graph test bodies use the same envelope. In `g_apply` the low flag bits
mean discard result (1), receiver present (2) and per-argument labels (4).
An empty label marks a positional argument. All other bits are reserved.
The new operations extend v1 with unused tags. Older readers reject tags
they do not recognize.

`nilassembler --hvb-check` checks structure. `nilcompiler --analyze` performs
semantic checks. `nilassembler --hvb-roundtrip INPUT -o OUTPUT` canonicalizes
tree forms, including byte literals and short declaration wrappers. It keeps
validated graph bytes intact. Binary source and compiled binary NIL are
different formats.

## Inline graph functions

Ny and Matrix accept the same top-level directive.

```text
inline hive "trail.hvb"
```

The file contains binary function definitions with no module header. The
host owns the names, so Ny can call `centerline(depth)` and Matrix can use
`centerline with depth being depth`. The compiler tracks the fragment as
a source dependency and records its own byte positions in debug information.
Keep the path relative to the host file. Give each included function a fresh
name. Use an import for an independent module. A single file cannot be both
a standalone module and an inline fragment in the same compilation.

## Live edits and probes

Run a development session once on a POSIX host with Python 3 and a matching
NIL SDK. In both terminals, export the same package directory as
`NIL_SDK` and set `PYTHONPATH="$NIL_SDK/hive.zip"`. Try the
`demo.hvb` from the first example in two terminals.

```sh
# Terminal 1
python3 -m hive.live demo.hvb --probe polynomial 2 --events session.ndjson

# Terminal 2, after the first waiting event
python3 -m hive demo.hvb polynomial 2 --int 9 --apply
```

The program prints 191, then 241. The watcher checks the entry and its
compiler-reported dependencies, including Ny, Matrix and inline Hivemind.
Each accepted save replaces the checked binary NIL image in the same VM.
If the source fails to compile, the current generation stays active. Save
the repair to try again. By default, an invalid initial program
exits with a diagnostic. Add `--wait-for-fix` to wait for the first valid save. Press Ctrl+C to stop.

For a short program, a normal return parks the VM. The next accepted update
re-enters `main` with fresh locals and the existing globals. Initializers run
once. Normal return still closes invocation resources. A program without
explicit points can also accept compatible edits while running. For a
renderer or service, choose a safe boundary between frames or requests.
Here is a complete cooperative Hivemind program.

```python
from pathlib import Path
from hive import branch, cell, fn, loop, reload_point, ret, show, unit

@fn
def score(frame):
    return frame + 40

@fn
def main():
    count = cell(0)
    def tick():
        generation = reload_point()
        branch(generation == 0, lambda: ret(0))
        count.v = count.v + 1
        show(score(count.v))
    loop(tick)
    return 0

Path("counter.hvb").write_bytes(unit(score, main))
```

Run `python3 -m hive.live counter.hvb --probe score 4`. In a second
terminal run `python3 -m hive counter.hvb score 2 --int 60 --apply`.
The output advances from 41 to 62. The probe shows the inputs available
before the return. The counter lives in the suspended caller.

| Graph API | Ny | Matrix expression |
| --- | --- | --- |
| `reload_point()` | `hotreload.point()` | `hotreload.point with nothing` |
| `reload_version()` | `hotreload.version()` | `hotreload.version with nothing` |
| `live_enabled()` | `hotreload.is_enabled()` | `hotreload.is-enabled with nothing` |
| `reload_run()` | `hotreload.run()` | `hotreload.run with nothing` |

The first point delivers generation 1. Subsequent points wait for a
code update or an explicit rerun. Process one frame per nonzero return,
including consecutive returns with the same generation. A point returns
0 at shutdown. Version and run reads never wait. Both counters are i32.
Ordinary VM and native builds return 0 or false for these operations.
The graph uses effectful opcode `g_live` (0x74) with selectors 0 through 3
in table order. A program containing explicit points must reach one to
apply a mid-run change. Keep them outside critical sections and avoid
blocking calls between a save and the next point.

### Machine interface

The launcher inherits the application's standard streams. It emits JSON
lines to stderr. Use `--events NEW_FILE` for a separate, exclusive mode
0600 log. A session reports `ready`, `waiting`, `applied`, `rejected`,
`probe` and `stopped` with PID and generation. Analysis failures include
up to eight structured diagnostics with byte offsets and, when resolvable,
graph function and node IDs. A probe samples the first execution of the
location in each run. Unreached nodes produce no sample. Use
`--source FILE --probe FUNCTION ID` for an imported graph or inline fragment.
Use `--source FILE --line N` for a one-based Ny or Matrix line. Graph probes
re-resolve the ID on each edit, even if its byte offset changes. `--effects`
includes effect edges and `--limit N` bounds the slice from 1 to 128.
Values are bounded summaries. A probe or event log can contain sensitive
locals, so choose its destination accordingly.

Djinn's `live` command obtains the project's entry and include paths from
`nilbuild describe`. The following example samples a Hivemind function
included in Stillwater's Matrix terrain module.

```sh
.execute/djinn.an live --live-source code/terrain/trail.hvb \
  --live-probe centerline 6 --live-events artifacts/session.ndjson \
  -- --live artifacts/live.tga 37 0 1
```

For text files use `--live-line N`. Use `--live-args` before the separator
when the first application arguments could be mistaken for Djinn options.
The VM API `nil.std.system.process::run_foreground` launches a program with
an argument array, inherits standard streams and returns its exit status.
Djinn uses it to keep the session in the foreground.

### Use a session from Python

`LiveSession` owns one foreground launcher. The same interface runs a source
entry directly or uses the project's own Djinn driver. A private socket
pair carries events and bounded rerun requests. Application output stays
on its own streams. No polling of a log file is required.

From a fresh copy of `hive/samples/host`, run this once with the SDK on
your Python path. The checked-in operation multiplies the delta by 2.

```python
from hive import LiveSession, Source

with LiveSession("main.ny", source="accumulator.hvb", probe=("advance", 6)) as vm:
    vm.wait()
    first = vm.probe
    source = Source("accumulator.hvb")
    frame = vm.apply(source.edit("advance", {3: 100}))
    assert first["pid"] == frame["pid"]
    assert first["values"]["5"] == vm.probe["values"]["1"] == 6
    assert vm.probe["values"]["5"] == 306
    print(frame["generation"], frame["elapsed_ms"])
```

For Stillwater, launch from the application directory. The probe is in the
Hivemind graph included by Matrix. This example leaves the source untouched.

```python
from hive import LiveSession

with LiveSession(project=".", source="code/terrain/trail.hvb",
                 probe=("centerline", 6),
                 args=["--live", "artifacts/live.tga", "37", "0", "1"]) as vm:
    frame = vm.wait()
    print(frame["pid"], vm.probe["nodes"][0])
    # Change only the camera, then inspect the Matrix caller on the next run.
    pan = vm.rerun(args=["--live", "artifacts/live.tga", "37", "-42", "1"])
    assert pan["pid"] == frame["pid"] and pan["generation"] == frame["generation"]
    assert pan["run"] == 2 and vm.probe["root"] == 6
    vm.rerun(source="code/terrain/erosion.matrix", line=17)
    print(vm.run, vm.probe["locals"])
```

### Code generations and reruns

Use the session identity and `(generation, run)` to identify an observation.
A successful code change increments the generation and resets the run to 1.
A rerun executes the loaded code with no compiler call, advances only the
run and rearms the probe. The VM and its globals persist. A parked ordinary
program enters `main` with fresh locals. A cooperative program resumes at
its point with its existing stack, local state and owned resources. Read
arguments **after** the point to see new values. Every rerun executes real
code and may perform I/O or advance state.

* Call `vm.rerun()` after `waiting` to repeat the current invocation.
  Pass `args=[...]` to replace the entire argument vector or `args=[]`
  to clear it. Arguments survive subsequent edits. The limit is 256 values
  and 65,536 bytes including one terminator per value. Strings, path-like
  values and raw bytes are accepted. NUL is reserved. There is no shell.
* To move a probe, pass `source=...` and either `probe=(function, node)`
  or `line=N`. Paths are relative to the launched program's working
  directory and must name a checked dependency. Omitting the source keeps
  the last probe file. Omitting both location options keeps the probe.
  Use `probe=None` to disable sampling. Moving to a different graph position
  can invoke the SDK assembler to index its current source bytes.
* `vm.request_rerun(...)` submits without waiting for the render. Consume
  `rerun`, an optional `probe`, then `waiting`. There is one outstanding
  request per session. Invalid locations or an intervening save can produce
  `rerun_rejected`. The refused request leaves the arguments, probe and
  counters intact. Wait for any competing edit to settle before retrying.
  A timeout stops waiting only. Drain pending events before another request.
* `vm.rerun(..., timeout=120)` is the synchronous version. It returns the
  completed frame and raises `LiveError` on a failed request or if another
  code generation supersedes the requested run.

### Session events and code edits

* `read(0)` is nonblocking. A positive timeout waits for one complete event.
  `wait()` waits for the next completed frame or normal return. Pass a kind
  such as `"probe"` or `"rejected"` to wait for that event. `wait` raises
  `LiveError` on unexpected rejections and exits. Inspect `error.event` for
  the original structured diagnostic. An elapsed deadline raises `TimeoutError`.
* `apply(candidate)` publishes an edited `Source` after a frame boundary.
  It waits for a new frame and checks that the watcher read the exact saved
  bytes. It refuses no-op edits and stale snapshots. Rejected runtime layouts
  leave the proposed file on disk for repair and keep the VM at its previous
  generation. Concurrent edits to many files can exceed the receipt limit.
* `ready` and `applied` report `compile_ms` and `image_bytes`. Changes
  against the accepted revision are listed in `changes`. `digests` records
  SHA-256 receipts for up to 64 paths. `waiting.elapsed_ms` is wall time
  from acknowledgement to the boundary, including application I/O. A normal
  return also supplies `exitCode`. A save with unchanged bytes does not
  re-run an already accepted program.
* `vm.probe` holds the last sample of the current run, or `None`.
  Scalar values are direct. Typed arrays, owned buffers and records expose
  their shape and at most four items or fields. Previews stop at two levels
  and 96 nested values across the probe. Enums report variant and arity,
  and boxed values report type. Look for `truncated` or `unavailable`.
  Moved owners cannot be read. Raw pointer bindings are masked.
* An initial source error is reported as a rejection at generation zero
  before a VM exists. Repair the source normally and wait for `ready`.
  Set `wait_for_fix=False` for an immediate failure. On the command line,
  opt in with `--wait-for-fix` or Djinn's `--live-wait-for-fix`.
* `stop()` requests shutdown. The context manager drains the remaining
  events, waits for the process and closes the channel. `vm.status` holds
  the VM's final exit status. The session has a single event reader.
  Pass file handles, inherited streams or `subprocess.DEVNULL` for I/O.

### Adding live state

Use `state(name, kind, initial)` for a mutable module variable shared by
calls in the same VM. Each read and write participates in the graph's
effect order. For example, this program prints 1, then 2 on a live rerun.

```python
from hive import fn, module, show, state, unit

frames = state("frames", "i64", 0)

@fn
def main():
    frames.v = frames.v + 1
    show(frames.v)
    return 0

program = unit(module("counter"), frames, main)
```

The declaration accepts `i32`, `i64`, `u8`, `f64`, `bool` and `text`.
Text can contain arbitrary bytes in HVB and the VM. The native text ABI
rejects embedded NUL. Graph instructions `get_global` (0x76) and
`set_global` (0x77) refer to a declaration in the same module by its
unqualified name. `Source.node()` reports that name in `target`.

To change a running computation, build a new source snapshot and apply it
once. This example uses the host sample's `advance` function. The return
keeps ID 6 when its first input is replaced with a computation.

```python
visits = state("visits", "i64", 0)

def reward(value):
    visits.v = visits.v + 1
    return value + visits.v

edit = source.with_state(visits).splice("advance", 6, 0, reward)
frame = vm.apply(edit)
```

Run `python3 hive/samples/host/extend.py` with the SDK environment set
to exercise the full example. The first call returns 6. The updated call
returns 13 and a rerun returns 21. Both the host total and the new counter
survive the rerun. Use explicit inputs and outputs for per-instance state
when several instances share a VM. A fresh VM initializes its own globals.

The VM matches storage by qualified name and type across all three frontends.
It stages only new scalar literals, with up to 16 MiB of new text per edit.
It never replays an existing initializer. Changing a default affects future
sessions. The new bindings become visible only after the continuation,
signature and layout checks pass. A compatible new record or enum definition
may accompany an edit. Adding a live aggregate or running a function to
initialize new storage requires a fresh session.

The `applied` event reports state changes when there are globals. The SDK
keeps this receipt in `vm.state` through reruns and rejected edits. Before
the first migration it is `None`. For the host sample the receipt is

```json
{"preserved":1,"added":[{"name":"accumulator::visits","type":"i64"}]}
```

This reports names and types only. The list holds at most 64 descriptors
and omits names longer than 256 bytes. If shortened, `truncated` is true
and `added_count` gives the full count. A rejected storage edit reports
`reason` and, when available, `slot`. Repair the proposed source on disk
to resume from the last accepted state.

### Stream and freeze a project

`LiveBuffer` starts one VM in a disposable project. Supply relative names
and source text, raw bytes or a checked `Source`. The first `wait()` verifies
the compiler's dependency digests and records the first completed frame.
Send a full replacement for one file with `push`, or a group with `push_many`.
The watcher holds off compilation until the whole batch is available. A
changed program still goes through NIL analysis and compilation. The buffer
skips editor debounce, keeps the VM running and leaves the original project
alone. Repeating identical bytes returns the existing frame.

```python
from hive import LiveBuffer

code = "fn main() -> i32\n    return 6\nend fn\n"
with LiveBuffer("main.ny", {"main.ny": code}) as live:
    first = live.wait()
    second = live.push("main.ny", code.replace("6", "42"))
    assert first["pid"] == second["pid"] and second["exitCode"] == 42
    live.restore(first["generation"])
    live.freeze("chosen", snapshot=second["generation"])
```

History consists of immutable **sources** keyed by generation. Only completed
revisions qualify. `live.history` lists the retained IDs, oldest first.
`restore(id)` submits those sources to the same compatibility checks as any
other edit. It retains compatible VM values and cannot undo I/O or roll back
the heap. For example, an older revision that drops a newly added variable
can be frozen even if the VM rejects its restoration. A rejected draft raises
`LiveError`. Repair it with another push or restore a compatible snapshot.

Use `live.source("caption.hvb")` for checked edits and pass the result to
`live.push` without calling `save`. `live.vm` exposes the session. Wait for
an application boundary before pushing. End a one-shot program normally or
use an explicit point in the event loop. A continuously running loop with no
point can still be driven with `LiveSession.ui` after `ready`.

The project file list is fixed at creation. Include any assets and project
manifest to be exported. A batch must change a watched source. SDK files
and external include directories remain external. The default limits are
4,096 files, 32 accepted generations and 64 MiB for source data, sharing
unchanged bytes. Use `history_limit` and `byte_limit` to tune retention.
The newest accepted version must fit alongside the proposed draft.
History is in memory by default. Call `freeze(new_directory, snapshot=id)` for a durable
copy, or omit the ID for the latest accepted version. The destination parent
must exist. Freeze creates a new directory atomically and refuses to overwrite
an existing one. Linux supports this through renameat2. The macOS exclusive
rename path has not been tested.

### Recover a checked source revision

Pass a new path as `journal=` when opening a buffer. Each completed revision
is committed before the waiting call returns. The journal stays in place
when the temporary project goes away. A rerun, repeated bytes or a rejected
draft adds no revision. Here the same edit is used after closing the VM.

```python
from hive import LiveBuffer, LiveJournal

program = "fn main() -> i32\n    return 6\nend fn\n"
path = "trial.hivejournal"
with LiveBuffer("main.ny", {"main.ny": program}, journal=path) as live:
    live.wait()
    live.push("main.ny", program.replace("6", "42"))
    assert live.revision == 2
    live.restore(1)
    assert live.revision == 3

saved = LiveJournal(path)
assert saved.history == (1, 2, 3)
assert saved.files(2)["main.ny"] == program.replace("6", "42").encode()
saved.freeze("answer", snapshot=2)
with saved.resume(snapshot=2) as live:
    first = live.wait()
    assert first["generation"] == 1 and first["exitCode"] == 42
    assert live.revision == 4
```

For an offline inspection, run the following in the same folder. It shows
file names and byte counts for changes since the previous retained revision.
The oldest retained revision lists all its files. Add `--freeze NEW_DIRECTORY`
to export a complete project. Neither operation launches a compiler or VM.

```sh
python3 -m hive.recover trial.hivejournal --snapshot 2
```

* `live.history` and `live.restore()` use this VM's generation numbers.
  `live.revision` is the most recent durable ID and starts as `None`.
  `LiveJournal(path)` reads a consistent, detached view. Its `history`,
  `files`, `freeze` and `resume` use durable IDs. Reopen to see newer edits.
* `resume()` starts a fresh VM, checks the chosen sources again and
  initializes globals from their declarations. Opening the latest revision
  reuses its ID. Reopening an older one appends a new ID after a successful
  frame. A stale reader or a second writer must wait for the current owner
  to close and open a fresh view. Supply SDK, include paths, arguments and
  probe options again if needed.
* The journal uses the buffer's retention limits, counting identical content
  once. The journal supports up to 256 revisions, 256 MiB of retained file
  contents and 1 MiB of project metadata. SQLite storage and temporary
  transaction files need additional disk space. The reader checks source
  digests and revision metadata before exposing any files. If storage fails
  after the VM accepted an edit, fix the storage issue and call `live.wait()`
  to retry that save without another run.
* Use a private local folder with file locking and Python's `sqlite3` module.
  The journal is created with owner-only permissions. It contains the **full
  project mapping** in plaintext, including any assets you supply. Keep it
  out of source control. It records no VM memory, UI events, launch options
  or external files. Keep SQLite companion files alongside it after a crash
  so SQLite can recover an interrupted transaction. Only resume trusted code.

### Compare graph revisions

Compare two files, or select one graph in a saved project. These commands
index the sources with `nilassembler` without compiling or starting a VM.

```sh
python3 -m hive before.hvb --diff after.hvb --limit 8
python3 -m hive.recover trial.hivejournal --snapshot 2 --graph caption.hvb
```

The journal command compares the selected revision (default latest) with
its previous retained revision. Pass `--compare ID` to choose a different
baseline. Both revisions must contain the requested project path. Omit
`--graph` to get just the file summary without needing the assembler.

In Python, call `before.diff(after, limit=8)` on two `Source` objects or
`journal.diff("caption.hvb", before=1, after=2)` on a `LiveJournal`. Omitting
`after` selects the latest revision. The journal CLI puts the report under
`graph`. Each entry in `changes` identifies a function and node ID. A missing
side is `null` for an insertion or removal. Changing the length of a literal
does not mark the enclosing branches or later nodes as edited.

* `changed` compares the complete sources. Check `outside_graph` and
  `reordered` even when `total` is zero. Declarations or sibling order can
  change without changing a node's own operands.
* `total` counts changed nodes. A positive `limit` bounds returned records
  (default 32). Check `truncated` before treating the list as complete.
  Each side shows up to 16 input IDs and adds `input_count` for longer lists.
* Reports show text byte counts and omit literal text and raw assembly.
  `payload_changed` flags a difference when both displayed summaries look
  identical. Names, numeric values and graph connections remain visible.

### Inspect and tune state

At a completed frame request up to 64 exact names with
`vm.inspect_state("stillwater::frames", "relief::ridge_offset")`. The result
maps each name to `type`, `mutable` and `value`. A read leaves the probe,
generation, run and state receipt untouched. Text returns as bytes, including
NUL and non-UTF-8 data. The snapshot has a 64 KiB text budget. Regular
migration receipts and automatic logs do not contain these snapshots.

```python
slot = "relief::ridge_offset"
before = vm.inspect_state(slot)
frame = vm.rerun(updates={slot: 9})
after = vm.inspect_state(slot)
```

Updates apply together before the next run. They can travel with replacement
arguments and a probe change. Only mutable, initialized scalar storage is
writable. Use Python integers in range for `i32`, `i64` and `u8`, finite
floats for `f64`, booleans for `bool`, and bytes or UTF-8 strings for `text`.
The update body fits in 65,536 bytes including names and framing. Use exact
names of at most 256 UTF-8 bytes. A rejected batch changes no values, probe,
arguments or run counter. A new run executes ordinary application code and
can change the values again. The asynchronous equivalents are
`request_inspect_state(*names)` and `request_rerun(updates=...)`. Wait for
`state_snapshot` or `rerun` respectively. Only one request can be outstanding.

### Test a live desktop

On Linux with GTK4 and a display, the attached VM exposes its own
`nil.std.ui` controls. Start the supplied example with
`python3 hive/samples/panel/drive.py --freeze Windfall` from the package root.
The Matrix event loop, Hivemind caption, text field and checkbox all stay
alive while the formatter changes and the previous graph returns.

```python
ui = live.vm.ui
entry = ui.find("entry")
ui.fill(entry, "Zoë")
ui.type(entry, " 雪")
ui.click(ui.find("checkbox", "At sunset"))
ui.click(ui.find("button", "Apply"))
card = ui.wait_for("label", "Greetings from Stillwater at sunset, Zoë 雪!", advance=True)
```

`tree()` returns immutable widget snapshots with parent IDs. Use `find(kind,
text=None)` to require a unique match. Use `read(widget)` for the current
value. Text previews stop at 1,024 bytes in a tree and 65,536 bytes in a
direct read. Truncated views say so. Password text is redacted. Input targets
must be live, visible, enabled controls in the attached session. `fill`
replaces text, `type` appends, `focus` requests focus, `select` picks a list
or drop-down index and `slide` changes a slider. The provider delivers
events through the application's own queue. Ordinary loops keep running.
For a cooperative program, `advance=True` allows `wait_for` to release more
frames. It defaults to false. There is no system-wide input or screen capture.

### Compatibility and trust

An update can change inactive function bodies and compatible continuations.
The VM checks active frames, local bindings, fault dispatch, global storage,
type layouts and existing callable signatures before publishing. An edit
that removes a function or global, changes an ABI or existing storage type,
or switches between implicit and explicit reload points requires a new
session. Incompatible active frames reject the
revision. An ordinary return allows a retry with fresh entry locals. A runtime
error in accepted code can end the session. External side effects cannot be
rolled back.

The launcher and interpreter share an inherited local socket pair. There
is no listening endpoint. Replacement packets carry binary NIL with a
128 MiB image limit. Use trusted projects and SDKs. Live execution has the
same rights as the application. This host is separate from `nilagent`,
`--ai` checkpoints, native code patching and legacy watcher callbacks.

## Verification and scope

Run `ctest --test-dir build -R hive --output-on-failure`. The regression
suite covers raw payloads, malformed input, references, pointers, loops,
functions, generics, tuples, typed faults, classes, traits, dispatch, pattern
matching, switches, queries, markup, properties, inline assembly, debugging,
edits and interoperation. Target restrictions follow NIL. In particular,
inline assembly requires native execution and properties require a solver.
The VM and LLVM both accept numeric casts to u16, u32 and u64. Plain
println can display a high-bit u64 as negative. Cast support alone does
not imply general wide unsigned arithmetic, formatting or aggregate layouts.

Graph v1 exposes a subset of the tree operations. Use tree declarations for
constructs such as structural pattern matching, queries and markup. No general-purpose
CFG or arbitrary physical register allocator is exposed. Opaque annotation
payloads, custom property generators,
editor completions for binary documents and exhaustive parity with every
Ny and Matrix feature combination remain outside the verified coverage.

The optional `tests/hive/authoring_cost.py` measures user-authored snippets
with a supplied offline tokenizer and executes both versions. Wire bytes,
authoring tokens, debugging effort and model reasoning are separate costs.
