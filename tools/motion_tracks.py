# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Extend a pinned Stillwater capture with a command ledger and stereo coordinate trace."""

import argparse
from contextlib import ExitStack, contextmanager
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
GAINS = tuple(abs(i - FRAMES // 2) - FRAMES // 4 for i in range(FRAMES))


def check_stroke(x, y, width, rgb):
    if (any(type(v) is not int for v in (x, y, width, rgb))
            or not (0 <= y < 288 and 0 <= x < x + width <= 512 and 0 <= rgb <= 0xffffff)):
        raise ValueError("invalid Stillwater stroke")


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
    data = view.read(0, view.size)
    for record in RECORD.iter_unpack(data):
        check_stroke(*record)
    return [data[i:i + RECORD.size] for i in range(0, len(data), RECORD.size)]


def render_cue(record):
    """One UTF-8 cue without its separator."""
    x, y, width, rgb = RECORD.unpack(record)
    return f"x={x:03} y={y:03} ×{width:03} #{rgb:06x}".encode("utf-8")


def render_audio(record):
    """One bipolar triangle. The first stereo pair encodes X and Y scaled by 16."""
    x, y, _, _ = RECORD.unpack(record)
    return b"".join(STEREO.pack(g * x, g * y) for g in GAINS)


def _wave(records):
    # This clock follows command order, independent of video time.
    buffer = BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(2)
        audio.setsampwidth(2)
        audio.setframerate(RATE)
        audio.writeframes(b"".join(map(render_audio, records)))
    return buffer.getvalue()


def track_targets():
    """Use the same encoders for batch builds and persistent previews."""
    return {"before-cues": ("edited-cues", render_cue),
            "before-audio": ("edited-audio", render_audio)}


@contextmanager
def open_tracks(capture, *, expected, incremental):
    """Keep the verified input and generated baseline open for the caller."""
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

        buffers = {rev: _records(parent, rev) for rev in ("before", "edited")}
        if incremental and len(buffers["before"]) != len(buffers["edited"]):
            raise ValueError("incremental tracks require equal command counts")

        tracks = {}
        for revision, records in buffers.items():
            cues, audio = revision + "-cues", revision + "-audio"
            tracks[revision] = dict(cues=cues, audio=audio, records=len(records),
                                    rate=RATE, frames_per_record=FRAMES)
            if incremental and revision == "edited":
                continue
            lines = list(map(render_cue, records))
            text = asset(cues, b"\n".join(lines) + b"\n")
            sound = asset(audio, _wave(records))
            for i, line in enumerate(lines):
                source = dict(source=revision + "-commands", source_offset=i * RECORD.size,
                              source_length=RECORD.size)
                cue = text.text(i, 0)
                sample = sound.sample(i * FRAMES, 0)
                book.derive(cues, cue.offset, len(line), **source)
                book.derive(audio, sample.offset, FRAMES * STEREO.size, **source)

        yield book, tracks


def build_tracks(capture, output, *, expected, incremental=False):
    """Publish both revisions, optionally reusing the first revision's unchanged ranges."""
    with open_tracks(capture, expected=expected, incremental=incremental) as (book, tracks):
        if incremental:
            from hive.incremental import recompute

            with recompute(book, sources={"before-commands": "edited-commands"},
                           targets=track_targets()) as (child, report):
                receipt = dict(child.save(output), incremental=report)
        else:
            receipt = book.save(output)
        return dict(receipt, parent_root_sha256=expected, tracks=tracks)


def load_library(library):
    sdk = Path(os.environ.get("NIL_SDK") or Path(__file__).resolve().parent)
    library = library or sdk / "hive.zip"
    if not library.is_file():
        raise ValueError("supply --hive /path/to/hive.zip from the NIL SDK")
    sys.path.insert(0, str(library.resolve()))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--expect-root", required=True, help="trusted SHA-256 root of the input capture")
    parser.add_argument("-o", "--output", type=Path, required=True, help="new capture path")
    parser.add_argument("--hive", type=Path, help="SDK hive.zip (default NIL_SDK or beside this script)")
    parser.add_argument("--incremental", action="store_true",
                        help="recompute only edited commands when both revisions have equal command counts")
    args = parser.parse_args(argv)
    try:
        load_library(args.hive)
        result = build_tracks(args.capture, args.output, expected=args.expect_root, incremental=args.incremental)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        print(json.dumps(dict(error=str(exc))), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
