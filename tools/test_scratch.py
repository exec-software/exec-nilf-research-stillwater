# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Compare three top-level terrain probes cold, on rerun and after an inline edit."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import hive_path, host_bin, sdk_root
from walk import ENTRIES, TERRAIN, compare, probe, readings

FIRST = [8, 0, 8]  # Raw ridge height, trail distance, distance one cell east.


class ProbeOutput(unittest.TestCase):
    def test_readings(self):
        event = dict(exitCode=0, stdout=b"-3\n0\n8\n", stdout_bytes=7, stdout_truncated=False)
        self.assertEqual(readings(event, 2), (-3, 0, 8))
        for changes, message in (
            ({"exitCode": 7}, "status 7"),
            ({"stdout": None}, "missing captured stdout"),
            ({"stdout_bytes": 10}, "expected 10 stdout bytes"),
            ({"stdout_bytes": 20, "stdout_truncated": True}, "truncated to 7 of 20 bytes"),
        ):
            with self.subTest(changes=changes), self.assertRaisesRegex(RuntimeError, "step 2.*" + message):
                readings({**event, **changes}, 2)

    def test_incomplete_or_malformed_output(self):
        for data in (b"", b"1\n2\n", b"1\n2\n3\n4\n", b"1\n?\n3\n", b"1\n\xff\n3\n"):
            with self.subTest(data=data), self.assertRaisesRegex(RuntimeError, "step 3.*three integer lines"):
                readings(dict(exitCode=0, stdout=data, stdout_bytes=len(data), stdout_truncated=False), 3)

    def test_divergence_closes_all_walks(self):
        closed = set()

        def altered(sdk, name, steps, move_trail):
            try:
                for step in range(1, steps + 1):
                    distance = 99 if step == 2 and name == ENTRIES["matrix"] else 8
                    yield dict(pid=name, step=step, generation=1, run=step,
                               ridge=10, distance=distance, east=16)
            finally:
                closed.add(name)

        with patch("walk.walk", altered):
            rows = compare(None, 5)
            self.assertEqual(next(rows)["distance"], 8)
            with self.assertRaisesRegex(RuntimeError, "step 2 in distance.*matrix.*99"):
                next(rows)
            self.assertEqual(closed, set(ENTRIES.values()))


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
        for moved in (False, True):
            with self.subTest(move_trail=moved):
                frames = list(compare(self.sdk, 5, move_trail=moved))
                self.assertEqual(set(frames[0]["pids"]), set(ENTRIES))
                self.assertEqual(len(set(frames[0]["pids"].values())), 3)
                self.assertTrue(all(f["pids"] == frames[0]["pids"] for f in frames))
                self.assertEqual([(f["generation"], f["run"]) for f in frames],
                                 [(1, 1), (1, 2), (2, 1), (2, 2), (2, 3)] if moved else
                                 [(1, 1), (1, 2), (1, 3), (1, 4), (1, 5)])
                distances = [0, 8, 0, 8, 16] if moved else [0, 8, 16, 24, 32]
                self.assertEqual([f["ridge"] for f in frames], [8, 10, 10, 9, 9])
                self.assertEqual([f["distance"] for f in frames], distances)
                self.assertEqual([f["east"] for f in frames], [d + 8 for d in distances])


if __name__ == "__main__":
    unittest.main()
