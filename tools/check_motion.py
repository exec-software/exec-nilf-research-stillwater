# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Catch a one-pixel water edit in the second warm frame of a live animation."""

import argparse
from contextlib import nullcontext
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import ROOT, host_bin

LANDSCAPE = "landscape.hvb"
FORWARD = "forward_stroke"
COORDINATE = "stroke_coordinate"
AXIS = "stroke_axis"


def _calls(scene, function, target):
    return [row[0] for row in scene.listing(function)["nodes"] if row[1:] == ["call", target]]


def _nested_scene(data, terrain, sdk, stdlib, *, arithmetic=False, returns=False, chain=False):
    """Route strokes through temporary helpers in a private copy of the scene."""
    from hive import Call, Source, call, fn, unit

    helpers = []
    returns = returns or chain
    if chain:
        @fn(name=AXIS)
        def axis(width, value):
            return (value + width) - width

        helpers.append(axis)
    if returns:
        @fn(name=COORDINATE)
        def coordinate(value, width):
            if chain:
                # Move value to the second slot inside the completed call.
                return call(AXIS, width, value)
            return (value + width) - width

        helpers.append(coordinate)

    @fn(name=FORWARD)
    def forward(out: "array<i32>", land: "array<i32>", at, x, y, width, color):
        if returns:
            # Use both results. The row comes from the earlier call, even
            # though the column returns from the same function more recently.
            y = call(COORDINATE, y, width)
            x = call(COORDINATE, x, width)
        elif arithmetic:
            # Keep the raster identical while making the row depend on two
            # real operands. Width varies across visits but survives the edit.
            y = (y + width) - width
        return call("stroke", out, land, at, x, y, width, color)

    # Source needs a path for import resolution and group validation. Finish
    # the edit before starting the VM so all three revisions share the wrapper.
    with tempfile.TemporaryDirectory(prefix="nested stroke ") as folder:
        path = Path(folder) / LANDSCAPE
        path.write_bytes(unit(data, *helpers, forward))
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


def _row_path(scene, row, source, *, function=FORWARD):
    """Verify the calculated row from the helper's own operands and operators."""
    width = scene.parameters(function).index("width") + 1
    difference = scene.node(function, source)
    if difference.get("operator") != "-" or difference["inputs"][1] != width:
        raise RuntimeError("Expected the helper to subtract the stroke width")
    addition = scene.node(function, difference["inputs"][0])
    if addition.get("operator") != "+" or addition["inputs"] != (row, width):
        raise RuntimeError("Expected the helper to add the stroke width to the row")
    return [row, addition["id"], source]


def _coordinate_return(scene, function, source, upstream):
    """Read the actual argument order and the calculation in the innermost helper."""
    value = scene.parameters(function).index("value") + 1
    ret, = [node for node in scene.nodes(function) if node["name"] == "g_ret"]
    root, = ret["inputs"]
    path = _row_path(scene, value, root, function=function)
    site = dict(file=LANDSCAPE, function=function, id=ret["id"])
    argument = dict(slot=value - 1, before=source, after=source, op="param", kind="same_source")
    operand = dict(id=value, op="param", kind="value_changed", path=path, argument=argument, upstream=upstream)
    return dict(site=site, root=root, operands=[operand])


