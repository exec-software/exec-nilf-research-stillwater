# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Catch a one-pixel water edit in the second warm frame of a live animation."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import ROOT, host_bin

LANDSCAPE = "landscape.hvb"
FORWARD = "forward_stroke"


def _calls(scene, function, target):
    return [row[0] for row in scene.listing(function)["nodes"] if row[1:] == ["call", target]]


def _nested_scene(data, terrain, sdk, stdlib, *, arithmetic=False):
    """Route the animation through one shared helper in a private copy."""
    from hive import Call, Source, call, fn, unit

    @fn(name=FORWARD)
    def forward(out: "array<i32>", land: "array<i32>", at, x, y, width, color):
        if arithmetic:
            # Keep the raster identical while making the row depend on two
            # real operands. Width varies across visits but survives the edit.
            y = (y + width) - width
        return call("stroke", out, land, at, x, y, width, color)

    # Source needs a path for import resolution and group validation. Finish
    # the edit before starting the VM so all three revisions share the wrapper.
    with tempfile.TemporaryDirectory(prefix="nested stroke ") as folder:
        path = Path(folder) / LANDSCAPE
        path.write_bytes(unit(data, forward))
        tools = host_bin(sdk)
        scene = Source(path, assembler=tools / "nilassembler", compiler=tools / "nilcompiler",
                       includes=(stdlib, terrain))
        edits = {key: Call(FORWARD) for key in _calls(scene, "motion", "stroke")}
        return bytes(scene.edit("motion", edits))


def move_fleck(scene, *, all_visits=False, target_name="stroke"):
    """Shift one sunlit or open-water fleck on tick three."""
    limit, = scene.literal_ids("motion", 340)
    guard, = scene.users("motion", limit)
    index, bound = scene.node("motion", guard)["inputs"]
    if bound != limit or scene.node("motion", guard).get("operator") != ">=":
        raise ValueError("Expected the 340-fleck loop guard")
    calls = _calls(scene, "motion", target_name)
    if not calls:
        raise ValueError("Missing sunlit stroke")
    tick = scene.parameters("motion").index("tick") + 1
    y_slot = scene.parameters("stroke").index("y")
    # Both water paths read the same row. Two extra sunlit sparkle calls
    # use the rows above and below it. Skip those and the flock and sail.
    row = scene.node("motion", calls[0])["inputs"][y_slot]
    sunlit, open_water = [node for node in scene.users("motion", row) if node in calls]
    if scene.node("motion", open_water)["inputs"][y_slot] != row:
        raise ValueError("Expected both water paths to use the sample row")
    target, fleck = (open_water, 321) if all_visits else (sunlit, 2)

    def shift(y, run, i):
        return y + (run == 3).select((i == fleck).select(1, 0), 0)

    return scene.splice("motion", target, y_slot, shift, tick, index)


def _check_visits(before, edited, restored, row, details):
    visits = [frame["probe_count"] for frame in before["frames"]]
    for report in (edited, restored):
        if report["counts"] != visits or report["visits"] != sum(visits):
            raise RuntimeError("Moving or restoring one fleck changed the number of strokes")
    if not restored["matched"] or restored["difference_count"]:
        raise RuntimeError("The restored water strokes differ from the original")
    if edited["matched"] or edited["difference_count"] != 1 or edited["omitted_differences"]:
        raise RuntimeError("Expected exactly one changed water stroke")
    change, = edited["differences"]
    location = change["frame"], change["hit"], change["field"], change["locals"]
    if location != (2, 293, "values", [str(row)]):
        raise RuntimeError("Expected the row of stroke 293 in frame two to change")
    result = dict(target=before["target"], visits=visits, compared=edited["visits"],
                  generations=[trace["generation"] for trace in (before, edited, restored)],
                  difference_count=edited["difference_count"], restored=True,
                  change=dict(frame=change["frame"], hit=change["hit"], input=str(row), parameter="y"))
    if details:
        result["change"]["actual"] = change["actual"][str(row)]
    return result


def _row_path(scene, row, source):
    """Verify the calculated row from the helper's own operands and operators."""
    width = scene.parameters(FORWARD).index("width") + 1
    difference = scene.node(FORWARD, source)
    if difference.get("operator") != "-" or difference["inputs"][1] != width:
        raise RuntimeError("Expected the helper to subtract the stroke width")
    addition = scene.node(FORWARD, difference["inputs"][0])
    if addition.get("operator") != "+" or addition["inputs"] != (row, width):
        raise RuntimeError("Expected the helper to add the stroke width to the row")
    return [row, addition["id"], source]


