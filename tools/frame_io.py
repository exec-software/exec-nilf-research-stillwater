# Copyright (C) MMVIII - MMXXVI Execute Software.  All rights reserved.
"""Read a complete, bounded Stillwater frame without following a substituted link."""

import os
import stat
import struct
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
