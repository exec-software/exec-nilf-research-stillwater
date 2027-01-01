# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Connect a live stroke probe to the emitted record and the pixels it paints."""

from collections import defaultdict
from contextlib import ExitStack
from itertools import groupby
import struct

from frame_io import WIDTH, HEIGHT

FRAME_BYTES = WIDTH * HEIGHT * 3
RECORD = struct.Struct("<4i")
LAYOUT = "x:i32le,y:i32le,width:i32le,rgb:i32le"


def meter():
    """Add one capture to the existing Hivemind meter, after clipping and before the next tick."""
    from profile_motion import meter_loop
    from hive import branch, call, check, current, fn, invoke, link, module, ret, span, unit

    def observe(run, background, strokes, used):
        def capture():
            branch((used % 4) != 0, lambda: ret(2))
            pixels = call("nil::std::collections::new_with_value", WIDTH * HEIGHT, 0)
            with span(0, WIDTH * HEIGHT) as i:
                pixels[i] = background[i]
            invoke("raster::stamp", pixels, strokes, used)
            output = call("nil::std::collections::new_u8", FRAME_BYTES + used * 4, current()(0).cast("u8"))
            packed = call("nil::std::image::try_pack_bgr24", pixels, WIDTH, HEIGHT, 1, output, 0)
            check(packed)
            with span(0, used) as i:
                word = strokes[i]
                base = FRAME_BYTES + i * 4
                for byte in range(4):
                    output[base + byte] = ((word >> (byte * 8)) & 255).cast("u8")
            path = call("nil::std::system::arg", 0)
            write = call("nil::std::io::write_bytes_atomic", path, output, False)
            branch(write.method("is_error"), lambda: ret(3))

        branch(run == 3, capture)

    @fn
    def main():
        return meter_loop(observe)

    return unit(module("meter"), link("nil.std.collections"), link("nil.std.system"),
                link("nil.std.io"), link("nil.std.image.raster"), link("landscape"), link("raster"), main)


def read_capture(path):
    """Consume a fresh tick from the meter's private output directory."""
    maximum = FRAME_BYTES + 8192 * 4
    with path.open("rb") as stream:
        blob = stream.read(maximum + 1)
    path.unlink()
    size = len(blob) - FRAME_BYTES
    if size <= 0 or len(blob) > maximum or size % RECORD.size:
        raise RuntimeError("Invalid tick capture length")
    return blob[:FRAME_BYTES], blob[FRAME_BYTES:]


def verify_watch(folder, captures, before, change, cursor, row):
    """Link one pre-clipping probe to one visible command and two final pixel values."""
    from hive import visit_matches
    from hive.archive import DataArchive, pack_chunks
    from hive.data import DataGraph
    from hive.views import AssetView, pack_video
    from frame_io import compare_frames

    original, edited, restored = captures
    if restored != original:
        raise RuntimeError("Restored stroke bytes or displayed pixels differ")
    if len(original[1]) != len(edited[1]):
        raise RuntimeError("Visible stroke count changed")
    diffs = [(i, a, b) for i, (a, b) in enumerate(zip(RECORD.iter_unpack(original[1]),
                                                     RECORD.iter_unpack(edited[1]))) if a != b]
    if len(diffs) != 1:
        raise RuntimeError("Expected exactly one changed visible command")
    index, (x, y, width, rgb), new = diffs[0]
    if width != 1 or new != (x, y + 1, width, rgb) or new[1] != change["actual"][str(row)]:
        raise RuntimeError("The changed command does not match the observed one-pixel move")

    # A clipped stroke advances by zero. A split one can emit several records.
    # Match both ends of this visit to prove it produced this exact record.
    frame, hit = change["frame"], change["hit"]
    if not (visit_matches(before, frame, hit, {str(cursor): index * 4, str(row): y})
            and visit_matches(before, frame, hit + 1, {str(cursor): index * 4 + 4})):
        raise RuntimeError("Stroke record does not match the observed write cursor or row")

    with ExitStack() as stack:
        def open_view(path, receipt):
            archive = stack.enter_context(DataArchive.open(path, expected=receipt["root_sha256"]))
            return AssetView(archive)

        commands, frames, images = [], [], []
        for name, (pixels, records) in zip(("before", "edited"), (original, edited)):
            path = folder / f"{name}-commands.hva"
            commands.append(open_view(path, pack_chunks([records], path, size=len(records))))
            path = folder / f"{name}-frame.hva"
            image = DataGraph.bgr24(WIDTH, HEIGHT, pixels)
            images.append(image)
            frames.append(open_view(path, pack_video([image], path, count=1, fps=24)))

        def watch(left, right, expected):
            event = left.watch(right)
            if not event["changed"] or event["moved"] or (left.value, right.value) != expected:
                raise RuntimeError("Data watch disagrees with the live motion capture")
            return event

        field = watch(*(view.field(LAYOUT, index, "y") for view in commands), (y, y + 1))
        delta = compare_frames(images[0].tga(), images[1].tga())
        if delta.changed != 2 or delta.bounds != (x, y, x + 1, y + 2):
            raise RuntimeError("Pixel changes outside the moved water fleck")
        pixels = [watch(*(view.pixel(0, x, line) for view in frames),
                        tuple(image.pixel(x, line)["rgb"] for image in images)) for line in (y, y + 1)]
        if pixels[0]["before"]["value"] != f"{rgb:06x}" or pixels[1]["after"]["value"] != f"{rgb:06x}":
            raise RuntimeError("The visible fleck does not have the emitted color")
        return dict(tick=3, cursor=index * 4, record=index, field=field, pixels=pixels, restored=True)


