# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Generate the trail in NIL, then move it and undo the edit in each live walk."""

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
        image = work / ("author.exe" if native else "author.nil")
        flags = ["--native"] if native else ["--no-bundle", "--emit-binary-nil"]
        subprocess.run([tools / "nilcompiler", "--quiet", "--no-stdlib",
                        "--sdk-path", sdk / "nilstd", *flags, Path(__file__).with_suffix(".ny"),
                        "-o", image], check=True, cwd=work, timeout=120)
        command = [image] if native else [tools / "nilinterpreter", "--strict-bounds", image]
        result = subprocess.check_output(command, cwd=work, text=True, timeout=60)
        if result.splitlines() != ["centerline(depth: i32) -> i32", "168", "184"]:
            raise RuntimeError(f"Unexpected reference path from NIL: {result!r}")
        return (work / "trail.hvb").read_bytes(), (work / "shifted.hvb").read_bytes()


def verify(sdk, original, shifted):
    if original != (TERRAIN / "trail.hvb").read_bytes():
        raise RuntimeError("NIL and the checked-in trail differ")
    for language, entry in ENTRIES.items():
        with open_walk(sdk, entry) as live:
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
    original, shifted = generate(sdk, native=parser.parse_args().native)
    print(f"NIL matched all {len(original)} trail bytes.")
    for language, samples in verify(sdk, original, shifted):
        print(f"{language} east distance in one VM: {' -> '.join(map(str, samples))}")
