# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Project visible commands onto the recorded AVI template for a track session."""

from frame_io import WIDTH
from motion_watch import FRAME_BYTES, RECORD, _dirty_spans, _visible_spans


def frame_projection(book):
    """Check both recordings once and retain only the shared, unpainted background."""
    try:
        view = book.view("background")
    except ValueError as error:
        raise ValueError("pixel preview requires a capture made with --with-background") from error
    if view.size != FRAME_BYTES:
        raise ValueError("invalid Stillwater background size")
    background = view.read(0, FRAME_BYTES)

    # open_tracks has already checked dimensions, command bounds and both visit streams.
    # Independently stamp every record, including obscured ones, in submission order.
    for revision in ("before", "edited"):
        source = book.view(revision + "-commands")
        image = bytearray(background)
        for x, y, width, rgb in RECORD.iter_unpack(source.read(0, source.size)):
            start = (y * WIDTH + x) * 3
            image[start:start + width * 3] = rgb.to_bytes(3, "little") * width
        if image != book.view(revision + "-frame").frame(0).raw():
            raise ValueError(f"background and {revision} commands disagree with the recorded frame")

    def project(frame, previous, current):
        before = previous.read(0, previous.size)
        after = current.read(0, current.size)
        edits = ((frame.pixel(0, x, y).offset, pixels)
                 for x, y, pixels in _dirty_spans(background, before, after))
        # Rebuild visibility even when a stroke uncovers an identical color.
        # Unpainted pixels are gaps and carry no recorded command writer.
        ranges = ((frame.pixel(0, x, y).offset, width * 3, owner * RECORD.size, RECORD.size)
                  for owner, x, y, width in _visible_spans(RECORD.iter_unpack(after)))
        return edits, ranges

    return project
