# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Preview cues, stereo samples and optional pixels from a pinned command buffer."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from motion_tracks import FRAMES, RECORD, check_stroke, load_library, open_tracks, track_targets

SOURCE = "before-commands"
FIELDS = ("x", "y", "width", "rgb")
MAX_LINE = 4096


@contextmanager
def open_session(capture, *, expected, pixels=False):
    """Hold the baseline and borrowed input open through edits and final publication."""
    from hive.data_session import DataSession

    with open_tracks(capture, expected=expected, incremental=True) as (book, _):
        options = {}
        if pixels:
            from motion_pixels import frame_projection

            options["projections"] = {"before-frame": ("preview-frame", SOURCE, frame_projection(book))}
        with DataSession(book, sources={SOURCE: "draft-commands"}, targets=track_targets(), **options) as session:
            yield session


def _inspect(session, record):
    # Every fixed-width ledger line has 24 scalars. The multiplication sign
    # occupies two UTF-8 bytes, so columns and byte offsets differ.
    cue = session.view("before-cues").text(record, 0, 24)
    audio = session.view("before-audio")
    trace = session.trace("before-cues", cue)
    writer = trace["spans"][0]["writer"] if trace["status"] == "complete" else None
    return dict(record=record, cue=cue.value, left=audio.sample(record * FRAMES, 0).value,
                right=audio.sample(record * FRAMES, 1).value, status=trace["status"], writer=writer)


def _pixel(session, x, y):
    try:
        view = session.view("before-frame")
    except ValueError as error:
        raise ValueError("pixel queries require --pixels at startup") from error
    pixel = view.pixel(0, x, y)
    trace = session.trace("before-frame", pixel)
    span, = trace["spans"]
    # A scratch record has a source offset even though it has no observed writer.
    path = span["path"]
    record = path[1]["offset"] // RECORD.size if len(path) > 1 else None
    return dict(x=x, y=y, rgb=pixel.value, record=record, status=trace["status"], writer=span["writer"])


def request(session, command, output=None):
    """Run one validated request. Only the host can choose the publication path."""
    op = command.get("op")
    keys = command.keys()
    if op == "pixel" and keys == {"op", "x", "y"}:
        return _pixel(session, command["x"], command["y"])
    if op in ("inspect", "edit"):
        record = command.get("record")
        if type(record) is not int or not 0 <= record < session.view(SOURCE).size // RECORD.size:
            raise ValueError("invalid record index")
        if op == "inspect" and keys == {"op", "record"}:
            return _inspect(session, record)
    revision = command.get("revision")
    if type(revision) is not int or revision != session.revision:
        raise ValueError("expected the current integer revision")
    if op == "edit":
        fields = keys - {"op", "revision", "record"}
        if not fields or not fields.issubset(FIELDS):
            raise ValueError("supply x, y, width or rgb")
        start = record * RECORD.size
        old = RECORD.unpack(session.view(SOURCE).read(start, RECORD.size))
        new = tuple(command.get(name, value) for name, value in zip(FIELDS, old))
        check_stroke(*new)
        return session.patch({SOURCE: [(start, RECORD.pack(*new))]}, expected_revision=revision)
    if op == "bind" and keys == {"op", "source", "revision"}:
        source = command["source"]
        if source not in ("before", "edited"):
            raise ValueError("expected before or edited")
        return session.bind({SOURCE: source + "-commands"}, expected_revision=revision)
    if keys == {"op", "revision"}:
        if op == "undo":
            return session.undo(expected_revision=revision)
        if op == "redo":
            return session.redo(expected_revision=revision)
        if op == "freeze":
            if output is None:
                raise ValueError("freeze requires --output at startup")
            return session.freeze(output, expected_revision=revision)
    raise ValueError("unknown operation or unexpected fields")


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def serve(session, stream, replies, *, output=None):
    def emit(op, fields, ok=True):
        reply = dict(fields, op=op, ok=ok, revision=session.revision)
        print(json.dumps(reply, separators=(",", ":"), allow_nan=False), file=replies, flush=True)

    emit("ready", dict(records=session.view(SOURCE).size // RECORD.size))
    while line := stream.readline(MAX_LINE + 1):
        op = None
        try:
            if len(line) > MAX_LINE:
                # Discard exactly the rest of this request. Its tail cannot become a command.
                while line and not line.endswith(b"\n"):
                    line = stream.readline(MAX_LINE + 1)
                raise ValueError("request exceeds 4096 bytes")
            command = json.loads(line.decode("utf-8"), object_pairs_hook=_unique)
            if not isinstance(command, dict) or not isinstance(command.get("op"), str):
                raise ValueError("expected an object with an op")
            op = command["op"]
            result = request(session, command, output)
        except (OSError, ValueError, RuntimeError, TypeError) as error:
            emit(op, dict(error=str(error)), ok=False)
        else:
            emit(op, result)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--expect-root", required=True, help="trusted SHA-256 root of the input capture")
    parser.add_argument("--hive", type=Path, help="SDK hive.zip (default NIL_SDK or beside this script)")
    parser.add_argument("--pixels", action="store_true",
                        help="preview and save moving pixels from a --with-background capture")
    parser.add_argument("-o", "--output", type=Path, help="new capture path for an explicit freeze request")
    args = parser.parse_args(argv)
    try:
        load_library(args.hive)
        with open_session(args.capture, expected=args.expect_root, pixels=args.pixels) as session:
            serve(session, sys.stdin.buffer, sys.stdout, output=args.output)
    except (ImportError, OSError, ValueError, RuntimeError, TypeError) as error:
        print(json.dumps(dict(ok=False, error=str(error))), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
