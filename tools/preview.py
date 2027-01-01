# Copyright (C) MMVIII - MMXXVI Execute Software.  All rights reserved.
"""Run Stillwater in one Djinn session. Refresh the preview only on completed frames."""

import argparse
import hashlib
import json
from pathlib import Path
import signal
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from frame_io import HEIGHT, WIDTH, compare_frames, read_frame
from nil_paths import ROOT, hive_path, sdk_root
from playback import next_seed, scene_args


def launch(project, frame, seed, camera, scale, *, djinn=None, production=False):
    # Keep argument validation and the stream reader usable without a built SDK.
    sdk = sdk_root()
    sys.path.insert(0, str(hive_path(sdk)))
    from hive import LiveSession

    return LiveSession(
        project=project,
        sdk=sdk,
        djinn=djinn,
        production=production,
        source="code/terrain/trail.hvb",
        probe=("centerline", 6),
        args=scene_args(frame, seed, camera, scale),
        # Keep stdout exclusively for the headless client's JSON stream.
        stdout=sys.stderr,
    )


class FrameGraphs:
    """Keep one previous graph in memory and publish each completed raster once."""

    def __init__(self, directory, pixel=None):
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700)
        self.pixel = pixel
        self.previous = None

    def capture(self, data, scale, generation, run):
        # launch() has selected the SDK. Plain previews work with older SDKs.
        try:
            from hive.data import DataGraph
        except ImportError as exc:
            raise RuntimeError("--data-graphs requires a NIL SDK with hive.data") from exc
        if any(type(n) is not int or n < 1 for n in (generation, run)):
            raise ValueError("Expected positive generation and run numbers")
        graph = DataGraph.bgr24(WIDTH * scale, HEIGHT * scale, data[18:])
        result = graph.summary()
        if self.previous is not None:
            result["previous_sha256"] = self.previous.sha256
            result["diff"] = self.previous.diff(graph, limit=16)
        if self.pixel is not None:
            result["pixel"] = graph.pixel(*self.pixel)
        result["path"] = str(graph.save(self.directory / f"g{generation}-r{run}.hvd"))
        self.previous = graph
        return result


def observations(session, frame, scale, timeout=0, *, display=None, reference=None, graphs=None):
    """Deliver a frame only once the renderer has reached its next boundary."""
    event = session.read(timeout)
    if event is None:
        return
    yield event
    if event["event"] != "waiting":
        return
    if "exitCode" in event:
        yield {"event": "error", "status": event["exitCode"] or 1,
               "message": f"Renderer returned before a frame (exit {event['exitCode']})"}
        return
    data = read_frame(frame, scale)
    if display is not None:
        display.frame(frame, data=data)
        return
    result = {"event": "frame", "generation": session.generation, "run": event.get("run", 1),
              "pid": session.pid,
              "path": str(frame), "sha256": hashlib.sha256(data).hexdigest(),
              "bytes": len(data), "elapsed_ms": event.get("elapsed_ms")}
    if reference is not None:
        delta = compare_frames(reference, data)
        result["comparison"] = {"reference_sha256": hashlib.sha256(reference).hexdigest(),
                                "changed_pixels": delta.changed, "total_pixels": WIDTH * HEIGHT,
                                "bounds": delta.bounds}
    if graphs is not None:
        result["data_graph"] = graphs.capture(data, scale, result["generation"], result["run"])
    yield result


def headless(session, frame, scale, limit, reference=None, *, play=None, graphs=None):
    seen = 0
    while not session.done:
        for event in observations(session, frame, scale, 0.25, reference=reference, graphs=graphs):
            kind = event["event"]
            if play and kind == "frame":
                event["seed"], event["camera"] = play
            print(json.dumps(event, separators=(",", ":")), flush=True)
            if kind == "frame":
                seen += 1
                if limit and seen == limit:
                    session.stop()
                elif play:
                    seed, camera = play
                    play = (next_seed(seed), camera)
                    session.request_rerun(args=scene_args(frame, *play, scale))
            elif kind == "error":
                return event.get("status", 1)
            elif play and kind in ("applied", "rejected", "rerun_rejected"):
                # A bounded walk describes one program. A competing save could
                # otherwise label its first frame with an unacknowledged seed.
                raise ValueError("Seed playback interrupted by a source edit or rejected rerun")
    if play and seen != limit:
        raise ValueError(f"Seed playback ended after {seen} of {limit} frames")
    return session.status or 0


