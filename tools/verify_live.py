# Copyright (C) MMVIII - MMXXVI Execute Software.  All rights reserved.
"""Verify Stillwater's language boundaries and live frame changes in a private copy."""

import argparse
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from frame_io import compare_frames
from nil_paths import ROOT, hive_path, host_bin, sdk_root
from verify_render import FRAMES, read_frame

SDK = sdk_root()
BIN = host_bin(SDK)
STDLIB = SDK / "nilstd" if BIN == SDK else SDK / "nilstd/src"
sys.path.insert(0, str(hive_path(SDK)))
from hive import LiveError, LiveSession, Source

# Each edge is an actual function call in the linked program. The last two
# check that the inline graphs live in their respective host modules.
EDGES = [
    ("stillwater__elevation", "relief__ridges"),
    ("stillwater__elevation", "erosion__path_distance"),
    ("relief__ridges", "erosion__roughness"),
    ("erosion__roughness", "waves__wave"),
    ("erosion__path_distance", "contours__distance"),
    ("relief__island", "contours__distance"),
    ("waves__wave", "waves__phase"),
    ("erosion__path_distance", "erosion__centerline"),
]


def verify_calls(artifact):
    body = artifact.read_text(encoding="utf-8")
    functions = dict(
        re.findall(r"^function (\w+)\b[^\n]*\n(.*?)^end function", body, re.MULTILINE | re.DOTALL)
    )
    for caller, callee in EDGES:
        if not re.search(rf"^\s*CALL\s+{callee}\s+\d+\b", functions.get(caller, ""), re.MULTILINE):
            raise AssertionError(f"Missing call from {caller} to {callee}")
    for op in ("LOAD_GLOBAL", "STORE_GLOBAL"):
        if not re.search(
            rf"^\s*{op}\s+stillwater::frames\s+i32\b", functions.get("main", ""), re.MULTILINE
        ):
            raise AssertionError(f"The frame counter is missing {op} in main")
    print(
        "Verified all six language directions, both inline calls and the named frame counter.",
        flush=True,
    )


def text_edit(path, old, new):
    data = path.read_bytes()
    if data.count(old) != 1:
        raise AssertionError(f"Expected one occurrence of {old!r} in {path.name}")
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(data.replace(old, new))
    temporary.replace(path)


def graph_source(path):
    return Source(path, compiler=BIN / "nilcompiler", assembler=BIN / "nilassembler",
                  includes=(path.parent, STDLIB))


def graph_edit(path, function, old, new):
    return graph_source(path).edit_literal(function, old, new)


