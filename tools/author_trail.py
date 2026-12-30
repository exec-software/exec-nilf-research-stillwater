# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Build four terrain functions in NIL, then move and restore the trail in each live walk."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import hive_path, host_bin, sdk_root
from walk import ENTRIES, TERRAIN, open_walk, readings


def generate(sdk, *, native=False):
    tools = host_bin(sdk)
    with tempfile.TemporaryDirectory(prefix="stillwater trail ") as folder:
        work = Path(folder)
        source = Path(__file__).resolve().parent

        # Inline source is resolved beside its caller. Keep both programs and
        # the scalar module beside the fresh outputs, away from the fixtures.
        for name in ("author_trail.ny", "terrain_kernels.ny", "compare_kernels.ny"):
            (work / name).write_bytes((source / name).read_bytes())

        def run(program):
            image = work / (program + (".exe" if native else ".nil"))
            flags = ["--native"] if native else ["--no-bundle", "--emit-binary-nil"]
            subprocess.run([tools / "nilcompiler", "--quiet", "--no-stdlib",
                            "--sdk-path", sdk / "nilstd", "-I", work,
                            *flags, work / (program + ".ny"), "-o", image],
                           check=True, cwd=work, timeout=120)
            command = [image] if native else [tools / "nilinterpreter", "--strict-bounds", image]
            result = subprocess.run(command, cwd=work, stdout=subprocess.PIPE, text=True, timeout=60)
            if result.returncode:
                raise RuntimeError(f"{program} exited with {result.returncode}: {result.stdout!r}")
            return result.stdout

        result = run("author_trail")
        if result.splitlines() != ["centerline(depth: i32) -> i32", "168", "184"]:
            raise RuntimeError(f"Unexpected reference path from NIL: {result!r}")
        terrain = {name: (work / name).read_bytes()
                   for name in ("trail.hvb", "fold.hvb", "contours.hvb")}
        for name, contents in terrain.items():
            if contents != (TERRAIN / name).read_bytes():
                raise RuntimeError(f"NIL and the checked-in {name} differ")
        if run("compare_kernels").splitlines() != ["641"]:
            raise RuntimeError("Incomplete terrain comparison")
        return terrain, (work / "shifted.hvb").read_bytes()


def verify(sdk, terrain, shifted):
    original = terrain["trail.hvb"]
    for language, entry in ENTRIES.items():
        with open_walk(sdk, entry, graphs=terrain) as live:
            first = live.wait(timeout=30)
            if readings(first, "start") != (8, 0, 8):
                raise RuntimeError(f"Unexpected {language} starting point")
            if shifted != bytes(live.source("trail.hvb").edit_literal("centerline", 164, 180)):
                raise RuntimeError("NIL edit differs from editing the single origin node")
            mark = live.vm.checkpoint("u", timeout=30)
            baseline = readings(live.vm.rerun(timeout=30), "baseline")
            distances = []
            for name, source in (("moved", shifted), ("restored", original)):
                changed = live.push("trail.hvb", source, timeout=30)
                readings(changed, name)
                replay = live.vm.replay(mark, timeout=30)
                if changed["pid"] != first["pid"] or replay["pid"] != first["pid"]:
                    raise RuntimeError(f"{language} restarted during {name}")
                ridge, distance, east = readings(replay, name)
                if ridge != baseline[0] or distance != 8 or east != (0 if name == "moved" else 16):
                    raise RuntimeError(f"Unexpected {language} {name} sample: {(ridge, distance, east)}")
                distances.append(east)
            if baseline[1:] != (8, 16):
                raise RuntimeError(f"Unexpected {language} baseline: {baseline}")
            yield language, (baseline[2], *distances)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", action="store_true", help="compile the graph author with LLVM")
    sdk = sdk_root()
    sys.path.insert(0, str(hive_path(sdk)))
    terrain, shifted = generate(sdk, native=parser.parse_args().native)
    print(f"NIL matched {sum(map(len, terrain.values()))} bytes across {len(terrain)} terrain files.")
    print("All four kernels matched their scalar functions over 641 coordinates.")
    for language, samples in verify(sdk, terrain, shifted):
        print(f"{language} east distance in one VM: {' -> '.join(map(str, samples))}")
