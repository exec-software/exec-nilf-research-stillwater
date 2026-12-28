# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Check the private stroke graph against a pixel-by-pixel reference."""

from itertools import groupby, islice
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from typing import NamedTuple
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import ROOT, host_bin, sdk_root

W, H = 512, 288
COLOR = 0x6F89AC
HIDDEN = dict.fromkeys((2, 3, 5, W * H - 9, W * H - 6, W * H - 5, W * H - 2), 1)


class Case(NamedTuple):
    x: int
    y: int
    width: int
    capacity: int
    at: int = 0
    color: int = COLOR


# End each length at the final mask pixel so strict bounds catches lookahead.
CASES = [Case(W - n, H - 1, n, 16) for n in range(13)] + [
    Case(-3, 0, 11, 12), Case(508, H - 1, 10, 12, 4), Case(2, 0, 2, 4),
    Case(0, -1, 4, 4), Case(0, H, 4, 4), Case(0, 0, 8, 8, -1),
    Case(0, 0, 8, 0), Case(0, 0, 8, 3), Case(0, 0, 8, 7), Case(0, 0, 8, 11, 4),
    # Validate the cursor even for hidden spans, but only on a nonempty scan.
    Case(0, 0, 8, 8, -7), Case(0, 0, 8, 8, 1), Case(2, 0, 2, 8, 1),
    Case(2, 0, 2, 8, 12), Case(2, 0, 2, 8, 8), Case(0, 0, 1, 8, 8),
    Case(-4, 0, 4, 8, 1), Case(W, 0, 4, 8, 1),
    # A point can miss either edge, be hidden, or land on the last pixel.
    Case(-1, 0, 1, 4), Case(W, 0, 1, 4), Case(W - 1, H - 1, 1, 4),
    Case(2, 0, 1, 0), Case(2, 0, 1, 8, 1), Case(2, 0, 1, 8, 4, -1),
    Case(0, 0, 1, 3), Case(0, 0, 1, 8, 4, -1), Case(0, 0, 1, 8, 4, 0xFFFFFF),
]
for color in (-1, 0, 0xFFFFFF, 0x1000000):
    CASES.extend((Case(0, 0, 8, 16, 4, color), Case(2, 0, 2, 8, 4, color)))

# Repeat every four-pixel pattern across group boundaries. Slide the start
# and vary the tail. Any nonzero mask value hides a pixel, even a negative one.
for pattern in range(16):
    row = pattern + 1
    for col in range(16):
        if pattern & (1 << (col % 4)):
            HIDDEN[row * W + col] = (1, -1, 0x100, 0xFF0000)[col % 4]
    for offset in range(4):
        CASES.append(Case(offset, row, 8 + offset, 28, 4))


# A run may start and end on either probe. Check all eight-pixel masks
# between clear neighbors, then remove the neighbors and limit capacity.
for pattern in range(256):
    row = 18 + pattern
    for col in range(8):
        if pattern & (1 << col):
            HIDDEN[row * W + col + 1] = (-2147483648, 1, 3, 256)[col % 4]
    CASES.extend((Case(0, row, 10, 24, 4), Case(1, row, 8, 10)))
for pattern in (0, 1, 0b10101010, 255):
    row = 18 + pattern
    CASES.extend((Case(-1, row, W + 2, 72), Case(0, row, W, 12, 4)))


def reference(x, y, width, capacity, at, color):
    out = [-77] * capacity
    if at >= 0 and 0 <= y < H:
        columns = range(max(0, x), min(W, x + width))
        if columns and (at % 4 or at > capacity):
            return [-1, *out]
        for hidden, group in groupby(columns, lambda col: y * W + col in HIDDEN):
            if hidden:
                continue
            if at + 4 > capacity or not 0 <= color <= 0xFFFFFF:
                return [-1, *out]
            span = list(group)
            out[at:at + 4] = [span[0], y, len(span), color]
            at += 4
    return [at, *out]


class Stroke(unittest.TestCase):
    def test_mask_scan(self):
        try:
            sdk = sdk_root()
        except SystemExit as error:
            if os.environ.get("NIL_SDK"):
                raise
            self.skipTest(str(error))
        tools = host_bin(sdk)
        if not (tools / "nilcompiler").is_file():
            self.skipTest("Build the Stillwater SDK before testing stroke")
        stroke = runpy.run_path(str(ROOT / "tools/sculpt.py"))["stroke"]
        from hive import branch, break_if, call, cell, check, fn, link, loop, show, unit

        @fn
        def probe(mask: "array<i32>", x, y, width, capacity, at, color):
            out = call("nil::std::collections::new_with_value", capacity, -77)
            used = stroke(out, mask, at, x, y, width, color)
            show(used)
            # A following valid, visible stroke must preserve a failed cursor.
            branch(used < 0, lambda: check(stroke(out, mask, used, 0, 0, 1, COLOR) == used))
            index = cell(0)

            @loop
            def dump():
                i = index.v
                break_if(i >= capacity)
                show(out[i])
                index.v = i + 1

        @fn
        def main():
            mask = call("nil::std::collections::new_with_value", W * H, 0)
            for pixel, value in HIDDEN.items():
                mask[pixel] = value
            for case in CASES:
                probe(mask, *case)
            return 0

        with tempfile.TemporaryDirectory(prefix="stroke test ") as folder:
            source = Path(folder) / "test.hvb"
            program = source.with_suffix(".nil")
            source.write_bytes(unit(link("nil.std.collections"), stroke, probe, main))
            stdlib = sdk / "nilstd" if tools == sdk else sdk / "nilstd/src"
            subprocess.run([tools / "nilcompiler", "--quiet", "--no-bundle", "-I", stdlib,
                            source, "-o", program], cwd=folder, check=True, timeout=90)
            result = subprocess.run([tools / "nilinterpreter", "--strict-bounds", program],
                                    cwd=folder, check=True, stdout=subprocess.PIPE, text=True, timeout=60)
        values = iter(map(int, result.stdout.splitlines()))
        for case in CASES:
            with self.subTest(case=case):
                expected = reference(*case)
                self.assertEqual(list(islice(values, len(expected))), expected)
        self.assertIsNone(next(values, None))


if __name__ == "__main__":
    unittest.main()
