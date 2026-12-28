# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Compare three top-level terrain probes cold, on rerun and after an inline edit."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import hive_path, host_bin, sdk_root
from walk import ENTRIES, TERRAIN, probe, walk

FIRST = [8, 0, 8]  # Raw ridge height, trail distance, distance one cell east.


class Scratchpads(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.sdk = sdk_root()
        except SystemExit as error:
            if os.environ.get("NIL_SDK"):
                raise
            raise unittest.SkipTest(str(error)) from error
        cls.tools = host_bin(cls.sdk)
        if not (cls.tools / "nilcompiler").is_file():
            raise unittest.SkipTest("Build the Stillwater SDK before testing scratchpads")
        sys.path.insert(0, str(hive_path(cls.sdk)))

    def test_terrain(self):
        for name in ENTRIES.values():
            with self.subTest(entry=name), tempfile.TemporaryDirectory(prefix="step ") as work:
                (Path(work) / name).write_bytes(probe(name))
                subprocess.run([self.tools / "nilcompiler", "--quiet", "--no-bundle", "--no-stdlib",
                                "-I", TERRAIN, name, "-o", "step.nil"], cwd=work, check=True, timeout=90)
                result = subprocess.check_output([self.tools / "nilinterpreter", "--strict-bounds",
                                                  "step.nil"], cwd=work, text=True, timeout=60)
                self.assertEqual(list(map(int, result.splitlines())), FIRST)

    @unittest.skipUnless(os.name == "posix", "Live sessions require a POSIX host")
    def test_walk_and_move_trail(self):
        for name in ENTRIES.values():
            with self.subTest(entry=name):
                frames = list(walk(self.sdk, name, 3, move_trail=True))
                self.assertEqual(len({f["pid"] for f in frames}), 1)
                self.assertEqual([(f["generation"], f["run"]) for f in frames],
                                 [(1, 1), (1, 2), (2, 1)])
                self.assertEqual([[f["ridge"], f["distance"], f["east"]] for f in frames],
                                 [FIRST, [10, 8, 16], [10, 0, 8]])


if __name__ == "__main__":
    unittest.main()
