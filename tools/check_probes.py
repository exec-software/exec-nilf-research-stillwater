# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Replay the Stillwater walker at every executed graph site across a live trail edit."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import hive_path, sdk_root
from walk import ENTRIES, file_counts, open_walk, readings, shift


def checked_probe(event, site, source, key):
    if not event or (event["source"], event["function"], event["root"], event["line"]) != (
            str(source), site["function"], site["id"], site["line"]):
        raise RuntimeError(f"Missing or misplaced graph probe at {key}")
    if event["truncated"]:
        raise RuntimeError(f"Truncated slice at {key}. Increase --probe-limit up to 128")
    if event.get("locals_truncated"):
        raise RuntimeError(f"Truncated debugger locals at {key}")
    # These straight-line graphs expose every upstream value. The root has
    # not executed at the stop, so a literal by itself has no visible value.
    producers = {str(node[0]) for node in event["nodes"] if node[0] != event["root"]}
    if (not event["nodes"] or event["nodes"][0][:2] != [site["id"], site["op"]] or
            producers != event["values"].keys()):
        raise RuntimeError(f"Incomplete or unexpected upstream values at {key}")
    return {k: v for k, v in event.items() if k not in ("pid", "pc", "source", "run")}


def capture(live, mark, generation):
    vm = live.vm
    frame = vm.replay(mark, probe=None, timeout=30)
    expected = (10, 8, 16 if generation == 1 else 0)
    if (frame["generation"] != generation or readings(frame, generation) != expected or
            vm.inspect_state("u", timeout=30)["u"]["value"] != mark["u"] + 8):
        raise RuntimeError(f"Unexpected terrain replay in generation {generation}")
    report = vm.profile
    if report["truncated"] or report["unresolved_graphs"] or report["status"] != "completed":
        raise RuntimeError(f"Incomplete graph profile in generation {generation}")
    costs = file_counts(vm.profile_frames(frames=1, group="file", limit=128, compare=False))
    sites, probes, sources = {}, {}, {}
    for site in report["sites"]:
        name, function, node = site["file"], site["function"], site["id"]
        if node is None:
            continue
        key = f"{name}/{function}/{node}"
        if key in probes:
            raise RuntimeError(f"Duplicate graph site {key}")
        if name not in sources:
            sources[name] = live.source(name).path
        result = vm.replay(mark, source=sources[name], probe=(function, node), timeout=30)
        if readings(result, key) != expected or result["stdout"] != frame["stdout"]:
            raise RuntimeError(f"Replay changed output at {key}")
        probes[key] = checked_probe(vm.probe, site, sources[name], key)
        sites[key] = {k: v for k, v in site.items() if k != "instructions"}
    if not probes:
        raise RuntimeError(f"No graph sites in generation {generation}")
    return dict(generation=generation, stdout=frame["stdout"].decode(), instructions=costs,
                graph_digests=report["graph_digests"], sites=sites, matching_probes=probes)


def measure(sdk, limit):
    entry = ENTRIES["hive"]
    with open_walk(sdk, entry, profile="counts", probe_limit=limit) as live:
        readings(live.wait(timeout=30), "startup")
        mark = live.vm.checkpoint("u", timeout=30)
        if mark["u"] != 176:
            raise RuntimeError(f"Expected the walker at 176, got {mark['u']}")
        before = capture(live, mark, 1)
        readings(shift(live), "reload")
        after = capture(live, mark, 2)
    if before["sites"].keys() != after["sites"].keys():
        raise RuntimeError("The trail literal edit changed the executed graph sites")
    return dict(coordinate=mark["u"], limit=limit, entry=entry, generations=[before, after])


def compare(report, reference):
    """Match source and debugger observations even if VM instruction costs changed."""
    def same(a, b):
        # Python considers True, 1 and 1.0 equal. NIL scalar types matter here.
        return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)

    if (not isinstance(reference, dict) or reference.get("entry") != report["entry"] or
            not same(reference.get("coordinate"), report["coordinate"]) or
            not isinstance(reference.get("generations"), list) or len(reference["generations"]) != 2):
        raise ValueError("Expected a two-generation reference from --details")
    for current, saved in zip(report["generations"], reference["generations"], strict=True):
        gen = current["generation"]
        if not isinstance(saved, dict) or not isinstance(saved.get("matching_probes"), dict):
            raise ValueError("Use --details when saving a reference")
        for field in ("generation", "stdout", "graph_digests", "sites", "matching_probes"):
            if same(current[field], saved.get(field)):
                continue
            if isinstance(current[field], dict) and isinstance(saved.get(field), dict):
                old, new = saved[field], current[field]
                key = min(k for k in old.keys() | new.keys()
                          if k not in old or k not in new or not same(old[k], new[k]))
                raise ValueError(f"Generation {gen} differs in {field} at {key}")
            raise ValueError(f"Generation {gen} differs in {field}")


def summary(report):
    rows = []
    for item in report["generations"]:
        probes = item["matching_probes"]
        rows.append(dict(generation=item["generation"], readings=list(map(int, item["stdout"].split())),
                         instructions=sum(item["instructions"].values()), probes=len(probes),
                         visible_values=sum(len(p["values"]) for p in probes.values())))
    return {**report, "generations": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe-limit", type=int, default=32,
                        help="bound on nodes and edges per upstream slice, from 1 to 128 (default 32)")
    parser.add_argument("--details", action="store_true", help="include all sites and probe records")
    parser.add_argument("--against", type=Path, help="compare with JSON saved using --details")
    args = parser.parse_args()
    if not 1 <= args.probe_limit <= 128:
        parser.error("--probe-limit must be between 1 and 128")
    sdk = sdk_root()
    sys.path.insert(0, str(hive_path(sdk)))
    try:
        reference = json.loads(args.against.read_text(encoding="utf-8")) if args.against else None
        result = measure(sdk, args.probe_limit)
        if args.against:
            compare(result, reference)
            result["matched"] = True
        print(json.dumps(result if args.details else summary(result), sort_keys=True))
    except (KeyError, OSError, RuntimeError, ValueError) as exc:
        parser.exit(1, f"check_probes: {exc}\n")
