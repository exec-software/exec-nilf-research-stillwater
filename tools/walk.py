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


def open_walk(sdk, name, *, profile=False, probe_limit=None, graphs=None):
    from hive import LiveBuffer

    files = {key: (TERRAIN / key).read_bytes() for key in ("relief.ny", "erosion.matrix", "waves.ny")}
    for key in ("contours.hvb", "fold.hvb", "trail.hvb"):
        files[key] = (TERRAIN / key).read_bytes() if graphs is None else graphs[key]
    files[name] = probe(name)
    # Ordinary walks can still compare counts against the previous SDK.
    options = {}
    if probe_limit is not None:
        from inspect import signature
        from hive import LiveSession
        if "probe_limit" not in signature(LiveSession).parameters:
            raise RuntimeError("Graph probe limits require the pinned NIL SDK. Check NIL_SDK.")
        options["probe_limit"] = probe_limit
    return LiveBuffer(name, files, sdk=sdk, stdout_limit=256, profile=profile, **options)


def shift(live):
    trail = live.source("trail.hvb").edit_literal("centerline", 164, 180)
    return live.push("trail.hvb", trail, timeout=30)


def file_counts(view):
    """Account for the complete selected run, including work without source."""
    if "total" not in view or "remainder" not in view:
        raise RuntimeError("File counts require the pinned NIL SDK with exact window totals")
    if view["truncated"] or view["remainder"]:
        raise RuntimeError("Incomplete file ranking for the terrain probe")
    costs = {row["file"]: row["total"] for row in view["hotspots"]}
    costs["<vm>"] = view["unattributed"]
    if sum(costs.values()) != view["total"]:
        raise RuntimeError("File counts disagree with the measured instruction total")
    return costs


def walk(sdk, name, steps, move_trail=False, *, by_file=False):
    with open_walk(sdk, name, profile="counts" if by_file else False) as live:
        for step in range(1, steps + 1):
            if step == 1:
                event = live.wait(timeout=30)
            elif move_trail and step == 3:
                event = shift(live)
            else:
                event = live.vm.rerun(timeout=30)
            ridge, distance, east = readings(event, step)
            row = dict(step=step, pid=event["pid"], generation=event["generation"],
                       run=event["run"], ridge=ridge, distance=distance, east=east)
            if by_file:
                view = live.vm.profile_frames(frames=1, group="file", limit=128, compare=False)
                row.update(by_file=file_counts(view), instructions=view["total"])
            yield row


def paired_walk(sdk, name, steps, *, by_file=False):
    """Measure the same cells before and after moving the inline path."""
    with open_walk(sdk, name, profile="counts") as live:
        vm = live.vm
        readings(live.wait(timeout=30), "startup")
        mark = vm.checkpoint("u", timeout=30)
        start = mark["u"]

        def sample(event, step, generation):
            ridge, distance, east = readings(event, step)
            expected = (mark.pid, generation, step + 1)
            if (event["pid"], event["generation"], event["run"]) != expected:
                raise RuntimeError(f"Unpaired frame at step {step}, expected {expected}")
            # The guest leaves its cursor one cell east of the sampled point.
            cursor = vm.inspect_state("u", timeout=30)["u"]["value"]
            if cursor != start + 8 * step:
                raise RuntimeError(f"Unexpected cursor {cursor} after step {step} in {name}")
            return ridge, distance, east

        baseline = [sample(vm.rerun(timeout=30), step, mark.generation)
                    for step in range(1, steps + 1)]
        # A successful edit runs once. Validate that frame but exclude it
        # from the pairs, just as we excluded the first startup frame.
        readings(shift(live), "reload")
        for step, (ridge, distance, east) in enumerate(baseline, 1):
            frame = vm.replay(mark, timeout=30) if step == 1 else vm.rerun(timeout=30)
            height, moved, neighbor = sample(frame, step, mark.generation + 1)
            if height != ridge:
                raise RuntimeError(f"Trail edit changed ridge at step {step} in {name} from {ridge} to {height}")
            # The original generation already finished the whole walk.
            # Select the matching run explicitly, including for a single pair.
            report = vm.profile_frames(frames=1, paired=True, end_run=frame["run"],
                                       group="file", limit=128 if by_file else 10)
            # With one measured run, the previous SDK's maximum is exact too.
            counts = {side: window.get("total", window["metrics"]["instructions"]["max"])
                      for side, window in (("before", report["previous"]), ("after", report))}
            row = dict(step=step, pid=mark.pid, u=start + 8 * (step - 1),
                       generations=(mark.generation, frame["generation"]), run=frame["run"],
                       ridge=ridge, distance_before=distance, distance_after=moved,
                       east_before=east, east_after=neighbor, instructions=counts)
            if by_file:
                row["by_file"] = dict(before=file_counts(report["previous"]), after=file_counts(report))
            yield row


def compare(sdk, steps, move_trail=False, *, compare_trail=False, by_file=False):
    """Advance one VM per language and stop at the first unequal reading."""
    if move_trail and compare_trail:
        raise ValueError("choose either move_trail or compare_trail")
    with ExitStack() as stack:
        walkers = {}
        for lang, name in ENTRIES.items():
            walker = (paired_walk(sdk, name, steps, by_file=by_file) if compare_trail
                      else walk(sdk, name, steps, move_trail, by_file=by_file))
            walkers[lang] = stack.enter_context(closing(walker))
        pids = None
        for step, rows in enumerate(zip(*walkers.values(), strict=True), start=1):
            sample = dict(zip(walkers, rows, strict=True))
            current = {lang: row["pid"] for lang, row in sample.items()}
            if pids is not None and pids != current:
                raise RuntimeError(f"VM identity changed at step {step} from {pids} to {current}")
            pids = current
            result = dict(step=step, pids=pids)
            for field in rows[0]:
                if field in ("pid", "step"):
                    continue
                values = {lang: row[field] for lang, row in sample.items()}
                if field in ("instructions", "by_file"):
                    # The frontends can lower the same computation differently.
                    result[field] = values
                    continue
                if len(set(values.values())) != 1:
                    raise RuntimeError(f"Probe mismatch at step {step} in {field} {values}")
                result[field] = rows[0][field]
            yield result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("language", choices=(*ENTRIES, "all"),
                        help="choose one frontend or check all three at each step")
    parser.add_argument("--steps", type=int, default=3, help="number of samples, from 1 to 64")
    parser.add_argument("--by-file", action="store_true",
                        help="report VM instruction counts per source file and unattributed work")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--move-trail", action="store_true", help="edit the path in memory on step 3")
    mode.add_argument("--compare-trail", action="store_true",
                      help="replay the same cells after an edit, starting one cell east of the first stone")
    args = parser.parse_args()
    if not 1 <= args.steps <= 64:
        parser.error("--steps must be between 1 and 64")
    if args.move_trail and args.steps < 3:
        parser.error("--move-trail needs at least three steps")
    sdk = sdk_root()
    sys.path.insert(0, str(hive_path(sdk)))
    if args.language == "all":
        rows = compare(sdk, args.steps, args.move_trail, compare_trail=args.compare_trail,
                       by_file=args.by_file)
    elif args.compare_trail:
        rows = paired_walk(sdk, ENTRIES[args.language], args.steps, by_file=args.by_file)
    else:
        rows = walk(sdk, ENTRIES[args.language], args.steps, args.move_trail, by_file=args.by_file)
    try:
        with closing(rows):
            for row in rows:
                print(json.dumps(row), flush=True)
    except RuntimeError as error:
        raise SystemExit(str(error)) from error
