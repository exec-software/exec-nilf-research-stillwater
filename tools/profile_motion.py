# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Measure warm Stillwater motion ticks in a single cooperative NIL VM."""

import argparse
import json
import math
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import ROOT, hive_path, host_bin, sdk_root

SDK = sdk_root()
STDLIB = SDK / "nilstd" if host_bin(SDK) == SDK else SDK / "nilstd/src"
sys.path.insert(0, str(hive_path(SDK)))
from hive import (LiveBuffer, LiveError, Source, branch, call, fn, link, loop, module,
                  reload_point, reload_run, ret, unit)


@fn
def main():
    def buffer(size):
        return call("nil::std::collections::new_with_value", size, 0)

    background = buffer(512 * 288)
    mask = buffer(512 * 288)
    samples = buffer(118 * 72)
    strokes = buffer(8192)

    status = call("landscape::stage", background, 37, 0, samples, mask)
    branch(status != 0, lambda: ret(status))

    @loop
    def tick():
        generation = reload_point()
        branch(generation == 0, lambda: ret(0))
        used = call("landscape::motion", strokes, mask, 37, 0, reload_run())
        branch(used < 0, lambda: ret(1))

    return 0


def measure(frames, budget_ms, counts_only, flecks, sort, baseline=None, by_target=False):
    terrain = ROOT / "code/terrain"
    files = {path.name: path.read_bytes() for path in terrain.iterdir()
             if path.suffix in (".hvb", ".ny", ".matrix")
             and path.name not in ("landscape.hvb", "main.hvb")}
    if baseline is not None:
        if flecks is not None:
            raise ValueError("choose a baseline or an in-memory fleck edit")
        assembler = host_bin(SDK) / "nilassembler"
        before = Source(baseline, assembler=assembler)
        after = Source(terrain / "landscape.hvb", assembler=assembler)
        if not before.same_except(after, "motion", "stroke"):
            raise ValueError("the prepared scene requires matching code outside motion and stroke")
        # Run exactly the two snapshots just checked, even if the files
        # change while the live VM is warming up.
        files["landscape.hvb"], current = bytes(before), bytes(after)
        if files["landscape.hvb"] == current:
            raise ValueError("baseline is identical to the current landscape")
    else:
        files["landscape.hvb"] = (terrain / "landscape.hvb").read_bytes()
    files["meter.hvb"] = unit(module("meter"), link("nil.std.collections"), link("landscape"), main)
    with LiveBuffer("meter.hvb", files, sdk=SDK, includes=[STDLIB],
                    profile="counts" if counts_only else True, stdout=subprocess.DEVNULL) as live:
        live.wait(timeout=360)
        vm = live.vm

        def warm_frames():
            # Run one includes setup or reload. Equal run numbers select
            # identical animation ticks on either side of the edit.
            for _ in range(frames):
                vm.rerun()

        warm_frames()
        comparing = baseline is not None or flecks is not None
        if comparing:
            candidate = (current if baseline is not None else
                         live.source("landscape.hvb").edit_literal("motion", 340, flecks))
            live.push("landscape.hvb", candidate, timeout=360)
            warm_frames()
        result = vm.profile(frames=frames, group="target" if by_target else "function",
                            budget_ms=budget_ms, sort=sort)
        if comparing and "previous" not in result:
            raise RuntimeError("the edit did not produce consecutive generations")
        windows = [result, result["previous"]] if comparing else [result]
        if any(w["frames"] != frames or w["first_run"] != 2 for w in windows):
            raise RuntimeError("requested warm frames did not fit in the live history")
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--frames", type=int, default=24, help="ticks per revision, 1 to 120")
    parser.add_argument("--budget-ms", type=float, default=1000 / 24, help="VM tick budget in ms")
    parser.add_argument("--counts-only", action="store_true", help="skip per-instruction clocks")
    comparison = parser.add_mutually_exclusive_group()
    comparison.add_argument("--flecks", type=int, help="compare with 0 to 339 water flecks in memory")
    comparison.add_argument("--baseline", type=Path, help="run a trusted older landscape.hvb first")
    parser.add_argument("--by-target", action="store_true", help="rank calls by caller and target name")
    parser.add_argument("--sort", choices=("instructions", "time", "calls", "allocated", "objects",
                                           "errors", "raises", "rethrows"))
    args = parser.parse_args()
    if not 1 <= args.frames <= 120:
        parser.error("--frames must be 1 to 120")
    if args.flecks is not None and not 0 <= args.flecks < 340:
        parser.error("--flecks must be 0 to 339")
    if not math.isfinite(args.budget_ms) or not 0.000001 <= args.budget_ms <= 1e12:
        parser.error("invalid frame budget")
    if args.counts_only and args.sort == "time":
        parser.error("--sort time requires instruction timing")
    if args.by_target and args.sort not in (None, "calls"):
        parser.error("--by-target ranks calls only")
    try:
        print(json.dumps(measure(**vars(args)), indent=2))
    except (KeyError, OSError, ValueError, RuntimeError, LiveError, TimeoutError) as exc:
        parser.exit(1, f"profile_motion: {exc}\n")
