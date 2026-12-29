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
from walk import TERRAIN, probe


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

    def test_node_and_edge_limits(self):
        # The return at node 10 has ten nodes and eleven edges upstream.
        for limit, node in ((8, 9), (10, 10)):
            with self.subTest(limit=limit), self.assertRaisesRegex(RuntimeError, f"fold.hvb/phase/{node}"):
                measure(self.sdk, limit)


if __name__ == "__main__":
    unittest.main()
