# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Connect a live stroke probe to the emitted record and the pixels it paints."""

from collections import defaultdict
from contextlib import ExitStack
from itertools import groupby, zip_longest
import struct

from frame_io import WIDTH, HEIGHT

FRAME_BYTES = WIDTH * HEIGHT * 3
RECORD = struct.Struct("<4i")
LAYOUT = "x:i32le,y:i32le,width:i32le,rgb:i32le"


def meter(*, incremental=False):
    """Add one capture to the existing Hivemind meter, after clipping and before the next tick."""
    from profile_motion import meter_loop
    from hive import branch, call, check, current, fn, invoke, link, module, ret, span, unit

    if incremental:
        from hive.archive import DataArchive
        if not hasattr(DataArchive, "replace_many"):
            raise RuntimeError("Incremental repaint requires a NIL SDK with DataArchive.replace_many")
    prefix = FRAME_BYTES * (2 if incremental else 1)

    def observe(run, background, strokes, used):
        def capture():
            branch((used % 4) != 0, lambda: ret(2))
            pixels = call("nil::std::collections::new_with_value", WIDTH * HEIGHT, 0)
            with span(0, WIDTH * HEIGHT) as i:
                pixels[i] = background[i]
            invoke("raster::stamp", pixels, strokes, used)
            output = call("nil::std::collections::new_u8", prefix + used * 4, current()(0).cast("u8"))
            packed = call("nil::std::image::try_pack_bgr24", pixels, WIDTH, HEIGHT, 1, output, 0)
            check(packed)
            if incremental:
                check(call("nil::std::image::try_pack_bgr24", background, WIDTH, HEIGHT, 1, output, FRAME_BYTES))
            with span(0, used) as i:
                word = strokes[i]
                base = prefix + i * 4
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


def read_capture(path, *, incremental=False):
    """Consume a fresh tick from the meter's private output directory."""
    prefix = FRAME_BYTES * (2 if incremental else 1)
    maximum = prefix + 8192 * 4
    with path.open("rb") as stream:
        blob = stream.read(maximum + 1)
    path.unlink()
    size = len(blob) - prefix
    if size <= 0 or len(blob) > maximum or size % RECORD.size:
        raise RuntimeError("Invalid tick capture length")
    tick = blob[:FRAME_BYTES], blob[prefix:]
    return (*tick, blob[FRAME_BYTES:prefix]) if incremental else tick


def verify_watch(folder, captures, before, change, cursor, row, *, incremental=False):
    """Link one pre-clipping probe to one visible command and two final pixel values."""
    from hive import visit_matches
    from hive.archive import DataArchive, pack_chunks
    from hive.data import DataGraph
    from hive.views import AssetView, pack_video
    from frame_io import compare_frames

    original, edited, restored = captures
    if restored != original:
        raise RuntimeError("Restored stroke bytes or displayed pixels differ")
    if incremental and original[2] != edited[2]:
        raise RuntimeError("Incremental stroke replay requires the same background")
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
        for name, (pixels, records) in zip(("before", "edited"), (original[:2], edited[:2])):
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
        result = dict(tick=3, cursor=index * 4, record=index, field=field, pixels=pixels, restored=True)
        if incremental:
            result["incremental"] = _repaint(folder, frames[0], original[2], original[1], edited[1])
            if result["incremental"]["root_sha256"] != frames[1].archive.root_sha256:
                raise RuntimeError("Incremental frame differs from the full render")
        return result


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


def _check_stroke(x, y, width, rgb):
    if not (0 <= y < HEIGHT and 0 <= x < x + width <= WIDTH and 0 <= rgb <= 0xFFFFFF):
        raise RuntimeError("Invalid visible stroke dimensions or color")


