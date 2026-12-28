# Stillwater

Stillwater renders a pixel-art landscape that you can edit while it runs.
Move the path through the pines, pan across the lake or change the ridgeline
and watch the next frame appear in the same virtual machine. A companion
GTK postcard editor shows how to change a running application while
preserving its form data.

![Stillwater at sunset, with a fire lookout above the pines and a sailboat crossing the lake](artifacts/stillwater.png)

[Build the toolchain](#build-the-toolchain) · [Render a frame](#render-a-frame) ·
[Edit the landscape](#edit-the-landscape) · [Android](mobile/readme.md) · [Hivemind SDK](research/sdk.md) ·
[Support Execute Software on Ko-fi](https://ko-fi.com/execsoftware)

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

The renderer checks whether a row can contain steps before asking Matrix
for its distance from the path. It also skips clearance calculations where
a pine cannot grow. [ADR 0007](docs/adr/0007-short-circuit-terrain.md)
records the change and the before-and-after measurements.

## Build the toolchain

Use x86-64 Linux with Git, a C++17 compiler, CMake 3.21 or later, Ninja,
Python 3.12 or later and LLVM 18 development files. See the
[framework setup guide](https://github.com/exec-software/exec-nilf/blob/76668871ca2a4da85434397f6640cb777ea52cdb/docs/getting-started/index.md)
for system packages. The interactive landscape uses Python's Tk bindings.
The postcard editor requires GTK4 and a graphical session.

The framework now includes Hivemind, the graph comparison tools and
short-circuit conditions. Its [source inventory](https://github.com/exec-software/exec-nilf/blob/76668871ca2a4da85434397f6640cb777ea52cdb/nilf.units.json)
pins 21 Git submodules, including the compiler, interpreter, standard library,
Hivemind and profiler. Build them together from the framework root. The
[previous patches](docs/adr/0008-framework-source-units.md) are historical.
Leave them unapplied on this revision.

```sh
git clone https://github.com/exec-software/exec-nilf-research-stillwater.git &&
  cd exec-nilf-research-stillwater
```

From the Stillwater root, build the tested framework revision in a fresh
sibling directory. For an existing checkout at this revision, set `NIL_SDK`
to its root and start at the submodule update step.

```sh
export NIL_SDK="$(dirname "$PWD")/exec-nilf"
(
  set -e
  git clone --no-checkout https://github.com/exec-software/exec-nilf.git "$NIL_SDK"
  git -C "$NIL_SDK" checkout --detach 76668871ca2a4da85434397f6640cb777ea52cdb
  git -C "$NIL_SDK" submodule update --init --recursive
  cmake -S "$NIL_SDK" -B "$NIL_SDK/build" -G Ninja \
    -DCMAKE_BUILD_TYPE=Release -DNIL_ENABLE_LLVM=ON -DBUILD_TESTING=ON
  cmake --build "$NIL_SDK/build" --parallel 4 --target \
    nilcompiler nilassembler nilinterpreter nilbuild niltest nilprofile hive_sdk
  python3 -I tools/sculpt.py --check
)
```

The last command verifies all five checked-in graphs without rewriting them.
An empty `hive/` or missing unit `CMakeLists.txt` usually means the submodule
step was skipped. For an existing project, keep local changes in each unit
before switching revisions. The Stillwater Python tools honor `NIL_SDK`
first and still recognize the older sibling directories `exec-nil-framework`
and `stillwater-nil`.

## Render a frame

Run the remaining commands from the Stillwater repository root. The
[Execute starter kit](https://github.com/exec-software/exec) supplies
the project layout. The bundled Djinn launcher includes live rendering.

```sh
export PYTHONPATH="$NIL_SDK/build/hive.zip"
sh setup.sh --name nilf-research-stillwater
.execute/djinn.an inspect
.execute/djinn.an check
.execute/djinn.an test
.execute/djinn.an build
.execute/djinn.an run -- artifacts/stillwater.tga 37 0 2
```

Open `artifacts/stillwater.tga` to see a 1024 × 576 image. The arguments
after the filename control the seed, horizontal camera position and pixel
scale. Try `615 -42 1` for a different view at 512 × 288. The
[renderer guide](docs/terrain.md) lists the ranges and output format.

## Edit the landscape

```sh
python3 -I tools/preview.py
```

Change **Seed** or **Camera** and press Enter to use the current program
again. Saving a source edit compiles a new generation. If compilation
fails, the viewer keeps the last completed frame visible. For a single
frame and a JSON digest without a display, run
`python3 -I tools/preview.py --headless --frames 1`.

![Stillwater inspector showing the landscape, the probed operation and a terrain setting](artifacts/inspector.png)

To move the path, leave the viewer open. Start Python in a second terminal
at the project root. Adjust the SDK path if you used a different directory.

```sh
export NIL_SDK="${NIL_SDK:-$(dirname "$PWD")/exec-nilf}"
export PYTHONPATH="$NIL_SDK/build/hive.zip"
python3
```

This example changes a tracked source file. Start with an unmodified
`code/terrain/trail.hvb`. Enter the following lines at the Python prompt.

```python
from hive import Source

trail = Source("code/terrain/trail.hvb")
trail.edit("centerline", {6: 180}).save()
```

Watch the probe on node 6. The path moves while the camera, seed and
frame counter stay in the running VM. Restore the original value before
running the source checks.

```python
Source("code/terrain/trail.hvb").edit("centerline", {6: 164}).save()
```

## Generate a scene on Android

The [Android app](mobile/readme.md) renders the lake on the device with the
NIL mobile kit. Tap **New scene** for another seed, drag to pan or tap
the landscape to hide the controls. Stillwater remembers the view on restart.

[![Stillwater generating the original scene on Android](artifacts/android.png)](mobile/readme.md)

## Save a postcard revision

![GTK postcard editor showing a greeting from Windfall with At sunset selected](artifacts/postcards.png)

The [postcard driver](code/postcards/drive.py) enters a multilingual
name, selects **At sunset** and changes the greeting from Stillwater to
Windfall and back. It verifies the visible label against Hivemind node 17
and checks that the name, selection and edition counter survive the edit.

Choose a new directory with no symlinks or `..` in its path. These commands
save the Windfall revision beside the checkout and build it independently.

```sh
windfall="$(dirname "$(pwd -P)")/windfall"
python3 code/postcards/drive.py --freeze "$windfall" &&
  (cd "$windfall" && "$NIL_SDK/build/bin/nilbuild" build --sdk "$NIL_SDK")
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
python3 tools/test_nil_paths.py
python3 tools/sculpt.py --check
python3 tools/verify_render.py --bundle .execute/djinn-void/stillwater/stillwater
python3 tools/verify_live.py --djinn --native
python3 tools/verify_live.py --rerun --djinn --native
python3 tools/verify_live.py --state --djinn --native
```

The first two checks exercise toolchain discovery and compare regenerated
graphs with the checked-in sources. The render check passes guest arguments
through the bundled interpreter and verifies the reference images.
The live checks use temporary copies to compare VM and native
frames, reject invalid edits and verify that changing a default preserves
the current value. The [roadmap](docs/roadmap.md) records the tested
scenarios and current limits.

## Contributors and license

Stillwater is distributed under the [MIT License](license).

[Contributors](contributors.md) · [Project notice](notice.md)
