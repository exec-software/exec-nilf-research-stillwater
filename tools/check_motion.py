# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Catch a one-pixel edit on the third water stroke of the second warm frame."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import ROOT

LANDSCAPE = "landscape.hvb"


def move_fleck(scene):
    """Shift only fleck index two on tick three in the sunlit water loop."""
    limit, = scene.literal_ids("motion", 340)
    guard, = scene.users("motion", limit)
    index, bound = scene.node("motion", guard)["inputs"]
    if bound != limit or scene.node("motion", guard).get("operator") != ">=":
        raise ValueError("Expected the 340-fleck loop guard")
    calls = [row[0] for row in scene.listing("motion")["nodes"] if row[1:] == ["call", "stroke"]]
    if not calls:
        raise ValueError("Missing sunlit stroke")
    tick = scene.parameters("motion").index("tick") + 1
    y_slot = scene.parameters("stroke").index("y")

    def shift(y, run, i):
        return y + (run == 3).select((i == 2).select(1, 0), 0)

    return scene.splice("motion", calls[0], y_slot, shift, tick, index)


def check(*, details=False):
    from profile_motion import SDK, STDLIB, main
    from hive import LiveBuffer, ProbeMismatch, capture_trace, compare_probes, link, module, unit

    terrain = ROOT / "code/terrain"
    files = {path.name: path.read_bytes() for path in terrain.iterdir()
             if path.suffix in (".hvb", ".ny", ".matrix") and path.name != "main.hvb"}
    files["meter.hvb"] = unit(module("meter"), link("nil.std.collections"), link("landscape"), main)
    with LiveBuffer("meter.hvb", files, sdk=SDK, includes=[STDLIB], profile="counts",
                    stdout_limit=256, probe_hits=8) as live:
        initial = live.wait(timeout=360)
        scene = live.source(LANDSCAPE)
        # The first stroke operation reads the write cursor and the y coordinate.
        node = scene.nodes("stroke")[0]
        row = scene.parameters("stroke").index("y") + 1
        if row not in node["inputs"]:
            raise ValueError("Expected stroke to read the row on entry")

        def capture():
            return capture_trace(live.vm, source=LANDSCAPE, probe=("stroke", node["id"]),
                                 frames=3, timeout=120)

        # Run one prepares the scene after each revision. Warm runs 2, 3
        # and 4 use the same animation ticks in all three recordings.
        before = capture()
        live.push(LANDSCAPE, move_fleck(scene), timeout=360)
        edited = capture()
        live.restore(initial["generation"], timeout=360)
        restored = capture()
        if live.vm.pid != initial["pid"]:
            raise RuntimeError("The VM changed while the animation was running")
        compare_probes(restored, before)
        try:
            compare_probes(edited, before)
        except ProbeMismatch as error:
            if (error.frame, error.hit, error.local) != (2, 3, str(row)):
                raise
            change = dict(frame=error.frame, hit=error.hit, input=error.local, parameter="y")
        else:
            raise RuntimeError("The checker missed the edited water stroke")

    visits = [frame["probe_count"] for frame in before["frames"]]
    if visits != [frame["probe_count"] for frame in edited["frames"]]:
        raise RuntimeError("Moving one fleck changed the number of strokes")
    result = dict(target=before["target"], visits=visits, hit_limit=before["hit_limit"],
                  generations=[trace["generation"] for trace in (before, edited, restored)],
                  change=change, restored=True)
    if details:
        result.update(before=before, edited=edited, restored_trace=restored)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true", help="include all three traces with debugger values")
    args = parser.parse_args()
    try:
        print(json.dumps(check(details=args.details), sort_keys=True))
    except ImportError:
        parser.exit(1, "check_motion: Repeated probes require the pinned NIL SDK. Check NIL_SDK.\n")
    except (KeyError, OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"check_motion: {error}\n")
