# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Replay the Stillwater walker at every executed graph site across a live trail edit."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import hive_path, sdk_root
from walk import ENTRIES, open_walk, readings, shift

# Keep reports written before the SDK checker readable by both versions.
FIELDS = ("generation", "stdout", "instructions", "graph_digests", "sites", "matching_probes")


def capture(live, mark, generation):
    from hive import capture_probes

    # All inputs are visible in these straight-line terrain graphs.
    row = capture_probes(live.vm, mark, require_all=True, timeout=30)
    expected = "10\n8\n16\n" if generation == 1 else "10\n8\n0\n"
    if (row["generation"] != generation or row["exit_code"] != 0 or row.get("stdout") != expected or
            live.vm.inspect_state("u", timeout=30)["u"]["value"] != mark["u"] + 8):
        raise RuntimeError(f"Unexpected terrain replay in generation {generation}")
    return {key: row[key] for key in FIELDS}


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
    """Compare corresponding trail versions, including their original generation numbers."""
    from hive import compare_probes

    def sdk_row(row):
        if (not isinstance(row, dict) or not all(key in row for key in FIELDS) or
                not isinstance(row["matching_probes"], dict)):
            raise ValueError("Use --details when saving a reference")
        return dict(schema="nil.probes.v1", exit_code=0, **{key: row[key] for key in FIELDS})

    if (not isinstance(reference, dict) or reference.get("entry") != report["entry"] or
            type(reference.get("coordinate")) is not int or reference["coordinate"] != report["coordinate"] or
            not isinstance(reference.get("generations"), list) or len(reference["generations"]) != 2):
        raise ValueError("Expected a two-generation reference from --details")
    for current, saved in zip(report["generations"], reference["generations"], strict=True):
        expected = sdk_row(saved)
        if type(expected["generation"]) is not int or expected["generation"] != current["generation"]:
            raise ValueError(f"Generation {current['generation']} differs from the saved trail version")
        compare_probes(sdk_row(current), expected)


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
    except ImportError:
        parser.exit(1, "check_probes: Probe regression requires the pinned NIL SDK. Check NIL_SDK.\n")
    except (KeyError, OSError, RuntimeError, ValueError) as exc:
        parser.exit(1, f"check_probes: {exc}\n")