def _returned_row(scene, forwarding, row, source, upstream, *, chain=False):
    """Bind the earlier result to y and verify the later call supplies x."""
    column = scene.parameters(FORWARD).index("x") + 1
    width = scene.parameters(FORWARD).index("width") + 1
    first, second = _calls(scene, FORWARD, COORDINATE)
    if (source != first or scene.node(FORWARD, forwarding)["inputs"][column - 1] != second
            or scene.node(FORWARD, first)["inputs"] != (row, width)
            or scene.node(FORWARD, second)["inputs"] != (column, width)):
        raise RuntimeError("Expected separate coordinate calls for the row and column, in that order")
    if not chain:
        return _coordinate_return(scene, COORDINATE, row, upstream)

    # The completed coordinate helper calls the axis helper with reversed
    # parameters. The inner width is slot 0, even though the outer row is slot 0.
    value = scene.parameters(COORDINATE).index("value") + 1
    width = scene.parameters(COORDINATE).index("width") + 1
    axis, = _calls(scene, COORDINATE, AXIS)
    ret, = [node for node in scene.nodes(COORDINATE) if node["name"] == "g_ret"]
    if (ret["inputs"] != (axis,) or scene.node(COORDINATE, axis)["inputs"] != (width, value)
            or scene.parameters(AXIS) != ("width", "value")):
        raise RuntimeError("Expected the coordinate helper to return the axis call with reversed arguments")
    caller = dict(file=LANDSCAPE, function=FORWARD, id=first)
    argument = dict(slot=value - 1, before=row, after=row, op="param", kind="same_source")
    inner = _coordinate_return(scene, AXIS, value, [dict(caller=caller, argument=argument), *upstream])
    operand = dict(id=axis, op="call", kind="value_changed", path=[axis], returned=inner)
    site = dict(file=LANDSCAPE, function=COORDINATE, id=ret["id"])
    return dict(site=site, root=axis, operands=[operand])


def _verify_explanation(explanation, scene, candidate, row, target, target_name, *,
                        arithmetic=False, returns=False, chain=False):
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
        if returns or chain:
            origin["returned"] = _returned_row(scene, forwarding, row, source, upstream, chain=chain)
            origin["argument"] = dict(slot=slot, before=source, after=source, op="call", kind="same_source")
        elif arithmetic:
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