def desktop(root, session, frame, scale, view):
    result = 0

    def close(*_):
        view.pause()
        root.quit()

    def poll():
        nonlocal result
        try:
            for event in observations(session, frame, scale, display=view):
                kind = event["event"]
                view.event(event)
                if kind == "error":
                    result = event.get("status", 1)
                    session.stop()
                    return
                if kind == "stopped":
                    result = event["status"]
                    return
        except (RuntimeError, OSError, ValueError) as exc:
            result = 1
            view.event({"event": "error", "message": str(exc)})
            session.stop()
            return
        root.after(35, poll)

    # Reuse the running session. Its events arrive in the same poll loop as
    # source edits, so a button callback never waits for the next frame.
    view.set_renderer(lambda seed, camera: session.request_rerun(
        args=scene_args(frame, seed, camera, scale)))
    root.protocol("WM_DELETE_WINDOW", close)
    root.bind("<Escape>", close)
    root.after(0, poll)
    root.mainloop()
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--production", action="store_true",
                        help="build each valid edit once, omitting test bodies from type checking")
    parser.add_argument("--seed", type=int, default=37)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--scale", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--headless", action="store_true", help="emit JSON lines without Tk")
    parser.add_argument("--play", action="store_true",
                        help="advance seeds in one VM, starting at --seed (headless requires --frames)")
    parser.add_argument("--frames", type=int, help="stop after N completed frames in headless mode")
    parser.add_argument("--compare", type=Path, metavar="FRAME.tga",
                        help="pin a Stillwater frame before starting the VM")
    parser.add_argument("--data-graphs", type=Path, metavar="NEW_DIR",
                        help="save each headless frame as a Hivemind data graph in a new directory")
    parser.add_argument("--pixel", type=int, nargs=2, metavar=("X", "Y"),
                        help="trace a zero-based output pixel in each saved data graph")
    args = parser.parse_args(argv)
    if not (0 <= args.seed <= 9999 and -128 <= args.camera <= 128):
        parser.error("seed must be 0..9999 and camera must be -128..128")
    if args.frames is not None and (not args.headless or args.frames < 1):
        parser.error("--frames requires --headless and a positive count")
    if args.play and args.headless and args.frames is None:
        parser.error("--headless --play requires --frames")
    if args.data_graphs is not None and not args.headless:
        parser.error("--data-graphs requires --headless")
    if args.pixel is not None:
        if args.data_graphs is None:
            parser.error("--pixel requires --data-graphs")
        x, y = args.pixel
        if not (0 <= x < WIDTH * args.scale and 0 <= y < HEIGHT * args.scale):
            parser.error("--pixel must be inside the scaled output frame")
    frame = ROOT / "artifacts/live.tga"
    try:
        reference = read_frame(args.compare) if args.compare is not None else None
        graphs = FrameGraphs(args.data_graphs, args.pixel) if args.data_graphs is not None else None
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    root = None
    if not args.headless:
        try:
            import tkinter as tk
            from preview_ui import Preview
        except ImportError as exc:
            parser.error(f"Tk unavailable. Use --headless. {exc}")
        try:
            root = tk.Tk()
            view = Preview(root, seed=args.seed, camera=args.camera, play=args.play)
            if reference is not None:
                view.pin(reference, args.compare.name)
        except tk.TclError as exc:
            parser.error(f"Cannot open display. Use --headless. {exc}")
    try:
        signal.signal(signal.SIGTERM, signal.default_int_handler)
        with launch(ROOT, frame, args.seed, args.camera, args.scale, production=args.production) as session:
            if args.headless:
                play = (args.seed, args.camera) if args.play else None
                return headless(session, frame, args.scale, args.frames, reference, play=play, graphs=graphs)
            return desktop(root, session, frame, args.scale, view)
    except KeyboardInterrupt:
        return 0
    except (RuntimeError, OSError, ValueError) as exc:
        print(json.dumps({"event": "error", "message": str(exc)}), file=sys.stderr)
        return 1
    finally:
        if root is not None:
            root.destroy()


if __name__ == "__main__":
    sys.exit(main())