def verify_live(root, native, timeout, djinn=False, rerun=False, state=False, production=False,
                fills=False, writer=False):
    scene = root / "code/terrain"
    shutil.copytree(ROOT / "code/terrain", scene)
    entry = scene / "main.hvb"
    frame, log = root / "frame.tga", root / "session.log"
    compiler = [BIN / "nilcompiler", "--quiet", "-I", STDLIB, "-I", scene, entry]
    linked = root / "scene.nil"
    subprocess.run([*compiler, "--no-bundle", "-o", linked], cwd=root, check=True, timeout=90)
    verify_calls(linked)

    if djinn:
        # Exercise the application's own driver with a private project. Copy
        # the manifests, never a developer's existing audit or working state.
        for name in ("nil.project.nildata", "djinn.nilf-research-stillwater.nildata"):
            shutil.copy2(ROOT / name, root / name)
        for name in ("audits", "logs"):
            (root / ".execute/djinn-runtime" / name).mkdir(parents=True)
        route = {"project": root, "djinn": ROOT / ".execute/djinn.an"}
    else:
        route = {"entry": entry, "cwd": root, "includes": (STDLIB, scene)}
    seen = []
    frame_log = []
    previous = None

    def native_frame(inputs):
        app, reference = root / "native", root / "native.tga"
        subprocess.run([*compiler, "--native", "-o", app], cwd=root, check=True, timeout=90)
        subprocess.run(
            [app, reference, *map(str, inputs)],
            cwd=root,
            check=True,
            timeout=90,
            stdout=subprocess.DEVNULL,
        )
        return read_frame(reference, inputs[2])

    def verify_frame(
        generation, label, candidate=None, *, run=1, inputs=(37, 0, 1), args=None,
        retained=False, reference=None,
    ):
        nonlocal previous
        if args is not None:
            event = session.rerun(args=args, timeout=timeout)
        elif candidate is not None:
            event = session.apply(candidate, timeout=timeout)
        else:
            event = session.wait(timeout=timeout)
        probe = session.probe
        sample = [6, "int", 180 if generation >= (2 if rerun else 6) else 164]
        if (
            event["event"] != "waiting"
            or event["generation"] != generation
            or event.get("run", 1) != run
            or "exitCode" in event
            or not session.pid
            or event["pid"] != session.pid
            or not probe
            or probe["pid"] != session.pid
            or probe["generation"] != generation
            or probe.get("run", 1) != run
            or probe["function"] != "centerline"
            or probe["root"] != 6
            or probe["nodes"][0] != sample
        ):
            raise AssertionError(f"Unexpected frame or probe: {event} {probe}")
        seed, camera, scale = inputs
        data = read_frame(frame, scale)
        digest = hashlib.sha256(data).hexdigest()
        if (fills or writer) and previous is not None:
            if data != previous:
                raise AssertionError(f"Swapping the graph changed the image for {label}")
        elif digest in seen and not (retained and digest == seen[-1]):
            raise AssertionError(f"Repeated frame for {label}")
        if generation == 1 and scale == 1 and digest != FRAMES[seed, camera]:
            raise AssertionError(f"Live frame differs from the reference for {inputs}")
        if native:
            if reference is None:
                reference = native_frame(inputs)
            if retained:
                if reference == data:
                    raise AssertionError("The changed initializer did not affect a fresh native render")
            elif reference != data:
                raise AssertionError(f"Frame {generation}.{run} differs from a fresh native build")
        detail = ""
        if previous is not None:
            delta = compare_frames(previous, data)
            detail = f"{delta.changed} changed pixels, bounds {delta.bounds}, "
        previous = data
        seen.append(digest)
        frame_log.append((str(len(seen)), str(generation), str(run)))
        print(
            f"Frame {len(seen)}, generation {generation}, run {run}, VM {session.pid}, "
            f"{label}, {event['elapsed_ms']} ms, {detail}SHA-256 {digest}",
            flush=True,
        )
        return reference

    def swap_graph(name, label, replacement):
        original = graph_source(entry)
        for generation, description, declaration in (
            (2, label, replacement),
            (3, f"restored {name}", original.graph_declaration(name)),
        ):
            candidate = graph_source(entry).replace_graph(name, declaration)
            if not original.same_except(candidate, name):
                raise AssertionError("The edit changed another declaration")
            # The two renderers must agree. Require an actual new file so a
            # missed write cannot be mistaken for byte-identical output.
            frame.unlink()
            verify_frame(generation, description, candidate)
        if entry.read_bytes() != bytes(original):
            raise AssertionError(f"Restoring {name} did not restore the original source")

    def change_inputs():
        # Wait for each complete image before requesting the next run. A new
        # probe must accompany every run, including unchanged code generations.
        for run, inputs in enumerate(((38, 0, 1), (37, -42, 1)), 2):
            verify_frame(
                1,
                f"inputs {inputs}",
                run=run,
                inputs=inputs,
                args=["--live", str(frame), *map(str, inputs)],
            )

        # A source edit resets the run number, retaining the latest camera.
        verify_frame(
            2,
            "Matrix inline path after rerun",
            graph_edit(scene / "trail.hvb", "centerline", 164, 180),
            inputs=(37, -42, 1),
        )

        # Numeric options may change. The original destination is fixed for
        # this session, even if replacement argv names another output file.
        other = root / "ignored.tga"
        verify_frame(
            2, "pixel doubling", run=2, inputs=(37, 0, 2), args=["--live", str(other), "37", "0", "2"]
        )
        if other.exists():
            raise AssertionError("An input-only redraw changed the session output path")
        verify_frame(2, "omitted options restore defaults", run=3, args=["--live", str(frame)])

    def change_state():
        counter, ridge = "stillwater::frames", "relief::ridge_offset"

        def inspect(frames, height=None):
            values = {counter: frames}
            if height is not None:
                values[ridge] = height
            slots = session.inspect_state(*values, timeout=timeout)
            expected = {
                name: {"type": "i32", "mutable": True, "value": value}
                for name, value in values.items()
            }
            if slots != expected:
                raise AssertionError(f"Expected {expected}, found {slots}")
            print(f"Live globals {values}", flush=True)

        inspect(1)
        ny = scene / "relief.ny"
        # Publish the declaration and its first use as one complete revision.
        original = ny.read_bytes()
        offset = original.replace(
            b"import erosion\n", b"import erosion\n\nlet mut ridge_offset: i32 = 3\n"
        )
        offset = offset.replace(
            b"+ erosion::roughness(u, depth, seed)",
            b"+ erosion::roughness(u, depth, seed) + (ridge_offset as i32)",
        )
        text_edit(ny, original, offset)
        verify_frame(2, "add Ny ridge offset")
        inspect(2, 3)
        migration = (session.state or {}).copy()
        if (
            migration.get("added") != [{"name": "relief::ridge_offset", "type": "i32"}]
            or migration.get("preserved", 0) < 1
        ):
            raise AssertionError(f"Unexpected state migration: {migration}")

        print(
            f"Preserved {migration['preserved']} slots and added relief::ridge_offset (i32).", flush=True
        )
        inputs = (38, 0, 1)
        verify_frame(
            2,
            "rerun with new seed",
            run=2,
            inputs=inputs,
            args=["--live", str(frame), *map(str, inputs)],
        )
        inspect(3, 3)
        text_edit(ny, b"ridge_offset: i32 = 3", b"ridge_offset: i32 = 9")
        verify_frame(3, "retain running offset 3 despite initializer 9", inputs=inputs, retained=True)
        inspect(4, 3)
        if seen[-1] != seen[-2]:
            raise AssertionError("A replacement initializer changed the running scene")
        if (
            not session.state
            or session.state.get("added") != []
            or session.state.get("preserved") != migration["preserved"] + 1
        ):
            raise AssertionError(f"Added slot did not survive the next edit: {session.state}")

        # The cast in ridges keeps both declarations well-typed. The VM must
        # reject changing storage even though the alternate source compiles.
        accepted = ny.read_bytes()
        accepted_state = session.state.copy()
        incompatible = accepted.replace(b"ridge_offset: i32", b"ridge_offset: i64")
        text_edit(ny, accepted, incompatible)
        rejected = session.wait("rejected", timeout=timeout)
        if (
            rejected.get("reason") != "global_type_changed"
            or rejected.get("slot") != "relief::ridge_offset"
            or rejected.get("generation") != 3
            or rejected.get("run") != 1
            or rejected.get("pid") != session.pid
            or (session.generation, session.run) != (3, 1)
            or session.state != accepted_state
            or hashlib.sha256(read_frame(frame, 1)).hexdigest() != seen[-1]
        ):
            raise AssertionError(f"Type rejection did not protect running state: {rejected}")
        print("Rejected i32 to i64 without advancing the VM or replacing the frame.", flush=True)

        # Keep the new default of 9. Render the repaired revision once with
        # that default in native code and once with the VM's retained value 3.
        repaired = accepted.replace(b"59, 45, 19, 12", b"59, 45, 26, 12")
        text_edit(ny, incompatible, repaired)
        reference = verify_frame(4, "repair type and raise summit", inputs=inputs, retained=True)
        inspect(5, 3)
        if seen[-1] == seen[-2]:
            raise AssertionError("Raising the summit did not change the scene")

        # A bad second write must leave the counter, image and run untouched.
        try:
            session.rerun(updates={counter: 90, ridge: 1 << 31}, timeout=timeout)
        except LiveError as error:
            detail = error.event
            if (
                detail.get("event") != "rerun_rejected"
                or detail.get("reason") != "global_out_of_range"
                or detail.get("slot") != ridge
                or (session.generation, session.run) != (4, 1)
                or hashlib.sha256(read_frame(frame, 1)).hexdigest() != seen[-1]
            ):
                raise AssertionError(f"Unexpected update rejection: {detail}") from error
        else:
            raise AssertionError("Accepted an out-of-range ridge offset")
        inspect(5, 3)
        print("Rejected both writes, leaving frame 5 intact.", flush=True)

        # Compare against the same native bytes as above, without a second
        # compile, a source edit or a VM restart.
        session.request_rerun(updates={ridge: 9})
        ack = session.wait("rerun", timeout=timeout)
        if (
            ack.get("compile_ms") != 0
            or ack.get("updated") != [ridge]
            or (ack["generation"], ack["run"]) != (4, 2)
        ):
            raise AssertionError(f"Unexpected tuning acknowledgement: {ack}")
        verify_frame(4, "set live offset to 9", run=2, inputs=inputs, reference=reference)
        inspect(6, 9)
        if ny.read_bytes() != repaired:
            raise AssertionError("Changing a live value modified the Ny source")

    with (
        log.open("w") as output,
        LiveSession(
            **route,
            sdk=SDK,
            production=production,
            source=scene / "trail.hvb",
            probe=("centerline", 6),
            args=["--live", frame, "37", "0", "1"],
            stdout=output,
            stderr=subprocess.STDOUT,
        ) as session,
    ):
        verify_frame(1, "original")
        if writer:
            from sculpt import scalar_writer
            swap_graph("save", "per-pixel writer", scalar_writer())
        elif fills:
            portable = graph_source(scene / "landscape.hvb").graph_declaration("box")
            swap_graph("box", "portable row loop", portable)
        elif state:
            change_state()
        elif rerun:
            change_inputs()
        else:
            ny = scene / "relief.ny"
            text_edit(ny, b"59, 45, 19, 12", b"59, 45, 26, 12")
            verify_frame(2, "Ny summit")
            matrix = scene / "erosion.matrix"
            text_edit(matrix, b"(fine over 7) minus 3", b"(fine over 7) minus missingValue")
            rejected = session.wait("rejected", timeout=timeout)
            if (
                not any(
                    issue.get("path") == str(matrix) and issue.get("severity") == "error"
                    for issue in rejected.get("diagnostics", [])
                )
                or rejected.get("generation") != 2
                or rejected.get("pid") != session.pid
                or hashlib.sha256(read_frame(frame, 1)).hexdigest() != seen[-1]
            ):
                raise AssertionError(f"Rejection replaced the running scene: {rejected}")
            print("Rejected invalid Matrix, preserved frame 2.", flush=True)
            text_edit(matrix, b"(fine over 7) minus missingValue", b"(fine over 7) minus 5")
            verify_frame(3, "Matrix erosion")
            verify_frame(
                4, "imported Hivemind scatter", graph_edit(scene / "contours.hvb", "scatter", 113, 127)
            )
            verify_frame(5, "inline Hivemind phase", graph_edit(scene / "fold.hvb", "phase", 4096, 4097))
            verify_frame(
                6, "Matrix inline Hivemind path", graph_edit(scene / "trail.hvb", "centerline", 164, 180)
            )
            verify_frame(7, "Hivemind sail", graph_edit(entry, "sail", 0xE86444, 0x008FB5))
    transcript = log.read_text(errors="replace")
    counters = re.findall(r"Stillwater frame (\d+) generation (\d+) run (\d+)", transcript)
    if counters != frame_log or session.status != 0:
        raise AssertionError(f"Frame state or shutdown was lost.\n{transcript[-3000:]}")
    if writer:
        print("Both writers produced identical frames and restored the original source.")
    elif fills:
        print("Both rectangle graphs produced identical frames and restored the original source.")
    elif state:
        print("Verified six frames, four generations and atomic tuning of the Ny ridge offset.")
    elif rerun:
        print("Verified two generations with three runs each, including probe re-arming and new inputs.")
    else:
        print("Verified centerline node 6 in all seven generations, from 164 to 180.")
    print("Live updates preserved the VM and frame counter through a clean shutdown.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--production", action="store_true",
                        help="build each valid edit once, omitting test bodies from type checking")
    parser.add_argument(
        "--native", action="store_true", help="compare every live frame to a fresh native build"
    )
    parser.add_argument("--djinn", action="store_true", help="use the project's Djinn live command")
    scenario = parser.add_mutually_exclusive_group()
    scenario.add_argument(
        "--state", action="store_true", help="inspect, migrate and atomically update live globals"
    )
    scenario.add_argument(
        "--rerun", action="store_true", help="check input-only runs and a code edit in two generations"
    )
    scenario.add_argument(
        "--fills", action="store_true", help="swap in the portable loop and restore the desktop rectangle live"
    )
    scenario.add_argument(
        "--writer", action="store_true", help="swap in the per-pixel writer and restore the packer live"
    )
    parser.add_argument("--calls", type=Path, help="only verify calls in a text NIL artifact")
    parser.add_argument("--timeout", type=float, default=180, help="maximum seconds per live frame")
    args = parser.parse_args()
    if args.calls:
        verify_calls(args.calls)
        return
    if not (args.state or args.fills or args.writer) and not hasattr(Source, "edit_literal"):
        parser.error("The live check needs Source.edit_literal. Rebuild the README's pinned Djinn package.")
    with tempfile.TemporaryDirectory(prefix="stillwater live ") as directory:
        verify_live(Path(directory), args.native, args.timeout, args.djinn, args.rerun,
                    args.state, production=args.production, fills=args.fills, writer=args.writer)


if __name__ == "__main__":
    main()
