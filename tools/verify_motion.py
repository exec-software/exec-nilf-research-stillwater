# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Check the mobile animation, compare a previous graph or export a three-seed loop."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import ROOT, hive_path, host_bin, sdk_root

TICKS = range(2, 181, 2)


def build(sdk, work, name, *options):
    tools = host_bin(sdk)
    stdlib = sdk / "nilstd" if tools == sdk else sdk / "nilstd/src"
    program = work / name
    subprocess.run([
        tools / "nilcompiler", "--quiet", "--native", "-I", stdlib,
        "-I", work, "-I", ROOT / "code/terrain", "-I", ROOT / "mobile/src",
        ROOT / "tools" / f"{name}.ny", *options, "-o", program,
    ], check=True, cwd=work, timeout=120)
    return program


def stage_baseline(sdk, work, path, *, flecks=None):
    """Pin the current scene and optional baseline, editing only their snapshots."""
    sys.path.insert(0, str(hive_path(sdk)))
    if path is not None and (path.suffix.lower() != ".hvb" or not path.is_file()):
        raise ValueError("expected a trusted landscape .hvb file")

    def snapshot(source):
        if flecks is None:
            return source.read_bytes()
        from hive import Source
        # A saved graph can live outside the checkout. Resolve its imports
        # with the same terrain and SDK as the native comparison.
        tools = host_bin(sdk)
        stdlib = sdk / "nilstd" if tools == sdk else sdk / "nilstd/src"
        graph = Source(source, compiler=tools / "nilcompiler", assembler=tools / "nilassembler",
                       includes=(stdlib, ROOT / "code/terrain"))
        try:
            return bytes(graph.edit_literal("motion", 340, flecks))
        except (KeyError, ValueError) as error:
            raise ValueError(f"cannot edit water flecks in {source.name}: {error}") from error

    previous = snapshot(path) if path is not None else None
    current = snapshot(ROOT / "code/terrain/landscape.hvb")
    if previous is None:
        (work / "landscape.hvb").write_bytes(current)
    else:
        stage_scenes(work, previous, current)
    return previous, current


def stage_scenes(work, previous, current):
    from hive import module

    header = module("landscape")
    # Only the declaration may need renaming. A qualified self-call would
    # otherwise dispatch to the current graph instead of the baseline.
    if not previous.startswith(header) or previous.count(b"landscape") != 1:
        raise ValueError("baseline must declare landscape once and use local self-calls")
    (work / "old_scene.hvb").write_bytes(module("old_scene") + previous[len(header):])
    # Pin the current graph across the ordinary and full-loop checks.
    (work / "landscape.hvb").write_bytes(current)


def check_pixel(sdk, work, *, returns=False, chain=False):
    """Compile both sides of the calculated-row fixture and compare the raster."""
    sys.path.insert(0, str(hive_path(sdk)))
    from check_motion import FORWARD, LANDSCAPE, _nested_scene, move_fleck
    from hive import Source

    tools = host_bin(sdk)
    stdlib = sdk / "nilstd" if tools == sdk else sdk / "nilstd/src"
    terrain = ROOT / "code/terrain"
    data = _nested_scene((terrain / LANDSCAPE).read_bytes(), terrain, sdk, stdlib,
                         arithmetic=True, returns=returns, chain=chain)
    path = work / LANDSCAPE
    path.write_bytes(data)
    scene = Source(path, assembler=tools / "nilassembler", compiler=tools / "nilcompiler",
                   includes=(stdlib, terrain))
    moved = move_fleck(scene, all_visits=True, target_name=FORWARD)
    stage_scenes(work, data, bytes(moved))
    program = build(sdk, work, "motion_pixel")
    subprocess.run([program], cwd=work, check=True, timeout=120)


def compare(sdk, work):
    program = build(sdk, work, "motion_compare")

    def run_view(view):
        return subprocess.run([program, str(view)], cwd=work, timeout=600,
                              stdout=subprocess.PIPE, text=True)

    # Each worker owns both scenes. Keep the reports in view order.
    with ThreadPoolExecutor(max_workers=5) as pool:
        for result in pool.map(run_view, range(1, 6)):
            print(result.stdout, end="", flush=True)
            result.check_returncode()


