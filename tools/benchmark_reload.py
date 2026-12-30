# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Compare Stillwater's two watcher paths without starting or timing the renderer."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
from statistics import median
import sys
import tempfile
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import ROOT, hive_path, sdk_root


def child_cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=int, default=6, help="alternating pairs after startup")
    args = parser.parse_args()
    if args.pairs < 1:
        parser.error("choose at least one pair")
    sdk = sdk_root()
    os.environ["NIL_SDK"] = str(sdk)
    sys.path.insert(0, str(hive_path(sdk)))
    # The pinned SDK's watcher lets us isolate packet construction from VM work.
    from hive.live import _Project
    scene = ROOT / "code/terrain"
    calls = []

    def count_compiles(name, event):
        if name == "subprocess.Popen" and Path(event[0]).name == "nilcompiler":
            calls.append(event[1])

    sys.addaudithook(count_compiles)
    results = {"default": [], "production": []}
    with tempfile.TemporaryDirectory(prefix="stillwater reload ") as directory:
        watchers = {}
        for mode in results:
            options = argparse.Namespace(
                entry=scene / "main.hvb", includes=[], debounce_ms=100,
                assembler=None, interpreter=None, compiler=None, profile=False,
                probe_caller=False, source=scene / "trail.hvb", probe_limit=32,
                effects=False, line=None, probe=("centerline", 6), production=mode == "production",
            )
            watchers[mode] = _Project(options, Path(directory))

        reference = None
        packets = {}
        for pair in range(args.pairs + 1):
            for mode in (reversed(results) if pair % 2 else results):
                watcher = watchers[mode]
                watcher.target.unlink(missing_ok=True)
                calls.clear()
                start_cpu, start = child_cpu(), perf_counter()
                packet, probe = watcher.packet(first=pair == 0)
                wall, cpu = perf_counter() - start, child_cpu() - start_cpu
                production = mode == "production"
                if (len(calls) != (1 if production else 2)
                        or ("--dependency-report" in calls[-1]) != production
                        or ("--analyze" in calls[0]) == production):
                    raise RuntimeError(f"Unexpected {mode} compiler invocations: {calls}")
                image = watcher.target.read_bytes()
                digest = hashlib.sha256(image).hexdigest()
                wire = hashlib.sha256(packet).hexdigest()
                current = (digest, watcher.digests, probe)
                if reference is None:
                    reference = current
                # Startup hands the image to the host on disk. Reload packets carry it.
                if (current != reference or wire != packets.setdefault(pair == 0, wire)
                        or not image or (pair and not packet.endswith(image))):
                    raise RuntimeError(f"Image, inputs, probe or packet changed at pair {pair}")
                results[mode].append(dict(wall_ms=round(wall * 1000, 2),
                                          child_cpu_ms=round(cpu * 1000, 2),
                                          compiler_calls=len(calls)))
    summary = {}
    for mode, samples in results.items():
        summary[mode] = {metric: round(median(s[metric] for s in samples[1:]), 2)
                         for metric in samples[0]}
    print(json.dumps(dict(pairs=args.pairs, image_sha256=digest, image_bytes=len(image),
                          inputs=len(watcher.digests), reload_medians=summary,
                          startup_and_reloads=results), indent=2))


if __name__ == "__main__":
    main()
