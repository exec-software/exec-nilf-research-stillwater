# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Verify debugger coverage and compare replayed observations with a saved report."""

import json
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_probes import checked_probe, compare, measure, summary
from nil_paths import hive_path, sdk_root


class ProbeRecords(unittest.TestCase):
    def test_require_complete_inputs_and_an_exact_stop(self):
        site = dict(function="phase", id=10, op="ret", line=68)
        event = dict(source="fold.hvb", function="phase", root=10, line=68, truncated=False,
                     nodes=[[10, "ret"], [9, "int", 12]], values={"9": 12}, pid=5, pc=15, run=1)

        def check(**changes):
            return checked_probe({**event, **changes}, site, "fold.hvb", "fold.hvb/phase/10")

        self.assertFalse({"pid", "pc", "source", "run"} & check().keys())
        for changes in (dict(source="step.hvb"), dict(line=67), dict(root=9), dict(values={}),
                        dict(truncated=True), dict(locals_truncated=True), dict(nodes=[])):
            with self.subTest(changes=changes), self.assertRaisesRegex(RuntimeError, "fold.hvb/phase/10"):
                check(**changes)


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

    def test_coverage_and_comparison(self):
        report = measure(self.sdk, 32)
        compact = summary(report)
        self.assertEqual(compact["coordinate"], 176)
        before, after = compact["generations"]
        self.assertEqual(before["readings"], [10, 8, 16])
        self.assertEqual(after["readings"], [10, 8, 0])
        for row in (before, after):
            self.assertEqual((row["probes"], row["visible_values"]), (34, 90))
        with self.assertRaisesRegex(ValueError, "--details"):
            compare(report, compact)
        saved = json.loads(json.dumps(report))
        saved["generations"][0]["instructions"]["step.hvb"] += 1
        compare(report, saved)
        probes = saved["generations"][1]["matching_probes"]
        probes["extra"] = None
        with self.assertRaisesRegex(ValueError, "Generation 2.*extra"):
            compare(report, saved)
        del probes["extra"]
        values = probes["trail.hvb/centerline/7"]["values"]
        self.assertEqual(values["3"], 1)
        values["3"] = True
        with self.assertRaisesRegex(ValueError, "Generation 2.*trail.hvb/centerline/7"):
            compare(report, saved)
        values["3"] = 1
        probes["fold.hvb/phase/10"]["values"]["9"] += 1
        with self.assertRaisesRegex(ValueError, "Generation 2.*fold.hvb/phase/10"):
            compare(report, saved)

    def test_node_and_edge_limits(self):
        # The return at node 10 has ten nodes and eleven edges upstream.
        for limit, node in ((8, 9), (10, 10)):
            with self.subTest(limit=limit), self.assertRaisesRegex(RuntimeError, f"fold.hvb/phase/{node}"):
                measure(self.sdk, limit)


if __name__ == "__main__":
    unittest.main()