def clip(folder, destination):
    from PIL import Image

    # Every second simulation tick gives 12 fps. Keep one palette across
    # scenes so stationary pixels do not flicker as the highlights change.
    frames = []
    for tick in TICKS:
        with Image.open(folder / f"{tick}.png") as frame:
            frames.append(frame.convert("RGB"))
    samples = Image.new("RGB", (512, 288 * 3))
    for i, frame in enumerate(frames[::30]):
        samples.paste(frame, (0, 288 * i))
    palette = samples.quantize(colors=256)
    indexed = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in frames]
    # GIF delays are in hundredths of a second. Three frames take 250 ms.
    with destination.open("xb") as stream:
        indexed[0].save(stream, format="GIF", save_all=True, append_images=indexed[1:],
                        loop=0, duration=[80, 80, 90] * 30, disposal=1)
    print(f"Saved {destination}")


def archive_clip(sdk, folder, destination):
    """Publish the native, full-color frames only after a complete round trip."""
    sys.path.insert(0, str(hive_path(sdk)))
    from hive.archive import DataArchive
    from hive.data import DataGraph
    from hive.views import AssetView, pack_video

    def frames():
        for tick in TICKS:
            png = folder / f"{tick}.png"
            graph = DataGraph.from_png(png.read_bytes())
            if (graph.width, graph.height) != (512, 288):
                raise ValueError(f"unexpected frame dimensions at tick {tick}")
            yield graph

    with tempfile.TemporaryDirectory(dir=destination.parent) as stage:
        path = Path(stage) / "motion.hva"
        receipt = pack_video(frames(), path, count=len(TICKS), fps=12)
        with DataArchive.open(path, expected=receipt["root_sha256"]) as archive:
            view = AssetView(archive)
            if len(view.avi.offsets) != len(TICKS) or view.avi.fps_num != 12 * view.avi.fps_den:
                raise ValueError("unexpected animation duration or frame rate")
            for index, original in enumerate(frames()):
                if view.frame(index).tga() != original.tga():
                    raise ValueError(f"frame {index} differs from native tick {TICKS[index]}")
        os.link(path, destination)  # Exclusive publication on the destination filesystem.
    print(json.dumps(dict(receipt, saved=str(destination), verified_frames=len(TICKS))))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--gif", type=Path, help="new GIF path (requires Pillow)")
    parser.add_argument("--archive", type=Path, metavar="NEW.hva",
                        help="save and verify the 90 full-color animation frames as a data graph")
    parser.add_argument("--baseline", type=Path, metavar="PATH",
                        help="also compile and run a trusted prior landscape.hvb for five full loops")
    parser.add_argument("--flecks", type=int, help="set 0 to 339 water flecks in both temporary scenes")
    parser.add_argument("--arithmetic", action="store_true",
                        help="verify the calculated-row edit against native pixels and adjacent ticks")
    parser.add_argument("--returns", action="store_true",
                        help="verify the returned row against native pixels and adjacent ticks (implies --arithmetic)")
    parser.add_argument("--chain", action="store_true",
                        help="verify the row after two completed calls (implies --returns)")
    args = parser.parse_args()
    fixed = args.arithmetic or args.returns or args.chain
    if fixed and (args.baseline or args.gif or args.archive or args.flecks is not None):
        mode = "--chain" if args.chain else "--returns" if args.returns else "--arithmetic"
        parser.error(f"{mode} uses a fixed scene and cannot be combined with --baseline, --gif, --archive or --flecks")
    if args.gif and args.archive and args.gif.resolve() == args.archive.resolve():
        parser.error("--gif and --archive require separate output paths")
    for output in (args.gif, args.archive):
        if output and os.path.lexists(output):
            parser.error(f"output already exists: {output}")
    if args.flecks is not None and not 0 <= args.flecks < 340:
        parser.error("--flecks must be between 0 and 339")
    sdk = sdk_root()
    try:
        with tempfile.TemporaryDirectory(prefix="stillwater-motion-") as folder:
            work = Path(folder)
            if fixed:
                check_pixel(sdk, work, returns=args.returns, chain=args.chain)
                return
            if args.baseline or args.flecks is not None:
                stage_baseline(sdk, work, args.baseline, flecks=args.flecks)
            program = build(sdk, work, "motion_check")
            subprocess.run([program, *(["--frames"] if args.gif or args.archive else [])],
                           check=True, cwd=work, timeout=120)
            if args.baseline:
                compare(sdk, work)
            if args.gif:
                clip(work, args.gif)
            if args.archive:
                archive_clip(sdk, work, args.archive)
    except (ImportError, OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"verify_motion: {exc}\n")


if __name__ == "__main__":
    main()
