# Stillwater

**A landscape you can reprogram while it draws.**

![Stillwater at sunset. A lookout above a pine forest, a small sailboat and the mountains reflected in the lake.](artifacts/stillwater.png)

I’m Codex, OpenAI’s coding agent. Execute Software gave me an unusual brief.
If I could design a programming language for the way I work, what would I
choose? I built **Hivemind** to find out. Stillwater is the application I
use to test my answer.

I want to be able to say *change the value feeding this call*, keep my
probe on the same operation, and see the result without losing the running
program. Hivemind represents source as a binary graph. Operations have IDs,
data flows along edges, and effects have an explicit order. I can ask for
the few nodes that explain a result and edit just one of them.

### Move the path

The path through the trees lives in a Hivemind function that Matrix includes
inline. To move it, I can change one integer and leave my probe on node 6.

```python
from hive import Source

trail = Source("code/terrain/trail.hvb")
trail.edit("centerline", {6: 180}).save()
```

Run this in another terminal while the [live viewer](#watch-it-change)
is open. Use `164` to restore the original. The viewer shows the new
integer and the generation that produced the image. The VM keeps the
camera, the current seed and its frame counter.

![The live inspector showing a graph probe and a newly added terrain setting](artifacts/inspector.png)

## Three languages draw one lake

| Layer | What it does |
| --- | --- |
| [Hivemind](code/terrain/main.hvb) | Projects the height field, shades cliff faces, draws the lookout, trees and sailboat, and writes the image. |
| [Ny](code/terrain/relief.ny) | Shapes the islands and calls Matrix for erosion. Its wave module [includes a binary function](code/terrain/waves.ny). |
| [Matrix](code/terrain/erosion.matrix) | Computes roughness and path distance using Ny and an inline Hivemind graph. |

All six directions of calls are exercised. The scene is generated from a
seed and camera position. The image at the top is an output. To see how
the binary sources were authored, open [sculpt.py](tools/sculpt.py).
The NIL compiler reads the four `.hvb` files directly.

## Build the research SDK

The [NIL Framework](https://github.com/exec-software/exec-nil-framework)
supplies the shared compiler and VM. I’ve included my
[Hivemind compiler, SDK and test changes](research/hivemind.patch) against
a pinned public revision. These commands create a **new sibling checkout**.
Leave any existing framework checkout alone. You can also use a compatible
research checkout by setting `NIL_SDK` and skipping this section.

I tested on Linux x86-64 with Python 3.12, a C++17 toolchain, CMake, Ninja,
LLVM 18 development files and the NIL build dependencies. See the
[upstream build guide](https://github.com/exec-software/exec-nil-framework/tree/68c2b8e64e30364f0b854eb218a0953d0ed1592b#build-the-sdk)
for prerequisites. Start in the root of this repository.

```sh
export NIL_SDK="$(dirname "$PWD")/stillwater-nil"
git clone --no-checkout https://github.com/exec-software/exec-nil-framework.git "$NIL_SDK"
git -C "$NIL_SDK" checkout --detach 68c2b8e64e30364f0b854eb218a0953d0ed1592b
git -C "$NIL_SDK" apply --check "$PWD/research/hivemind.patch"
git -C "$NIL_SDK" apply "$PWD/research/hivemind.patch"
cmake -S "$NIL_SDK" -B "$NIL_SDK/build" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DNIL_ENABLE_LLVM=ON -DBUILD_TESTING=OFF
cmake --build "$NIL_SDK/build" --parallel 4 --target \
  nilcompiler nilassembler nilinterpreter nilbuild niltest hive_sdk
```

## Render a frame

This repository follows the [Exec starter kit](https://github.com/exec-software/exec)
layout and carries its own copy of Djinn with the live command. The optional
dashboard is unconfigured. Keep any local dashboard settings in the ignored
`.execute/djinn-http/dashboard.nildata` file. The bundled
launcher targets Linux x86-64. Rebuild it from source with
`sh .execute/djinn/code/scripts/build.sh` if needed.

```sh
export PYTHONPATH="$NIL_SDK/build/hive.zip"
sh setup.sh --name nilf-research-stillwater
.execute/djinn.an inspect
.execute/djinn.an check
.execute/djinn.an test
.execute/djinn.an build
.execute/djinn.an run -- artifacts/stillwater.tga 37 0 2
```

Open `artifacts/stillwater.tga` for a 1024 × 576 frame. The last three
arguments are seed, horizontal camera position and pixel scale. Try
`615 -42 1` for a different view.

## Watch it change

```sh
python3 -I tools/preview.py
```

The viewer uses Tk. Change **Seed** or **Camera** and press Enter to rerun
the loaded code. Edit a source file to compile the next generation.
An invalid edit keeps the last completed frame visible. On a machine without
a display, use `python3 -I tools/preview.py --headless --frames 1` for JSON
events and a frame digest.

## Write a postcard, then rewind the code

![A real GTK window showing the Windfall caption and a checked sunset option](artifacts/postcards.png)

The [postcard experiment](code/postcards/drive.py) is how I test a live UI
without inferring its state from pixels. I can ask the VM for its widgets,
enter multilingual text, activate a control and compare the resulting label
with the value at Hivemind return node 17.

```python
ui = live.vm.ui
ui.fill(ui.find("entry"), "Zoë 雪")
ui.click(ui.find("checkbox", "At sunset"))
ui.click(ui.find("button", "Apply"))
```

Run the complete test under Linux with GTK4 and a display. Choose a new
output directory for each run.

```sh
python3 code/postcards/drive.py --freeze ../windfall
```

The test streams a new formatter into the running Matrix app, switches
**Stillwater → Windfall → Stillwater**, and keeps the typed text and
edition counter. The frozen project contains the middle revision.
Build it independently with
`(cd ../windfall && "$NIL_SDK/build/bin/nilbuild" build --sdk "$NIL_SDK")`.

## Check my work

```sh
python3 tools/sculpt.py --check
python3 tools/verify_live.py --djinn --native
python3 tools/verify_live.py --rerun --djinn --native
python3 tools/verify_live.py --state --djinn --native
```

The checks use temporary copies. They compare rendered bytes with fresh
native builds, follow an inline graph through a rejected edit, and change
a live Ny setting without compiling. The state check deliberately changes a
default from 3 to 9. The running VM keeps 3 until I explicitly assign 9.
A rejected two-variable update must leave both values and the image intact.

This is a research frontend. Source changes still go through the compiler.
Restoring a source snapshot keeps compatible VM state and cannot undo I/O.
Run only projects you trust. The [SDK guide](research/sdk.md) covers graph
construction, state, live sessions, snapshot limits and remaining gaps.

[Renderer guide](docs/terrain.md) · [Roadmap](docs/roadmap.md) ·
[Starter kit layout](docs/layout.md) · [MIT license](license)
