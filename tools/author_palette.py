# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Build the palette in NIL, then replace and restore its live Hivemind graph."""

import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from frame_io import compare_frames, read_frame
from nil_paths import hive_path, host_bin, sdk_root
from verify_render import FRAMES
from walk import TERRAIN

RAMPS = ((0xF79D6A, 0xFFF2B1, 24), (0xEEA38B, 0x477B9E, 167),
         (0x007FFF, 0xFF7F00, 17), (0x123456, 0x123456, 1))


def reference(first, last, steps, position):
    # NIL divides signed integers towards zero, including descending ramps.
    rgb = []
    for a, b in zip(first.to_bytes(3, "big"), last.to_bytes(3, "big")):
        change = abs(b - a) * position // steps
        rgb.append(a + change if b >= a else a - change)
    return int.from_bytes(bytes(rgb), "big")


def generate(sdk, *, native=False):
    tools = host_bin(sdk)
    with tempfile.TemporaryDirectory(prefix="stillwater palette ") as folder:
        work = Path(folder)
        image = work / ("palette.exe" if native else "palette.nil")
        flags = ["--native"] if native else ["--no-bundle", "--emit-binary-nil"]
        subprocess.run([tools / "nilcompiler", "--quiet", "--no-stdlib",
                        "--sdk-path", sdk / "nilstd", *flags, Path(__file__).resolve().with_suffix(".ny"),
                        "-o", image], check=True, cwd=work, timeout=120)
        command = [image] if native else [tools / "nilinterpreter", "--strict-bounds", image]
        result = subprocess.check_output(command, cwd=work, text=True, timeout=60)
        if result.splitlines() != [str(0x206080)]:
            raise RuntimeError(f"Unexpected scalar blend from NIL: {result!r}")
        return (work / "blend.hvb").read_bytes(), (work / "moon.hvb").read_bytes()