def _command_runs(cursors, count):
    """Map one-based visit numbers to disjoint [start, stop) i32 cursor ranges."""
    if not cursors or cursors[0] != 0:
        raise RuntimeError("The first stroke did not start at cursor zero")
    for hit, start in enumerate(cursors, 1):
        stop = cursors[hit] if hit < len(cursors) else count * 4
        if (type(start) is not int or type(stop) is not int or start % 4 or stop % 4
                or not 0 <= start <= stop <= count * 4):
            raise RuntimeError("Invalid or unresolved stroke cursor interval")
        if stop > start:
            yield hit, start, stop


def _visible_spans(records):
    """Mirror raster::stamp in submission order. Later commands cover earlier pixels."""
    rows = defaultdict(lambda: [None] * WIDTH)
    for index, (x, y, width, rgb) in enumerate(records):
        if not (0 <= y < HEIGHT and 0 <= x < x + width <= WIDTH and 0 <= rgb <= 0xFFFFFF):
            raise RuntimeError("Invalid visible stroke dimensions or color")
        rows[y][x:x + width] = [index] * width
    for y in sorted(rows):
        x = 0
        for owner, pixels in groupby(rows[y]):
            width = sum(1 for _ in pixels)
            if owner is not None:
                yield owner, x, y, width
            x += width


def save_provenance(folder, destination, watch, frame, cursor, row, before, edited):
    """Seal the two verified snapshots and the evidence for every observed write."""
    from hive import VisitIndex
    from hive.archive import DataArchive
    from hive.provenance import Provenance
    from hive.views import AssetView

    book = Provenance()
    cursor, row = str(cursor), str(row)
    with ExitStack() as stack:
        for revision, side, (reference, source) in (("before", "before", before), ("edited", "after", edited)):
            command_name, picture_name = revision + "-commands", revision + "-frame"

            def asset(name, selection):
                path = folder / (name + ".hva")
                archive = stack.enter_context(DataArchive.open(path, expected=selection[side]["root_sha256"]))
                view = AssetView(archive)
                book.asset(name, view)
                return view

            commands = asset(command_name, watch["field"])
            picture = asset(picture_name, watch["pixels"][0])
            book.visits(revision, reference, source=source)
            records = list(RECORD.iter_unpack(commands.read(0, commands.size)))
            # The cursor is in i32 units. Validate every visit, including those that
            # contributed no records. The final stop is the captured used length.
            cursors = VisitIndex(reference).resolve(frame, cursor, range(0, len(records) * 4 + 1, 4))
            for hit, start, stop in _command_runs(cursors, len(records)):
                y = records[start // 4][1]
                if any(record[1] != y for record in records[start // 4:stop // 4]):
                    raise RuntimeError("Split stroke emitted commands on different rows")
                following = {cursor: stop} if hit < len(cursors) else None
                book.record(command_name, start * 4, (stop - start) * 4, visits=revision, frame=frame,
                            hit=hit, values={cursor: start, row: y}, following=following)

            for index, x, y, width in _visible_spans(records):
                offset = picture.pixel(0, x, y).offset
                color = records[index][3].to_bytes(3, "little")
                if picture.read(offset, width * 3) != color * width:
                    raise RuntimeError("Final pixels disagree with the last visible stroke")
                book.derive(picture_name, offset, width * 3, source=command_name,
                            source_offset=index * RECORD.size, source_length=RECORD.size)
        return book.save(destination)
