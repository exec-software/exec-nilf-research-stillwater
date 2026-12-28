# Copyright (C) MMVIII - MMXXVI Execute Software.  All rights reserved.
"""Read a complete, bounded Stillwater frame without following a substituted link."""

import os
import stat
import struct
from dataclasses import dataclass
from pathlib import Path

WIDTH, HEIGHT = 512, 288


def read_frame(path, scale=None):
    path = Path(path)
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as stream:
        meta = os.fstat(fd)
        if not stat.S_ISREG(meta.st_mode):
            raise ValueError(f"{path.name} must be a regular file")
        header = stream.read(18)
        if not header or len(header) != 18:
            raise ValueError(f"{path.name} has an incomplete TGA header")
        if scale is None:
            scale = int.from_bytes(header[12:14], "little") // WIDTH
        width, height = WIDTH * scale, HEIGHT * scale
        if scale not in (1, 2, 3) or header != struct.pack(
            "<BBB9xHHBB", 0, 0, 2, width, height, 24, 32
        ):
            raise ValueError(f"{path.name} is not a Stillwater TGA at this scale")
        size = width * height * 3
        if meta.st_size != 18 + size or len(pixels := stream.read(size + 1)) != size:
            raise ValueError(f"{path.name} has an incorrect pixel count")
        return header + pixels


def _grid(frame):
    """One BGR sample per logical pixel of a validated Stillwater frame."""
    scale = int.from_bytes(frame[12:14], "little") // WIDTH
    if scale == 1:
        return frame[18:]
    row = WIDTH * scale * 3
    grid = bytearray(WIDTH * HEIGHT * 3)
    for y in range(HEIGHT):
        start = 18 + y * row * scale
        dest = y * WIDTH * 3
        for channel in range(3):
            grid[dest + channel:dest + WIDTH * 3:3] = frame[start + channel:start + row:scale * 3]
    return bytes(grid)


@dataclass(frozen=True)
class FrameDelta:
    changed: int
    bounds: tuple[int, int, int, int] | None
    highlight: bytes | None


def compare_frames(reference, current, *, highlight=False):
    """Compare logical pixels. Bounds are left, top, exclusive right and bottom."""
    before, after = _grid(reference), _grid(current)
    # Optionally render a dark silhouette with the changed samples in amber.
    mask = bytearray() if highlight else None
    count = 0
    left, top, right, bottom = WIDTH, HEIGHT, 0, 0
    for i in range(0, len(after), 3):
        if before[i:i + 3] == after[i:i + 3]:
            if highlight:
                shade = sum(after[i:i + 3]) // 15
                mask.extend((shade + 29, shade + 16, shade + 10))
            continue
        if highlight:
            mask.extend(b"\x78\xbc\xff")
        y, x = divmod(i // 3, WIDTH)
        count += 1
        left, top = min(x, left), min(y, top)
        right, bottom = max(x + 1, right), max(y + 1, bottom)
    bounds = (left, top, right, bottom) if count else None
    return FrameDelta(count, bounds, bytes(mask) if highlight else None)
