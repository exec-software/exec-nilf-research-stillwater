# Stillwater

Stillwater turns a seed and camera position into a pixel-art landscape. It draws a fire lookout, a path to the lake, pine-covered cliffs and a sailboat. The image below comes from the default scene at pixel scale 2.

![Stillwater at sunset](../artifacts/stillwater.png)

## Run a scene

Follow the [toolchain setup](../readme.md#build-the-toolchain) and build the project with Djinn from the Stillwater root. The entry point is `code/terrain/main.hvb`. The resulting executable bundles the NIL interpreter. Single renders need neither Python nor image libraries. The `--` separator sends options such as `--help` to Stillwater.

```sh
app=.execute/djinn-void/stillwater/stillwater
"$app" --strict-bounds -- --help
"$app" --strict-bounds -- artifacts/lookout.tga 37 0 2
"$app" --strict-bounds -- artifacts/west.tga 615 -42 1
```

After the optional `--live` flag, arguments are positional. To set a later argument, include the preceding ones.

| Argument | Default | Effect |
| --- | --- | --- |
| Output | `artifacts/stillwater.tga` | Write a 24-bit, top-left-origin TGA. The parent directory must exist. A successful write atomically replaces the destination. |
| Seed | `37` | An integer from 0 to 9999 controls ridge detail, vegetation, clouds and ripples. |
| Camera | `0` | Pan from −128 to 128. Positive values move the camera right. More distant layers move more slowly. |
| Pixel scale | `1` | Choose 1 for 512 × 288, 2 for 1024 × 576 or 3 for 1536 × 864. Each sample expands to a square of identical pixels. |

Use `--help` or `--version` as the first argument. Invalid numeric arguments exit with code 64 before rendering. A failed image write exits with code 1.

## Live rendering

Run `python3 -I tools/preview.py` to watch the scene update in a Tk window.
The viewer starts the project's own Djinn driver through the SDK's
`LiveSession`. It validates the TGA only at a completed frame boundary.
The headless variant `python3 -I tools/preview.py --headless --frames 1`
emits a JSON digest without a graphical dependency. To exercise the
decoder and the resize, probe and error states, run
`python3 -B tools/test_preview_ui.py` in a session with a display.

### Play the seeds

Click **Play seeds** or press Space with the landscape focused. The next
seed follows the phone's **New scene** sequence. A typed seed or camera
change gets its own render first. Each completed frame stays on screen
for at least 750 ms before another request. Pausing lets an in-flight
render finish. Typing, minimizing the window or a rejected edit pauses
playback. Pinning and comparison work throughout the walk.

Start the viewer with `--play` or collect a bounded sequence as JSON.

```sh
python3 -I tools/preview.py --headless --play --frames 3 --seed 37 --camera -42
```

Look for three `frame` records with one PID and generation, runs 1–3,
seeds 37, 4568 and 9719, and camera −42. The headless walk advances
immediately on completion. A competing source edit interrupts the walk
so the log cannot silently mix two revisions. Each run replaces the live
TGA. Add `--compare` to track changes against one saved reference.

The live inspector renders a complete landscape per seed. Use the
[native canvas](../mobile/readme.md) for motion within a landscape.

### Trace a pixel across live frames

Capture the first two seeds and export the first frame after the second
has replaced the live TGA. The example uses `jq` to read the preview log.

```sh
NIL_SDK="$(python3 -I tools/nil_paths.py)" && export NIL_SDK
work="$(mktemp -d)"
python3 -IB tools/preview.py --headless --play --frames 2 --scale 2 \
  --data-graphs "$work/frames" --pixel 512 288 > "$work/events.ndjson"
jq 'select(.event == "frame") | {generation, run, data_graph}' "$work/events.ndjson"
pin="$(jq -r 'select(.event == "frame" and .run == 1) | .data_graph.sha256' "$work/events.ndjson")"
PYTHONPATH="$NIL_SDK/hive.zip" python3 -B -m hive.data export \
  "$work/frames/g1-r1.hvd" --expect "$pin" --format png -o "$work/first.png"
next_pin="$(jq -r 'select(.event == "frame" and .run == 2) | .data_graph.sha256' "$work/events.ndjson")"
PYTHONPATH="$NIL_SDK/hive.zip" python3 -B -m hive.data replay \
  "$work/frames/g1-r1.hvd" "$work/frames/g1-r2.hvd" --pixel 512 288 \
  --expect "$pin" --expect-other "$next_pin"
```

The replay command opens a separate probe VM with a fixed Hivemind
reader. It samples the original, rejects the second frame under the
original pin, samples the approved revision and restores the first.
All four runs share one code generation.

Each `frame` event now includes a `data_graph` object. Its SHA-256 covers
the whole HVD1 file. The outer event still identifies the TGA. One span
represents one row of the scaled image. Equal rows can share a payload.
The optional `--pixel X Y` uses zero-based coordinates from the top left.
`pixel.offset` counts bytes from the start of the unpacked BGR raster.
`pixel.wire_offset` points to the blue byte in the saved graph. `pixel.rgb`
gives the color as six hex digits in display order.

From the second frame onward, `previous_sha256` identifies the prior graph
and `diff` counts changed rows, listing the first 16. A rejected edit leaves
the previous graph in place. The capture directory must be new and its
parent must exist. Use `--frames` to bound disk use. If you need to verify
the capture later, keep the event log in a trusted location separate from
the files it describes.

### Compare two frames

Press **P** to keep the displayed frame, then change the controls or save
a source edit. Drag the divider to reveal more of either image. Each side
shows the generation, run, seed and camera of the completed frame. **D**
switches between the split and a map of changed pixels in amber. A rejected
edit leaves both frames intact. Press **P** again to release the pin.

To start with an existing reference, use `--compare FILE.tga`. The preview
reads it once before launching the VM, even if the renderer will overwrite
that same path. These commands use the first render as the reference.

```sh
python3 -I tools/preview.py --headless --frames 1
python3 -I tools/preview.py --headless --frames 1 --seed 615 --camera -42 \
  --scale 2 --compare artifacts/live.tga
```

The second `frame` event contains a `comparison` object with the reference
file's SHA-256, `changed_pixels`, `total_pixels` and `bounds`. A pixel counts
once if any channel changes. The logical grid is always 512 × 288. The
comparison samples the top-left pixel of each repeated square at 2× and 3×.
Bounds are `[left, top, right, bottom]` with the right and bottom edges
excluded. They are `null` for identical images. The example changes 89,116
of 147,456 pixels in `[0, 7, 512, 288]`. Only `--compare` adds the
`comparison` field.

### Watch sources directly

The Djinn command below starts the SDK watcher and forwards `--live` to the renderer. The equivalent SDK command shows the two include paths the application needs. Use one command at a time. The optional `--events` log needs a fresh name for each session.

```sh
NIL_SDK="$(python3 -I tools/nil_paths.py)" && export NIL_SDK
.execute/djinn.an live -- --live artifacts/live.tga 37 0 1

PYTHONPATH="$NIL_SDK/hive.zip" python3 -m hive.live code/terrain/main.hvb \
  -I "$NIL_SDK/nilstd" -I "$PWD/code/terrain" \
  --events artifacts/live.ndjson -- --live artifacts/live.tga 37 0 1
```

Wait for `Stillwater frame 1 generation 1 run 1` before making an edit. A code edit starts run 1 of the next generation. In the preview, enter a seed or camera position and press Enter to run the current code again. The VM retains the latest inputs across code edits. The frame counter keeps advancing across both kinds of change. It counts completed live renders. The raw terminal examples leave image display to your own viewer. Press Ctrl+C to stop. With a normal interpreter or native executable, `--live` renders one frame and exits.

For a reversible edit, change `(fine over 7) minus 3` to `(fine over 7) minus 5` in `erosion.matrix` and save. This lowers the islands. Restore the original value and save again. The watcher reads the source files directly. Editing the Python generator affects the running scene only after you regenerate the binary files.

### State in a running scene

The **STATE** line beside the graph probe shows how many slots survived
the last accepted edit. A wide window also shows the first new name and
type. A rejected edit leaves that summary and the frame intact, with the
incompatible slot named in the diagnostic below.

The Hivemind declaration `state("frames", "i32", 0)` gives the session a named counter, `stillwater::frames`. The renderer increments it after each successful live write. A fresh VM starts at zero. Within the same VM, a compatible code edit keeps the current value. Changing only a slot’s initializer affects fresh sessions.

Run `python3 tools/verify_live.py --state --djinn --native` to follow six frames in a temporary copy. The verifier reads the Hivemind frame counter after each render. It adds the Ny global `relief::ridge_offset` with an initial value of 3 and changes the seed. When it edits the initializer to 9, the running VM still reports 3. The fourth frame matches the third byte for byte. A fresh native render uses 9 and produces a different image.

The VM rejects an edit that would widen the stored integer from `i32` to `i64`. Restoring the type and raising a summit produces frame 5. The verifier saves a native render of this repaired scene at 9. It then asks the VM to set the frame counter to 90 and the offset to a value outside the range of `i32` in one request. The VM rejects both writes. The counter stays at 5, the offset stays at 3 and the image stays intact.

At a waiting frame, use the SDK to inspect or adjust the running scene. These calls assume the temporary Ny declaration has been added.

```python
slots = session.inspect_state("stillwater::frames", "relief::ridge_offset")
frame = session.rerun(updates={"relief::ridge_offset": 9})
```

The verifier uses the asynchronous form, `request_rerun`, to check that the VM acknowledges the update with `compile_ms` equal to zero. Frame 6 is run 2 of generation 4. The source stays unchanged and the image now matches the saved native render byte for byte.

## How it works

The program samples a height field on a staggered isometric grid. Each column projects into a diamond top and two differently lit side faces. It draws the water and reflected silhouettes first, then sweeps through columns from back to front. Pines and the lookout share the column ordering. The mountains, sky and sailboat are layered pixel art. The camera pans horizontally and maintains a fixed viewing angle.

The reflection pass records one elevation per grid point. The terrain pass reads those heights in the same order, so a column and its reflection share a single height calculation. Each new frame overwrites the visited height slots, including after a live edit. The renderer reuses the same pixel and height buffers and allocates one output buffer per scale on first use. At a fixed scale the large allocations are reused. Switching back to a smaller scale retains the larger buffer.

The renderer clips each rectangle once. The desktop frame calls
`try_fill_rows` with the first visible pixel, clipped width and height,
and a stride of 512 elements. The mobile and animation module uses the
same clipping logic and calls `try_fill_range` for each visible row.
Contiguous fills also draw sky rows and reset the animation mask.
Only the exposed bottom tips of the inner column faces need an extra stroke.

All of this runs in NIL. The program draws into a shared integer framebuffer.
The desktop graph writes the 18-byte TGA header, calls the Ny raster
module's `try_pack_bgr24` to fill the payload and checks the result before
calling the standard library's atomic file writer. No texture or pre-rendered backdrop is loaded.

## Language boundaries

Each call below contributes to the image. The underlying module dependencies are acyclic.

| Source | Responsibility and calls |
| --- | --- |
| [main.hvb](../code/terrain/main.hvb) | Hivemind draws the scene. Its elevation graph queries Ny’s `relief::ridges` and Matrix’s `erosion::path_distance`. |
| [relief.ny](../code/terrain/relief.ny) | Ny shapes four slopes with Hivemind’s `contours::distance` and adds Matrix’s `erosion::roughness`. |
| [erosion.matrix](../code/terrain/erosion.matrix) | Matrix samples Ny’s `waves::wave` at two wavelengths and measures the distance to its inline trail centerline using Hivemind’s `contours::distance`. |
| [waves.ny](../code/terrain/waves.ny) | Ny uses `inline hive "fold.hvb"` to include the private `phase` function, then folds the result around zero with `contours::distance`. |
| [fold.hvb](../code/terrain/fold.hvb) | A binary declaration without a module header. Its signed phase calculation belongs to the host module as `waves::phase`. |
| [trail.hvb](../code/terrain/trail.hvb) | Matrix includes this binary declaration as `erosion::centerline`. Both the steps and the tree clearance follow the same trail through the scene. |
| [contours.hvb](../code/terrain/contours.hvb) | An imported Hivemind module provides absolute distance and seeded point scattering. |

## Application graphs

Across the four Hivemind files, the SDK traces 20 functions with `@fn` and four independent tests with `@test`. All 24 bodies are binary Hivemind graphs. Each records the intermediate values an operation uses and the order of its side effects.

| Graph functions | Work performed by NIL |
| --- | --- |
| `main` | Validate the scene inputs at each boundary, retain the frame counter and reuse the render buffers. |
| `distance`, `phase`, `centerline`, `scatter`, `blend` | Fold the terrain waves, position the trail, scatter details by seed and interpolate color channels. |
| `box`, `column`, `fir` | Clip rectangles once, draw lit faces and fill the staggered grid with pines. |
| `atmosphere`, `ranges`, `bird` | Generate the sky, water and mountain layers. Select just the needed color blend for each band. Read the flock from an array of five coordinate pairs. |
| `lookout`, `sail` | Position the tower supports and window bars from arrays of offsets, then draw the boat and its reflection. |
| `elevation`, `reflection`, `terrain` | Sample one height field for reflected and solid columns. A lazy choice evaluates the staircase or the island profile at each sample. |
| `tga_header`, `save`, `render` | Order the layers, construct a byte array for the image header, expand the pixels in BGR order, write the file and report the destination. |

The generator’s `span` helper traces a loop body once. A mutable counter in the graph advances at runtime. The `grid` helper uses two such loops to keep world coordinates aligned between terrain and reflections. The runtime never loads the generator.

## Inspect and test

Four unit tests contain 31 graph assertions covering the lookout elevation and stairs, clipped framebuffer writes, color interpolation and the 3× TGA header. The render check runs an already-built artifact in a temporary directory. It compares each unscaled TGA against a saved digest for three seed and camera pairs, checks every repeated pixel at 2× and 3×, preserves spaces in the reported output path and exercises failure paths.

```sh
NIL_SDK="$(python3 -I tools/nil_paths.py)" && export NIL_SDK
src=code/terrain/main.hvb
for file in code/terrain/*.hvb; do "$NIL_SDK/nilassembler" --hvb-check "$file"; done
"$NIL_SDK/nilassembler" --hvb-dump "$src" > .execute/djinn-void/terrain-nodes.json
"$NIL_SDK/niltest" run -I "$NIL_SDK/nilstd" -I "$PWD/code/terrain" "$src"
"$NIL_SDK/nilcompiler" -q --no-bundle -I "$NIL_SDK/nilstd" -I "$PWD/code/terrain" \
  "$src" -o .execute/djinn-void/terrain.nil
python3 tools/verify_live.py --calls .execute/djinn-void/terrain.nil
python3 tools/verify_render.py --bundle .execute/djinn-void/stillwater/stillwater
```

The graph inspector gives each test its own set of operation IDs. Use the packaged Python module to list every graph or inspect just the TGA header assertions.

```sh
PYTHONPATH="$NIL_SDK/hive.zip" python3 -m hive "$src"
PYTHONPATH="$NIL_SDK/hive.zip" python3 -m hive "$src" \
  'test:The 3x TGA header stores both dimensions in little-endian order'
```

With an LLVM-enabled build, run the same tests on both backends and verify the native artifact.

```sh
"$NIL_SDK/niltest" run --target all -I "$NIL_SDK/nilstd" -I "$PWD/code/terrain" "$src"
native=.execute/djinn-void/stillwater-native
"$NIL_SDK/nilcompiler" --native -I "$NIL_SDK/nilstd" -I "$PWD/code/terrain" "$src" -o "$native"
python3 tools/verify_render.py "$native"
python3 tools/verify_live.py --djinn --native
python3 tools/verify_live.py --rerun --djinn --native
python3 tools/verify_live.py --state --djinn --native
python3 tools/verify_live.py --fills --djinn --production --native
python3 tools/verify_live.py --writer --djinn --production --native
```

The `--fills` test replaces the desktop rectangle graph with the mobile
row loop, then restores the original bytes in the same VM. Each edit
has to recreate the output file. All three frames must match each other
and the seed 37 reference. With `--native`, the test also checks each
revision against a fresh native build.

The `--rerun` test checks six frames in two code generations. It changes the seed and camera, then edits an inline Hivemind function, doubles the output scale and restores the defaults. It verifies the original output path and compares the application's printed run counter with the SDK. The desktop controls keep the original scale. Programmatic reruns may select scales 1 through 3.

The default live test uses a private source copy. With `--djinn` it runs the project driver against copies of both manifests. Without that flag it runs the SDK watcher directly. Both routes sample the `centerline` graph in Matrix’s inline source on every accepted revision. The value at node 6 moves from 164 to 180 in frame six and persists through frame seven. It checks the linked calls in all six directions between languages and both inline calls. It then edits the Ny summit, Matrix erosion, imported scattering graph, both inline graphs and the sail color one at a time. It also submits invalid Matrix and checks that the watcher keeps the last good frame until the error is repaired. It verifies the VM process ID, the frame and generation counters, and each new image. The optional `--native` comparison compiles an independent reference for each source revision and input combination.

## Archive the animation

The native motion check can save its three scenes as a full-color HVA1
archive. Use the [matched Linux SDK](../readme.md#build-the-toolchain)
with native compilation enabled. Run these commands from the Stillwater
root. The example uses `jq` to read the final JSON receipt.

```sh
NIL_SDK="$(python3 -I tools/nil_paths.py)" && export NIL_SDK
work="$(mktemp -d)"
python3 -IB tools/verify_motion.py --archive "$work/clip.hva" > "$work/check.log"
root="$(tail -n 1 "$work/check.log" | jq -er .root_sha256)"
export PYTHONPATH="$NIL_SDK/hive.zip"
python3 -B -m hive.views inspect "$work/clip.hva" --pixel 20 144 81 --expect-root "$root"
python3 -B -m hive.views frame "$work/clip.hva" --frame 20 --format png \
  --expect-root "$root" -o "$work/frame.png"
python3 -B -m hive.archive export "$work/clip.hva" --expect-root "$root" -o "$work/clip.avi"
```

Each seed contributes 30 frames in order, starting with 37, then 4568
and 9719. At 12 frames per second, the clip runs for 7.5 seconds. Frame
and pixel coordinates start at zero. Frame 20 is seed 37 at tick 42.
With the default scene, pixel `(144, 81)` has RGB value `f39880` and
stored BGR bytes `8098f3`. The query also reports its logical offset,
archive segment, page and physical byte position.

The exporter checks all 90 frames against the native output before
publishing the archive. It requires a new path and uses neither Pillow
nor FFmpeg. Add `--gif "$work/preview.gif"` to the motion check to
generate a palette preview in the same run. Only that option needs
Pillow. Keep the trusted root digest separately if you intend to
verify the archive later. See [ADR 0046](adr/0046-motion-archive.md).

## Watch a water fleck

Run the following command on a POSIX host with the matched SDK. The
check uses a private live VM and needs neither a window nor a phone.

```sh
python3 -IB tools/check_motion.py --watch
```

The JSON follows one change in tick 3 of seed 37. The second warm frame
is the same tick in each generation.

1. `change.explanation` identifies call 159 in `motion`. The edit rewires
   its row input from node 80 to addition 570. Only visit 293 of `stroke`
   in this frame sees a changed row.
2. `watch.field` follows the write cursor to visible record 166 of 277
   (zero based). The four-byte `y` at offset 2,660 changes from 170 to
   171. A stroke can be clipped or split, so the visit number alone
   would point to the wrong record.
3. `watch.pixels` shows RGB `bd9890` moving from (378, 170) to (378, 171).
   Each capture is a one-frame archive, so both selections use frame 0.
   Each reports its own byte offset, graph page and archive roots.
4. `watch.restored` confirms the original command stream and all 147,456
   pixels returned byte for byte after undo.

This mode includes the three selected values in the report. It discards
the captures after comparison. Add `--chain` to route the same edit
through two completed helper calls. See [the capture design](adr/0047-motion-watch.md).

## Trace pixels after the VM exits

To keep the evidence from the [water fleck check](#watch-a-water-fleck),
use `--provenance` with a new file. The capture contains the actual
original and edited `landscape.hvb` snapshots, visit fingerprints,
selected input values, command streams and images. Treat it as private
debugging material. The regular `--watch` still discards these captures.

Run this from the project root with the [matched SDK](../readme.md#build-the-toolchain).
The second process needs only the SDK library, the saved file and the
root recorded by the first process.

```sh
work=$(mktemp -d)
python3 -IB tools/check_motion.py --provenance "$work/tick.hva" > "$work/receipt.json"
pin=$(python3 -I -c 'import json,sys; print(json.load(sys.stdin)["provenance"]["root_sha256"])' < "$work/receipt.json")
export PYTHONPATH="$NIL_SDK/hive.zip"
python3 -BS -m hive.provenance verify "$work/tick.hva" --expect-root "$pin"
python3 -BS -m hive.provenance trace "$work/tick.hva" --expect-root "$pin" \
  --asset edited-frame --pixel 0 378 171
```

The three BGR bytes at offset 264,022 came from record 166 in
`edited-commands` at offset 2,656. Its row field starts at 2,660.
The writer was visit 293 of `stroke` in warm frame 2, called from
`motion` node 159 in generation 2. Pixel coordinates use the single
stored frame, numbered 0. The visit stream numbers frames and hits from 1.

Try `--asset before-frame --pixel 0 378 170` for the original write.
At the same coordinate in `edited-frame` the background has no observed
motion writer. Expect `unknown`. Add `--chain` to the capture command with
a fresh destination to include the forwarding caller. Keep the approved
root separately when transferring a capture. See [the writer mapping
decision](adr/0048-persistent-writers.md) for scope and limitations.

## Follow a stroke across text, sound and pixels

Start with the [private capture and pin](#trace-pixels-after-the-vm-exits)
above. The application can stay closed. The following commands use the
same `work`, `pin`, `NIL_SDK` and `PYTHONPATH` as that example.

```sh
python3 -IBS tools/motion_tracks.py "$work/tick.hva" --expect-root "$pin" \
  --hive "$NIL_SDK/hive.zip" -o "$work/tracks.hva" > "$work/tracks.json"
tracks=$(python3 -I -c 'import json,sys; print(json.load(sys.stdin)["root_sha256"])' < "$work/tracks.json")
python3 -BS -m hive.provenance related "$work/tracks.hva" --expect-root "$tracks" \
  --asset edited-audio --sample 10624 1 \
  --as edited-cues text --as edited-frame pixel --as edited-audio sample \
  --as edited-commands x:i32le,y:i32le,width:i32le,rgb:i32le
```

Each record gets a UTF-8 line and 64 stereo sample frames. At the start
of that window, the left and right signed 16-bit values divided by 16
give the stroke's X and Y. This diagnostic signal runs at 8 kHz in
command order. It has no playback-time relationship to the AVI frame.

For command 166 the right sample changes from 2,720 to 2,736. The edited
cue reads `x=378 y=171 ×001 #bd9890`. Use `--asset edited-cues --text 166 8 --count 3`
or `--asset edited-frame --pixel 0 378 171` in place of the audio selector.
All three find the same writer and its effects. For a fully covered
stroke try `--asset edited-cues --text 9 0`. The record, cue and sample
window survive even though there is no final pixel.

Export ordinary files to new paths with the same pin.

```sh
python3 -BS -m hive.provenance export "$work/tracks.hva" --expect-root "$tracks" \
  --asset edited-cues -o "$work/edited.txt"
python3 -BS -m hive.provenance export "$work/tracks.hva" --expect-root "$tracks" \
  --asset edited-audio -o "$work/edited.wav"
```

The [offline track decision](adr/0049-motion-tracks.md) covers the
encoding, limits and interpretation. Keep the full capture private.
An exported track contains the chosen data without the graph source.

## Rebuild only the affected ranges

Use the [matched SDK](../readme.md#build-the-toolchain) and a new
private directory. This check reads the background from the live
meter, repaints the old and new footprints and checks the result
against the full edited frame. Add `--chain` for a forwarded call.

```sh
work=$(mktemp -d)
export PYTHONPATH="$NIL_SDK/hive.zip"
python3 -IB tools/check_motion.py --incremental --provenance "$work/tick.hva" > "$work/run.json"
pin=$(python3 -I -c 'import json,sys; print(json.load(sys.stdin)["provenance"]["root_sha256"])' < "$work/run.json")
python3 -IBS tools/motion_tracks.py "$work/tick.hva" --expect-root "$pin" \
  --incremental -o "$work/delta.hva" > "$work/delta.json"
python3 -IBS tools/motion_tracks.py "$work/tick.hva" --expect-root "$pin" \
  -o "$work/full.hva" > "$work/full.json"
cmp "$work/delta.hva" "$work/full.hva"
```

The full build and the incremental one must have identical bytes.
See `watch.incremental` in `run.json` and `incremental.targets` in
`delta.json`. Here is the work on the edited revision.

| Output | Recomputed | Reused | Changed bytes |
| --- | ---: | ---: | ---: |
| Frame | 2 pixels | 147,454 pixels | 6 |
| UTF-8 | 1 cue | 276 cues | 1 |
| PCM16 stereo | 1 window | 276 windows | 82 |

The track builder produces the original revision once, then applies
the edit. The right channel changes in 62 of the window's 64 sample
frames. A changed 16-bit value can change both bytes. Every cue and
sample still leads to the edited writer, even when its bytes are reused.

Preview the fixed-layout dependencies from the saved result with no VM
and no encoders. The planner reports a 25-byte cue and 256-byte sample
window, both derived from record 166.

```sh
root=$(python3 -I -c 'import json,sys; print(json.load(sys.stdin)["root_sha256"])' < "$work/delta.json")
python3 -BS -m hive.incremental "$work/delta.hva" --expect-root "$root" \
  --source before-commands edited-commands --target before-cues --target before-audio
```

The check still renders the full frame for comparison, and archive
publication writes a complete file. The counts measure work avoided
in the incremental path. If record counts differ, build the tracks
without `--incremental`. See [the incremental decision](adr/0050-incremental-motion.md)
for the distinction between fixed records and moving pixels.

## Preview stroke edits in one session

Use the `work` directory and `pin` from
[the incremental check](#rebuild-only-the-affected-ranges). Leave off the
here-document to enter one JSON object per line interactively. Replies
are flushed as each command completes. The process starts at revision
zero and keeps the original tracks open.

```sh
python3 -IBS tools/track_session.py "$work/tick.hva" --expect-root "$pin" \
  --hive "$NIL_SDK/hive.zip" -o "$work/session.hva" <<'REQUESTS'
{"op":"inspect","record":166}
{"op":"bind","source":"edited","revision":0}
{"op":"inspect","record":166}
{"op":"edit","record":166,"y":172,"revision":1}
{"op":"inspect","record":166}
{"op":"undo","revision":2}
{"op":"redo","revision":3}
{"op":"undo","revision":4}
{"op":"inspect","record":166}
{"op":"freeze","revision":5}
REQUESTS
cmp "$work/session.hva" "$work/full.hva"
```

| Record 166 | Y | First right sample | Writer |
| --- | ---: | ---: | --- |
| Before | 170 | 2720 | Original visit |
| Edited recording | 171 | 2736 | Edited visit 293 |
| Manual edit | 172 | 2752 | Unknown |
| Final undo | 171 | 2736 | Edited visit 293 |

`edit` accepts any combination of integer `x`, `y`, `width` and `rgb`
within the stroke bounds. A changed buffer loses writer attribution
for all its records until you undo or bind a recording. Use `before`
or `edited` as the source. Send the latest returned revision on every
operation except `inspect`. Rejected commands return `ok: false` and
leave the revision unchanged. The limit is 4,096 bytes per line,
including the newline.

The session previews cues and stereo samples. Both recorded frames
stay unchanged. Only `freeze` writes to the new path provided at startup.
EOF discards any unpublished work. See [the session decision](adr/0051-track-sessions.md).

## Edit a stroke and inspect the pixels

Use the [matched SDK](../readme.md#build-the-toolchain). Save one tick
including the unpainted background. The ordinary recording omits this
asset. For the forwarded call path add `--chain` to the capture command.

```sh
work=$(mktemp -d)
python3 -IB tools/check_motion.py --with-background --provenance "$work/tick.hva" > "$work/run.json"
pin=$(python3 -I -c 'import json,sys; print(json.load(sys.stdin)["provenance"]["root_sha256"])' < "$work/run.json")
```

Open the Tk editor. On a smaller display it uses the native 512 × 288
frame. On a larger display it doubles each pixel.

```sh
python3 -IBS tools/stroke_studio.py "$work/tick.hva" --expect-root "$pin" --hive "$NIL_SDK/hive.zip"
```

Click the scene to move stroke 166. Shift-click a painted pixel to pick
its visible owner. Use the arrow keys to move by one pixel, brackets to
cycle through records and minus or plus to change width. Click the color
swatch to recolor a stroke. The magnifier marks the first pixel. The
two graphs show 64 stereo sample frames for this command. The numbers
are the first left and right samples. **Before** and **Edited** restore
recorded inputs. **Freeze** saves a new independent capture.

For automation, use the same session through JSON lines. Each `pixel`
query reports the displayed color, the visible command index and any
observed writer. A background pixel has a null record. Coordinates
start at the top left.

```sh
python3 -IBS tools/track_session.py "$work/tick.hva" --pixels --expect-root "$pin" \
  --hive "$NIL_SDK/hive.zip" -o "$work/result.hva" <<'REQUESTS'
{"op":"pixel","x":378,"y":170}
{"op":"bind","source":"edited","revision":0}
{"op":"pixel","x":378,"y":170}
{"op":"pixel","x":378,"y":171}
{"op":"edit","record":166,"y":181,"revision":1}
{"op":"inspect","record":166}
{"op":"pixel","x":378,"y":181}
{"op":"undo","revision":2}
{"op":"freeze","revision":3}
REQUESTS
```

The recorded move restores the background at (378, 170) and puts the
fleck at (378, 171). At row 181, the manual edit changes the cue and
right sample to 2896. A later stroke, record **172**, covers the edited
fleck. The pixel therefore reports record 172 and no observed writer.
Undo restores the recording. Reopen the result through `hive.provenance`
using the root from the freeze receipt. The `preview-frame` AVI should
match `edited-frame` exactly. The original frames remain available.

See [the editor decision](adr/0052-stroke-studio.md) for capture
requirements, visibility and session lifetime.

## Check a stroke with native Matrix

Start with the [background capture](#edit-a-stroke-and-inspect-the-pixels)
above. Keep `work` and its trusted `pin` in the same shell. Use the
matched Linux SDK, or set `tools` to the extracted NIL AI workload.

```sh
tools="$NIL_SDK"
python3 -IBS tools/check_hivepick.py "$work/tick.hva" --expect-root "$pin" \
  --sdk "$tools" -o "$work/picks" > "$work/checked.json"
```

The checker compares three revisions against the editor, then writes a
new directory. Each revision has two HVD1 files, one for the commands
and one for the displayed pixels. Keep the checked manifest with the
export. Each file has its own trusted SHA-256. The enclosing capture
has a separate root.

```sh
commands=$(python3 -IBS -c 'import json,sys; print(json.load(sys.stdin)["revisions"]["edited"]["commands"]["sha256"])' < "$work/checked.json")
"$tools/hivepick" owner "$work/picks/edited-commands.hvd" "$commands" 512 288 378 171
"$tools/hivepick" bytes "$work/picks/edited-commands.hvd" "$commands" 2656 16
```

The two queries run without Python or a VM once you have the pin.
Record 166 moves from row 170 to 171. Its 16 bytes start at offset
2,656. The tag is the color `#bd9890` in decimal. In the manual
revision the same command moves to row 181, where record 172 paints
over it. A lookup there returns 172 even though the bytes for record
166 describe that point. To trace the original VM call, reopen the
recording in the [stroke editor](#edit-a-stroke-and-inspect-the-pixels).

## Profile the animation

Select the [pinned Djinn package](../readme.md#build-the-toolchain).
The following experiment uses the same Hivemind motion graph that draws
the birds, boat and water on Android. It runs in a private host VM, so
you can try it without a window or phone.

```sh
python3 -I tools/profile_motion.py --frames 120 --counts-only --flecks 200 --focus-run 45
```

The driver prepares seed 37 at camera zero once. It keeps the foreground
mask and stroke storage alive across reload points. It measures runs 2
through 121, changes the water loop from 340 flecks to 200 in memory,
then measures the same ticks again. The first run in each generation
is warmup. Closing the session discards the edit.

Read `previous` for the baseline and `metrics` for the active graph.
`changes` ranks differences in average work per tick. On this revision
the average fell from 273,626 to 191,281 VM instructions. The largest
change was in `stroke`. Neither set of warm ticks allocated any logical
heap bytes. Fewer flecks change the image, so the app keeps 340.

For a comparison the driver also asks Hivemind for `paired=True`.
Check `paired.frames` and the `lower`, `equal` and `higher` counts under
`paired.metrics.instructions`. Negative changes mean fewer instructions.
The percentiles describe the signed differences between matching ticks.
`paired.budget` counts recovered and newly missed deadlines as well as
ticks that stayed on the same side of the budget. VM timing includes
profiling overhead and varies with host load.

Read `paired.groups.added` and `paired.groups.saved` to see how the
work moved. Each direction ranks groups by total magnitude over the
matched runs. `runs` counts affected ticks and `max_run` identifies the
first occurrence of the largest change. A group can appear in both
rankings. For each direction the listed totals plus `remainder` give
`total`. Include the corresponding entry in `paired.groups.unattributed`
when reconciling the two totals with the frame delta.

The optional `focus` object explains one matched tick. In the example
above, tick 45 fell from 270,925 to 189,359 instructions. `stroke`
saved 41,825, `motion` saved 37,035 and unattributed work fell by
2,706. `changes` lists at most ten groups. Check `changed_groups` before
summing the list. With `--by-origin`, the focus groups lines by helper.
With `--by-target`, it compares calls. The whole-window report is unchanged.

Pass `--focus-run peak` to select the earliest largest signed change in
the ranked metric. If every tick improved, this finds the smallest saving.
An explicit number must be a measured warm run from 2 through
`--frames` plus one. Both options require `--baseline` or `--flecks`.
The driver queries the same retained history without another VM run.

Omit `--flecks` to measure the original scene alone. Pass any value from
0 through 339 to try a lighter water layer. Use `--sort calls` or
`--sort allocated` to change the ranking. Omit `--counts-only` for
per-instruction timing. Both modes measure elapsed VM time on each tick.
`--budget-ms` defaults to 1000/24. Misses vary with host load. This
measurement excludes native drawing, display refresh and time spent
waiting between ticks.

### Trace a hot line to the generator

Save the current landscape and its maps before editing the generator.
Only the trusted builder in this checkout runs. Its output must match
the checked-in graphs byte for byte. Choose a fresh map directory.

```sh
work="$(mktemp -d)"
cp code/terrain/landscape.hvb "$work/before.hvb"
python3 -I tools/profile_motion.py --counts-only --frames 120 --by-origin --save-origins "$work/maps"
PYTHONPATH="$NIL_SDK/hive.zip" python3 -m hive code/terrain/landscape.hvb stroke 153 --origins "$work/maps/landscape.hvb.origins.json"
```

On this revision, the top line is the span writer inside `scan`.
It costs 30,019 VM instructions per tick. The top three individual IDs
are 153, 156 and 161. The command above follows the less-than comparison
back to the span writer. The most expensive operation
across the entire line is `break_if`. Its eight contributing IDs together
cost 4,835 instructions per tick.
Add `--slice up` to see the producers of that value.

Each hotspot's `nodes` list ranks up to three contributing operations.
Their `total` values plus `remainder` equal the line total. `example_ids`
lists those same IDs in cost order. The metric is the one selected by
`--sort`. For instance, `--sort calls` includes only operations that
actually dispatched a call during the measured ticks.

`operations` groups every contributing ID before ranking the top three
operation and operator combinations. Each entry counts the distinct IDs
in `nodes`. Add `operation_remainder` to the group totals to recover the
same line total. Use the two rankings separately to avoid double counting.

After changing `motion` or `stroke` and regenerating the graphs, compare
against the saved pair in the same shell.

```sh
python3 -I tools/profile_motion.py --counts-only --frames 120 --by-origin \
  --baseline "$work/before.hvb" --baseline-origins "$work/maps/landscape.hvb.origins.json"
```

`changes` includes lines that moved. `helper_changes` combines lines
within each helper, file and graph function, including same-named lambdas.
For `--by-origin` comparisons, `paired.groups` tracks the lines and
`paired.helpers` combines the lines of each helper before comparing runs.
Use the helper view when an edit moves an otherwise unchanged line.
The other terrain modules use the current checkout in both generations.
Map files contain relative paths and helper names. Regenerate them after
any Python change, even one that leaves graph bytes unchanged. An in-memory
`--flecks` edit has no corresponding builder map.

### Measure the water loop

To reproduce the [visible run comparison](adr/0020-visible-runs.md) without
an old map, compare function costs against the previous graph.
Use a trusted baseline. Extract only `motion` and `stroke` into a private
copy of today's renderer. This keeps the sky and palette identical across
the two measurements. The following commands execute both versions.

```sh
work=$(mktemp -d)
git show 276aef4642d6b860baaffb5ce7bc1d7b8d77cf1f:code/terrain/landscape.hvb > "$work/prior-history.hvb"
cp code/terrain/landscape.hvb "$work/prior.hvb"
PYTHONPATH="$NIL_SDK/hive.zip" python3 -m hive "$work/prior.hvb" \
  -I code/terrain -I "$NIL_SDK/nilstd" \
  --copy-graphs "$work/prior-history.hvb" motion stroke --apply
python3 -I tools/profile_motion.py --frames 120 --counts-only --baseline "$work/prior.hvb" --focus-run peak
python3 -I tools/verify_motion.py --baseline "$work/prior.hvb"
python3 -I tools/verify_motion.py --baseline "$work/prior.hvb" --flecks 136
python3 -I tools/test_motion_edits.py
python3 -I tools/test_motion_colors.py
python3 -I tools/test_stroke.py
```

The verifier applies `--flecks` to both temporary graphs. Counts from
0 to 339 are valid. Omit the option for the original 340. Without a
baseline, the same option checks the current graph and can be combined
with `--gif`. No source files change. The first 135 flecks are sunlit.
Some landscapes hide the first open-water fleck, so the edit test also
checks the transition with an unobstructed mask.

Use `--vm` for the strict interpreter without profiling. The native
commands require Linux and a C compiler. Keep the commands on the same
available CPU with `taskset -c` if desired. The last command compares
the current graph with itself to estimate noise.

```sh
python3 -I tools/benchmark_motion.py --vm --baseline "$work/prior.hvb" --pairs 16
python3 -I tools/benchmark_motion.py --baseline "$work/prior.hvb" --pairs 80
python3 -I tools/benchmark_motion.py --baseline code/terrain/landscape.hvb --pairs 20
```

Each pair runs 120 calls per version at seed 37 and camera zero. The
driver checks every output word during warmup, alternates execution
order and exchanges module positions for the second half. The pair
count must be a multiple of four from 4 through 100. Read
`wall.median_reduction_percent` for the median of paired reductions.
The native path also reports `thread_cpu`. The VM reads a monotonic
millisecond clock. The report records the clock unit in `clock_unit_ns`
and converts both backends to nanoseconds. Each `batches_ns` row contains the
baseline and current batch durations in that order. These measurements
exclude building, scene setup, rasterization and presentation.

### Compare two motion graphs

Take the earlier graph from this repository. Use a trusted baseline.
The profiler executes it in a VM and the verifier compiles it to native
code. Both use the current terrain dependencies.

```sh
work="$(mktemp -d)"
git show e20e746e617223b90915586cffc7a93b1dbb819a:code/terrain/landscape.hvb > "$work/old-history.hvb"
cp code/terrain/landscape.hvb "$work/old.hvb"
PYTHONPATH="$NIL_SDK/hive.zip" python3 -m hive "$work/old.hvb" \
  -I code/terrain -I "$NIL_SDK/nilstd" \
  --copy-graphs "$work/old-history.hvb" motion stroke --apply
PYTHONPATH="$NIL_SDK/hive.zip" python3 -m hive "$work/old.hvb" motion --eager-calls --limit 2
PYTHONPATH="$NIL_SDK/hive.zip" python3 -m hive code/terrain/landscape.hvb motion --eager-calls
python3 -I tools/profile_motion.py --frames 120 --counts-only --by-target --baseline "$work/old.hvb"
python3 -I tools/verify_motion.py --baseline "$work/old.hvb"
```

The first query finds eight calls. At select 85, nodes 78 and 84 both
computed a color before the selection. The other six calls produced
wave values. The new graph uses lazy choices and has no such findings
in `motion`. Review the effects of each call before making this change.

The profiler requires the two snapshots to match outside the `motion`
and `stroke` graph bodies. It prepares one foreground, runs the older
graph, then loads the current one in the same VM. `--by-target` ranks
calls using the source file, caller and target name across both sets of
ticks. Removing the flag gives exclusive function costs.

The verifier stages the older module under a separate name. Its graph
must declare `landscape` and use local self-calls. The two graphs draw
their own backgrounds and masks. Five workers compare those pixels and
then the length and contents of every stroke buffer for ticks 0 through
9,504. Each reports either a count or the first mismatch in that view.

## Replay a terrain update

Use the [matched SDK](../readme.md#build-the-toolchain) and a checkout
containing the previous revision. From the Stillwater root, run

```sh
(
  set -e
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  git show 119fcdea5e4ed447cfdca88ac6704b37055f3af2:code/terrain/main.hvb > "$tmp/before.hvb"
  python3 -IB tools/verify_conditions.py "$tmp/before.hvb"
)
```

The script runs the supplied graph with the current scene dependencies.
Only use a trusted baseline. It starts the seed 37 scene at camera 0 and
scale 1, repeats the frame, replaces `main.hvb` in memory and restores
the original snapshot. The four frames must come from one VM. Each must
write a fresh copy of the reference TGA. The JSON records the generation
and run for each frame, the image digest and the profile differences.

| VM instructions | Previous | Updated | Saved |
| --- | ---: | ---: | ---: |
| `terrain` | 3,792,768 | 3,636,531 | 156,237 |
| `reflection` | 1,641,840 | 1,581,129 | 60,711 |
| `elevation` | 1,603,613 | 1,553,123 | 50,490 |
| Warm live frame | 31,775,365 | 31,507,927 | 267,438 |
| Standalone render | 31,775,538 | 31,508,100 | 267,438 |

The first three rows account for the entire saving in either mode.
The live comparison skips startup. Its 224,580 calls to 29 named targets
stayed the same, and restoring the snapshot recovered the old counts.
The standalone render includes startup and made 224,585 calls to 31
named targets in both versions. These are VM counts. They do not measure
elapsed time. [ADR 0045](adr/0045-strict-conditions.md) explains why the
frame loop stays unchanged.

## Profile the image writer

The same `save` signature can use the original per-pixel graph or the
packed Ny operation. Only the packed version ships in `main.hvb`. To
restore the original loop temporarily, run these from Stillwater.

```sh
python3 -IB tools/verify_live.py --writer --djinn --production --native
python3 -IB tools/profile_fills.py --writer --pairs 4
python3 -IB tools/profile_fills.py --writer --scale 2
python3 -IB tools/profile_fills.py --writer --scale 3
```

The live test uses a private project. It renders with the packer, replaces
`save` with its old graph and restores the original source in the same VM.
It requires three fresh identical images and checks each one against a
new native build. The profiler independently compares both graphs with
the same inputs, header, output path and atomic file operation.

| Scale | Full frame with pixel loop | Full frame with packer | Fewer VM instructions |
| --- | ---: | ---: | ---: |
| 1× | 47,748,699 | 31,508,100 | 34.0% |
| 2× | 96,429,651 | 31,508,124 | 67.3% |
| 3× | 177,550,900 | 31,508,125 | 82.3% |

At each scale the new `save` graph executes 740 instructions. The packer
still writes three bytes per output pixel. Its internal work is invisible
to the VM instruction counter. Use `--pairs` to measure unprofiled VM
process time separately. [ADR 0043](adr/0043-raster-packing.md) describes
the buffer contract and the source-map checks.

## Profile the drawing loop

Run the comparison from the Stillwater root. It uses the `box`
declaration in `landscape.hvb` as the baseline. The profiler swaps
just that graph into a private copy of `main.hvb`. Both runs use the
same host SDK, paths, seed, camera and scale. This measures the cost of
the two implementations on the desktop VM. All columns below use the
packed image writer so only drawing costs vary.

```sh
python3 -IB tools/profile_fills.py --pairs 4
```

| VM instructions at seed 37 | Original | Row loop | Whole rectangles |
| --- | ---: | ---: | ---: |
| Rectangle graph | 53,834,330 | 27,156,312 | 9,892,866 |
| Atmosphere | 3,817,415 | 277,319 | 277,319 |
| Remaining work | 21,337,915 | 21,337,915 | 21,337,915 |
| Full frame | 78,989,660 | 48,771,546 | 31,508,100 |

The runtime still writes every selected pixel. The optional `--pairs`
measurement alternates unprofiled binary NIL runs, checks each output
file and reports median child CPU and wall time. It includes interpreter
startup and writing the TGA. Compilation is outside the timed section.
Omit the option for instruction counts alone.

To compare with the original implementation before either optimization,
supply an earlier trusted source. This mode replaces both `box` and
`atmosphere`. See [ADR 0041](adr/0041-checked-fills.md) and
[ADR 0042](adr/0042-checked-rows.md) for the two changes.

```sh
out="$(mktemp -d)"
git show 75369ceccf6c75ddae359d3676b3458f94da0d0e:code/terrain/main.hvb > "$out/main.hvb"
python3 -IB tools/profile_fills.py --baseline "$out/main.hvb"
```

## Change the scene

The compiler reads the checked-in Hivemind, Ny and Matrix sources directly.
The optional generator `tools/sculpt.py` imports the shared `hive` API from
the host package. With `NIL_SDK` unset, the Python tools check the sibling
folders `exec-nilf`, `exec-nil-framework` and `stillwater-nil` in order.
From Stillwater, run `.execute/djinn.an package --project ../exec-nilf`
after switching framework revisions and updating the submodules.
You can also point `NIL_SDK` directly at an installed SDK containing `hive.zip`.

Run `python3 tools/sculpt.py --check` for a read-only comparison. Run
`python3 tools/sculpt.py` to regenerate the Hivemind files after changing
the scene description. Keep the generator in sync with any direct binary
edits before regenerating. The renderer calculates terrain, pixel colors
and file bytes at runtime.

After an intentional visual change, inspect the new output before updating the reference digests in `tools/verify_render.py` and the preview in `artifacts/stillwater.png`.