def check(*, details=False, all_visits=False, explain=False, nested=False, arithmetic=False, returns=False,
          chain=False, watch=False, provenance=None, incremental=False, with_background=False):
    if with_background and provenance is None:
        raise ValueError("--with-background requires --provenance")
    incremental = incremental or with_background

    from profile_motion import SDK, STDLIB, main
    from hive import LiveBuffer, ProbeMismatch, capture_trace, compare_probes, link, module, unit

    terrain = ROOT / "code/terrain"
    files = {path.name: path.read_bytes() for path in terrain.iterdir()
             if path.suffix in (".hvb", ".ny", ".matrix") and path.name != "main.hvb"}
    watch = watch or incremental or provenance is not None
    if watch:
        from motion_watch import meter, read_capture, verify_watch
        files["meter.hvb"] = meter(incremental=incremental)
        files["raster.ny"] = (ROOT / "mobile/src/raster.ny").read_bytes()
        captures = []
    else:
        files["meter.hvb"] = unit(module("meter"), link("nil.std.collections"), link("landscape"), main)
    returns = returns or chain
    arithmetic = arithmetic or returns
    nested = nested or arithmetic
    explain = explain or nested or watch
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
        if returns:
            if not hasattr(LiveSession, "probe_returns"):
                raise RuntimeError("Return tracing requires the pinned NIL SDK. Check NIL_SDK.")
            options["probe_returns"] = True
        if chain:
            if not hasattr(LiveSession, "return_depth"):
                raise RuntimeError("Tracing a chain of returns requires the pinned NIL SDK. Check NIL_SDK.")
            options["return_depth"] = 2
        files[LANDSCAPE] = _nested_scene(files[LANDSCAPE], terrain, SDK, STDLIB,
                                         arithmetic=arithmetic, returns=returns, chain=chain)
        options["caller_depth"] = 2
    scratch = tempfile.TemporaryDirectory(prefix="stillwater-watch-") if watch else nullcontext()
    with scratch as folder, LiveBuffer(
        "meter.hvb", files, sdk=SDK, includes=[STDLIB], profile="counts", stdout_limit=256,
        args=[str(Path(folder) / "tick.bin")] if watch else [], **options,
    ) as live:
        initial = live.wait(timeout=360)
        scene = live.source(LANDSCAPE)
        # The first stroke operation reads the write cursor and the y coordinate.
        node = scene.nodes("stroke")[0]
        row = scene.parameters("stroke").index("y") + 1
        if row not in node["inputs"]:
            raise ValueError("Expected stroke to read the row on entry")

        def capture(reference=None, *, retain=False):
            if all_visits and reference is not None:
                recording = {"retain": True} if retain else {}
                report = compare_visits(live.vm, reference, max_differences=1,
                                        details=details or watch, timeout=120, **recording)
            else:
                record = capture_visits if all_visits else capture_trace
                report = record(live.vm, source=LANDSCAPE, probe=("stroke", node["id"]),
                                frames=3, timeout=120)
            if live.vm.run != 4:
                raise RuntimeError("Expected one warmup and three animation ticks per revision")
            if watch:
                captures.append(read_capture(Path(folder) / "tick.bin", incremental=incremental))
            return report

        # Run one prepares the scene after each revision. Warm runs 2, 3
        # and 4 use the same animation ticks in all three recordings.
        before = capture()
        candidate = move_fleck(scene, all_visits=all_visits, target_name=target_name)
        live.push(LANDSCAPE, candidate, timeout=360)
        if provenance is not None and bytes(live.source(LANDSCAPE)) != bytes(candidate):
            raise RuntimeError("The active landscape differs from the edited snapshot")
        edited = capture(before, retain=provenance is not None)
        live.restore(initial["generation"], timeout=360)
        restored = capture(before)
        if live.vm.pid != initial["pid"]:
            raise RuntimeError("The VM changed while the animation was running")
        if all_visits:
            result = _check_visits(before, edited, restored, row, details)
            if explain:
                explanation = edited["differences"][0].get("explanation")
                _verify_explanation(explanation, scene, candidate, row, node["id"], target_name,
                                    arithmetic=arithmetic, returns=returns, chain=chain)
                result["change"]["explanation"] = explanation
            if watch:
                cursor = scene.parameters("stroke").index("at") + 1
                result["watch"] = verify_watch(Path(folder), captures, before,
                                               edited["differences"][0], cursor, row, incremental=incremental)
                if provenance is not None:
                    from motion_watch import save_provenance
                    result["provenance"] = save_provenance(
                        Path(folder), provenance, result["watch"], result["change"]["frame"], cursor, row,
                        (before, bytes(scene)), (edited["reference"], bytes(candidate)),
                        background=captures[0][2] if with_background else None)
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
    parser.add_argument("--watch", action="store_true",
                        help="connect the changed visit to its stroke data and displayed pixels (implies --explain)")
    parser.add_argument("--incremental", action="store_true",
                        help="redraw only changed stroke footprints and check the full frame (implies --watch)")
    parser.add_argument("--provenance", type=Path, metavar="OUTPUT.hva",
                        help="save private snapshots and writer evidence for offline tracing (implies --watch)")
    parser.add_argument("--with-background", action="store_true",
                        help="embed the shared unpainted BGR24 image (requires --provenance, implies --incremental)")
    parser.add_argument("--nested", action="store_true",
                        help="trace the row through a temporary forwarding function (implies --explain)")
    parser.add_argument("--arithmetic", action="store_true",
                        help="trace the changed operand through a calculated row (implies --nested)")
    parser.add_argument("--returns", action="store_true",
                        help="follow the row through a completed coordinate call (implies --arithmetic)")
    parser.add_argument("--chain", action="store_true",
                        help="follow the row through two completed helpers with swapped slots (implies --returns)")
    parser.add_argument("--details", action="store_true",
                        help="include the changed row with --all-visits, otherwise all three sampled traces")
    args = parser.parse_args()
    try:
        print(json.dumps(check(**vars(args)), sort_keys=True))
    except ImportError:
        parser.exit(1, "check_motion: Repeated probes require the pinned NIL SDK. Check NIL_SDK.\n")
    except (KeyError, OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"check_motion: {error}\n")
