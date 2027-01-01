# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Compare native HVD1 queries with Stillwater's pinned pixel session."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from frame_io import HEIGHT, WIDTH
from motion_tracks import RECORD, load_library
from track_session import SOURCE, open_session, request

SELECTED = 166
COLUMN = 378
ROWS = (170, 171, 181)


def native_tool(sdk):
    """Resolve exactly one matched SDK. The offline check needs no VM or compiler."""
    tool = sdk / ("hivepick.exe" if os.name == "nt" else "hivepick")
    if not tool.is_file() or not os.access(tool, os.X_OK):
        raise ValueError(f"expected an executable hivepick in {sdk}")
    return tool.resolve()


def query(tool, folder, op, graph, *args, **fields):
    command = [tool, op, graph["file"], graph["sha256"], *map(str, args)]
    run = subprocess.run(command, cwd=folder, stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
    if run.returncode:
        raise RuntimeError(f"hivepick {op} failed for {graph['file']} (exit {run.returncode})")
    result = json.loads(run.stdout)
    expected = dict(schema="hive.pick.v1", op=op, **fields)
    if result != expected or any(type(result[k]) is not type(v) for k, v in expected.items()):
        raise ValueError(f"hivepick {op} disagrees with the session for {graph['file']} at {args}")


def revision(live, name, row, owners, tool, folder):
    from hive.data import DataGraph

    def save(kind, graph):
        filename = f"{name}-{kind}.hvd"
        graph.save(folder / filename)
        return dict(file=filename, sha256=graph.sha256)

    source = live.view(SOURCE)
    commands = save("commands", DataGraph.pack(source.read(0, source.size)))
    frame = save("frame", live.view("before-frame").frame(0))
    start = SELECTED * RECORD.size
    selected = source.read(start, RECORD.size)
    if RECORD.unpack(selected)[:3] != (COLUMN, row, 1):
        raise ValueError(f"expected the one-pixel water fleck at ({COLUMN}, {row})")
    query(tool, folder, "bytes", commands, start, RECORD.size, value=selected.hex())

    pixels = []
    for y, expected in zip(ROWS, owners):
        cell = request(live, dict(op="pixel", x=COLUMN, y=y))
        owner, color = cell["record"], int(cell["rgb"], 16)
        if owner != expected:
            raise ValueError(f"unexpected owner at ({COLUMN}, {y}) in {name}")
        if name == "manual" and cell["writer"] is not None:
            raise ValueError("a scratch record cannot have a recorded writer")
        query(tool, folder, "pixel", frame, COLUMN, y, value=color)
        # In Stillwater the opaque span tag is the submitted RGB color.
        hit = owner is not None
        query(tool, folder, "owner", commands, WIDTH, HEIGHT, COLUMN, y,
              record=owner, value=color if hit else None,
              offset=owner * RECORD.size if hit else None, length=RECORD.size if hit else 0)
        pixels.append(dict(x=COLUMN, y=y, rgb=cell["rgb"], record=owner))
    return dict(frame=frame, commands=commands, pixels=pixels,
                selected=dict(record=SELECTED, offset=start, length=RECORD.size, hex=selected.hex()))


def check(capture, *, expected, tool, output=None):
    # Validate every reply before creating the requested output directory.
    parent = output.parent if output is not None else None
    with TemporaryDirectory(dir=parent, prefix="stillwater-pick-") as tmp:
        folder = Path(tmp)
        revisions = {}
        with open_session(capture, expected=expected, pixels=True) as live:
            if live.view(SOURCE).size != 277 * RECORD.size:
                raise ValueError("expected the 277-record Stillwater tick")
            revisions["before"] = revision(live, "before", 170, (166, None, 172), tool, folder)
            request(live, dict(op="bind", source="edited", revision=0))
            revisions["edited"] = revision(live, "edited", 171, (None, 166, 172), tool, folder)
            # Record 172 covers the selected command even though its bytes moved to row 181.
            request(live, dict(op="edit", record=SELECTED, y=181, revision=1))
            revisions["manual"] = revision(live, "manual", 181, (None, None, 172), tool, folder)

        report = dict(schema="stillwater.hivepick.v1", capture_root_sha256=expected,
                      width=WIDTH, height=HEIGHT, records=277, revisions=revisions)
        if output is not None:
            output.mkdir(mode=0o700)
            for file in folder.glob("*.hvd"):
                os.link(file, output / file.name)
            # Publish the manifest last so it only references complete files.
            path = folder / "manifest.json"
            path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            os.link(path, output / path.name)
        return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("capture", type=Path, help="tick from check_motion.py --with-background")
    parser.add_argument("--expect-root", required=True, help="trusted SHA-256 root of the capture")
    parser.add_argument("--sdk", type=Path, required=True, help="directory holding hivepick and hive.zip")
    parser.add_argument("-o", "--output", type=Path, help="new directory for six HVD1 graphs and manifest.json")
    args = parser.parse_args(argv)
    try:
        sdk = args.sdk.expanduser().resolve()
        tool = native_tool(sdk)
        load_library(sdk / "hive.zip")
        result = check(args.capture, expected=args.expect_root, tool=tool, output=args.output)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (ImportError, OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as error:
        print(json.dumps(dict(error=str(error))), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
