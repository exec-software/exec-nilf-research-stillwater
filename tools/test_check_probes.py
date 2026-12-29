# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Verify debugger coverage and compare replayed observations with a saved report."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_probes import compare, measure, summary
from nil_paths import hive_path, sdk_root
from walk import ENTRIES, TERRAIN, open_walk, probe


def terrain_line(name, statement):
    lines = (TERRAIN / name).read_text(encoding="utf-8").splitlines()
    number, = (n for n, line in enumerate(lines, 1) if line.strip().startswith(statement))
    return name, number


@unittest.skipUnless(os.name == "posix", "Live sessions require a POSIX host")
class ProbeWalk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.sdk = sdk_root()
            sys.path.insert(0, str(hive_path(cls.sdk)))
        except SystemExit as error:
            if os.environ.get("NIL_SDK"):
                raise
            raise unittest.SkipTest(str(error)) from error

        cls.report = measure(cls.sdk, 32)

    def test_original_report_shapes(self):
        report = self.report
        self.assertEqual(set(report), {"coordinate", "entry", "limit", "generations"})
        for row in report["generations"]:
            self.assertEqual(set(row), {"generation", "stdout", "graph_digests", "instructions",
                                        "sites", "matching_probes"})
        compact = summary(report)
        self.assertEqual(compact["coordinate"], 176)
        before, after = compact["generations"]
        self.assertEqual(before["readings"], [10, 8, 16])
        self.assertEqual(after["readings"], [10, 8, 0])
        for row in (before, after):
            self.assertEqual(set(row), {"generation", "readings", "instructions", "probes", "visible_values"})
            self.assertEqual((row["probes"], row["visible_values"]), (34, 90))
        with self.assertRaisesRegex(ValueError, "--details"):
            compare(report, compact)

    def test_compare_legacy_trail_versions(self):
        saved = json.loads(json.dumps(self.report))
        # The first report also included costs from the earlier compiler.
        for row in saved["generations"]:
            row["prior_instructions"] = row["instructions"].copy()
            row["instructions"]["step.hvb"] += 1
        saved["limit"] = 11
        compare(self.report, saved)
        saved["coordinate"] = 184
        with self.assertRaisesRegex(ValueError, "two-generation"):
            compare(self.report, saved)
        saved["coordinate"] = 176
        saved["generations"].reverse()
        with self.assertRaisesRegex(ValueError, "Generation 1"):
            compare(self.report, saved)
        saved["generations"].reverse()
        probes = saved["generations"][1]["matching_probes"]
        probes["fold.hvb/phase/10"]["values"]["9"] += 1
        with self.assertRaisesRegex(ValueError, "Generation 2.*fold.hvb/phase/10"):
            compare(self.report, saved)

    def test_phase_inputs_across_frontends(self):
        # Use one shared reference even though the callers have different
        # graphs, file names and instruction counts.
        with tempfile.TemporaryDirectory(prefix="phase inputs ") as folder:
            ref = Path(folder) / "phase.json"
            for name in ("step.ny", "step.matrix", "step.hvb"):
                with self.subTest(entry=name):
                    entry = Path(folder) / name
                    entry.write_bytes(probe(name))
                    option = "--save" if name == "step.ny" else "--against"
                    result = subprocess.check_output(
                        [self.sdk / "nilprofile", "--regress", entry, "-I", TERRAIN,
                         "--state", "u", "--require-all", "--function", "phase",
                         "--max-sites", "8", option, ref], timeout=60)
                    row = json.loads(result)
                    self.assertEqual((row["probes"], row["visible_values"]), (8, 32))
                    if option == "--against":
                        self.assertIs(row["matched"], True)

    def test_terrain_locals_across_frontends(self):
        from hive import capture_lines, compare_probes

        ridge = terrain_line("relief.ny", "return higher(west, east)")
        trail = terrain_line("erosion.matrix", "give contours::distance")
        reference = None
        for name in ENTRIES.values():
            with self.subTest(entry=name), open_walk(self.sdk, name, profile="counts") as live:
                live.wait(timeout=30)
                mark = live.vm.checkpoint("u", timeout=30)
                report = capture_lines(live.vm, mark, lines=[ridge, trail], timeout=30)
                state = report["state"]["u"]
                self.assertEqual((state["before"], state["after"]), (176, 184))
                hits = report["matching_probes"]
                self.assertEqual(hits["%s:%d" % ridge]["locals"],
                                 dict(depth=44, east=-38, seed=37, u=176, west=10))
                self.assertEqual(hits["%s:%d" % trail]["locals"], dict(axis=168, depth=44, u=176))
                if reference is None:
                    reference = report
                else:
                    compare_probes(report, reference)

    def test_losing_ridge_change_with_identical_output(self):
        from hive import ProbeMismatch, capture_lines, compare_probes

        ridge = terrain_line("relief.ny", "return higher(west, east)")
        original = (TERRAIN / "relief.ny").read_bytes()
        # The western ridge still wins. Only the debugger sees the eastern change.
        edited = original.replace(b"let east = higher(", b"let east = 1 + higher(")
        with open_walk(self.sdk, ENTRIES["hive"], profile="counts") as live:
            live.wait(timeout=30)
            mark = live.vm.checkpoint("u", timeout=30)
            before = capture_lines(live.vm, mark, lines=[ridge], timeout=30)
            live.push("relief.ny", edited, timeout=30)
            after = capture_lines(live.vm, mark, lines=[ridge], timeout=30)
            self.assertEqual(after["stdout"], before["stdout"])
            self.assertEqual(after["state"], before["state"])
            self.assertEqual(after["matching_probes"]["%s:%d" % ridge]["locals"]["east"], -37)
            with self.assertRaises(ProbeMismatch) as change:
                compare_probes(after, before)
            self.assertEqual(change.exception.site, "%s:%d" % ridge)
            self.assertEqual(change.exception.local, "east")
            live.push("relief.ny", original, timeout=30)
            restored = capture_lines(live.vm, mark, lines=[ridge], timeout=30)
            self.assertEqual(restored["generation"], 3)
            compare_probes(restored, before)

    def test_node_and_edge_limits(self):
        # The return at node 10 has ten nodes and eleven edges upstream.
        for limit, node in ((8, 9), (10, 10)):
            with self.subTest(limit=limit), self.assertRaisesRegex(RuntimeError, f"fold.hvb/phase/{node}"):
                measure(self.sdk, limit)


if __name__ == "__main__":
    unittest.main()
