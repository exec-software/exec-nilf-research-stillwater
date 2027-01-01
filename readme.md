# Stillwater

Stillwater renders a pixel-art landscape that you can edit while it runs.
Move the path through the pines, pan across the lake or change the ridgeline
and watch the next frame appear in the same virtual machine. A companion
GTK postcard editor shows how to change a running application while
preserving its form data.

![Three Stillwater seeds with moving birds, a bobbing sailboat and sunlight on the lake](artifacts/motion.gif)

On the [native canvas](mobile/readme.md), press **Play** to follow the
same sequence as **New scene**. Turn off **Cycle seeds** to linger on a
favorite lake. The loop above comes from the app’s Hivemind graph.
You can also [profile a live change to the water](docs/terrain.md#profile-the-animation)
without changing the artwork on disk.

[Build the toolchain](#build-the-toolchain) · [Render a frame](#render-a-frame) · [Try moonlight](#try-moonlight) ·
[Edit the landscape](#edit-the-landscape) · [Android](mobile/readme.md) · [Hivemind SDK](research/sdk.md) ·
[Support Execute Software on Ko-fi](https://ko-fi.com/execsoftware)

## Follow a pixel through a live edit

[Record two frames](docs/terrain.md#trace-a-pixel-across-live-frames)
as Hivemind data graphs. Ask which stored row supplied a pixel, export
the first image to PNG after the second has arrived and replay the pair
in a single VM. The host pins the exact bytes of each accepted frame.
At 2× scale, each pair of identical rows can share one payload.

## How the landscape works

Stillwater combines three languages in one
[NIL Framework](https://github.com/exec-software/exec-nilf) program.
Each language calls functions in both of the others.

| Language | Role in the scene |
| --- | --- |
| [Hivemind](tools/sculpt.py) | Projects the terrain, shades the cliffs, draws the trees, lookout and sailboat, and writes the image. |
| [Ny](code/terrain/relief.ny) | Shapes the islands and calls Matrix to vary the ground surface. Its [wave function](code/terrain/waves.ny) includes a Hivemind calculation. |
| [Matrix](code/terrain/erosion.matrix) | Combines Ny waves to shape the ridges. An inline Hivemind function places the path and the clearing around it. |

Codex designed **Hivemind** for Execute Software to explore how a coding
agent could inspect and change a single operation in a running program.
A graph assigns each operation a stable number. A probe can follow that
operation across edits. The compiler reads the binary `.hvb` sources
in [the terrain module](code/terrain/) directly.

The generator uses Hivemind’s [`span` loops](research/sdk.md#trace-a-counted-loop)
for rows and terrain samples. The profiler names the water loop `fleck`, while
the TGA writer uses one short loop for its header. Python traces each
body once. NIL runs the iterations. [ADR 0035](docs/adr/0035-sdk-spans.md)
records how we verified that all five graphs stayed byte-identical.

The renderer checks whether a row can contain steps before asking Matrix
for its distance from the path. It also skips clearance calculations where
a pine cannot grow. [ADR 0007](docs/adr/0007-short-circuit-terrain.md)
records the change and the before-and-after measurements.

The [function profiler](docs/terrain.md#profile-the-drawing-loop) showed
that a one-pixel-wide mountain column still needed a call for every row.
Hivemind now sends the whole clipped rectangle to a Matrix library
function in one call. The desktop reference frame fell from 65,279,583
to 48,016,137 VM instructions, a further 26.4% reduction. The mobile
module keeps its portable loop. [Swap the two implementations live](docs/adr/0042-checked-rows.md)
and check that every pixel stays the same.

The next pass moved pixel conversion into the shared Ny raster library.
At normal size the desktop frame fell to 31,775,538 VM instructions.
At 3× scale, the old writer took 177.8 million instructions for the full
frame. The packed version took 31.8 million and wrote the same 3,981,330
bytes. [Swap the writers live](docs/terrain.md#profile-the-image-writer)
or repeat the measurement at any of the three scales.

The terrain now reuses Boolean values it has already computed. That saves
267,438 instructions at seed 37 and brings the desktop frame down to
**31,508,100 VM instructions**. [Replay the edit](docs/terrain.md#replay-a-terrain-update)
to watch one VM redraw the scene, accept the new code and restore the
old code. Every frame must match the reference image byte for byte.

[Archive all 90 frames](docs/terrain.md#archive-the-animation) to
inspect original colors at any tick captured by the animation. The
native image at frame 20, pixel `(144, 81)` is `#f39880`. The shared
GIF palette displays `#f29780` there. The archive keeps the full RGB
value and can export a single frame or recover the complete AVI.

[Follow one water fleck](docs/terrain.md#watch-a-water-fleck) from
motion node 159 to visible stroke 166 and the two pixels it changes.
The live check moves the fleck down one row, restores the source and
compares every pixel and drawing command with the original.

[Trace pixels after the VM exits](docs/terrain.md#trace-pixels-after-the-vm-exits).
Save the two frames, drawing records, source revisions and visit evidence
in a single private capture. Look up a pixel or follow a visit forward to
its recorded output using the SDK alone.

[Follow the same stroke across text, sound and pixels](docs/terrain.md#follow-a-stroke-across-text-sound-and-pixels).
Pick a cue or a stereo sample and find the graph visit that wrote its
drawing record. Even commands hidden by later strokes remain inspectable.

[Rebuild only the affected ranges](docs/terrain.md#rebuild-only-the-affected-ranges).
A one-row move repaints two pixels and regenerates one cue and one
stereo window. Check the result against a full rebuild byte for byte.

[Preview stroke edits in one session](docs/terrain.md#preview-stroke-edits-in-one-session).
Change a coordinate, inspect the cue and stereo samples, undo the
experiment and save the recorded revision without reopening the capture.

[Open the stroke editor](docs/terrain.md#edit-a-stroke-and-inspect-the-pixels).
Move a fleck across the lake and watch the magnified pixels, cue and
stereo trace change together. Pick a visible stroke, undo an experiment
or freeze the current revision to a new file.

[Check a stroke with native Matrix](docs/terrain.md#check-a-stroke-with-native-matrix).
Export the editor's three revisions, then ask the SDK which command
painted a pixel. The native query runs after the editor and VM exit.

The [motion profiler](docs/terrain.md#profile-the-animation) traced the
cost of writing checked drawing records to the foreground scan. Flushing
spans only at obstructions and the clipped edge cut VM instructions by
13.44% over 120 ticks. All 90 exported frames matched the original.

The next pass found that every water fleck mixed two colors before
choosing one. [Making the color choice lazy](docs/terrain.md#compare-two-motion-graphs)
and skipping zero-width flecks saved another 14.16% of VM instructions.
We kept all 340 flecks and checked every stroke across five complete loops.

The [generator profile](docs/terrain.md#trace-a-hot-line-to-the-generator)
leads from a VM instruction to the Python line that generated it.
It showed us where three samples of each fleck repeated the same
calculation. Sharing that work saved another 8.11% of VM instructions
with all 12,202,229 strokes unchanged.

A single line that writes a visible span expands to 215 graph operations.
The [node ranking](docs/adr/0016-measured-nodes.md) shows which ones
used the most VM instructions. Sharing constants and scanning four foreground
pixels per loop brought the average down to 469,679 VM instructions
per tick, a further 17.64% reduction. The exported GIF is byte-identical.

[Pairing each tick across a reload](docs/terrain.md#measure-the-water-loop)
showed that all 120 ticks improved when we moved constants out of the
water loop and specialized two color ramps and a wave. The new graph
averages 367,459 VM instructions, down 21.76%. On one Linux host the
median reduction in native motion time was 13.5% across 80 paired
batches. The [measurement notes](docs/adr/0017-paired-motion.md)
cover the controls and the limits of this result.

The [operation profile](docs/adr/0018-checked-writer.md) showed that
50 separate selections on one line cost 22,901 instructions per tick.
The checked writer now stops at the first failed check. All 120 ticks
used fewer instructions, averaging 338,918. In paired Linux benchmarks
the median time spent generating strokes fell 10.1% in the interpreter
and 45.7% in native code. Both versions drew the same 12,202,229 strokes.

[Separating increases from savings](docs/adr/0019-water-paths.md) exposed
something the average hid. The mask scan did more work on 53 ticks and
less on 65. Across the whole scene, separate drawing paths for points,
sunlight and open water helped all 120 ticks. The new graph averages
307,184 VM instructions, down 9.36%. Paired motion time fell 8.76% in
the interpreter and 15.22% in native code on the same Linux host.

[Inspecting individual ticks](docs/adr/0020-visible-runs.md) helped
check the next change. The foreground scan now skips hidden pixels
and writes each visible run once. All 120 warm ticks improved, even
the smallest saving of 6,919 instructions at tick 39. The average
fell to 298,889 instructions. Native motion time fell another 12.40%
and interpreter time fell 2.96% in paired Linux measurements.

[Breaking down the walk by file](docs/adr/0024-instruction-costs.md)
revealed a saving shared by all three languages. The compiler now skips
integer conversions when the preceding operation already produced the
required width and signedness. The same 120 warm ticks took 32,835,092
VM instructions, down 8.45% from 35,866,627. All 90 exported animation
frames matched the previous SDK byte for byte.

## Build the toolchain

Use x86-64 Linux with Git, a C++17 compiler, CMake 3.21 or later, Ninja,
Python 3.12 or later and LLVM 18 development files. See the
[framework setup guide](https://github.com/exec-software/exec-nilf/blob/8b929d04a148de8a9f7c9c1902591817c7dca7bc/docs/getting-started/index.md)
for system packages. The interactive landscape uses Python's Tk bindings.
The postcard editor requires GTK4 and a graphical session.

This revision uses Hivemind's kernel builders, strict and lazy conditions,
graph queries, source maps and live profiles. The [source inventory](https://github.com/exec-software/exec-nilf/blob/8b929d04a148de8a9f7c9c1902591817c7dca7bc/nilf.units.json)
pins 21 Git submodules, including the compiler, interpreter, standard library,
Hivemind and profiler. Build them together with Stillwater's Djinn driver. The
[previous patches](docs/adr/0008-framework-source-units.md) are historical.
Leave them unapplied on this revision.

```sh
git clone https://github.com/exec-software/exec-nilf-research-stillwater.git &&
  cd exec-nilf-research-stillwater
```

From the Stillwater root, clone the framework into a fresh sibling directory.
If you already have this revision, skip the clone and checkout. Initialize
the pinned components and let Djinn build and stage the host tools.

```sh
(
  set -e
  git clone --no-checkout https://github.com/exec-software/exec-nilf.git ../exec-nilf
  git -C ../exec-nilf checkout --detach 8b929d04a148de8a9f7c9c1902591817c7dca7bc
  git -C ../exec-nilf submodule update --init --recursive
  .execute/djinn.an package --project ../exec-nilf
)
```

Use the staged package for both Djinn and Python. Run these commands
from Stillwater. The helper looks for the sibling checkout by default.
If `NIL_SDK` already points elsewhere, run `unset NIL_SDK` first or
export the absolute path of your chosen framework checkout.

```sh
NIL_SDK="$(python3 -I tools/nil_paths.py)" &&
  export NIL_SDK PYTHONPATH="$NIL_SDK/hive.zip" &&
  python3 -I tools/sculpt.py --check
```

At this revision the package is `.execute/djinn-void/packages/nilf-v1.0.0`
inside the framework checkout. It contains the executables, `nilstd` and
`hive.zip`. The last command checks all five graphs without rewriting them.
If a component is missing or at a different revision, check
`git -C ../exec-nilf submodule status --recursive`. Preserve any local edits
before repeating the submodule update. Rerun the package command after
changing revisions. Keep the generated `.execute/djinn-void/` out of Git.

## Render a frame

Run the remaining commands from the Stillwater root. The
[Execute starter kit](https://github.com/exec-software/exec/tree/ad806a663b933b35d7dfb36cdf22b795634f3937)
supplies the project driver. Run setup once for a fresh clone.
Djinn's `ci` command inspects the project, checks the code, runs the
tests and builds the renderer.

```sh
sh setup.sh --name nilf-research-stillwater
.execute/djinn.an ci
.execute/djinn.an run -- artifacts/stillwater.tga 37 0 2
```

Open `artifacts/stillwater.tga` to see a 1024 × 576 image. The arguments
after the filename control the seed, horizontal camera position and pixel
scale. Try `615 -42 1` for a different view at 512 × 288. The
[renderer guide](docs/terrain.md) lists the ranges and output format.

## Walk the trail in a scratchpad

Try the same small program in [Ny](tools/scratch/step.ny),
[Matrix](tools/scratch/step.matrix) or [Hivemind](tools/scratch/step.py).
Each one calls the real terrain modules. The renderer keeps its explicit
`main`. The scratchpads start at the first stone step and move one grid
cell east on every run.

With the staged SDK on a POSIX host, run any of these from the project root.

```sh
python3 -I tools/walk.py ny
python3 -I tools/walk.py matrix --steps 5
python3 -I tools/walk.py hive --move-trail
python3 -I tools/walk.py all --steps 64 --move-trail
python3 -I tools/walk.py all --steps 5 --compare-trail
python3 -I tools/walk.py all --steps 3 --compare-trail --by-file
```

Each line reports the VM process, generation, run, raw ridge height,
distance from the trail and distance one cell east. Use `--move-trail`
with any language to shift the path two cells east just before step
three. The distance then reads `0, 8, 0` instead of `0, 8, 16`.
The inline graph changes in memory. The VM retains the walker's position
and the files on disk stay unchanged. See [ADR 0021](docs/adr/0021-terrain-scratchpads.md).

Use `all` to run three independent VMs side by side. Each JSON line
lists their process IDs under `pids` and one set of agreed readings.
The walk stops at the first difference and reports the step, field and
each language's value. The [live output check](docs/adr/0022-live-probe-output.md)
also rejects incomplete or truncated readings before comparing them.

Use `--compare-trail` to walk **the same cells twice**. The first run
puts the walker at `u = 176`. The probe saves that position, measures
the original trail, shifts the inline path and replays from the saved
position in the same VM. At `u = 184` look for `distance_before` of
16, `distance_after` of 0 and a ridge height of 10. Each JSON line
includes the matched run and [instruction counts](docs/adr/0023-replay-trail.md)
for both versions. The counts can differ between languages.

Add `--by-file` to any walk to see the source of those costs. In the
paired example, each language spends 591 instructions in the terrain
files and 264 outside a source file (`<vm>`). Look at `step.hvb`,
`step.ny` and `step.matrix` for the difference. The Hivemind entry
uses 47 instructions, while Ny and Matrix each use 23. The Hivemind
graph keeps intermediate values available for inspection.

### Write the trail in NIL

The [four terrain functions](tools/terrain_kernels.ny) each have two uses.
Call `centerline(44)` to get 168. Call `build_centerline("erosion")` to
get an editable graph built from that same expression.

```ny
@signature(trail)
@kernel(build_centerline)
pub fn centerline(depth: i32) -> i32
    return 164 + (depth - 43) * 4
end fn
```

The [Ny author](tools/author_trail.ny) writes two private declarations
for Matrix and Ny, plus one public module shared by all three languages.
It moves the trail origin from 164 to 180 in a second snapshot. Run
the first command on the VM or the second with LLVM.

```sh
python3 -I tools/author_trail.py
python3 -I tools/author_trail.py --native
```

The driver checks all 356 bytes against the host-generated files. A
[NIL comparison](tools/compare_kernels.ny) then calls the fresh graphs
and scalar functions at 641 coordinates. Each live walk starts with
these generated graphs. At one fixed coordinate the distance to the
path changes from 16 to 0 and back to 16 without restarting the VM.
The driver leaves the terrain files untouched. See [ADR 0037](docs/adr/0037-terrain-kernels.md).

To measure how the annotations affect ordinary calls, run
`sh tools/profile_kernels.sh`. The [sweep](tools/terrain_cost.ny) runs the
same 641 coordinates with plain functions, with the writer imported and
with all four builders available. It checks the result and compares VM
work in the last two runs. On Linux the builders added 9,152 bytes to the
authoring program and zero instructions to the scalar sweep. The scene
only consumes the generated graphs.

### Try moonlight

![Stillwater’s moonlight palette with a blue sky and bright lake reflections](artifacts/moonlight.png)

The [Ny palette author](tools/author_palette.ny) writes a single color
channel calculation. The compiler expands three calls to it into the
`blend` graph used by the scene. The author saves that declaration,
then extends its result to turn a warm sunset into blue moonlight.

```sh
python3 -I tools/author_palette.py
work="$(mktemp -d)"
python3 -I tools/author_palette.py --native --frames "$work/gallery"
```

The first command runs a small live test of 213 colors. The second
compiles the author with LLVM and runs the complete scene in one VM.
It writes `daylight.tga`, `moon.tga` and a frozen `moon/` source directory
inside a new gallery. The [driver](tools/author_palette.py) restores
daylight and checks every byte of the original frame. The project
files stay untouched.

To compile the frozen scene independently, use the same SDK.

```sh
moon="$work/gallery/moon"
"$NIL_SDK/nilcompiler" --quiet --native --no-stdlib --sdk-path "$NIL_SDK/nilstd" \
  -I "$moon" "$moon/main.hvb" -o "$work/replay"
"$work/replay" "$work/replay.tga"
cmp "$work/replay.tga" "$work/gallery/moon.tga"
```

The ordinary daylight blend now reuses a factor three times in each
channel. That saved 42,516 instructions in the seed-37 atmosphere pass.
[ADR 0038](docs/adr/0038-live-palette.md) describes the test and why
the warm animation loop has a different cost.

### Change the sky independently

![A crescent moon and stars above the blue lake](artifacts/midnight.png)

Keep the same boat, mountains and cabin. Switch the sky and palette in
both renderers at once, then restore just the warm palette.

![The same crescent and stars with the warm palette](artifacts/twilight.png)

```sh
work="$(mktemp -d)"
python3 -IB tools/author_palette.py --skies "$work/gallery"
```

The six revisions run in one VM. The gallery holds four TGA frames and
three frozen source directories. To replay a crescent scene, use
`midnight` or `twilight` in place of `moon` in the compile command above
and compare with its matching TGA. The live driver checks each image,
reapplies the cool palette and restores the original scene byte for byte.

[ADR 0039](docs/adr/0039-selective-skies.md) describes the two edits and
the saved instructions. The new daylight graph removes another 565,266
instructions from the seed-37 atmosphere pass. Rebuild any origin maps
made before this change.

### Check every graph probe

The [probe checker](tools/check_probes.py) replays the same coordinate
at each executed Hivemind operation, moves the trail and repeats the
inspection in the same VM. It uses the profiler to find the stops.
The default summary counts 34 probes and 90 visible values in each
generation. The eastern distance changes from 16 to zero.

```sh
python3 -I tools/check_probes.py
work="$(mktemp -d)"
python3 -I tools/check_probes.py --details > "$work/reference.json"
python3 -I tools/check_probes.py --probe-limit 11 --against "$work/reference.json"
```

Use `--against` after rebuilding the SDK to catch changes in graph
identity, source locations or intermediate values. The comparison
allows VM instruction counts and addresses to change. The checker
asks for 32 nodes and edges per probe. Try `--probe-limit 10` to see
the first incomplete return in `fold.hvb`. That operation has ten
nodes and eleven edges. See [ADR 0025](docs/adr/0025-probe-replay.md).

The [SDK checker](docs/adr/0026-framework-probe-regression.md) can
also compare different callers. Save the inputs to `phase` from the Ny
scratchpad, then check them from Matrix.

```sh
work="$(mktemp -d)"
"$NIL_SDK/nilprofile" --regress tools/scratch/step.ny -I code/terrain \
  --state u --function phase --require-all --save "$work/phase.json"
"$NIL_SDK/nilprofile" --regress tools/scratch/step.matrix -I code/terrain \
  --state u --function phase --require-all --against "$work/phase.json"
```

Both callers reach eight stops with 32 visible inputs. The
[test](tools/test_check_probes.py) compares the Hivemind entry against
the same Ny reference. Keep detailed reports private. These runs
repeat guest effects and reset only the walker coordinate.

### Catch a change that leaves the landscape unchanged

At coordinate 176 the western ridge is higher. Increasing the eastern
height from −38 to −37 leaves the walk's three readings unchanged.
The [line regression test](tools/test_check_probes.py) catches the
change in `east` at `relief.ny:20`, restores the source in the same VM
and matches the original reference again.

To compare the Ny and Matrix callers at the two shared stops, run
these commands from the Stillwater root. Give the debugger paths
relative to the scratchpad entry in `tools/scratch`.

```sh
work="$(mktemp -d)"
"$NIL_SDK/nilprofile" --regress tools/scratch/step.ny -I code/terrain --state u \
  --line ../../code/terrain/relief.ny:20 --line ../../code/terrain/erosion.matrix:17 \
  --save "$work/terrain.json"
"$NIL_SDK/nilprofile" --regress tools/scratch/step.matrix -I code/terrain --state u \
  --line ../../code/terrain/relief.ny:20 --line ../../code/terrain/erosion.matrix:17 \
  --against "$work/terrain.json"
python3 -I tools/test_check_probes.py -v
```

The callers agree on eight visible locals and advance `u` from 176 to
184. The tests include the Hivemind caller. Use `--lines` in place of
the two selectors for all executed Ny and Matrix lines, including
the caller's own lines. See [ADR 0027](docs/adr/0027-line-regression.md).

### Find one moving pixel

The [motion checker](tools/check_motion.py) follows the water strokes
of three consecutive animation frames. It moves one fleck down by
one pixel in memory, compares the same ticks and restores the original
graph without restarting the VM.

```sh
python3 -I tools/check_motion.py
```

The difference appears at **frame 2, hit 3**. The `y` input to
`stroke` changes from 179 to 180. Every first hit stays the same.
The three frames visit the operation 429, 413 and 419 times. The
checker counts all 1,261 visits and compares the first eight previews
per frame. Restoring the graph matches all 24 previews.

To catch a change beyond the sampled strokes, try the open-water edit.

```sh
python3 -I tools/check_motion.py --all-visits
```

This time the checker compares **all 1,261 visits**. It finds one
change at **frame 2, hit 293**. A single pixel moves from row 170
to 171. Restoring the graph matches every visit in the same VM.

Add `--details` to see the changed row in this mode or all three
traces in the sampled mode. See [ADR 0028](docs/adr/0028-motion-trace.md)
for sampling, [ADR 0029](docs/adr/0029-all-water-strokes.md) for full
coverage and [the SDK notes](research/sdk.md#trace-a-water-stroke)
for the Python API.

### Find the call that moved the pixel

```sh
python3 -I tools/check_motion.py --explain
```

`--explain` includes the full comparison. At stroke 293 the VM
identifies **call 159 in `motion`**. The edit rewired the fifth
argument from node 80 to node 570, which adds the offset to the
original row. Inside `stroke`, parameter 5 carries that row into
node 8. The checker verifies the path against both in-memory graphs.
Add `--details` to see the new row. See [ADR 0030](docs/adr/0030-stroke-caller.md)
and the [SDK walkthrough](research/sdk.md#trace-the-stroke-caller).

### Follow the row through a helper

```sh
python3 -I tools/check_motion.py --nested --details
```

This version routes all 40 drawing calls through one temporary
helper. Every visit now reaches `stroke` from **call 8 in
`forward_stroke`**. That call just passes the row along. Follow
`upstream` in the report to find which of the 40 calls supplied
the new row. The checker still finds call 159 in `motion` on the
same visit and verifies the restored animation in the same VM.
The helper lives only in the test scene. See [ADR 0031](docs/adr/0031-forwarded-stroke.md)
and the [SDK example](research/sdk.md#follow-a-forwarded-row).

### Find the operand that changed

```sh
python3 -I tools/check_motion.py --arithmetic --details
```

The temporary helper now computes `(y + width) - width`. The same
two operations run on every stroke. Width varies across the scene,
but on the changed visit it stayed at one pixel. The trace follows
only `y` through addition 8 and subtraction 9, then identifies call
159 in `motion` as the source of the new row. See
[ADR 0032](docs/adr/0032-calculated-row.md) and
[the SDK example](research/sdk.md#trace-a-calculated-row).

Run `python3 -I tools/verify_motion.py --arithmetic` for an independent
native check. It builds both graphs, stamps their visible strokes with
the mobile rasterizer and checks that the fleck moved from `(378, 170)`
to `(378, 171)`. Both adjacent ticks must match.

### Follow a value after its function returns

```sh
python3 -I tools/check_motion.py --returns --details
python3 -I tools/verify_motion.py --returns
```

The temporary wrapper calls `stroke_coordinate` twice before drawing.
Call 8 returns the row. Call 9 returns the column. Both have finished
by the time the debugger observes the stroke. On the changed visit
the report follows call 8 back to the edit in `motion`. The later
call still returns 378. The native check confirms that the fleck
moves down one pixel without changing columns. See
[ADR 0033](docs/adr/0033-returned-row.md) and the
[SDK example](research/sdk.md#trace-a-returned-row).

### Follow a value through two completed calls

```sh
python3 -I tools/check_motion.py --chain --details
python3 -I tools/verify_motion.py --chain
```

Here `stroke_coordinate(value, width)` delegates to
`stroke_axis(width, value)`. The row switches argument positions.
Both calls finish before the column is computed through the same
pair of helpers. One probe at `stroke` follows the row through
both returns to call 159 in `motion`. The native check confirms
the same one-pixel move at x=378. See
[ADR 0034](docs/adr/0034-return-chain.md) and the
[SDK example](research/sdk.md#trace-a-chain-of-returns).

## Edit the landscape

```sh
python3 -I tools/preview.py
```

Change **Seed** or **Camera** and press Enter to use the current program
again. Saving a source edit compiles a new generation. If compilation
fails, the viewer keeps the last completed frame visible. For a single
frame and a JSON digest without a display, run
`python3 -I tools/preview.py --headless --frames 1`.

For faster edits, run `python3 -I tools/preview.py --production`.
The watcher gets the program and file digests from the same checked
compile. Production builds omit test bodies from type checking. The
default preview checks those too. The palette driver uses production
mode for both its color tests and its live scene.

Run `python3 -IB tools/benchmark_reload.py --pairs 6` to compare watcher
time and child CPU before rendering. The [benchmark](docs/adr/0040-production-reload.md)
checks both modes against the same program bytes, input digests, probe
location and VM packets.

Press **Play seeds** or Space over the landscape to walk the seeds in
one VM. Pause stops further requests and lets a pending render finish.
The [headless playback example](docs/terrain.md#play-the-seeds) records
the seed and camera with each completed frame.

Click **Pin frame** or press **P**. Change the seed or camera and render
again. Drag across the image to compare the pinned view on the left with
the new frame on the right. Press **D** to highlight every changed pixel.
**Unpin** returns to the live image. You can also
[compare against a saved frame from the command line](docs/terrain.md#compare-two-frames).

![Stillwater comparing two camera positions and reporting 89,116 changed pixels](artifacts/comparison.png)

To move the path, leave the viewer open. Start Python in a second terminal
at the project root. If the checkout is elsewhere, export its absolute
path as `NIL_SDK` in this terminal too.

```sh
NIL_SDK="$(python3 -I tools/nil_paths.py)" &&
  export NIL_SDK PYTHONPATH="$NIL_SDK/hive.zip" &&
  python3
```

This example changes a tracked source file. Start with an unmodified
`code/terrain/trail.hvb`. Enter the following lines at the Python prompt.

```python
from hive import Source

trail = Source("code/terrain/trail.hvb")
trail.edit_literal("centerline", 164, 180).save()
```

Watch the probe on node 6. The path moves while the camera, seed and
frame counter stay in the running VM. Restore the original value before
running the source checks.

```python
Source("code/terrain/trail.hvb").edit_literal("centerline", 180, 164).save()
```

## Generate a scene on Android

The [Android app](mobile/readme.md) renders the lake on the device with the
NIL mobile kit. Press **Play**, then tap the landscape to hide the
controls while it runs. Tap again to bring them back. Drag to pan or tap
**New scene** for a single step. Stillwater remembers the view on restart.

[![Stillwater generating the original scene on Android](artifacts/android.png)](mobile/readme.md)

## Save a postcard revision

![GTK postcard editor showing a greeting from Windfall with At sunset selected](artifacts/postcards.png)

The [postcard driver](code/postcards/drive.py) enters a multilingual
name, selects **At sunset** and changes the greeting from Stillwater to
Windfall and back. It verifies the visible label against Hivemind node 17
and checks that the name, selection and edition counter survive the edit.

Choose a new directory with no symlinks or `..` in its path. These commands
save the Windfall revision beside the checkout and build it independently.
The snapshot contains just the postcard sources and a NIL project manifest,
so use the packaged `nilbuild` directly for this export.

```sh
windfall="$(dirname "$(pwd -P)")/windfall"
python3 code/postcards/drive.py --freeze "$windfall" &&
  (cd "$windfall" && "$NIL_SDK/nilbuild" build --sdk "$NIL_SDK")
```

Restoring a source snapshot preserves compatible VM state. It cannot undo
file writes or other external effects. Run only projects you trust.

## Recover a postcard after closing the VM

The first command saves three checked source revisions in a local journal.
The second inspects the Windfall edit without running the application.
The last command starts a fresh VM from that edit.

```sh
history_dir="$(mktemp -d)"
journal="$history_dir/postcards.hivejournal"
python3 code/postcards/drive.py --journal "$journal"
python3 -m hive.recover "$journal" --snapshot 2
python3 code/postcards/drive.py --resume "$journal" --snapshot 2
```

Only `caption.hvb` changed in revision 2. The new window opens at edition 1
with **Greetings from Windfall at sunrise, Mira!** The driver types `Zoë 雪`
and selects sunset again. The journal records the reopened sources as
revision 4. Running `--resume "$journal"` again uses that latest revision.

To [compare graph nodes](research/sdk.md#compare-graph-revisions), run
`python3 -m hive.recover "$journal" --snapshot 2 --graph caption.hvb`.
The SDK assembler finds one edit in `postcard`. Node 3 changed from a
10-byte string to an 8-byte string. The report omits the text itself.

Use a private local folder for long-term storage. The journal contains
the full source files in plaintext. It leaves out form input and VM state.
With Python's SQLite support and the SDK on `PYTHONPATH`, you can
[export a saved revision](research/sdk.md#recover-a-checked-source-revision)
even on a machine without GTK or the NIL compiler.

## Verify the renderer

```sh
python3 -I tools/test_nil_paths.py
python3 -I tools/sculpt.py --check
python3 -I tools/test_scratch.py
python3 -I tools/test_check_probes.py
python3 -I tools/test_check_motion.py
python3 -I tools/test_profile_motion.py
python3 -I tools/test_stroke.py
python3 -I tools/test_motion_colors.py
python3 -I tools/test_motion_edits.py
python3 -I tools/verify_render.py --bundle .execute/djinn-void/stillwater/stillwater
python3 tools/verify_live.py --djinn --native
python3 tools/verify_live.py --djinn --production --native
python3 tools/verify_live.py --rerun --djinn --native
python3 tools/verify_live.py --state --djinn --native
```

The first two checks exercise toolchain discovery and compare regenerated
graphs with the checked-in sources. The profile tests follow two live
revisions back to their builders and reject stale maps before startup.
The stroke test compares 632 cases against a pixel-by-pixel reference
with strict VM bounds checks, including every eight-pixel mask pattern.
The color test checks every gradient step against the general blend
function and a separate integer reference.
The edit test changes the fleck count in temporary graphs and removes
the foreground to check the last sunlit and first open-water strokes.
The render check passes guest arguments
through the bundled interpreter and verifies the reference images.
The live checks use temporary copies to compare VM and native
frames, reject invalid edits and verify that changing a default preserves
the current value. The [roadmap](docs/roadmap.md) records the tested
scenarios and current limits.

## Contributors and license

Stillwater is distributed under the [MIT License](license).

[Contributors](contributors.md) · [Project notice](notice.md)