def _dirty_spans(background, before, after):
    """Reconstruct only the union of old and new post-clipping stroke footprints."""
    if len(background) != FRAME_BYTES:
        raise RuntimeError("Invalid background length")
    dirty, rows = defaultdict(set), defaultdict(list)
    for old, new in zip_longest(RECORD.iter_unpack(before), RECORD.iter_unpack(after)):
        if old is not None:
            _check_stroke(*old)
        if new is not None:
            _check_stroke(*new)
            rows[new[1]].append(new)
        if old != new:
            for command in (old, new):
                if command is not None:
                    x, y, width, _ = command
                    dirty[y].update(range(x, x + width))

    for y in sorted(dirty):
        # Consecutive columns share the same column minus index.
        for _, group in groupby(enumerate(sorted(dirty[y])), lambda pair: pair[1] - pair[0]):
            columns = [x for _, x in group]
            left, right = columns[0], columns[-1] + 1
            base = (y * WIDTH + left) * 3
            pixels = bytearray(background[base:base + 3 * (right - left)])
            # Redraw unchanged commands too. They may become exposed or hide the edit.
            for x, _, width, rgb in rows[y]:
                lo, hi = max(x, left), min(x + width, right)
                if lo < hi:
                    pixels[(lo - left) * 3:(hi - left) * 3] = rgb.to_bytes(3, "little") * (hi - lo)
            yield left, y, bytes(pixels)


def _repaint(folder, frame, background, before, after):
    """Patch the original archive without consulting any pixels of the edited frame."""
    dirty = changed = byte_count = 0
    patches = []
    for x, y, pixels in _dirty_spans(background, before, after):
        offset = frame.pixel(0, x, y).offset
        previous = frame.read(offset, len(pixels))
        dirty += len(pixels) // 3
        if previous != pixels:
            patches.append((offset, pixels))
            byte_count += sum(a != b for a, b in zip(previous, pixels))
            changed += sum(previous[i:i + 3] != pixels[i:i + 3] for i in range(0, len(pixels), 3))
    receipt = frame.archive.replace_many(folder / "incremental-frame.hva", patches)
    return dict(frame_pixels=WIDTH * HEIGHT, dirty_pixels=dirty, reused_pixels=WIDTH * HEIGHT - dirty,
                changed_pixels=changed, changed_bytes=byte_count, patches=len(patches),
                changed_segments=receipt["changed_segments"], root_sha256=receipt["root_sha256"])


def _visible_spans(records):
    """Resolve overdraw only at endpoints, preserving the last submitted owner."""
    rows = defaultdict(lambda: defaultdict(list))
    for index, (x, y, width, rgb) in enumerate(records):
        _check_stroke(x, y, width, rgb)
        rows[y][x].append(index)
        rows[y][x + width].append(index)
    for y in sorted(rows):
        active = set()
        owner, start = None, 0
        for x in sorted(rows[y]):
            # Positive widths give each record two distinct boundaries. Ends
            # and starts at the same column take effect together.
            active.symmetric_difference_update(rows[y][x])
            current = max(active, default=None)
            if current != owner:
                if owner is not None:
                    yield owner, start, y, x - start
                owner, start = current, x


def save_provenance(folder, destination, watch, frame, cursor, row, before, edited, *, background=None):
    """Seal the two verified snapshots and the evidence for every observed write."""
    from hive import VisitIndex
    from hive.archive import DataArchive, pack_chunks
    from hive.provenance import Provenance
    from hive.views import AssetView

    book = Provenance()
    cursor, row = str(cursor), str(row)
    with ExitStack() as stack:
        def asset(name, receipt):
            path = folder / (name + ".hva")
            archive = stack.enter_context(DataArchive.open(path, expected=receipt["root_sha256"]))
            view = AssetView(archive)
            book.asset(name, view)
            return view

        if background is not None:
            # verify_watch checked equality across the two runs and restore.
            # No stroke visit owns the unpainted, top-down BGR24 bytes.
            if len(background) != FRAME_BYTES:
                raise RuntimeError("Invalid background length")
            asset("background", pack_chunks([background], folder / "background.hva", size=FRAME_BYTES))

        for revision, side, (reference, source) in (("before", "before", before), ("edited", "after", edited)):
            command_name, picture_name = revision + "-commands", revision + "-frame"
            commands = asset(command_name, watch["field"][side])
            picture = asset(picture_name, watch["pixels"][0][side])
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
