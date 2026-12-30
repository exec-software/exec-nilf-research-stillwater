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
from nil_paths import ROOT, hive_path, host_bin, sdk_root
from author_palette import RAMPS, check_ramps, generate, reference


class MotionColors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.sdk = sdk_root()
            cls.tools = host_bin(cls.sdk)
        except SystemExit as error:
            if os.environ.get("NIL_SDK"):
                raise
            raise unittest.SkipTest(str(error))
        if not (cls.tools / "nilcompiler").is_file():
            raise unittest.SkipTest("Build the Stillwater SDK before testing motion")
        sys.path.insert(0, str(hive_path(cls.sdk)))

    def test_composed_palette(self):
        daylight, moon = generate(self.sdk)
        self.assertEqual(check_ramps(self.sdk, daylight, moon), 213)

    def test_batched_skies(self):
        from hive import Source
        from sculpt import atmosphere, blend, night_atmosphere

        terrain = ROOT / "code/terrain"
        _, moon = generate(self.sdk)
        stars = night_atmosphere()
        for name in ("main.hvb", "landscape.hvb"):
            with self.subTest(module=name):
                source = Source(terrain / name, assembler=self.tools / "nilassembler",
                                compiler=self.tools / "nilcompiler",
                                includes=(terrain, self.sdk / "nilstd"))
                night = source.replace_graphs({"atmosphere": stars, "blend": moon})
                self.assertTrue(source.same_except(night, "blend", "atmosphere"))
                self.assertEqual(night.graph_declaration("blend"), moon)
                self.assertEqual(night.graph_declaration("atmosphere"), stars)
                reset = night.replace_graphs({"blend": blend, "atmosphere": atmosphere})
                self.assertEqual(bytes(reset), bytes(source))

    def test_every_step(self):
        tools = self.tools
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
