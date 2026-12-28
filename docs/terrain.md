# Stillwater

Stillwater turns a seed and camera position into a pixel-art landscape. It draws a fire lookout, a path to the lake, pine-covered cliffs and a sailboat. The image below comes from the default scene at pixel scale 2.

![Stillwater at sunset](../artifacts/stillwater.png)

## Run a scene

Follow the [toolchain setup](../readme.md#build-the-toolchain) and build the project with Djinn from the Stillwater root. The entry point is `code/terrain/main.hvb`. The resulting executable bundles the NIL interpreter. Single renders need neither Python nor image libraries. The `--` separator sends options such as `--help` to Stillwater.

```sh
export NIL_SDK="${NIL_SDK:-$(cd ../exec-nilf && pwd)}"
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

The Djinn command below starts the SDK watcher and forwards `--live` to the renderer. The equivalent SDK command shows the two include paths the application needs. Use one command at a time. The optional `--events` log needs a fresh name for each session.

```sh
.execute/djinn.an live -- --live artifacts/live.tga 37 0 1

PYTHONPATH="$NIL_SDK" python3 -m hive.live code/terrain/main.hvb \
  -I "$NIL_SDK/nilstd/src" -I "$PWD/code/terrain" \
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

The renderer clips each rectangle once. For widths of 1, 2, 4 and 8 pixels, the graph writes a full row without a loop over its individual pixels. Other widths use the general loop. Only the exposed bottom tips of the inner column faces need an extra stroke.

All of this runs in NIL. The program writes into a shared integer framebuffer, expands the pixels into BGR bytes and uses the standard library's atomic file writer. No texture or pre-rendered backdrop is loaded.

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

Four unit tests contain 17 graph assertions covering the lookout elevation and stairs, clipped framebuffer writes, color interpolation and the 3× TGA header. The render check runs an already-built artifact in a temporary directory. It compares each unscaled TGA against a saved digest for three seed and camera pairs, checks every doubled pixel, preserves spaces in the reported output path and exercises failure paths.

```sh
export NIL_SDK="${NIL_SDK:-$(cd ../exec-nilf && pwd)}"
bin="$NIL_SDK/build/bin"
src=code/terrain/main.hvb
for file in code/terrain/*.hvb; do "$bin/nilassembler" --hvb-check "$file"; done
"$bin/nilassembler" --hvb-dump "$src" > .execute/djinn-void/terrain-nodes.json
"$bin/niltest" run -I "$NIL_SDK/nilstd/src" -I "$PWD/code/terrain" "$src"
"$bin/nilcompiler" -q --no-bundle -I "$NIL_SDK/nilstd/src" -I "$PWD/code/terrain" \
  "$src" -o .execute/djinn-void/terrain.nil
python3 tools/verify_live.py --calls .execute/djinn-void/terrain.nil
python3 tools/verify_render.py --bundle .execute/djinn-void/stillwater/stillwater
```

The graph inspector gives each test its own set of operation IDs. In a framework checkout, list every graph or inspect just the TGA header assertions.

```sh
PYTHONPATH="$NIL_SDK" python3 -m hive "$src"
PYTHONPATH="$NIL_SDK" python3 -m hive "$src" \
  'test:The 3x TGA header stores both dimensions in little-endian order'
```

With an installed SDK, use `PYTHONPATH="$NIL_SDK/hive.zip"` instead.

With an LLVM-enabled build, run the same tests on both backends and verify the native artifact.

```sh
"$bin/niltest" run --target all -I "$NIL_SDK/nilstd/src" -I "$PWD/code/terrain" "$src"
native=.execute/djinn-void/stillwater-native
"$bin/nilcompiler" --native -I "$NIL_SDK/nilstd/src" -I "$PWD/code/terrain" "$src" -o "$native"
python3 tools/verify_render.py "$native"
python3 tools/verify_live.py --djinn --native
python3 tools/verify_live.py --rerun --djinn --native
python3 tools/verify_live.py --state --djinn --native
```

The `--rerun` test checks six frames in two code generations. It changes the seed and camera, then edits an inline Hivemind function, doubles the output scale and restores the defaults. It verifies the original output path and compares the application's printed run counter with the SDK. The desktop controls keep the original scale. Programmatic reruns may select scales 1 through 3.

The default live test uses a private source copy. With `--djinn` it runs the project driver against copies of both manifests. Without that flag it runs the SDK watcher directly. Both routes sample the `centerline` graph in Matrix’s inline source on every accepted revision. The value at node 6 moves from 164 to 180 in frame six and persists through frame seven. It checks the linked calls in all six directions between languages and both inline calls. It then edits the Ny summit, Matrix erosion, imported scattering graph, both inline graphs and the sail color one at a time. It also submits invalid Matrix and checks that the watcher keeps the last good frame until the error is repaired. It verifies the VM process ID, the frame and generation counters, and each new image. The optional `--native` comparison compiles an independent reference for each source revision and input combination.

## Change the scene

The compiler reads the checked-in Hivemind, Ny and Matrix sources directly. For regeneration, point `NIL_SDK` at an installed SDK containing `hive.zip` or at a framework checkout. The optional development script `tools/sculpt.py` imports the shared `hive` API from that location. Use a version with `@test`, typed arrays, tuples, formatted text, lazy choices, early returns, reload points and named state. Python reads the SDK archive in place. With `NIL_SDK` unset, the script checks the sibling folders `exec-nilf`, `exec-nil-framework` and `stillwater-nil` in order. If the new checkout has empty source directories, run `git submodule update --init --recursive` from the framework root. Run `python3 tools/sculpt.py --check` for a read-only comparison. Run `python3 tools/sculpt.py` to regenerate the Hivemind files after changing the scene description. Keep the generator in sync with any direct binary edits before regenerating. The renderer calculates terrain, pixel colors and file bytes at runtime.

After an intentional visual change, inspect the new output before updating the reference digests in `tools/verify_render.py` and the preview in `artifacts/stillwater.png`.
