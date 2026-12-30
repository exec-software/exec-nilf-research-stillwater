# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Compare the portable row loop with whole rectangles on one full frame.

By default, borrow just box from the shipped landscape module. With
--baseline, borrow box and atmosphere from a trusted earlier main.hvb.
Each delta is the current VM instruction count minus the baseline count.
Add --pairs to time unprofiled VM renders. Every frame must match exactly.
"""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
from statistics import median
import subprocess
import sys
import tempfile
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from frame_io import compare_frames, read_frame
from nil_paths import ROOT, hive_path, sdk_root

GRAPHS = ("box", "atmosphere")
SEED, CAMERA, SCALE = 37, 0, 1


def capture(profiler, entry, source):
    # Reuse the same paths and require a fresh frame from each invocation.
    entry.write_bytes(bytes(source))
    frame = entry.parent / "frame.tga"
    frame.unlink(missing_ok=True)
    run = subprocess.run(
        [profiler, "--counts-only", entry, "--by-function", "--limit", "128",
         "--", frame, str(SEED), str(CAMERA), str(SCALE)],
        cwd=entry.parent, capture_output=True, text=True, timeout=420,
    )
    if run.returncode:
        raise RuntimeError(run.stderr.strip() or f"nilprofile exited with status {run.returncode}")
    report = json.loads(run.stdout)
    if report["metric"] != "instructions" or report["truncated"]:
        raise ValueError("expected a complete instruction profile by function")
    counts = {"total": report["instructions"]}
    for name in GRAPHS:
        rows = [row for row in report["functions"]
                if row["file"] == entry.name and row["function"] == name]
        if len(rows) != 1:
            raise ValueError(f"expected one profile row for {entry.name} {name}")
        counts[name] = rows[0]["instructions"]
    counts["other"] = counts["total"] - sum(counts[name] for name in GRAPHS)
    return counts, read_frame(frame, SCALE)


def time_vm(sdk, entry, previous, current, reference, pairs):
    # resource is POSIX-only. Counts are still available without this option.
    import resource

    def cpu():
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        return usage.ru_utime + usage.ru_stime

    images = {}
    for name, source in (("before", previous), ("after", current)):
        entry.write_bytes(bytes(source))
        images[name] = entry.with_name(name + ".nil")
        subprocess.run([sdk / "nilcompiler", "--quiet", "--no-bundle", "--no-stdlib",
                        "--emit-binary-nil", "-I", sdk / "nilstd", "-I", entry.parent,
                        entry, "-o", images[name]], check=True, timeout=180)
    frame = entry.with_name("timed.tga")
    samples = {name: [] for name in images}
    for pair in range(pairs):
        for name in (reversed(images) if pair % 2 else images):
            frame.unlink(missing_ok=True)
            command = [sdk / "nilinterpreter", "--strict-bounds", images[name], "--",
                       frame, str(SEED), str(CAMERA), str(SCALE)]
            start_cpu, start = cpu(), perf_counter()
            subprocess.run(command, check=True, timeout=240, stdout=subprocess.DEVNULL)
            elapsed, used = perf_counter() - start, cpu() - start_cpu
            if read_frame(frame, SCALE) != reference:
                raise ValueError(f"timed {name} frame differs in pair {pair + 1}")
            samples[name].append(dict(cpu_ms=round(used * 1000, 2), wall_ms=round(elapsed * 1000, 2)))
    medians = {name: {key: round(median(row[key] for row in rows), 2) for key in rows[0]}
               for name, rows in samples.items()}
    return dict(pairs=pairs, medians=medians, samples=samples)


def measure(baseline=None, pairs=0):
    sdk = sdk_root()
    if not (sdk / "hive.zip").is_file() or not (sdk / "nilprofile").is_file():
        raise ValueError("set NIL_SDK to a complete Djinn package containing nilprofile")
    sys.path.insert(0, str(hive_path(sdk)))
    from hive import Source

    with tempfile.TemporaryDirectory(prefix="stillwater fills ") as folder:
        terrain = shutil.copytree(ROOT / "code/terrain", Path(folder) / "terrain")
        entry = terrain / "main.hvb"
        assembler = sdk / "nilassembler"
        current = Source(entry, assembler=assembler, compiler=sdk / "nilcompiler",
                         includes=(terrain, sdk / "nilstd"))
        # Both programs use today's imports, entry and tests. In the default
        # comparison even the atmosphere graph stays fixed.
        selected = ("box",) if baseline is None else GRAPHS
        old = Source(terrain / "landscape.hvb" if baseline is None else baseline,
                     assembler=assembler)
        previous = current.replace_graphs({name: old.graph_declaration(name) for name in selected})
        if not current.same_except(previous, *selected):
            raise ValueError("unexpected changes outside the selected drawing graphs")
        before, reference = capture(sdk / "nilprofile", entry, previous)
        after, frame = capture(sdk / "nilprofile", entry, current)
        if frame != reference:
            diff = compare_frames(reference, frame)
            raise ValueError(f"render changed at {diff.changed} pixels within {diff.bounds}")
        timings = time_vm(sdk, entry, previous, current, reference, pairs) if pairs else None
    result = {
        "seed": SEED, "camera": CAMERA, "scale": SCALE,
        "replaced_graphs": list(selected),
        "identical_tga": True, "tga_sha256": hashlib.sha256(frame).hexdigest(),
        "vm_instructions": {
            name: dict(before=count, after=after[name], delta=after[name] - count)
            for name, count in before.items()
        },
    }
    if timings is not None:
        result["unprofiled_vm"] = timings
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--baseline", type=Path, metavar="MAIN.HVB",
                        help="borrow box and atmosphere from an earlier trusted main.hvb")
    parser.add_argument("--pairs", type=int, default=0,
                        help="alternate unprofiled VM renders for N pairs on POSIX (default 0)")
    args = parser.parse_args()
    if args.pairs < 0:
        parser.error("--pairs must be nonnegative")
    try:
        print(json.dumps(measure(args.baseline, args.pairs), indent=2))
    except (ImportError, KeyError, OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"profile_fills: {exc}\n")