def _verify_explanation(explanation, scene, candidate, row, target, target_name, *, arithmetic=False):
    """Check the VM's observed caller against the two in-memory sources."""
    # Identify the edited call independently of the SDK's visit evidence.
    delta = scene.diff(candidate)
    calls = [change for change in delta["changes"] if change["function"] == "motion"
             and change["before"] and change["before"].get("target") == target_name]
    if delta["truncated"] or len(calls) != 1:
        raise RuntimeError("Expected one edited call to stroke")
    call, = calls
    slot = row - 1  # Parameter IDs start at one and call slots start at zero.
    old, new = call["before"]["inputs"], call["after"]["inputs"]
    if old[:slot] != new[:slot] or old[slot + 1:] != new[slot + 1:]:
        raise RuntimeError("Expected only the row argument to change")
    before, after = old[slot], new[slot]
    producer = candidate.node("motion", after)
    if producer.get("operator") != "+" or producer["inputs"][0] != before:
        raise RuntimeError("Expected the edited call to add the offset to the original row")
    argument = dict(slot=slot, before=before, after=after, kind="rewired",
                    op=producer["op"], operator=producer["operator"])
    caller = dict(file=LANDSCAPE, function="motion", id=call["id"])
    origin = dict(id=row, op="param", path=[row, target], argument=argument)
    if target_name == FORWARD:
        forwarding, = _calls(scene, FORWARD, "stroke")
        source = scene.node(FORWARD, forwarding)["inputs"][slot]
        if not scene.same_except(candidate, "motion"):
            raise RuntimeError("Expected the same helper in both revisions")
        upstream = [dict(caller=caller, argument=argument)]
        if arithmetic:
            path = _row_path(scene, row, source)
            origin["operands"] = [dict(id=row, op="param", kind="value_changed", path=path, upstream=upstream)]
            origin["argument"] = dict(slot=slot, before=source, after=source,
                                      op="binary", operator="-", kind="same_source")
        else:
            if source != row:
                raise RuntimeError("Expected the helper to forward the row directly")
            origin["upstream"] = upstream
            origin["argument"] = dict(slot=slot, before=source, after=source, op="param", kind="same_source")
        caller = dict(file=LANDSCAPE, function=FORWARD, id=forwarding)
    if explanation != dict(status="traced", caller=caller, origins=[origin]):
        raise RuntimeError("The observed stroke caller or argument differs from the edit")


def check(*, details=False, all_visits=False, explain=False, nested=False, arithmetic=False):
    from profile_motion import SDK, STDLIB, main
    from hive import LiveBuffer, ProbeMismatch, capture_trace, compare_probes, link, module, unit

    terrain = ROOT / "code/terrain"
    files = {path.name: path.read_bytes() for path in terrain.iterdir()
             if path.suffix in (".hvb", ".ny", ".matrix") and path.name != "main.hvb"}
    files["meter.hvb"] = unit(module("meter"), link("nil.std.collections"), link("landscape"), main)
    nested = nested or arithmetic
    explain = explain or nested
    all_visits = all_visits or explain
    if all_visits:
        from hive import capture_visits, compare_visits
    options = dict(probe_stream=True) if all_visits else dict(probe_hits=8)
    if explain:
        from hive import LiveSession
        if not hasattr(LiveSession, "probe_caller"):
            raise RuntimeError("Caller tracing requires the pinned NIL SDK. Check NIL_SDK.")
        options["probe_caller"] = True
    target_name = FORWARD if nested else "stroke"
    if nested:
        if not hasattr(LiveSession, "caller_depth"):
            raise RuntimeError("Nested caller tracing requires the pinned NIL SDK. Check NIL_SDK.")
        if arithmetic:
            if not hasattr(LiveSession, "probe_arithmetic"):
                raise RuntimeError("Arithmetic tracing requires the pinned NIL SDK. Check NIL_SDK.")
            options["probe_arithmetic"] = True
        files[LANDSCAPE] = _nested_scene(files[LANDSCAPE], terrain, SDK, STDLIB, arithmetic=arithmetic)
        options["caller_depth"] = 2
    with LiveBuffer("meter.hvb", files, sdk=SDK, includes=[STDLIB], profile="counts",
                    stdout_limit=256, **options) as live:
        initial = live.wait(timeout=360)
        scene = live.source(LANDSCAPE)
        # The first stroke operation reads the write cursor and the y coordinate.
        node = scene.nodes("stroke")[0]
        row = scene.parameters("stroke").index("y") + 1
        if row not in node["inputs"]:
            raise ValueError("Expected stroke to read the row on entry")

        def capture(reference=None):
            if all_visits and reference is not None:
                report = compare_visits(live.vm, reference, max_differences=1, details=details, timeout=120)
            else:
                record = capture_visits if all_visits else capture_trace
                report = record(live.vm, source=LANDSCAPE, probe=("stroke", node["id"]),
                                frames=3, timeout=120)
            if live.vm.run != 4:
                raise RuntimeError("Expected one warmup and three animation ticks per revision")
            return report

        # Run one prepares the scene after each revision. Warm runs 2, 3
        # and 4 use the same animation ticks in all three recordings.
        before = capture()
        candidate = move_fleck(scene, all_visits=all_visits, target_name=target_name)
        live.push(LANDSCAPE, candidate, timeout=360)
        edited = capture(before)
        live.restore(initial["generation"], timeout=360)
        restored = capture(before)
        if live.vm.pid != initial["pid"]:
            raise RuntimeError("The VM changed while the animation was running")
        if all_visits:
            result = _check_visits(before, edited, restored, row, details)
            if explain:
                explanation = edited["differences"][0].get("explanation")
                _verify_explanation(explanation, scene, candidate, row, node["id"], target_name,
                                    arithmetic=arithmetic)
                result["change"]["explanation"] = explanation
            return result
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
    parser.add_argument("--all-visits", action="store_true",
                        help="move a late fleck and compare every visit to the stroke operation")
    parser.add_argument("--explain", action="store_true",
                        help="trace the changed row to its caller and verify the edit (implies --all-visits)")
    parser.add_argument("--nested", action="store_true",
                        help="trace the row through a temporary forwarding function (implies --explain)")
    parser.add_argument("--arithmetic", action="store_true",
                        help="trace the changed operand through a calculated row (implies --nested)")
    parser.add_argument("--details", action="store_true",
                        help="include the changed row with --all-visits, otherwise all three sampled traces")
    args = parser.parse_args()
    try:
        print(json.dumps(check(**vars(args)), sort_keys=True))
    except ImportError:
        parser.exit(1, "check_motion: Repeated probes require the pinned NIL SDK. Check NIL_SDK.\n")
    except (KeyError, OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"check_motion: {error}\n")
