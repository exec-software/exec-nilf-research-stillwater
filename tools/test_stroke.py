# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Check the private stroke graph against a pixel-by-pixel reference."""

from itertools import groupby, islice
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import ROOT, host_bin, sdk_root

W, H = 512, 288
COLOR = 0x6F89AC
HIDDEN = (2, 3, 5, W * H - 9, W * H - 6, W * H - 5, W * H - 2)

# x, y, width, capacity, starting cursor. End every scan length at the
# final mask pixel so strict bounds catches any lookahead past the tail.
CASES = [(W - n, H - 1, n, 16, 0) for n in range(10)] + [
    (-3, 0, 11, 12, 0), (508, H - 1, 10, 12, 4), (2, 0, 2, 4, 0),
    (0, -1, 4, 4, 0), (0, H, 4, 4, 0), (0, 0, 8, 8, -1),
    (0, 0, 8, 3, 0), (0, 0, 8, 7, 0), (0, 0, 8, 11, 4),
]


def reference(x, y, width, capacity, at):
    out = [-77] * capacity
    if at >= 0 and 0 <= y < H:
        columns = range(max(0, x), min(W, x + width))
        for hidden, group in groupby(columns, lambda col: y * W + col in HIDDEN):
            if hidden:
                continue
            if at + 4 > capacity:
                return [-1, *out]
            span = list(group)
            out[at:at + 4] = [span[0], y, len(span), COLOR]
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
        from hive import array, call, fn, link, show, unit

        @fn
        def main():
            mask = call("nil::std::collections::new_with_value", W * H, 0)
            for pixel in HIDDEN:
                mask[pixel] = 1
            for x, y, width, capacity, at in CASES:
                out = array(*([-77] * capacity), kind="i32")
                show(stroke(out, mask, at, x, y, width, COLOR))
                for index in range(capacity):
                    show(out[index])
            return 0

        with tempfile.TemporaryDirectory(prefix="stroke test ") as folder:
            source = Path(folder) / "test.hvb"
            program = source.with_suffix(".nil")
            source.write_bytes(unit(link("nil.std.collections"), stroke, main))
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
