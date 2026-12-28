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
from hive import (LiveBuffer, LiveError, branch, call, fn, link, loop, module,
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


def measure(frames, budget_ms, counts_only, flecks, sort):
    terrain = ROOT / "code/terrain"
    files = {path.name: path.read_bytes() for path in terrain.iterdir()
             if path.suffix in (".hvb", ".ny", ".matrix") and path.name != "main.hvb"}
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
        if flecks is not None:
            candidate = live.source("landscape.hvb").edit_literal("motion", 340, flecks)
            live.push("landscape.hvb", candidate)
            warm_frames()
        result = vm.profile(frames=frames, group="function", budget_ms=budget_ms, sort=sort)
        if flecks is not None and "previous" not in result:
            raise RuntimeError("the fleck edit did not produce consecutive generations")
        windows = [result] if flecks is None else [result, result["previous"]]
        if any(w["frames"] != frames or w["first_run"] != 2 for w in windows):
            raise RuntimeError("requested warm frames did not fit in the live history")
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--frames", type=int, default=24, help="ticks per revision, 1 to 120")
    parser.add_argument("--budget-ms", type=float, default=1000 / 24, help="VM tick budget in ms")
    parser.add_argument("--counts-only", action="store_true", help="skip per-instruction clocks")
    parser.add_argument("--flecks", type=int, help="compare with 0 to 339 water flecks in memory")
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
    try:
        print(json.dumps(measure(**vars(args)), indent=2))
    except (OSError, ValueError, RuntimeError, LiveError, TimeoutError) as exc:
        parser.exit(1, f"profile_motion: {exc}\n")
