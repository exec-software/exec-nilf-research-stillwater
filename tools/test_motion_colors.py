# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Check fixed palette ramps in the VM against both blend and a signed reference."""

import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import ROOT, host_bin, sdk_root

RAMPS = ((0xF79D6A, 0xFFF2B1, 24), (0xEEA38B, 0x477B9E, 167),
         (0x007FFF, 0xFF7F00, 17), (0x123456, 0x123456, 1))


def reference(first, last, steps, position):
    rgb = []
    for a, b in zip(first.to_bytes(3, "big"), last.to_bytes(3, "big")):
        change = abs(b - a) * position // steps
        rgb.append(a + change if b >= a else a - change)
    return int.from_bytes(bytes(rgb), "big")


class MotionColors(unittest.TestCase):
    def test_every_step(self):
        try:
            tools = host_bin(sdk_root())
        except SystemExit as error:
            if os.environ.get("NIL_SDK"):
                raise
            self.skipTest(str(error))
        if not (tools / "nilcompiler").is_file():
            self.skipTest("Build the Stillwater SDK before testing motion")
        scene = runpy.run_path(str(ROOT / "tools/sculpt.py"))
        from hive import break_if, cell, fn, loop, show, unit
        blend = scene["blend"]

        @fn
        def main():
            for first, last, steps in RAMPS:
                ramp = scene["color_ramp"](first, last, steps)
                counter = cell(0)

                @loop(hoist_literals=True)
                def sample():
                    i = counter.v
                    break_if(i > steps)
                    show(ramp(i))
                    show(blend(first, last, i, steps))
                    counter.v = i + 1
            return 0

        with tempfile.TemporaryDirectory(prefix="color test ") as folder:
            source = Path(folder) / "test.hvb"
            program = source.with_suffix(".nil")
            source.write_bytes(unit(blend, main))
            subprocess.run([tools / "nilcompiler", "--quiet", "--no-stdlib", "--no-bundle",
                            source, "-o", program], cwd=folder, check=True, timeout=90)
            output = subprocess.check_output([tools / "nilinterpreter", "--strict-bounds", program],
                                             cwd=folder, text=True, timeout=60)
        values = iter(map(int, output.splitlines()))
        for ramp in RAMPS:
            for step in range(ramp[2] + 1):
                with self.subTest(ramp=ramp, step=step):
                    expected = reference(*ramp, step)
                    self.assertEqual((next(values), next(values)), (expected, expected))
        self.assertIsNone(next(values, None))


if __name__ == "__main__":
    unittest.main()
