# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Measure warm Stillwater motion ticks in a single cooperative NIL VM."""

import argparse
import json
import math
from pathlib import Path
import runpy
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import ROOT, hive_path, host_bin, sdk_root

SDK = sdk_root()
STDLIB = SDK / "nilstd" if host_bin(SDK) == SDK else SDK / "nilstd/src"
sys.path.insert(0, str(hive_path(SDK)))
from hive import (LiveBuffer, LiveError, NodeCosts, OriginMap, Source, branch, call, fn, link,
                  loop, module, reload_point, reload_run, ret, trace_origins, unit)


def meter_loop(observe=None):
    """Build the production motion loop, optionally observing its completed strokes."""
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
        run = reload_run()
        used = call("landscape::motion", strokes, mask, 37, 0, run)
        branch(used < 0, lambda: ret(1))
        if observe is not None:
            observe(run, background, strokes, used)

    return 0


@fn
def main():
    return meter_loop()


def generator_maps(terrain, files):
    # Only execute this checkout's trusted builder, never a baseline's Python.
    with trace_origins(root=ROOT) as trace:
        generated = runpy.run_path(str(ROOT / "tools/sculpt.py"))["sources"]
    maps = {}
    for name in sorted(generated.keys() & files.keys()):
        source = Source(terrain / name, assembler=host_bin(SDK) / "nilassembler")
        if bytes(source) != generated[name] or bytes(source) != files[name]:
            raise ValueError(f"{name} does not match tools/sculpt.py, regenerate it first")
        maps[name] = trace.bind(source)
    return maps


def parse_focus(value):
    if value == "peak":
        return value
    try:
        return int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("expected a warm run number or peak") from None


def check_focus(focus_run, frames, comparing):
    if focus_run is None:
        return
    if not comparing:
        raise ValueError("--focus-run requires --baseline or --flecks")
    if focus_run != "peak" and (type(focus_run) is not int or not 2 <= focus_run <= frames + 1):
        raise ValueError(f"--focus-run must be peak or a warm run from 2 to {frames + 1}")


def focus_comparison(profile, report, focus_run, sort):
    """Explain one matched tick from the same retained measurements."""
    metric = report["metric"]
    if focus_run == "peak":
        focus_run = report["paired"]["metrics"][metric]["max_run"]
    # Moving a line can create large offsetting changes. Combine lines by
    # helper before ranking this tick, just as in the whole-window comparison.
    group = "helper" if report["group"] == "origin" else report["group"]
    view = profile(frames=1, end_run=focus_run, paired=True, group=group, sort=sort)
    previous = view["previous"]
    # Keep single-tick comparisons usable with the preceding SDK.
    before = previous.get("total", previous["metrics"][metric]["max"])
    after = view.get("total", view["metrics"][metric]["max"])
    return dict(run=focus_run, metric=metric, group=group, before=before, after=after,
                delta=after - before, changed_groups=view["changed_groups"],
                changes=view["changes"],
                unattributed_delta=view["unattributed"] - previous["unattributed"])


