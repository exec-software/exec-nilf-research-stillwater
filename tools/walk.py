# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Walk east through Stillwater in one live VM, optionally moving the trail."""

import argparse
import json
from pathlib import Path
import runpy
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import ROOT, hive_path, sdk_root

TERRAIN = ROOT / "code/terrain"
PROBES = ROOT / "tools/scratch"
ENTRIES = {"ny": "step.ny", "matrix": "step.matrix", "hive": "step.hvb"}


def probe(name):
    if name == "step.hvb":
        return runpy.run_path(str(PROBES / "step.py"))["source"]
    return (PROBES / name).read_bytes()


def walk(sdk, name, steps, move_trail=False):
    from hive import LiveBuffer

    files = {key: (TERRAIN / key).read_bytes() for key in
             ("relief.ny", "erosion.matrix", "waves.ny", "contours.hvb", "fold.hvb", "trail.hvb")}
    files[name] = probe(name)
    # An independent reader can consume one completed run without seeking
    # the VM's stdout. The guest waits at the run boundary between steps.
    with tempfile.NamedTemporaryFile() as output, open(output.name, "rb") as reader:
        with LiveBuffer(name, files, sdk=sdk, stdout=output) as live:
            for step in range(1, steps + 1):
                if step == 1:
                    event = live.wait(timeout=30)
                elif move_trail and step == 3:
                    # Move the centerline east by two cells to meet the probe.
                    trail = live.source("trail.hvb").edit_literal("centerline", 164, 180)
                    event = live.push("trail.hvb", trail, timeout=30)
                else:
                    event = live.vm.rerun(timeout=30)
                if event["exitCode"] != 0:
                    raise RuntimeError(f"Probe failed at step {step} with status {event['exitCode']}")
                ridge, distance, east = map(int, reader.readlines())
                yield dict(step=step, pid=event["pid"], generation=event["generation"],
                           run=event["run"], ridge=ridge, distance=distance, east=east)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("language", choices=ENTRIES)
    parser.add_argument("--steps", type=int, default=3, help="number of samples, from 1 to 64")
    parser.add_argument("--move-trail", action="store_true", help="edit the path in memory on step 3")
    args = parser.parse_args()
    if not 1 <= args.steps <= 64:
        parser.error("--steps must be between 1 and 64")
    if args.move_trail and args.steps < 3:
        parser.error("--move-trail needs at least three steps")
    sdk = sdk_root()
    sys.path.insert(0, str(hive_path(sdk)))
    for row in walk(sdk, ENTRIES[args.language], args.steps, args.move_trail):
        print(json.dumps(row), flush=True)
