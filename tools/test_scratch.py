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
from walk import ENTRIES, TERRAIN, compare, file_counts, paired_walk, probe, readings

FIRST = [8, 0, 8]  # Raw ridge height, trail distance, distance one cell east.


class ProbeOutput(unittest.TestCase):
    def test_file_counts_require_complete_accounting(self):
        view = dict(total=30, hotspots=[dict(file="step.ny", total=27)], unattributed=3,
                    truncated=False, remainder=0)
        self.assertEqual(file_counts(view), {"step.ny": 27, "<vm>": 3})
        for changes in (dict(total=31), dict(truncated=True), dict(remainder=1)):
            with self.subTest(changes=changes), self.assertRaises(RuntimeError):
                file_counts({**view, **changes})
        with self.assertRaisesRegex(RuntimeError, "pinned NIL SDK"):
            file_counts({})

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

        def altered(sdk, name, steps, move_trail, *, by_file):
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

    def test_paired_divergence(self):
        def shifted(sdk, name, steps, *, by_file):
            yield dict(pid=name, step=1, distance_before=8,
                       distance_after=9 if name == ENTRIES["hive"] else 8)

        with patch("walk.paired_walk", shifted):
            with self.assertRaisesRegex(RuntimeError, "step 1 in distance_after.*hive.*9"):
                list(compare(None, 1, compare_trail=True))
        with self.assertRaises(ValueError):
            list(compare(None, 3, move_trail=True, compare_trail=True))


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

    def test_nil_authored_terrain(self):
        from author_trail import generate, verify

        terrain, shifted = generate(self.sdk)
        self.assertEqual(set(terrain), {"trail.hvb", "fold.hvb", "contours.hvb"})
        for name, graph in terrain.items():
            self.assertEqual(graph, (TERRAIN / name).read_bytes())
        self.assertNotEqual(terrain["trail.hvb"], shifted)
        self.assertEqual(dict(verify(self.sdk, terrain, shifted)),
                         {name: (16, 0, 16) for name in ENTRIES})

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

    @unittest.skipUnless(os.name == "posix", "Live sessions require a POSIX host")
    def test_replay_same_cells(self):
        frames = list(compare(self.sdk, 5, compare_trail=True))
        self.assertEqual(len(set(frames[0]["pids"].values())), 3)
        self.assertEqual([f["ridge"] for f in frames], [10, 10, 9, 9, 7])
        for step, row in enumerate(frames, 1):
            self.assertNotIn("by_file", row)
            self.assertEqual(row["pids"], frames[0]["pids"])
            self.assertEqual(set(row["instructions"]), set(ENTRIES))
            for counts in row["instructions"].values():
                self.assertGreater(counts["before"], 0)
                self.assertEqual(counts["before"], counts["after"])
            self.assertEqual((row["step"], row["generations"], row["run"]), (step, (1, 2), step + 1))
            u = 168 + step * 8
            self.assertEqual(row["u"], u)
            for side, axis in (("before", 168), ("after", 184)):
                self.assertEqual(row["distance_" + side], abs(u - axis))
                self.assertEqual(row["east_" + side], abs(u + 8 - axis))

    @unittest.skipUnless(os.name == "posix", "Live sessions require a POSIX host")
    def test_costs_by_file(self):
        # The plain walk includes the cold run. Match its second run to the
        # first pair and compare the measured costs, including unnamed work.
        single = list(compare(self.sdk, 2, by_file=True))[1]
        paired, = compare(self.sdk, 1, compare_trail=True, by_file=True)
        for language, entry in ENTRIES.items():
            original = single["by_file"][language]
            self.assertGreater(original[entry], 0)
            self.assertGreater(original["<vm>"], 0)
            self.assertEqual(sum(original.values()), single["instructions"][language])
            self.assertEqual(original, paired["by_file"][language]["before"])
            for side in ("before", "after"):
                costs = paired["by_file"][language][side]
                self.assertEqual(sum(costs.values()), paired["instructions"][language][side])
                self.assertTrue({"relief.ny", "erosion.matrix", "trail.hvb"} <= costs.keys())

    @unittest.skipUnless(os.name == "posix", "Live sessions require a POSIX host")
    def test_detect_cursor_drift(self):
        name = ENTRIES["ny"]
        wrong = probe(name).replace(b"u = u + 8", b"u = u + 16")
        with patch("walk.probe", return_value=wrong):
            with self.assertRaisesRegex(RuntimeError, "Unexpected cursor.*step 1"):
                list(paired_walk(self.sdk, name, 1))


if __name__ == "__main__":
    unittest.main()
