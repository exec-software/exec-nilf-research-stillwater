# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Extend a pinned Stillwater capture with a command ledger and stereo coordinate trace."""

import argparse
from contextlib import ExitStack
from io import BytesIO
import json
import os
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import wave

# The offline tool travels with hive.zip. It needs neither Stillwater nor a VM.
RECORD = struct.Struct("<4i")
STEREO = struct.Struct("<hh")
RATE = 8000
FRAMES = 64


def _records(book, revision):
    name = revision + "-commands"
    view = book.view(name)
    if not 0 < view.size <= 8192 * 4 or view.size % RECORD.size:
        raise ValueError("expected a nonempty Stillwater stroke buffer")
    video = book.view(revision + "-frame").avi
    if (video.width, video.height, len(video.offsets)) != (512, 288, 1):
        raise ValueError("expected one 512 by 288 Stillwater frame")

    # A visit can emit multiple records. Require each record to belong to
    # exactly one observed visit in this revision, including overdrawn records.
    coverage = book.explain(name, 0, view.size)
    for span in coverage["spans"]:
        if (not span["writer"] or span["writer"]["visits"] != revision
                or len(span["path"]) != 1 or span["path"][0]["length"] % RECORD.size):
            raise ValueError("expected whole commands with direct writers in this revision")
    records = list(RECORD.iter_unpack(view.read(0, view.size)))
    for x, y, width, color in records:
        if not (0 <= y < video.height and 0 <= x < x + width <= video.width and 0 <= color <= 0xffffff):
            raise ValueError("invalid Stillwater stroke")
    return records


def _wave(records):
    # One bipolar triangle per record. At the first sample the exact coordinates
    # are (left / 16, right / 16). This clock follows command order, not video time.
    buffer = BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(2)
        audio.setsampwidth(2)
        audio.setframerate(RATE)
        gains = [abs(i - FRAMES // 2) - FRAMES // 4 for i in range(FRAMES)]
        audio.writeframes(b"".join(STEREO.pack(g * x, g * y)
                                   for x, y, _, _ in records for g in gains))
    return buffer.getvalue()


def build_tracks(capture, output, *, expected):
    """Publish a new capture. Leave the source, line breaks and WAV headers untouched."""
    from hive.archive import DataArchive, pack_chunks
    from hive.provenance import Provenance
    from hive.views import AssetView

    with Provenance.open(capture, expected=expected) as parent, ExitStack() as stack:
        if not hasattr(parent, "fork"):
            raise ValueError("expected a Hivemind SDK with Provenance.fork")
        book = parent.fork()
        folder = Path(stack.enter_context(TemporaryDirectory(prefix="stillwater tracks ")))

        def asset(name, data):
            path = folder / name
            pin = pack_chunks([data], path, size=len(data))["root_sha256"]
            archive = stack.enter_context(DataArchive.open(path, expected=pin))
            view = AssetView(archive)
            book.asset(name, view)
            return view

        tracks = {}
        for revision in ("before", "edited"):
            records = _records(parent, revision)
            lines = [f"x={x:03} y={y:03} ×{width:03} #{rgb:06x}" for x, y, width, rgb in records]
            cues, audio = revision + "-cues", revision + "-audio"
            text = asset(cues, ("\n".join(lines) + "\n").encode("utf-8"))
            sound = asset(audio, _wave(records))
            for i, line in enumerate(lines):
                source = dict(source=revision + "-commands", source_offset=i * RECORD.size,
                              source_length=RECORD.size)
                cue = text.text(i, 0, len(line))
                sample = sound.sample(i * FRAMES, 0)
                book.derive(cues, cue.offset, len(cue.raw), **source)
                book.derive(audio, sample.offset, FRAMES * STEREO.size, **source)
            tracks[revision] = dict(cues=cues, audio=audio, records=len(records),
                                    rate=RATE, frames_per_record=FRAMES)
        return dict(book.save(output), parent_root_sha256=expected, tracks=tracks)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--expect-root", required=True, help="trusted SHA-256 root of the input capture")
    parser.add_argument("-o", "--output", type=Path, required=True, help="new capture path")
    parser.add_argument("--hive", type=Path, help="SDK hive.zip (default NIL_SDK or beside this script)")
    args = parser.parse_args(argv)
    try:
        sdk = Path(os.environ.get("NIL_SDK") or Path(__file__).resolve().parent)
        library = args.hive or sdk / "hive.zip"
        if not library.is_file():
            raise ValueError("supply --hive /path/to/hive.zip from the NIL SDK")
        sys.path.insert(0, str(library.resolve()))
        result = build_tracks(args.capture, args.output, expected=args.expect_root)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        print(json.dumps(dict(error=str(exc))), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
