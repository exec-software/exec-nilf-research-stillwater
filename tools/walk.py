# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Walk east through Stillwater in one live VM, optionally moving the trail."""

import argparse
from contextlib import ExitStack, closing
import json
from pathlib import Path
import runpy
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import ROOT, hive_path, sdk_root

TERRAIN = ROOT / "code/terrain"
PROBES = ROOT / "tools/scratch"
ENTRIES = {"ny": "step.ny", "matrix": "step.matrix", "hive": "step.hvb"}


def probe(name):
    if name == "step.hvb":
        return runpy.run_path(str(PROBES / "step.py"))["source"]
    return (PROBES / name).read_bytes()


def readings(event, step):
    """Decode one complete probe result without accepting a truncated prefix."""
    label = f"Probe at step {step}"
    if event["exitCode"] != 0:
        raise RuntimeError(f"{label} failed with status {event['exitCode']}")
    data = event.get("stdout")
    total = event.get("stdout_bytes")
    truncated = event.get("stdout_truncated")
    if not isinstance(data, bytes) or type(total) is not int or type(truncated) is not bool:
        raise RuntimeError(f"{label} is missing captured stdout or its size information")
    if truncated:
        raise RuntimeError(f"{label} stdout was truncated to {len(data)} of {total} bytes")
    if total != len(data):
        raise RuntimeError(f"{label} expected {total} stdout bytes, received {len(data)}")
    lines = data.splitlines()
    if len(lines) != 3 or not all(line.removeprefix(b"-").isdigit() for line in lines):
        raise RuntimeError(f"{label} expected three integer lines for ridge, distance and east")
    return tuple(map(int, lines))


def walk(sdk, name, steps, move_trail=False):
    from hive import LiveBuffer

    files = {key: (TERRAIN / key).read_bytes() for key in
             ("relief.ny", "erosion.matrix", "waves.ny", "contours.hvb", "fold.hvb", "trail.hvb")}
    files[name] = probe(name)
    with LiveBuffer(name, files, sdk=sdk, stdout_limit=256) as live:
        for step in range(1, steps + 1):
            if step == 1:
                event = live.wait(timeout=30)
            elif move_trail and step == 3:
                # Move the centerline east by two cells to meet the probe.
                trail = live.source("trail.hvb").edit_literal("centerline", 164, 180)
                event = live.push("trail.hvb", trail, timeout=30)
            else:
                event = live.vm.rerun(timeout=30)
            ridge, distance, east = readings(event, step)
            yield dict(step=step, pid=event["pid"], generation=event["generation"],
                       run=event["run"], ridge=ridge, distance=distance, east=east)


def compare(sdk, steps, move_trail=False):
    """Advance one VM per language and stop at the first unequal reading."""
    with ExitStack() as stack:
        walkers = {lang: stack.enter_context(closing(walk(sdk, name, steps, move_trail)))
                   for lang, name in ENTRIES.items()}
        pids = None
        for step, rows in enumerate(zip(*walkers.values(), strict=True), start=1):
            sample = dict(zip(walkers, rows, strict=True))
            current = {lang: row["pid"] for lang, row in sample.items()}
            if pids is not None and pids != current:
                raise RuntimeError(f"VM identity changed at step {step} from {pids} to {current}")
            pids = current
            result = dict(step=step, pids=pids)
            for field in ("generation", "run", "ridge", "distance", "east"):
                values = {lang: row[field] for lang, row in sample.items()}
                if len(set(values.values())) != 1:
                    raise RuntimeError(f"Probe mismatch at step {step} in {field} {values}")
                result[field] = rows[0][field]
            yield result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("language", choices=(*ENTRIES, "all"),
                        help="choose one frontend or check all three at each step")
    parser.add_argument("--steps", type=int, default=3, help="number of samples, from 1 to 64")
    parser.add_argument("--move-trail", action="store_true", help="edit the path in memory on step 3")
    args = parser.parse_args()
    if not 1 <= args.steps <= 64:
        parser.error("--steps must be between 1 and 64")
    if args.move_trail and args.steps < 3:
        parser.error("--move-trail needs at least three steps")
    sdk = sdk_root()
    sys.path.insert(0, str(hive_path(sdk)))
    rows = (compare(sdk, args.steps, args.move_trail) if args.language == "all"
            else walk(sdk, ENTRIES[args.language], args.steps, args.move_trail))
    try:
        with closing(rows):
            for row in rows:
                print(json.dumps(row), flush=True)
    except RuntimeError as error:
        raise SystemExit(str(error)) from error
