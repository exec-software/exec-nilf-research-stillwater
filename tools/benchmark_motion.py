# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Compare native or unprofiled VM motion batches with a trusted older landscape.hvb."""

import argparse
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from nil_paths import ROOT, host_bin, sdk_root
from verify_motion import build, stage_baseline, stage_scenes


def measure(baseline, pairs, *, vm=False):
    sdk = sdk_root()
    tools = host_bin(sdk)
    with tempfile.TemporaryDirectory(prefix="motion timing ") as directory:
        work = Path(directory)
        original, current = stage_baseline(sdk, work, baseline)
        from hive import Source
        old = work / "original.hvb"
        old.write_bytes(original)
        assembler = tools / "nilassembler"
        a = Source(old, assembler=assembler)
        b = Source(work / "landscape.hvb", assembler=assembler)
        if not a.same_except(b, "motion", "stroke"):
            raise ValueError("timing requires matching code outside motion and stroke")
        old.unlink()
        if not vm:
            subprocess.run(["cc", "-std=c11", "-O2", f"-DMOTION_PAIRS={pairs // 2}",
                            "-c", HERE / "motion_clock.c", "-o", "clock.o"],
                           cwd=work, timeout=30, check=True)

        def run_layout(folder):
            if vm:
                stdlib = sdk / "nilstd" if tools == sdk else sdk / "nilstd/src"
                source = folder / "motion_timing.ny"
                source.write_bytes(b"@define MOTION_VM yes\n" + (HERE / source.name).read_bytes())
                program = source.with_suffix(".nil")
                subprocess.run([tools / "nilcompiler", "--quiet", "--no-bundle",
                                "-I", stdlib, "-I", folder, "-I", ROOT / "code/terrain",
                                source, "-o", program], cwd=folder, check=True, timeout=120)
                return subprocess.check_output([tools / "nilinterpreter", "--strict-bounds",
                                                program, "--", str(pairs // 2)], cwd=folder,
                                               timeout=120 + 15 * pairs, text=True)
            exe = build(sdk, folder, "motion_timing", "--link", work / "clock.o")
            return subprocess.check_output([exe], cwd=folder, timeout=240, text=True)

        normal = run_layout(work)
        swapped = work / "swapped"
        swapped.mkdir()
        stage_scenes(swapped, current, original)
        reverse = run_layout(swapped)
    return summarize(normal, reverse, pairs, vm=vm)


def summarize(normal, reverse, pairs, *, vm=False):
    # Each executable alternates AB and BA. The second exchanges the modules
    # as well, so neither code placement nor batch order favors one graph.
    ordered = []
    fields = ("wall",) if vm else ("thread_cpu", "wall")
    # The interpreter exposes milliseconds. Keep the raw batch report in
    # nanoseconds on both paths and declare the original clock unit.
    scale = 1_000_000 if vm else 1
    for swapped, output in enumerate((normal, reverse)):
        rows = [tuple(int(item) * scale for item in line.split()) for line in output.splitlines()]
        if len(rows) != pairs or any(len(row) != len(fields) or min(row) <= 0 for row in rows):
            raise ValueError("missing motion timings")
        for i in range(pairs // 2):
            first, second = rows[2 * i:2 * i + 2]
            ordered.append((second, first) if i % 2 != swapped else (first, second))
    result = {"pairs": pairs, "pairs_per_layout": pairs // 2, "ticks_per_batch": 120,
              "backend": "vm" if vm else "native", "clock_unit_ns": scale}
    for j, field in enumerate(fields):
        values = [(a[j], b[j]) for a, b in ordered]
        divisor = result["ticks_per_batch"] * 1000
        result[field] = dict(before_us=median(a for a, b in values) / divisor,
                             after_us=median(b for a, b in values) / divisor,
                             median_reduction_percent=median(100 * (a - b) / a for a, b in values),
                             faster_pairs=sum(b < a for a, b in values), batches_ns=values)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--pairs", type=int, default=20)
    parser.add_argument("--vm", action="store_true", help="time the strict interpreter without profiling")
    args = parser.parse_args()
    if not args.vm and sys.platform != "linux":
        parser.error("native timing currently requires Linux")
    if not 4 <= args.pairs <= 100 or args.pairs % 4:
        parser.error("--pairs must be a multiple of four between 4 and 100")
    try:
        print(json.dumps(measure(args.baseline, args.pairs, vm=args.vm), indent=2))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"benchmark_motion: {exc}\n")