def measure(frames, budget_ms, counts_only, flecks, sort, baseline=None, by_target=False,
            by_origin=False, save_origins=None, baseline_origins=None, focus_run=None):
    comparing = baseline is not None or flecks is not None
    check_focus(focus_run, frames, comparing)
    terrain = ROOT / "code/terrain"
    files = {path.name: path.read_bytes() for path in terrain.iterdir()
             if path.suffix in (".hvb", ".ny", ".matrix")
             and path.name not in ("landscape.hvb", "main.hvb")}
    files["landscape.hvb"] = (terrain / "landscape.hvb").read_bytes()
    if by_origin and (by_target or flecks is not None):
        raise ValueError("generator profiles require an unedited graph and a single grouping")
    if save_origins is not None and not by_origin:
        raise ValueError("saving maps requires a generator profile")
    if (baseline_origins is not None) != (by_origin and baseline is not None):
        raise ValueError("a generator comparison needs both a baseline graph and its map")
    current_maps = generator_maps(terrain, files) if by_origin else {}
    maps = current_maps.copy() if by_origin else None
    if baseline is not None:
        if flecks is not None:
            raise ValueError("choose a baseline or an in-memory fleck edit")
        assembler = host_bin(SDK) / "nilassembler"
        before = Source(baseline, assembler=assembler)
        after = Source(terrain / "landscape.hvb", assembler=assembler)
        if bytes(after) != files["landscape.hvb"]:
            raise ValueError("landscape changed during profile setup")
        if not before.same_except(after, "motion", "stroke"):
            raise ValueError("the prepared scene requires matching code outside motion and stroke")
        # Run exactly the two snapshots just checked, even if the files
        # change while the live VM is warming up.
        files["landscape.hvb"], current = bytes(before), bytes(after)
        if files["landscape.hvb"] == current:
            raise ValueError("baseline is identical to the current landscape")
        if by_origin:
            maps["landscape.hvb"] = (OriginMap.load(baseline_origins, before), maps["landscape.hvb"])
    if save_origins is not None:
        save_origins.mkdir(mode=0o700)
        for name, points in current_maps.items():
            points.save(save_origins / (name + ".origins.json"))
    files["meter.hvb"] = unit(module("meter"), link("nil.std.collections"), link("landscape"), main)
    with LiveBuffer("meter.hvb", files, sdk=SDK, includes=[STDLIB], origins=maps,
                    profile="counts" if counts_only else True, stdout=subprocess.DEVNULL) as live:
        live.wait(timeout=360)
        vm = live.vm

        def warm_frames(costs=None):
            # Run one includes setup or reload. Equal run numbers select
            # identical animation ticks on either side of the edit.
            for _ in range(frames):
                vm.rerun()
                if costs is not None:
                    costs.record(vm.profile)

        if comparing:
            warm_frames()
            candidate = (current if baseline is not None else
                         live.source("landscape.hvb").edit_literal("motion", 340, flecks))
            live.push("landscape.hvb", candidate, timeout=360)
        # Keep only the active revision's measured IDs. A reload can reuse
        # the old numbers for different operations in the same function.
        costs = NodeCosts(origins=current_maps, sort=sort) if by_origin else None
        warm_frames(costs)
        group = "origin" if by_origin else "target" if by_target else "function"
        result = vm.profile(frames=frames, group=group, budget_ms=budget_ms, sort=sort,
                            paired=comparing)
        if by_origin:
            for row in result["hotspots"]:
                detail = costs.at(row, limit=3)
                row["nodes"] = detail["nodes"]
                row["remainder"] = detail["remainder"]
                row["example_ids"] = [node["id"] for node in detail["nodes"]]
                # The costliest individual IDs can hide a cheaper operation
                # repeated many times. Group the full line before truncation.
                grouped = costs.operations(row, limit=3)
                row["operations"] = grouped["operations"]
                row["operation_remainder"] = grouped["remainder"]
        if comparing and "previous" not in result:
            raise RuntimeError("the edit did not produce consecutive generations")
        if by_origin and comparing:
            # Combine each helper's lines before comparing matching ticks.
            # Merely moving a line must not count as extra work in its helper.
            helpers = vm.profile(frames=frames, group="helper", sort=sort, paired=True)
            result["helper_changes"] = helpers["changes"]
            result["changed_helpers"] = helpers["changed_groups"]
            result["paired"]["helpers"] = helpers["paired"]["groups"]
        windows = [result, result["previous"]] if comparing else [result]
        if any(w["frames"] != frames or w["first_run"] != 2 for w in windows):
            raise RuntimeError("requested warm frames did not fit in the live history")
        if focus_run is not None:
            result["focus"] = focus_comparison(vm.profile, result, focus_run, sort)
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--frames", type=int, default=24, help="ticks per revision, 1 to 120")
    parser.add_argument("--budget-ms", type=float, default=1000 / 24, help="VM tick budget in ms")
    parser.add_argument("--focus-run", metavar="N|peak", type=parse_focus,
                        help="explain a warm comparison tick or the largest signed change")
    parser.add_argument("--counts-only", action="store_true", help="skip per-instruction clocks")
    comparison = parser.add_mutually_exclusive_group()
    comparison.add_argument("--flecks", type=int, help="compare with 0 to 339 water flecks in memory")
    comparison.add_argument("--baseline", type=Path, help="run a trusted older landscape.hvb first")
    grouping = parser.add_mutually_exclusive_group()
    grouping.add_argument("--by-target", action="store_true", help="rank calls by caller and target name")
    grouping.add_argument("--by-origin", action="store_true", help="rank work by generator line")
    parser.add_argument("--save-origins", type=Path, help="write current graph maps to a new directory")
    parser.add_argument("--baseline-origins", type=Path, help="generator map for the older landscape")
    parser.add_argument("--sort", choices=("instructions", "time", "calls", "allocated", "objects",
                                           "errors", "raises", "rethrows"))
    args = parser.parse_args()
    if not 1 <= args.frames <= 120:
        parser.error("--frames must be 1 to 120")
    try:
        check_focus(args.focus_run, args.frames, args.baseline is not None or args.flecks is not None)
    except ValueError as exc:
        parser.error(str(exc))
    if args.flecks is not None and not 0 <= args.flecks < 340:
        parser.error("--flecks must be 0 to 339")
    if not math.isfinite(args.budget_ms) or not 0.000001 <= args.budget_ms <= 1e12:
        parser.error("invalid frame budget")
    if args.counts_only and args.sort == "time":
        parser.error("--sort time requires instruction timing")
    if args.by_target and args.sort not in (None, "calls"):
        parser.error("--by-target ranks calls only")
    if args.save_origins and not args.by_origin:
        parser.error("--save-origins requires --by-origin")
    if args.by_origin and args.flecks is not None:
        parser.error("a literal edit has no generator map, use --baseline with --baseline-origins")
    if bool(args.baseline_origins) != (args.by_origin and args.baseline is not None):
        parser.error("a --by-origin comparison needs both --baseline and --baseline-origins")
    try:
        print(json.dumps(measure(**vars(args)), indent=2))
    except (KeyError, OSError, ValueError, RuntimeError, LiveError, TimeoutError) as exc:
        parser.exit(1, f"profile_motion: {exc}\n")
