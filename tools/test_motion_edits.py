# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Check temporary water edits and the boundary between the two drawing paths."""

from itertools import islice
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import ROOT, hive_path, host_bin, sdk_root
from verify_motion import stage_baseline, stage_scenes


class MotionEdits(unittest.TestCase):
    def test_cli_rejects_invalid_counts(self):
        for count in ("-1", "340", "1.5"):
            with self.subTest(count=count):
                result = subprocess.run([sys.executable, "-I", ROOT / "tools/verify_motion.py",
                                         "--flecks", count], capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 2)
                self.assertIn("--flecks", result.stderr)

    def test_calculated_row_requires_its_own_scene(self):
        for mode in ("--arithmetic", "--returns", "--chain"):
            for option, value in (("--flecks", "0"), ("--baseline", "prior.hvb"), ("--gif", "loop.gif")):
                with self.subTest(mode=mode, option=option):
                    result = subprocess.run([sys.executable, "-I", ROOT / "tools/verify_motion.py",
                                             mode, option, value], capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn(f"{mode} uses a fixed scene", result.stderr)

    def sdk(self):
        try:
            sdk = sdk_root()
        except SystemExit as error:
            if os.environ.get("NIL_SDK"):
                raise
            self.skipTest(str(error))
        assembler = host_bin(sdk) / "nilassembler"
        if not assembler.is_file():
            self.skipTest("Build the Stillwater SDK before testing motion edits")
        sys.path.insert(0, str(hive_path(sdk)))
        return sdk

    def test_snapshots(self):
        sdk = self.sdk()
        assembler = host_bin(sdk) / "nilassembler"
        from hive import Source, fn, module, unit

        def scene(name, count):
            @fn
            def motion(tick):
                return tick + count
            return unit(module(name), motion)

        path = ROOT / "code/terrain/landscape.hvb"
        current = Source(path, assembler=assembler)
        key, = current.literal_ids("motion", 340)
        with tempfile.TemporaryDirectory(prefix="motion edits ") as folder:
            work = Path(folder)
            baseline = work / "prior.hvb"
            baseline.write_bytes(scene("landscape", 340))
            for count in (0, 134, 135, 136, 339):
                with self.subTest(count=count):
                    stage_baseline(sdk, work, baseline, flecks=count)
                    expected = bytes(current.edit("motion", {key: count}))
                    self.assertEqual((work / "landscape.hvb").read_bytes(), expected)
                    self.assertEqual((work / "old_scene.hvb").read_bytes(), scene("old_scene", count))
            self.assertEqual(baseline.read_bytes(), scene("landscape", 340))
            self.assertEqual(stage_baseline(sdk, work, baseline), (baseline.read_bytes(), bytes(current)))
            # Off-tree snapshots still need the terrain imports for validation.
            baseline.write_bytes(bytes(current))
            prior, active = stage_baseline(sdk, work, baseline, flecks=135)
            self.assertEqual(prior, active)
            self.assertEqual(baseline.read_bytes(), bytes(current))
            baseline.write_bytes(scene("other", 340))
            with self.assertRaisesRegex(ValueError, "declare landscape"):
                stage_baseline(sdk, work, baseline, flecks=135)
            baseline.write_bytes(scene("landscape", 339))
            with self.assertRaisesRegex(ValueError, "cannot edit water flecks"):
                stage_baseline(sdk, work, baseline, flecks=135)

        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            stage_baseline(sdk, work, None, flecks=0)
            self.assertFalse((work / "old_scene.hvb").exists())
            self.assertEqual((work / "landscape.hvb").read_bytes(), bytes(current.edit("motion", {key: 0})))
        self.assertEqual(path.read_bytes(), bytes(current))

    def test_visible_boundary(self):
        # The foreground can hide the first open-water fleck. On a clear
        # mask, tick 14 puts it at full strength with a sample divisible
        # by five. It must not produce the two extra sunlit sparkles.
        sdk = self.sdk()
        tools = host_bin(sdk)
        stdlib = sdk / "nilstd" if tools == sdk else sdk / "nilstd/src"
        terrain = ROOT / "code/terrain"
        from hive import Source, break_if, call, cell, fn, link, loop, show, unit
        graph = Source(terrain / "landscape.hvb", assembler=tools / "nilassembler",
                       compiler=tools / "nilcompiler", includes=(stdlib, terrain))

        @fn
        def main():
            mask = call("nil::std::collections::new_with_value", 512 * 288, 0)
            out = call("nil::std::collections::new_with_value", 8192, -1)
            for name in ("old_scene", "landscape"):
                used = call(name + "::motion", out, mask, 37, 0, 14)
                show(used)
                cursor = cell(0)

                @loop
                def dump():
                    i = cursor.v
                    break_if(i >= used)
                    show(out[i])
                    cursor.v = i + 1
            return 0

        with tempfile.TemporaryDirectory(prefix="water boundary ") as folder:
            work = Path(folder)
            stage_scenes(work, bytes(graph.edit_literal("motion", 340, 134)),
                         bytes(graph.edit_literal("motion", 340, 136)))
            source, program = work / "probe.hvb", work / "probe.nil"
            source.write_bytes(unit(link("nil.std.collections"), link("old_scene"), link("landscape"), main))
            subprocess.run([tools / "nilcompiler", "--quiet", "--no-bundle", "-I", stdlib,
                            "-I", work, "-I", terrain, source, "-o", program],
                           cwd=work, check=True, timeout=90)
            output = subprocess.check_output([tools / "nilinterpreter", "--strict-bounds", program],
                                             cwd=work, text=True, timeout=60)
        words = iter(map(int, output.splitlines()))

        def strokes():
            used = next(words)
            self.assertGreaterEqual(used, 0)
            self.assertEqual(used % 4, 0)
            data = list(islice(words, used))
            self.assertEqual(len(data), used)
            return data

        before, after = strokes(), strokes()
        self.assertIsNone(next(words, None))
        self.assertEqual(len(after), len(before) + 8)
        at = next(i for i in range(0, len(before), 4) if before[i:i + 4] != after[i:i + 4])
        self.assertEqual(after[at:at + 8], [332, 186, 5, 0xFDE0A2, 413, 161, 14, 0xC69A8F])
        self.assertEqual(after[at + 8:], before[at:])


if __name__ == "__main__":
    unittest.main()