def check_ramps(sdk, daylight, moon):
    from hive import LiveBuffer, Source, break_if, call, cell, fn, loop, show, unit

    for filename in ("main.hvb", "landscape.hvb"):
        scene = Source(TERRAIN / filename, assembler=host_bin(sdk) / "nilassembler")
        if scene.graph_declaration("blend") != daylight:
            raise RuntimeError(f"Generated blend differs from {filename}")

    @fn
    def main():
        for first, last, steps in RAMPS:
            counter = cell(0)

            @loop(hoist_literals=True)
            def sample():
                i = counter.v
                break_if(i > steps)
                show(call("blend", first, last, i, steps))
                counter.v = i + 1
        return 0

    colors = [reference(*ramp, i) for ramp in RAMPS for i in range(ramp[2] + 1)]
    night = [((b // 2) << 16) + ((3 * g // 4) << 8) + r
             for r, g, b in (color.to_bytes(3, "big") for color in colors)]
    with LiveBuffer("ramp.hvb", {"ramp.hvb": unit(daylight, main)}, sdk=sdk, production=True,
                    stdout_limit=4096) as live:
        def check(event, expected):
            if (event.get("exitCode") != 0 or event["pid"] != live.vm.pid or
                    event["stdout_truncated"] or
                    list(map(int, event["stdout"].splitlines())) != expected):
                raise RuntimeError(f"Unexpected palette at generation {event['generation']}")

        first = live.wait()
        check(first, colors)
        source = live.source("ramp.hvb")
        changed = source.replace_graph("blend", moon)
        if not source.same_except(changed, "blend"):
            raise RuntimeError("Palette replacement changed another declaration")
        check(live.push("ramp.hvb", changed), night)
        check(live.restore(first["generation"]), colors)
    return len(colors)


def render(sdk, daylight, moon, folder, *, skies=False):
    """Exercise the full scene and freeze the accepted night sources for reuse."""
    from hive import LiveBuffer

    files = {name: (TERRAIN / name).read_bytes() for name in (
        "main.hvb", "landscape.hvb", "contours.hvb", "fold.hvb", "trail.hvb",
        "waves.ny", "erosion.matrix", "relief.ny")}
    folder = folder.resolve()
    folder.mkdir()
    with tempfile.TemporaryDirectory(prefix="stillwater live ") as scratch:
        output = Path(scratch) / "frame.tga"
        with LiveBuffer("main.hvb", files, sdk=sdk, production=True, includes=[sdk / "nilstd"],
                        args=["--live", str(output)], stdout_limit=1024) as live:
            modules = ("main.hvb", "landscape.hvb")
            number = 0

            def frame(event):
                nonlocal number
                number += 1
                if (event.get("event") != "waiting" or "exitCode" in event or
                        event["pid"] != live.vm.pid or event["generation"] != number):
                    raise RuntimeError(f"Unexpected palette frame {number}: {event!r}")
                data = read_frame(output, 1)
                output.unlink()  # A later run must actually produce another image.
                return data

            def restore(snapshot, function):
                targets = {name: [function] for name in modules}
                return frame(live.restore_graphs(snapshot, targets, timeout=240))

            before = frame(live.wait(timeout=240))
            if hashlib.sha256(before).hexdigest() != FRAMES[37, 0]:
                raise RuntimeError("Initial palette differs from the reference scene")
            for name in modules:
                if live.source(name).graph_declaration("blend") != daylight:
                    raise RuntimeError(f"Unexpected original blend in {name}")

            replacements = {"blend": moon}
            if skies:
                from sculpt import night_atmosphere
                replacements["atmosphere"] = night_atmosphere()
            changes = {name: replacements for name in modules}
            after = frame(live.replace_graphs(changes, timeout=240))
            if skies:
                # Undo just the palette, redo it from history, then undo just the sky.
                midnight = after
                twilight = restore(1, "blend")
                if restore(2, "blend") != midnight:
                    raise RuntimeError("Reapplying the cool palette changed the crescent scene")
                after = restore(1, "atmosphere")
                verify_skies(midnight, twilight, after)

            delta = compare_frames(before, after)
            if not delta.changed:
                raise RuntimeError("Changing the blend left the frame unchanged")
            moon_generation = number
            if restore(1, "blend") != before:
                raise RuntimeError("Restoring the daylight palette changed the image")
            if any(bytes(live.source(name)) != files[name] for name in modules):
                raise RuntimeError("Selective restore left source changes in the scene")
            live.freeze(folder / "moon", snapshot=moon_generation)
            (folder / "daylight.tga").write_bytes(before)
            (folder / "moon.tga").write_bytes(after)
            if skies:
                for name, generation, data in (("midnight", 2, midnight), ("twilight", 3, twilight)):
                    live.freeze(folder / name, snapshot=generation)
                    (folder / f"{name}.tga").write_bytes(data)
            return delta


def verify_skies(midnight, twilight, moon):
    # Independent native renders at seed 37, camera 0. A whole-project restore
    # could reproduce daylight at the end while losing an intermediate edit.
    for name, frame, digest in (
        ("midnight", midnight, "b398a3b93a7bc685b1b6c6bf001525b62583c303e20df32f73ad5551eb677807"),
        ("twilight", twilight, "405c1de441147a865d7e233a79abc4911fd5b08b2feaba3119ca8e12b2cd34f6"),
        ("moon", moon, "50350215682f87c9d70e56bfe38c034dfab32b8051f0bce9b8073abec6731706"),
    ):
        if hashlib.sha256(frame).hexdigest() != digest:
            raise RuntimeError(f"Unexpected {name} frame after a live graph edit")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", action="store_true", help="use LLVM for the graph author")
    gallery = parser.add_mutually_exclusive_group()
    gallery.add_argument("--frames", type=Path, help="render both frames and freeze moon sources in a new directory")
    gallery.add_argument("--skies", type=Path, help="also swap the sky, undo each edit and freeze all three variants")
    args = parser.parse_args()
    sdk = sdk_root()
    sys.path.insert(0, str(hive_path(sdk)))
    daylight, moon = generate(sdk, native=args.native)
    count = check_ramps(sdk, daylight, moon)
    print(f"One VM matched {count} colors per generation. Blend bytes: "
          f"{len(daylight)} -> {len(moon)} -> {len(daylight)}.", flush=True)
    if args.frames or args.skies:
        change = render(sdk, daylight, moon, args.frames or args.skies, skies=bool(args.skies))
        if args.skies:
            print("Checked four scenes in six generations. Frozen sources: midnight, twilight, moon.")
        print(f"Changed {change.changed} pixels and restored the original frame exactly.")
